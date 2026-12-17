// Render: abre la plantilla del estilo en un navegador sin ventana, dibuja cada fotograma
// y se lo pasa a ffmpeg. Usa varios hilos (RENDER_HILOS) y al final junta video + audio.
import fs from "node:fs";
import path from "node:path";
import http from "node:http";
import { chromium } from "playwright";
import { CFG, FORMATOS, DIR_LISTOS } from "./config.js";
import { dirProyecto, leer, guardar } from "./proyectos.js";
import { leerEstilo } from "./estilos.js";
import { servirArchivo } from "./estatico.js";
import { ffmpeg, ffmpegTubo } from "./ff.js";
import { mezclar } from "./audio.js";

const LOTE = 6; // fotogramas por viaje al navegador

function buscarChrome() {
  if (CFG.chrome) return CFG.chrome;
  const candidatos = process.platform === "win32"
    ? [] // en Windows usamos el Chromium que instala Playwright
    : ["/usr/bin/google-chrome", "/usr/bin/chromium", "/usr/bin/chromium-browser"];
  return candidatos.find((c) => fs.existsSync(c)) || undefined;
}

export async function abrirNavegador() {
  return chromium.launch({
    executablePath: buscarChrome(),
    args: ["--ignore-gpu-blocklist", "--enable-gpu-rasterization", "--disable-dev-shm-usage", "--autoplay-policy=no-user-gesture-required"],
  });
}

// servidor temporal para que el navegador lea la plantilla y los datos del proyecto
export function servidorTemporal() {
  return new Promise((res) => {
    const s = http.createServer((req, r) => { if (!servirArchivo(req, r, req.url)) { r.writeHead(404); r.end(); } });
    s.listen(0, "127.0.0.1", () => res({ s, base: `http://127.0.0.1:${s.address().port}` }));
  });
}

export async function abrirPagina(nav, base, proyecto, fmt) {
  const pag = await nav.newPage({ viewport: { width: fmt.w, height: fmt.h }, deviceScaleFactor: 1 });
  const errores = [];
  pag.on("pageerror", (e) => errores.push(e.message));
  await pag.goto(`${base}/estilos/${proyecto.estilo}/plantilla.html?p=${encodeURIComponent(proyecto.id)}&f=${encodeURIComponent(proyecto.formato)}&render=1`);
  try {
    await pag.waitForFunction(() => window.__listo === true || window.__error, null, { timeout: 90000 });
  } catch { throw new Error("La plantilla no terminó de cargar. " + errores.join(" | ")); }
  const err = await pag.evaluate(() => window.__error || null);
  if (err) throw new Error("La plantilla falló: " + err);
  return pag;
}

export async function fotogramas(id, segundos, salidaDir) {
  // saca imágenes sueltas (para revisar o para la portada)
  const proyecto = leer(id, "proyecto.json");
  const fmt = FORMATOS[proyecto.formato];
  const { s, base } = await servidorTemporal();
  const nav = await abrirNavegador();
  try {
    const pag = await abrirPagina(nav, base, proyecto, fmt);
    fs.mkdirSync(salidaDir, { recursive: true });
    const archivos = [];
    for (const [i, t] of segundos.entries()) {
      const [b64] = await pag.evaluate(([t]) => window.__frames(t, 1, 0, 0.92), [t]);
      const f = path.join(salidaDir, `f${String(i + 1).padStart(2, "0")}.jpg`);
      fs.writeFileSync(f, Buffer.from(b64, "base64"));
      archivos.push(f);
    }
    return archivos;
  } finally { await nav.close(); s.close(); }
}

export async function render(id, avisar = () => {}) {
  // modo diálogos: la voz sale del audio de los clips. Si un clip se rehízo después de armar la voz, la voz vieja ya no
  // coincide con el video (se desfasa): se vuelve a armar sola antes de renderizar.
  const pr0 = leer(id, "proyecto.json");
  if (pr0?.opciones?.modo === "dialogos") {
    const voz = path.join(dirProyecto(id), "voz.mp3"), clips = path.join(dirProyecto(id), "clips");
    const tVoz = fs.existsSync(voz) ? fs.statSync(voz).mtimeMs : 0;
    const nuevos = fs.existsSync(clips) && fs.readdirSync(clips).some((x) => /^escena-\d+\.(mp4|mov|webm)$/i.test(x) && fs.statSync(path.join(clips, x)).mtimeMs > tVoz);
    if (tVoz && nuevos) {
      avisar({ paso: "render", progreso: 0.01, msg: "Hay clips nuevos: vuelvo a sacar las voces de los clips para que queden en sincronía…" });
      const { hacerVoz } = await import("./voz.js");
      await hacerVoz(id, (a) => avisar({ ...a, paso: "render", progreso: 0.02 }));
    }
  }
  const proyecto = leer(id, "proyecto.json");
  const tiempos = leer(id, "tiempos.json");
  const guion = leer(id, "guion.json");
  if (!tiempos) throw new Error(leerEstilo(proyecto.estilo)?.importado ? "No se pudo transcribir la narración: revisa ELEVENLABS_API_KEY (Speech to Text) en el .env y dale «Rehacer»." : "Primero hace falta la voz.");
  const estilo = leerEstilo(proyecto.estilo);
  const fmt = FORMATOS[proyecto.formato];
  const dir = dirProyecto(id);
  const tmp = path.join(dir, "_render"); fs.rmSync(tmp, { recursive: true, force: true }); fs.mkdirSync(tmp);
  // Papel y recorte va a 60 cuadros (el corte que atraviesa la pantalla se nota a 30); en el panel se puede bajar a 30
  const fps = (!estilo.render && ({ alta: 60, media: 30 }[(proyecto.opciones || {}).fluidez] || estilo.fps)) || CFG.fps;
  const portadaEn = estilo.recortes ? Math.min(tiempos.duracion - 0.2, (await import("./recortes.js")).armar(guion, tiempos)[0].tk + 0.5) : estilo.portadaEn ?? 1.2;
  const total = Math.ceil(tiempos.duracion * fps);
  const hilos = Math.min(CFG.hilos, Math.max(1, Math.floor(total / 60)));
  const t0 = Date.now();

  // Cine · Toma continua (Wan 3.0): el clip ya trae imagen, diálogo y sonido; solo se ajusta y se le queman los subtítulos
  // videos que ya vienen hechos (Trauma · Mitos 3D): solo gancho + subtítulos dinámicos en el área segura y audio a -14 LUFS
  if (estilo.render === "importado") {
    const { renderImportado } = await import("./importado.js");
    await renderImportado(id, avisar, tmp);
    return await terminar();
  }
  if (estilo.render === "wan") {
    const { renderWan } = await import("./wan.js");
    await renderWan(id, avisar, tmp);
    return await terminar();
  }

  avisar({ paso: "render", progreso: 0, msg: "Preparando el audio…" });
  let sugerida = null; // sin música propia: la que recomienda la fábrica (generadas del nicho, del estilo o la biblioteca)
  try { const B = await import("./banco.js"); const o = await B.opcionesMusica(id); if (o.recomendada) sugerida = B.archivoMusica(o.recomendada); } catch {}
  const mezcla = await mezclar({ estilo, guion, tiempos, voz: path.join(dir, "voz.mp3"), salida: path.join(tmp, "mezcla.m4a"), tmp: path.join(tmp, "sfx"), dirProyecto: dir, sugerida, opciones: proyecto.opciones || {} });

  // estilos de imagen fija y larga duración: render directo con ffmpeg (sin navegador), mucho más rápido
  if (estilo.render === "ffmpeg") {
    let extraASS = "";
    if (estilo.preparar === "corporativo" && guion.modo === "rafaga") { // video de marca de 60-75 s cortado al golpe de la música (core/rafaga.js)
      const R = await import("./rafaga.js");
      const propia = ["musica.mp3", "musica.m4a", "musica.wav"].map((n) => path.join(dir, n)).find((f) => fs.existsSync(f));
      const soloVideo = await R.renderRafaga({ id, guion, tiempos, fmt, tmp, avisar, musica: propia || sugerida });
      avisar({ paso: "render", progreso: 1, msg: "Juntando video y audio…" });
      const final = path.join(dir, "final.mp4");
      await ffmpeg(["-i", soloVideo, "-i", mezcla, "-c:v", "copy", "-c:a", "copy", "-shortest", "-movflags", "+faststart", final]);
      await ffmpeg(["-ss", String(estilo.portadaEn ?? 1.2), "-i", final, "-frames:v", "1", "-q:v", "2", path.join(dir, "portada.jpg")]);
      return await terminar();
    }
    if (estilo.preparar === "corporativo") { // material real + tomas de Wan, con sobreimpresos
      const C = await import("./corporativo.js");
      await C.prepararCorporativo(id, avisar);
      extraASS = C.sobreimpresos(guion, tiempos, fmt);
    } else {
      const { prepararHistoria } = await import("./historia.js");
      await prepararHistoria(id, avisar);
    }
    const { renderImagenes } = await import("./render-ffmpeg.js");
    // Historia en tinta (15 dic 2026): gancho grande arriba mientras se dice la escena 1 + subtítulos dinámicos de 1-3 palabras
    // (los mismos de Trauma: core/importado.js), todo dentro del área segura de 1080×1920
    let assPropio = null;
    if (estilo.subtitulos === "dinamicos") {
      const I = await import("./importado.js");
      const p0 = tiempos.escenas?.[0]?.palabras || [], finGancho = Math.min(4.5, Math.max(2, (p0.at(-1)?.t1 ?? 2.5) + 0.3));
      const conSubs = (proyecto.opciones || {}).subtitulos !== "no";
      const gancho = String(guion.gancho || guion.escenas?.[0]?.voz || "").trim();
      assPropio = I.archivoASS({ ...guion, gancho }, conSubs ? tiempos : { ...tiempos, escenas: [] }, { acento: guion.acento, finGancho, letrasGancho: 15, tamGancho: 130 });
    }
    const soloVideo = await renderImagenes({ id, guion, tiempos, estilo, fmt, tmp, avisar, extraASS, assPropio });
    avisar({ paso: "render", progreso: 1, msg: "Juntando video y audio…" });
    const final = path.join(dir, "final.mp4");
    await ffmpeg(["-i", soloVideo, "-i", mezcla, "-c:v", "copy", "-c:a", "copy", "-shortest", "-movflags", "+faststart", final]);
    await ffmpeg(["-ss", String(estilo.portadaEn ?? 1.2), "-i", final, "-frames:v", "1", "-q:v", "2", path.join(dir, "portada.jpg")]);
    return await terminar();
  }

  const { s, base } = await servidorTemporal();
  const nav = await abrirNavegador();
  let hechos = 0;
  try {
    if (estilo.recortes) {
      const { prepararRecortes } = await import("./recortes.js");
      await prepararRecortes(id, avisar);
    } else if (estilo.preparar === "historia") {
      const { prepararHistoria } = await import("./historia.js");
      await prepararHistoria(id, avisar);
    }
    if (estilo.preparar === "mapas") {
      const { prepararMapa } = await import("./mapas.js");
      await prepararMapa(id, avisar, { abrirPagina, nav, base, fmt });
    }
    const tramo = Math.ceil(total / hilos);
    const segmentos = [];
    await Promise.all(Array.from({ length: hilos }, async (_, h) => {
      const desde = h * tramo, hasta = Math.min(total, desde + tramo);
      if (desde >= hasta) return;
      const seg = path.join(tmp, `seg${h}.mp4`); segmentos[h] = seg;
      const pag = await abrirPagina(nav, base, proyecto, fmt);
      const tubo = ffmpegTubo(["-f", "image2pipe", "-c:v", "mjpeg", "-framerate", String(fps), "-i", "-",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-maxrate", fps > 40 ? "14M" : "9M", "-bufsize", "18M", "-pix_fmt", "yuv420p", "-r", String(fps), seg]);
      for (let f = desde; f < hasta; f += LOTE) {
        const n = Math.min(LOTE, hasta - f);
        const lote = await pag.evaluate(([t, n, dt]) => window.__frames(t, n, dt, 0.9), [f / fps, n, 1 / fps]);
        for (const b64 of lote) await tubo.escribir(Buffer.from(b64, "base64"));
        hechos += n;
        const seg_ = (Date.now() - t0) / 1000;
        const falta = hechos ? Math.round((seg_ / hechos) * (total - hechos)) : 0;
        avisar({ paso: "render", progreso: hechos / total, msg: `Dibujando ${hechos} de ${total} fotogramas · faltan ~${falta < 90 ? falta + " s" : Math.round(falta / 60) + " min"}` });
      }
      await tubo.cerrar();
      await pag.close();
    }));

    avisar({ paso: "render", progreso: 1, msg: "Juntando video y audio…" });
    const lista = path.join(tmp, "lista.txt");
    fs.writeFileSync(lista, segmentos.filter(Boolean).map((p) => `file '${p.replace(/\\/g, "/")}'`).join("\n"));
    const soloVideo = path.join(tmp, "video.mp4");
    await ffmpeg(["-f", "concat", "-safe", "0", "-i", lista, "-c", "copy", soloVideo]);
    const final = path.join(dir, "final.mp4");
    await ffmpeg(["-i", soloVideo, "-i", mezcla, "-c:v", "copy", "-c:a", "copy", "-shortest", "-movflags", "+faststart", final]);

    // portada + texto para subir
    const pag = await abrirPagina(nav, base, proyecto, fmt);
    const [b64] = await pag.evaluate(([t]) => window.__frames(t, 1, 0, 0.92), [portadaEn]);
    fs.writeFileSync(path.join(dir, "portada.jpg"), Buffer.from(b64, "base64"));
  } finally { await nav.close(); s.close(); }
  return await terminar();

  async function terminar() {
  try { const { mejoraAuto } = await import("./revision.js"); await mejoraAuto(id); } catch (e) { console.error("Mejoras automáticas:", e.message); }
  const nombre = `${id}-${proyecto.formato.replace(":", "x")}`;
  fs.copyFileSync(path.join(dir, "final.mp4"), path.join(DIR_LISTOS, `${nombre}.mp4`));
  fs.copyFileSync(path.join(dir, "portada.jpg"), path.join(DIR_LISTOS, `${nombre}.jpg`));
  fs.writeFileSync(path.join(DIR_LISTOS, `${nombre}.txt`), textoParaSubir(guion, estilo, tiempos, leer(id, "fondo.json")));
  fs.rmSync(tmp, { recursive: true, force: true });
  try { const { revisar } = await import("./revision.js"); await revisar(id); } catch (e) { console.error("Revisión antes de publicar:", e.message); }
  return { segundos: Math.round((Date.now() - t0) / 1000), archivo: `listos/${nombre}.mp4` };
  }
}

export function textoParaSubir(guion, estilo, tiempos, fondo) {
  const s = guion.subir || {};
  const lineas = [s.titulo || guion.titulo || "", "", s.descripcion || ""];
  // capítulos (útiles en YouTube largo)
  if (tiempos?.duracion > 120) {
    const caps = guion.escenas.map((e, i) => ({ e, t: tiempos.escenas[i]?.ini })).filter((x) => x.e.capitulo);
    if (caps.length) {
      lineas.push("", ...caps.map(({ e, t }, i) => `${i === 0 ? "0:00" : `${Math.floor(t / 60)}:${String(Math.floor(t % 60)).padStart(2, "0")}`} ${e.capitulo}`));
    }
  }
  if (s.hashtags?.length) lineas.push("", s.hashtags.join(" "));
  if (guion.fuentes?.length) lineas.push("", "Fuentes:", ...guion.fuentes.map((f) => `- ${f.dato}: ${f.url}`));
  if (fondo?.credito) lineas.push("", fondo.credito);
  if (estilo.creditos) lineas.push("", estilo.creditos);
  return lineas.join("\n").trim() + "\n";
}
