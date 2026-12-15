// Videos que ya vienen hechos (shorts 3D de Higgsfield/Seedance, Flow/Omni…): la fábrica NO los genera, solo les pone
// el título de gancho (0-3 s), subtítulos dinámicos palabra por palabra y el audio a -14 LUFS, y los deja listos para
// programar en la cuenta de GHL de su marca (p. ej. Trauma, con GHL_TOKEN_TRAUMA / GHL_LOCATION_ID_TRAUMA).
//
// Zonas (esquema «Ultra-Segura Cross-Platform», 1080×1920, sirve igual en TikTok, Reels y Shorts sin recortes):
//   arriba 250 px (pestañas Siguiendo / Para ti) · abajo 510 px (usuario, descripción, audio)
//   derecha 180 px (perfil, like, comentar, guardar) · izquierda 90 px
//   → área útil 810 × 1160 px: x 90-900, y 250-1410. Gancho en la franja de arriba del área; subtítulos en el tercio de abajo.
import fs from "node:fs";
import path from "node:path";
import { RAIZ } from "./config.js";
import { crearProyecto, dirProyecto, leer, guardar, listarProyectos, marcar } from "./proyectos.js";
import { leerEstilo } from "./estilos.js";
import { ffmpeg, duracion } from "./ff.js";
import { leerAjustes, guardarAjustes } from "./ajustes.js";

export const ZONA = { W: 1080, H: 1920, arriba: 250, abajo: 510, izq: 90, der: 180 };
export const AREA = { x0: ZONA.izq, x1: ZONA.W - ZONA.der, y0: ZONA.arriba, y1: ZONA.H - ZONA.abajo }; // 90-900 × 250-1410
const CX = (AREA.x0 + AREA.x1) / 2; // 495: centro del área útil (no del lienzo: la columna de botones va a la derecha)

export const fuenteDe = (id) => path.join(dirProyecto(id), "clips", "fuente.mp4");
const rutaFiltro = (f) => f.replace(/\\/g, "/").replace(/:/g, "\\:").replace(/'/g, "\\'");

// ---------------- importar: un proyecto por video (no repite el mismo enlace o archivo) ----------------
// lista: [{ url | archivo, tema, gancho? }] · también acepta texto: una línea por video «url | tema | gancho opcional»
export function leerLista(texto) {
  return String(texto || "").split(/\r?\n/).map((l) => l.trim()).filter((l) => l && !l.startsWith("#")).map((l) => {
    const [fuente, tema = "", gancho = ""] = l.split("|").map((x) => x.trim());
    return /^https?:\/\//i.test(fuente) ? { url: fuente, tema, gancho } : { archivo: fuente, tema, gancho };
  });
}

export function asegurarNicho(marca) {
  const dir = path.join(RAIZ, "investigacion", "nichos"), f = path.join(dir, `${marca}.json`);
  if (fs.existsSync(f)) return;
  fs.mkdirSync(dir, { recursive: true });
  // sin este archivo la fábrica usaría el de Levania (sus hashtags y cierres) en los copys
  fs.writeFileSync(f, JSON.stringify({
    id: marca, nombre: marca[0].toUpperCase() + marca.slice(1), canal: marca,
    descripcion: "Shorts 3D estilo documental que desmienten mitos y cuentan lo que realmente pasó (historia, ciencia, cuerpo humano, animales).",
    marca: "Narrador seguro y directo; datos verificables; nada de sensacionalismo médico.",
    hashtags: ["#mitos", "#sabiasque", "#datoscuriosos", "#ciencia", "#historia"], cierres: [], estilos: ["trauma-zack"],
  }, null, 2));
}

export function importar(lista, { marca = "trauma", estilo = "trauma-zack" } = {}) {
  asegurarNicho(marca);
  const ya = new Set(listarProyectos().map((p) => p.fuente?.url || p.fuente?.archivo).filter(Boolean));
  const creados = [], repetidos = [];
  for (const x of lista) {
    const clave = x.url || x.archivo; if (!clave) continue;
    if (ya.has(clave)) { repetidos.push(clave); continue; }
    if (x.archivo && !fs.existsSync(x.archivo)) throw new Error(`No encuentro el archivo ${x.archivo}`);
    const tema = x.tema || path.basename(String(clave)).replace(/\.mp4$/i, "");
    const p = crearProyecto({ estilo, titulo: `${marca} ${tema}`, idea: tema, opciones: { subtitulos: "si", gancho: ganchoInicial() } });
    p.nicho = marca; p.canal = marca; p.fuente = x.url ? { url: x.url } : { archivo: path.resolve(x.archivo) };
    guardar(p.id, "proyecto.json", p);
    if (x.gancho) guardar(p.id, "guion.json", { titulo: tema, gancho: x.gancho, escenas: [] });
    ya.add(clave); creados.push(p.id);
  }
  return { creados, repetidos };
}

// ---------------- paso «voz»: bajar el video, sacar su audio y los tiempos de cada palabra ----------------
async function bajar(id, avisar) {
  const p = leer(id, "proyecto.json"), destino = fuenteDe(id);
  if (fs.existsSync(destino) && fs.statSync(destino).size > 10000) return destino;
  fs.mkdirSync(path.dirname(destino), { recursive: true });
  if (p.fuente?.archivo) { fs.copyFileSync(p.fuente.archivo, destino); return destino; }
  if (!p.fuente?.url) throw new Error("Este video no tiene fuente: súbelo como clips/fuente.mp4 o vuelve a importarlo con su enlace.");
  avisar({ paso: "voz", progreso: 0.05, msg: "Bajando el video…" });
  const r = await fetch(p.fuente.url, { signal: AbortSignal.timeout(300000) });
  if (!r.ok) throw new Error(`No pude bajar el video (${r.status}). Revisa el enlace o súbelo como clips/fuente.mp4.`);
  fs.writeFileSync(destino, Buffer.from(await r.arrayBuffer()));
  return destino;
}

// oraciones (para el guion y el panel) a partir de las palabras con tiempo
function oraciones(palabras) {
  const out = []; let cur = [];
  for (const [i, w] of palabras.entries()) {
    cur.push(w);
    if (/[.!?…]$/.test(w.w) || i === palabras.length - 1) { out.push(cur); cur = []; }
  }
  return out;
}

// sin transcripción: reparte las palabras del guion a lo largo del audio (aprox.)
function estimar(texto, D) {
  const ws = String(texto || "").split(/\s+/).filter(Boolean); if (!ws.length) return [];
  const a = 0.2, paso = Math.max(0.2, (D - 0.6) / ws.length);
  return ws.map((w, j) => ({ w, t0: a + j * paso, t1: a + (j + 1) * paso - 0.03 }));
}

// ElevenLabs Speech to Text con el error real (la de wan.js se lo traga: así no se sabía por qué fallaba)
async function transcribirEleven(audio) {
  const { CFG } = await import("./config.js");
  if (!CFG.elevenKey) return { error: "falta ELEVENLABS_API_KEY en el .env" };
  // 30 nov 2026: al pegar la llave nueva salía «fetch failed» sin más. Se limpia la llave (comillas, espacios, caracteres
  // invisibles que trae el copiar/pegar) y se dice la causa real; los cortes de red se reintentan 3 veces.
  const llave = String(CFG.elevenKey).replace(/^["']|["']$/g, "").replace(/[^\x21-\x7E]/g, "");
  const sucia = llave !== CFG.elevenKey;
  let ultimo = "";
  for (let intento = 1; intento <= 3; intento++) {
    try {
      const fd = new FormData();
      fd.append("model_id", "scribe_v1"); fd.append("language_code", "spa");
      fd.append("file", new Blob([fs.readFileSync(audio)], { type: "audio/mpeg" }), "voz.mp3");
      const r = await fetch("https://api.elevenlabs.io/v1/speech-to-text", { method: "POST", headers: { "xi-api-key": llave }, body: fd, signal: AbortSignal.timeout(180000) });
      const t = await r.text();
      if (!r.ok) {
        if (r.status >= 500 && intento < 3) { ultimo = `ElevenLabs respondió ${r.status}`; await new Promise((ok) => setTimeout(ok, 3000 * intento)); continue; }
        const permiso = /permission|speech_to_text/i.test(t) || r.status === 401;
        return { error: `ElevenLabs respondió ${r.status}${permiso ? " (tu llave no tiene permiso de Speech to Text, o la llave del .env no es la que editaste: en elevenlabs.io → Developers → API Keys, activa «Speech to Text» y revisa que sea la misma)" : ""}: ${t.slice(0, 160)}` };
      }
      const j = JSON.parse(t);
      const ws = (j.words || []).filter((w) => w.type === "word" && String(w.text).trim()).map((w) => ({ w: String(w.text).trim(), t0: +w.start, t1: +w.end }));
      return ws.length ? { palabras: ws } : { error: "ElevenLabs no encontró palabras (¿el video trae narración?)" };
    } catch (e) {
      const causa = e.cause ? ` (${e.cause.code || ""} ${e.cause.message || e.cause}`.replace(/\s+/g, " ").trim() + ")" : "";
      ultimo = `${e.name === "TimeoutError" ? "tardó más de 3 min" : e.message}${causa ? " " + causa.trim() : ""}`;
      if (/header/i.test(ultimo)) break; // llave con caracteres inválidos: reintentar no sirve
      if (intento < 3) await new Promise((ok) => setTimeout(ok, 3000 * intento));
    }
  }
  const pista = /header/i.test(ultimo) ? " · la llave del .env trae caracteres raros: vuelve a pegarla limpia"
    : /ENOTFOUND|EAI_AGAIN|ECONNREFUSED|ECONNRESET|ETIMEDOUT|UND_ERR|certificate|tardó/i.test(ultimo) ? " · no se pudo conectar con ElevenLabs desde este equipo (internet, antivirus o VPN): vuelve a darle «Rehacer» en un momento" : "";
  return { error: `ElevenLabs: ${ultimo}${pista}${sucia ? " (la llave traía comillas o espacios: ya se limpian solos)" : ""}` };
}

// respaldo: Gemini escucha el audio y devuelve cada palabra con su tiempo (aprox., ±0.2 s)
async function transcribirGemini(audio, D) {
  const { CFG } = await import("./config.js");
  if (!CFG.geminiKey) return { error: "sin GEMINI_API_KEY" };
  try {
    const { gemini, jsonDe } = await import("./llm.js");
    const datos = fs.readFileSync(audio).toString("base64");
    const r = await gemini("Transcribes narraciones en español palabra por palabra con su tiempo exacto en segundos. Devuelve SOLO JSON.",
      [{ type: "image", source: { media_type: "audio/mp3", data: datos } },
       { type: "text", text: `Transcribe esta narración (dura ${D.toFixed(1)} s) palabra por palabra, con la puntuación pegada a cada palabra. JSON: {"palabras":[{"w":"palabra","t0":0.00,"t1":0.31}]}` }]);
    const j = jsonDe(r.texto);
    const ws = (j.palabras || []).filter((x) => String(x.w || "").trim()).map((x) => ({ w: String(x.w).trim(), t0: Math.max(0, +x.t0 || 0), t1: Math.min(D, +x.t1 || 0) })).filter((x) => x.t1 > x.t0);
    return ws.length > 5 ? { palabras: ws } : { error: "Gemini no devolvió las palabras" };
  } catch (e) { return { error: `Gemini: ${e.message.slice(0, 160)}` }; }
}

export async function prepararImportado(id, avisar = () => {}) {
  try { return await prepararImportadoX(id, avisar); }
  catch (e) { const p = leer(id, "proyecto.json"); if (p) { p.errorVoz = e.message; guardar(id, "proyecto.json", p); } throw e; }
}

async function prepararImportadoX(id, avisar = () => {}) {
  const fuente = await bajar(id, avisar);
  const dir = dirProyecto(id), voz = path.join(dir, "voz.mp3");
  avisar({ paso: "voz", progreso: 0.3, msg: "Sacando el audio de la narración…" });
  await ffmpeg(["-i", fuente, "-vn", "-ac", "1", "-ar", "44100", "-b:a", "160k", voz]);
  const D = await duracion(fuente);
  const g = leer(id, "guion.json") || {};
  let palabras = Array.isArray(g.palabras) && g.palabras.length ? g.palabras : null, origen = "guion";
  const fallas = [];
  if (!palabras) {
    avisar({ paso: "voz", progreso: 0.5, msg: "Transcribiendo la narración (ElevenLabs) para los subtítulos…" });
    const r = await transcribirEleven(voz); palabras = r.palabras; origen = "elevenlabs"; if (r.error) fallas.push(r.error);
  }
  if (!palabras?.length) {
    avisar({ paso: "voz", progreso: 0.6, msg: "ElevenLabs no transcribió: pruebo con Gemini…" });
    const r = await transcribirGemini(voz, D); palabras = r.palabras; origen = "gemini"; if (r.error) fallas.push(r.error);
  }
  if (!palabras?.length) {
    const texto = (g.escenas || []).map((e) => e.voz || e.texto).join(" ");
    palabras = estimar(texto, D); origen = "estimadas";
    if (!palabras.length) throw new Error(`No pude transcribir la narración. ${fallas.join(" · ")}`);
  }
  // el guion se arma (o se completa) con lo que dice la narración: una escena por oración. El gancho no se toca.
  const ors = oraciones(palabras);
  const escenas = ors.map((ws) => ({ tipo: "narracion", voz: ws.map((w) => w.w).join(" ") }));
  const nuevo = { ...g, titulo: g.titulo || leer(id, "proyecto.json").idea, escenas: g.escenas?.length ? g.escenas : escenas, transcripcion: origen };
  guardar(id, "guion.json", nuevo);
  const tiempos = {
    duracion: D, prueba: false, sinVoz: false, modelo: "narracion-del-video", subtitulos: origen,
    escenas: ors.map((ws, i) => ({ ini: i ? ws[0].t0 : 0, finVoz: ws.at(-1).t1, fin: i < ors.length - 1 ? ors[i + 1][0].t0 : D, palabras: ws })),
  };
  guardar(id, "tiempos.json", tiempos);
  // sin gancho: lo escribe la IA del servidor (Gemini/Claude) leyendo la narración; si no hay IA, lo escribe Richie en el panel o Claude Code
  if (!nuevo.gancho) {
    try { avisar({ paso: "voz", progreso: 0.9, msg: "Escribiendo el gancho y los títulos…" }); Object.assign(nuevo, await escribirConIA(id)); } catch (e) { if (e.message !== "SIN_IA") console.warn("Gancho con IA:", e.message); }
  }
  marcar(id, "guion", nuevo.gancho ? "listo" : "pendiente");
  { const p2 = leer(id, "proyecto.json"); if (p2?.errorVoz) { delete p2.errorVoz; guardar(id, "proyecto.json", p2); } }
  avisar({ paso: "voz", progreso: 1, msg: nuevo.gancho ? "Listo." : "Listo. Falta el gancho (título de 0-3 s): escríbelo en el guion o pídeselo a Claude Code." });
  return { duracion: D, palabras: palabras.length, origen, gancho: !!nuevo.gancho };
}

// ---------------- gancho, títulos y descripción con la IA del servidor (sin IA: SIN_IA) ----------------
export async function escribirConIA(id) {
  const { hayIA, pedir, jsonDe } = await import("./llm.js");
  if (!hayIA()) throw new Error("SIN_IA");
  const g = leer(id, "guion.json") || {}, narr = (g.escenas || []).map((e) => e.voz || e.texto).join(" ").slice(0, 2000);
  if (!narr.trim()) throw new Error("No hay narración transcrita.");
  const reglas = fs.readFileSync(path.join(RAIZ, "estilos", "trauma-zack", "GUION.md"), "utf8");
  const sistema = `Escribes el texto de pantalla y la publicación de un Short 3D que desmiente un mito, en español de México. Sigue estas reglas:\n${reglas}\nUsa SOLO lo que dice la narración: no agregues datos. Devuelve SOLO JSON: {"gancho":"...","subir":{"titulos":["...","...","..."],"descripcion":"...","hashtags":["#...","#...","#..."]}}`;
  const j = jsonDe(await pedir(sistema, `Narración del video:\n${narr}`));
  if (!String(j.gancho || "").trim()) throw new Error("La IA no devolvió el gancho.");
  const nuevo = { ...leer(id, "guion.json"), gancho: String(j.gancho).trim(), subir: { ...(g.subir || {}), ...(j.subir || {}) }, ganchoPor: "ia" };
  guardar(id, "guion.json", nuevo);
  ponerTema(id);
  return { gancho: nuevo.gancho, subir: nuevo.subir };
}

// ---------------- «Copiar para Claude»: el mismo pedido de la IA, para pegarlo en el chat de Claude y pegar de vuelta su respuesta ----------------
export function pedidoClaude(id) {
  const g = leer(id, "guion.json") || {}, narr = (g.escenas || []).map((e) => e.voz || e.texto).join(" ");
  if (!narr.trim()) throw new Error("Todavía no está la transcripción: espera a que termine de procesar (o dale «Rehacer»).");
  const reglas = fs.readFileSync(path.join(RAIZ, "estilos", "trauma-zack", "GUION.md"), "utf8");
  return `Escribe el gancho de pantalla y la publicación de este Short 3D de Trauma (desmiente un mito), en español de México.

REGLAS (de la fábrica):
${reglas}

NARRACIÓN DEL VIDEO (transcrita):
${narr}

Usa solo lo que dice la narración; si algún dato te parece dudoso, dímelo aparte. Devuelve SOLO este JSON (sin texto antes ni después):
{"gancho":"3-7 palabras con *palabra* clave","subir":{"titulos":["…","…","…"],"descripcion":"2-3 líneas que cierran con una pregunta del tema","hashtags":["#…","#…","#…"]}}`;
}

export async function respuestaClaude(id, texto) {
  const { jsonDe } = await import("./llm.js");
  let j; // el celular cambia las comillas por “curvas”: se enderezan si no se deja leer así
  try { j = jsonDe(String(texto)); } catch { try { j = jsonDe(String(texto).replace(/[“”„«»]/g, '"')); } catch { throw new Error("No entendí la respuesta: pega el JSON completo que te dio Claude."); } }
  const gancho = String(j.gancho || "").trim();
  if (!gancho) throw new Error("La respuesta no trae «gancho». Pega el JSON completo que te dio Claude.");
  const g = leer(id, "guion.json") || {};
  guardar(id, "guion.json", { ...g, gancho, ganchoPor: "claude", subir: { ...(g.subir || {}), ...(j.subir || {}) } });
  const c = path.join(dirProyecto(id), "copys.json"); // el copy se rehace con los títulos nuevos (salvo que lo hayas editado a mano)
  try { if (fs.existsSync(c) && !JSON.parse(fs.readFileSync(c, "utf8")).editado) fs.rmSync(c); } catch {}
  const p = leer(id, "proyecto.json"); p.estado = { ...(p.estado || {}), guion: "listo" }; guardar(id, "proyecto.json", p); // sin «desactualizar» la transcripción
  ponerTema(id);
  return { gancho };
}

// ---------------- panel «Trauma · subir videos»: lista, descarga y limpieza ----------------
// Al descargar el video terminado se marca y, pasados unos minutos (por si la descarga se cortó), se borra TODO el proyecto
// (original, audio, video final y sus copias en listos/). Mientras tanto se puede «Deshacer».
export const MIN_BORRAR = 15;
export const esImportado = (p) => !!leerEstilo(p?.estilo)?.importado;

// «Gancho en pantalla» (30 nov 2026, prueba A/B de Richie: Zack D Films no lo pone): ajustes.json → traumaGancho =
// "si" | "no" | "alternar" (por defecto "si"). Con "alternar" cada video nuevo toma el contrario del anterior.
export function ganchoInicial() {
  const a = leerAjustes(), modo = ["si", "no", "alternar"].includes(a.traumaGancho) ? a.traumaGancho : "si";
  if (modo !== "alternar") return modo;
  const v = a.traumaUltimo === "si" ? "no" : "si";
  guardarAjustes({ traumaUltimo: v });
  return v;
}
export const conGancho = (p) => (p?.opciones || {}).gancho !== "no";

// nombre de archivo que no dice nada (hash, «IMG_1234»…) → el tema se pone cuando haya títulos
export const temaFeo = (t) => !String(t || "").trim() || /\b(?=[0-9a-f]*\d)(?=[0-9a-f]*[a-f])[0-9a-f]{6,}\b/i.test(t) || /^(img|vid|video|pxl|dsc|screen ?recording|grabacion)?[ _-]?\d+$/i.test(String(t).trim());
export function ponerTema(id) { // el primer título bueno se vuelve el tema y el título del proyecto (si el nombre era feo)
  const p = leer(id, "proyecto.json"), g = leer(id, "guion.json") || {}, t = (g.subir?.titulos || []).map((x) => String(x).trim()).find(Boolean);
  if (!p || !t || !temaFeo(p.idea)) return;
  p.idea = t; p.titulo = t; guardar(id, "proyecto.json", p);
  if (temaFeo(g.titulo)) guardar(id, "guion.json", { ...g, titulo: t });
}

export function crearDesdeSubida(nombreArchivo, { marca = "trauma", gancho = "" } = {}) {
  asegurarNicho(marca);
  let tema = String(nombreArchivo || "video").replace(/\.[^.]+$/, "").replace(/[_-]+/g, " ").trim().slice(0, 60) || "video";
  if (temaFeo(tema)) tema = `video ${new Date().toLocaleString("es-MX", { timeZone: "America/Mexico_City", day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit" })}`;
  const p = crearProyecto({ estilo: "trauma-zack", titulo: `${marca} ${tema}`, idea: tema, opciones: { subtitulos: "si", gancho: ganchoInicial() } });
  p.nicho = marca; p.canal = marca; p.fuente = { subido: String(nombreArchivo || "") }; guardar(p.id, "proyecto.json", p);
  if (gancho) guardar(p.id, "guion.json", { titulo: tema, gancho, escenas: [] });
  fs.mkdirSync(path.dirname(fuenteDe(p.id)), { recursive: true });
  return p;
}

export function borrarProyecto(id) {
  const dir = dirProyecto(id);
  if (!fs.existsSync(path.join(dir, "proyecto.json")) || !esImportado(leer(id, "proyecto.json"))) throw new Error("Solo se borran aquí los videos importados.");
  fs.rmSync(dir, { recursive: true, force: true });
  const listos = path.join(RAIZ, "listos");
  for (const f of fs.existsSync(listos) ? fs.readdirSync(listos) : []) if (f.startsWith(`${id}-`)) fs.rmSync(path.join(listos, f), { force: true });
}

// borra los descargados hace más de MIN_BORRAR minutos; devuelve los ids borrados
export function limpiarDescargados() {
  const out = [];
  for (const p of listarProyectos()) if (esImportado(p) && p.descargado && Date.now() - new Date(p.descargado).getTime() > MIN_BORRAR * 60000) { try { borrarProyecto(p.id); out.push(p.id); } catch {} }
  return out;
}

export function listaImportados(marca) {
  return listarProyectos().filter((p) => esImportado(p) && (!marca || p.nicho === marca)).map((p) => {
    const g = leer(p.id, "guion.json") || {}, dir = dirProyecto(p.id), hay = (f) => fs.existsSync(path.join(dir, f));
    const meta = hay("metadatos.json") ? leer(p.id, "metadatos.json") : null, copys = hay("copys.json") ? leer(p.id, "copys.json") : null;
    return { id: p.id, tema: p.idea, creado: p.creado, estado: p.estado, error: p.errorVoz || p.error || null,
      tituloRec: meta?.elegido || copys?.youtube?.titulo || "", copys: copys ? { instagram: copys.instagram || "", facebook: copys.facebook || "", tiktok: copys.tiktok || "", youtube: copys.youtube || {} } : null, gancho: g.gancho || "", titulos: g.subir?.titulos || [], ganchoPor: g.ganchoPor || null, conGancho: conGancho(p),
      transcripcion: (g.escenas || []).map((e) => e.voz || e.texto).join(" "), qa: p.qa?.estado || null,
      final: hay("final.mp4") ? `/proyectos/${encodeURIComponent(p.id)}/final.mp4` : null, portada: hay("portada.jpg") ? `/proyectos/${encodeURIComponent(p.id)}/portada.jpg` : null,
      tieneFuente: fs.existsSync(fuenteDe(p.id)), descargado: p.descargado || null,
      borraEn: p.descargado ? Math.max(0, Math.ceil(MIN_BORRAR - (Date.now() - new Date(p.descargado).getTime()) / 60000)) : null };
  });
}

// ---------------- render: gancho (0-3 s) + subtítulos dinámicos, todo dentro del área segura ----------------
const colorASS = (hex) => { const h = String(hex).replace("#", ""); return `&H00${h.slice(4, 6)}${h.slice(2, 4)}${h.slice(0, 2)}`.toUpperCase(); };
const esc = (t) => String(t).replace(/[{}]/g, "").replace(/\\/g, "");
const tc = (s) => { s = Math.max(0, s); const h = Math.floor(s / 3600), m = Math.floor((s % 3600) / 60), x = (s % 60).toFixed(2).padStart(5, "0"); return `${h}:${String(m).padStart(2, "0")}:${x}`; };

// parte un texto en renglones de máx. n letras (sin cortar palabras)
function renglones(texto, n) {
  const out = []; let l = "";
  for (const w of String(texto).split(/\s+/).filter(Boolean)) { if ((l + " " + w).trim().length > n && l) { out.push(l); l = w; } else l = (l + " " + w).trim(); }
  if (l) out.push(l);
  return out;
}

// gancho en 1-3 renglones parejos: 1 si cabe en ~16 letras; si no, el reparto en 2 (o 3) con el renglón más largo más corto
function renglonesParejos(texto) {
  const ws = String(texto).split(/\s+/).filter(Boolean), L = (a) => a.join(" ").length;
  if (L(ws) <= 16 || ws.length < 2) return [ws.join(" ")];
  // un renglón no debe acabar en artículo/preposición («ASÍ NACIÓ EL / MITO…»): castigo para que se vaya al siguiente
  const DEBIL = /^(EL|LA|LOS|LAS|LO|UN|UNA|UNOS|DE|DEL|AL|A|EN|Y|E|O|QUE|POR|PARA|CON|SIN|SU|SUS|TU|TUS|MI|MIS|SE|NO|ES)$/;
  const costo = (r) => Math.max(...r.map(L)) + r.slice(0, -1).filter((x) => DEBIL.test(x.at(-1))).length * 8;
  let mejor = null;
  for (let i = 1; i < ws.length; i++) { const r = [ws.slice(0, i), ws.slice(i)], c = costo(r); if (!mejor || c < mejor.c) mejor = { r, c, m: Math.max(...r.map(L)) }; }
  if (mejor.m > 20 && ws.length >= 3) {
    for (let i = 1; i < ws.length - 1; i++) for (let j = i + 1; j < ws.length; j++) {
      const r = [ws.slice(0, i), ws.slice(i, j), ws.slice(j)], c = costo(r); if (c < mejor.c) mejor = { r, c, m: Math.max(...r.map(L)) };
    }
  }
  return mejor.r.map((x) => x.join(" "));
}

// grupos de 1-3 palabras que caben en un renglón del área útil (Zack: pocas palabras, grandes, cambiando rápido)
function grupos(palabras, maxLetras = 14) {
  const out = []; let cur = [];
  for (const [i, p] of palabras.entries()) {
    const sig = palabras[i + 1], largo = [...cur, p].map((x) => x.w).join(" ").length;
    if (cur.length && largo > maxLetras) { out.push(cur); cur = []; }
    cur.push(p);
    if (cur.length >= 3 || /[.,;:!?…]$/.test(p.w) || !sig || sig.t0 - p.t1 > 0.45) { out.push(cur); cur = []; }
  }
  if (cur.length) out.push(cur);
  return out;
}

export function archivoASS(guion, tiempos, op = {}) {
  const acento = op.acento || "#FFD400";
  const tamGancho = op.tamGancho || 96, tamSub = op.tamSub || 88;
  const cab = `[Script Info]
ScriptType: v4.00+
PlayResX: ${ZONA.W}
PlayResY: ${ZONA.H}
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Gancho,Montserrat ExtraBold,${tamGancho},&H00FFFFFF,&H00FFFFFF,&H00000000,&H64000000,-1,0,0,0,100,100,0,0,1,9,4,8,0,0,0,1
Style: Sub,Montserrat ExtraBold,${tamSub},&H00FFFFFF,&H00FFFFFF,&H00000000,&H96000000,-1,0,0,0,100,100,0,0,1,7,3,2,0,0,0,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
`;
  const ev = [];
  // gancho: franja de arriba del área útil, centrado en el área (no en el lienzo), entra con un golpe de escala y se va a los 3 s
  const gancho = String(guion.gancho || "").trim();
  const finGancho = Math.min(op.finGancho ?? 3, tiempos.duracion || 3);
  if (gancho) {
    // *palabra* = palabra clave en color de acento (se cuenta sin los asteriscos para partir renglones)
    const marcadas = new Set([...gancho.matchAll(/\*([^*]+)\*/g)].flatMap((m) => m[1].toUpperCase().split(/\s+/).map((w) => w.replace(/^[¿¡"«(]+|[.,;:!?…"»)]+$/g, ""))));
    // 30 nov 2026 (Richie: «muy espaciado»): renglones parejos (sin palabras sueltas tipo «EL» al final), letra lo más grande
    // que quepa en el área útil y renglones pegados (interlineado 0.98, cada renglón es su propio evento: ASS no deja ajustarlo)
    // op.letrasGancho (Historia en tinta): renglones cortos de ≤ N letras → letra más grande (4 renglones de ~12 letras)
    const lineas = op.letrasGancho ? renglones(gancho.replace(/\*/g, "").toUpperCase(), op.letrasGancho) : renglonesParejos(gancho.replace(/\*/g, "").toUpperCase());
    const largo = Math.max(...lineas.map((l) => l.length));
    const fs = Math.round(Math.max(72, Math.min(op.tamGancho || 128, (AREA.x1 - AREA.x0 - 30) / (0.47 * largo))));
    const paso = Math.round(fs * 0.98);
    lineas.forEach((l, i) => {
      const txt = l.split(" ").map((w) => (marcadas.has(w) || marcadas.has(w.replace(/^[¿¡"«(]+|[.,;:!?…"»)]+$/g, "")) ? `{\\c${colorASS(acento)}}${esc(w)}{\\c&H00FFFFFF&}` : esc(w))).join(" ");
      ev.push(`Dialogue: 1,${tc(0)},${tc(finGancho)},Gancho,,0,0,0,,{\\an8\\pos(${CX},${AREA.y0 + 24 + i * paso})\\fs${fs}\\fscx72\\fscy72\\t(0,160,\\fscx106\\fscy106)\\t(160,260,\\fscx100\\fscy100)\\fad(0,220)}${txt}`);
    });
  }
  // subtítulos: cada grupo se ve mientras se dice; la palabra que suena va en color de acento y un poco más grande
  const palabras = (tiempos.escenas || []).flatMap((e) => e.palabras || []).filter((p) => String(p.w).trim());
  // 30 nov 2026 (Richie: «se ve mucho texto»): un solo texto a la vez. Mientras está el gancho no hay subtítulos;
  // empiezan cuando el gancho se va (lo que se dice antes lo cubre el gancho). Sin gancho, salen desde el inicio.
  const desde = gancho ? finGancho : 0;
  const y = AREA.y1 - 40; // base del renglón: justo arriba de la zona de usuario/descripción
  const gs = grupos(palabras);
  for (const [k, gr] of gs.entries()) {
    const finGrupo = gs[k + 1] ? Math.min(gs[k + 1][0].t0, gr.at(-1).t1 + 0.6) : gr.at(-1).t1 + 0.5;
    for (const [j, p] of gr.entries()) {
      const ini = Math.max(p.t0, desde), fin = gr[j + 1] ? gr[j + 1].t0 : finGrupo;
      if (fin - ini < 0.02) continue;
      const texto = gr.map((q, i) => (i === j ? `{\\c${colorASS(acento)}\\fscx112\\fscy112}${esc(q.w).toUpperCase()}{\\c&H00FFFFFF&\\fscx100\\fscy100}` : esc(q.w).toUpperCase())).join(" ");
      const pop = j === 0 ? "\\fscx88\\fscy88\\t(0,90,\\fscx100\\fscy100)" : "";
      ev.push(`Dialogue: 0,${tc(ini)},${tc(fin)},Sub,,0,0,0,,{\\an2\\pos(${CX},${y})${pop}}${texto}`);
    }
  }
  return cab + ev.join("\n") + "\n";
}

export async function renderImportado(id, avisar = () => {}, tmp) {
  const p = leer(id, "proyecto.json"), g = leer(id, "guion.json") || {}, t = leer(id, "tiempos.json");
  if (!t) throw new Error("Primero «Preparar» (baja el video y saca los tiempos de la narración).");
  const fuente = fuenteDe(id);
  if (!fs.existsSync(fuente)) throw new Error("Falta el video original (clips/fuente.mp4): vuelve a «Preparar».");
  const ganchoSi = conGancho(p);
  if (ganchoSi && !String(g.gancho || "").trim()) avisar({ paso: "render", progreso: 0.02, msg: "Ojo: sin gancho, el video sale solo con subtítulos." });
  const dir = dirProyecto(id), final = path.join(dir, "final.mp4");
  const ass = path.join(tmp, "subs.ass"), fuentes = path.join(RAIZ, "estilos", "_comun", "fuentes");
  const conSubs = (p.opciones || {}).subtitulos !== "no";
  fs.writeFileSync(ass, archivoASS(ganchoSi ? g : { ...g, gancho: "" }, conSubs ? t : { ...t, escenas: [] }, { acento: g.acento, finGancho: g.finGancho }));
  avisar({ paso: "render", progreso: 0.2, msg: "Poniendo gancho y subtítulos…" });
  const vf = `scale=${ZONA.W}:${ZONA.H}:force_original_aspect_ratio=increase,crop=${ZONA.W}:${ZONA.H},fps=30,ass='${rutaFiltro(ass)}':fontsdir='${rutaFiltro(fuentes)}',format=yuv420p`;
  await ffmpeg(["-i", fuente, "-vf", vf, "-map", "0:v:0", "-map", "0:a:0?",
    "-c:v", "libx264", "-profile:v", "high", "-preset", "veryfast", "-crf", "19",
    "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-movflags", "+faststart", final]);
  // portada = un cuadro con el gancho completo (Facebook/Reels toman el inicio)
  await ffmpeg(["-ss", "0.5", "-i", final, "-frames:v", "1", "-q:v", "2", path.join(dir, "portada.jpg")]);
  try { fs.copyFileSync(path.join(dir, "portada.jpg"), path.join(RAIZ, "listos", `${id}-portada.jpg`)); } catch {}
  avisar({ paso: "render", progreso: 1, msg: "Listo." });
}
