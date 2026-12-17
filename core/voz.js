// Voz con ElevenLabs (con marcas de tiempo por letra → sabemos en qué segundo se dice cada palabra).
// Sin llave de ElevenLabs genera una "voz de prueba" muda con tiempos estimados, para ensayar el video.
import fs from "node:fs";
import { leerAjustes } from "./ajustes.js";
import path from "node:path";
import { CFG, vozDeEstilo } from "./config.js";
import { dirProyecto, leer, guardar, textoEscena } from "./proyectos.js";
import { leerEstilo } from "./estilos.js";
import { ffmpeg, duracion } from "./ff.js";

const SR = 44100;
import crypto from "node:crypto";

// Pronunciación: palabras que la voz lee mal (marcas, siglas). Se le manda a ElevenLabs la forma "dicha",
// pero los subtítulos siguen mostrando la palabra escrita. Se suman: base → ajustes.json → pronunciacion → guion.pronunciacion.
export const PRONUNCIACION_BASE = { SRYLED: "Ese-erre-i-led" }; // 24 nov 2026: Richie probó 4 formas en v4 Turbo; esta suena seguida y clara
export function diccionario(guion = {}) {
  return { ...PRONUNCIACION_BASE, ...(leerAjustes().pronunciacion || {}), ...(guion.pronunciacion || {}) };
}
const limpiaClave = (w) => String(w).normalize("NFC").toLowerCase();
// texto → { dicho, mapa }: mapa[j] = posición (i, f) en el texto dicho de la palabra j del texto escrito
export function paraDecir(texto, dic = {}) {
  const tabla = new Map(Object.entries(dic).filter(([k, v]) => k && v).map(([k, v]) => [limpiaClave(k), String(v)]));
  const mapa = []; let dicho = "";
  for (const p of palabrasCon(texto)) {
    const m = p.w.match(/^([¿¡"«“(\[]*)(.*?)([.,;:!?…"»”)\]]*)$/u) || [, "", p.w, ""];
    const nuevo = tabla.get(limpiaClave(m[2]));
    const w = nuevo ? m[1] + nuevo + m[3] : p.w;
    if (dicho) dicho += " ";
    mapa.push({ w: p.w, i: dicho.length, f: dicho.length + w.length - 1 });
    dicho += w;
  }
  return { dicho, mapa };
}

function palabrasCon(texto) {
  const out = [];
  const re = /\S+/g; let m;
  while ((m = re.exec(texto))) out.push({ w: m[0], i: m.index, f: m.index + m[0].length - 1 });
  return out;
}

// Modelo de voz: el del estilo (panel) → el general (panel) → ELEVENLABS_MODEL del .env.
// "google_chirp3" usa Google Cloud TTS (Chirp 3 HD): mucho más barato, pero no da tiempos por letra
// y los estimamos repartiendo la duración real de cada escena entre sus letras.
let modeloBueno = null; // si el modelo pedido no existe, se usa el estable y se avisa una vez
const normaliza = (m) => String(m || "").replace(/^eleven_multilingual_v(3|4)$/, "eleven_v$1");
// un estilo puede usar la voz y el modelo de otro mientras no tenga los suyos ("vozComo" en estilo.json; Historia en tinta = Estatuas)
const vozComo = (estiloId) => { try { return leerEstilo(estiloId)?.vozComo || null; } catch { return null; } };
export function modeloDe(estiloId, nicho) {
  const a = leerAjustes(), otro = vozMarca(estiloId, nicho) || vozComo(estiloId);
  return normaliza(a.modeloPorEstilo?.[estiloId] || (otro && a.modeloPorEstilo?.[otro]) || a.modeloVoz || CFG.elevenModelo);
}
// un estilo para varias marcas toma la voz que ya usa cada una ("vozPorMarca": { monarca: "reflexion-estatuas" }, id de otro estilo)
const vozMarca = (estiloId, nicho) => { try { return (nicho && leerEstilo(estiloId)?.vozPorMarca?.[nicho]) || null; } catch { return null; } };
function vozPorDefecto(estiloId, nicho) {
  const a = leerAjustes(), otro = vozMarca(estiloId, nicho) || vozComo(estiloId);
  return a.vozPorEstilo?.[estiloId] || process.env["VOZ_" + estiloId.toUpperCase().replace(/[^A-Z0-9]/g, "_")] || (otro && (a.vozPorEstilo?.[otro] || vozDeEstilo(otro))) || vozDeEstilo(estiloId);
}
export const esGoogle = (m) => /^google_/.test(m);
// v3/v4 no aceptan previous_text/next_text (solo v2 y flash): sin ellos cada escena va sola
const esNuevo = (m) => /^eleven_v[3-9]/.test(m);
export const hayVozReal = (modelo, vozId) => esGoogle(modelo) ? !!CFG.googleTtsKey : !!(CFG.elevenKey && vozId);

export async function sintetizar(modelo, voz, texto, anterior, siguiente, salida) {
  if (esGoogle(modelo)) return ttsGoogle(texto, salida);
  const m = modeloBueno || modelo;
  let r = await pedirTTS(voz, texto, esNuevo(m) ? null : anterior, esNuevo(m) ? null : siguiente, m);
  if (r.status === 400 && !esNuevo(m) && /previous_text|next_text/i.test(await r.clone().text())) r = await pedirTTS(voz, texto, null, null, m);
  if (r.status === 400 && !modeloBueno) {
    const t = await r.clone().text();
    if (/model_not_found|model with model id/i.test(t) && m !== "eleven_multilingual_v2") {
      console.warn(`ElevenLabs: el modelo "${m}" no existe o tu cuenta no lo tiene; uso eleven_multilingual_v2.`);
      modeloBueno = "eleven_multilingual_v2";
      r = await pedirTTS(voz, texto, anterior, siguiente, modeloBueno);
    }
  }
  return terminarTTS(r, salida);
}
async function pedirTTS(voz, texto, anterior, siguiente, modelo) {
  return fetch(`https://api.elevenlabs.io/v1/text-to-speech/${voz}/with-timestamps?output_format=mp3_44100_128`, {
    method: "POST",
    headers: { "xi-api-key": CFG.elevenKey, "content-type": "application/json" },
    body: JSON.stringify({
      text: texto, model_id: modelo,
      previous_text: anterior || undefined, next_text: siguiente || undefined,
      voice_settings: { stability: 0.5, similarity_boost: 0.8, style: 0.2, speed: 1.0 },
    }),
  });
}
async function terminarTTS(r, salida) {
  if (!r.ok) throw new Error(`ElevenLabs respondió ${r.status}: ${(await r.text()).slice(0, 300)}`);
  const j = await r.json();
  fs.writeFileSync(salida, Buffer.from(j.audio_base64, "base64"));
  return j.alignment; // { characters, character_start_times_seconds, character_end_times_seconds }
}

// Google Cloud Text-to-Speech (Chirp 3 HD). Llave: GOOGLE_TTS_KEY; voz: GOOGLE_TTS_VOZ (p. ej. es-US-Chirp3-HD-Charon)
async function ttsGoogle(texto, salida) {
  const voz = CFG.googleTtsVoz;
  const r = await fetch(`https://texttospeech.googleapis.com/v1/text:synthesize?key=${encodeURIComponent(CFG.googleTtsKey)}`, {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify({
      input: { text: texto },
      voice: { languageCode: voz.split("-").slice(0, 2).join("-"), name: voz },
      audioConfig: { audioEncoding: "MP3", sampleRateHertz: SR, speakingRate: CFG.googleTtsVelocidad },
    }),
  });
  if (!r.ok) throw new Error(`Google TTS respondió ${r.status}: ${(await r.text()).slice(0, 300)}`);
  const j = await r.json();
  fs.writeFileSync(salida, Buffer.from(j.audioContent, "base64"));
  // tiempos estimados: reparte la duración entre las letras (los espacios y signos pesan menos)
  const dur = await duracion(salida);
  const peso = [...texto].map((c) => (/\s/.test(c) ? 0.4 : /[.,;:!?¿¡…]/.test(c) ? 1.5 : 1));
  const total = peso.reduce((a, b) => a + b, 0) || 1;
  const util = Math.max(0.1, dur - 0.15), ini = [], fin = [];
  let t = 0.05;
  for (const w of peso) { ini.push(t); t += (w / total) * util; fin.push(t); }
  return { characters: [...texto], character_start_times_seconds: ini, character_end_times_seconds: fin, estimado: true };
}

// opciones.soloEscenas = [k, …] (base 0): rehace la voz solo de esas escenas y une el resto con lo que ya estaba
// (voz-escenas/eK.wav + eK.json). Las que cambiaron de texto, voz o modelo también se rehacen; las que nunca se guardaron, igual.
export async function hacerVoz(id, avisar = () => {}, opciones = {}) {
  const proyecto = leer(id, "proyecto.json");
  const guion = leer(id, "guion.json");
  if (!guion) throw new Error("Primero hace falta el guion.");
  const estilo = leerEstilo(proyecto.estilo);
  const pausaBase = (guion.pausaEntreEscenas ?? estilo.pausaEntreEscenas ?? 0.5) / ({ rapido: 1.35, pausado: 0.78 }[(proyecto.opciones || {}).ritmo] || 1);
  const dir = dirProyecto(id);
  const tmp = path.join(dir, "_voz"); fs.rmSync(tmp, { recursive: true, force: true }); fs.mkdirSync(tmp);
  const nicho = estilo.vozPorMarca ? await (await import("./banco.js")).nichoDeProyecto(proyecto).catch(() => proyecto.nicho) : null;
  const vozId = proyecto.vozId || vozPorDefecto(estilo.id, nicho);
  const sinVoz = proyecto.conVoz === false;          // el usuario eligió video sin voz (solo música)
  const modelo = modeloDe(estilo.id, nicho);
  // modo diálogos (Historia con Flow): hablan los personajes en cada clip de Flow; no se usa ElevenLabs, la pista de voz sale del audio de los clips
  const dialogos = (proyecto.opciones || {}).modo === "dialogos" && !sinVoz;
  const HIS = dialogos ? await import("./historia.js") : null;
  const prueba = !dialogos && (sinVoz || !hayVozReal(modelo, vozId));
  // ritmo del texto cuando va sin voz: Normal / Rápido / Pausado (opción del proyecto)
  const vel = { rapido: 1.35, pausado: 0.78 }[(proyecto.opciones || {}).ritmo] || 1;
  const base = estilo.lectura || { porSegundo: 2.2, extra: 1.4 };
  const lect = sinVoz ? { porSegundo: base.porSegundo * vel, extra: base.extra / vel } : { porSegundo: 2.6, extra: 0.3 };
  // versión TikTok/YouTube: las escenas con vozTT usan ese texto (el cierre cambia según la red)
  const tt = (proyecto.opciones || {}).cierre === "tt";
  const escenas = guion.escenas.map((e) => (tt && e.vozTT ? { ...e, voz: e.vozTT } : e));
  const dic = diccionario(guion);
  const soloEsc = Array.isArray(opciones.soloEscenas) ? new Set(opciones.soloEscenas.map(Number)) : null;
  const dirCache = path.join(dir, "voz-escenas"); fs.mkdirSync(dirCache, { recursive: true });
  let reusadas = 0;

  const piezas = [];   // wavs en orden
  const tiempos = [];  // por escena
  let t = dialogos ? 0 : (guion.inicioVoz ?? estilo.inicioVoz ?? 0.4); // un respiro al principio (Levania: 0, la voz entra en el primer cuadro)
  if (t > 0) piezas.push(await silencio(tmp, "ini", t));

  // voz de corrido (Papel y recorte): las escenas duran 1-2 s; con un audio por escena la voz sale cortada y con silencios.
  // Se graban varias escenas en una sola toma y los tiempos por letra dicen dónde empieza cada una. Una escena con "pausa"
  // cierra su toma (así el silencio cae donde se pide). Al rehacer una escena se rehace su toma completa.
  if (estilo.vozSeguida && !prueba && !dialogos) {
    const tomas = [[]];
    escenas.forEach((e, k) => { const a = tomas.at(-1), letras = a.reduce((n, j) => n + textoEscena(escenas[j]).length, 0);
      if (a.length && letras + textoEscena(e).length > (estilo.vozSeguida === true ? 900 : estilo.vozSeguida)) tomas.push([k]); else a.push(k);
      if (e.pausa > 0 && k < escenas.length - 1) tomas.push([]); });
    const decir = (ks) => ks.map((k) => textoEscena(escenas[k])).filter(Boolean).join(" ");
    for (const [j, ks] of tomas.entries()) {
      const texto = decir(ks); if (!ks.length) continue;
      const { dicho, mapa } = paraDecir(texto, dic), vel = Math.max(0.8, Math.min(1.3, +(guion.velocidadVoz ?? estilo.velocidadVoz ?? 1) || 1));
      const clave = crypto.createHash("sha1").update([dicho, vozId, modeloBueno || modelo, vel].join("|")).digest("hex").slice(0, 16);
      const fWav = path.join(dirCache, `t${clave}.wav`), fJson = path.join(dirCache, `t${clave}.json`);
      let toma = null; try { toma = JSON.parse(fs.readFileSync(fJson, "utf8")); } catch {}
      if (texto && !(toma && fs.existsSync(fWav) && soloEsc && !ks.some((k) => soloEsc.has(k)))) {
        avisar({ paso: "voz", progreso: j / tomas.length, msg: `Voz: toma ${j + 1} de ${tomas.length} (${ks.length} pantallas de corrido)` });
        const mp3 = path.join(tmp, `t${j}.mp3`), al = await sintetizar(modelo, vozId, dicho, tomas[j - 1] ? decir(tomas[j - 1]) : null, tomas[j + 1] ? decir(tomas[j + 1]) : null, mp3);
        await ffmpeg(["-y", "-i", mp3, "-ar", String(SR), "-ac", "1", ...(vel !== 1 ? ["-af", `atempo=${vel}`] : []), fWav]); // un poco más ágil sin cambiar el tono
        const ini = al.character_start_times_seconds.map((x) => x / vel), fin = al.character_end_times_seconds.map((x) => x / vel), d = await duracion(fWav);
        toma = { clave, texto, dur: d, palabras: mapa.map((p) => ({ w: p.w, t0: ini[p.i] ?? 0, t1: fin[Math.min(p.f, fin.length - 1)] ?? d })) };
        fs.writeFileSync(fJson, JSON.stringify(toma));
      } else if (texto) reusadas++;
      const ini0 = t; let q = 0;
      for (const k of ks) { const n = palabrasCon(textoEscena(escenas[k])).length, ws = (toma?.palabras || []).slice(q, q + n).map((p) => ({ w: p.w, t0: ini0 + p.t0, t1: ini0 + p.t1 })); q += n; tiempos.push({ palabras: ws }); }
      if (texto) { piezas.push(fWav); t += toma.dur; }
      const pausa = escenas[ks.at(-1)].pausa > 0 ? +escenas[ks.at(-1)].pausa : j < tomas.length - 1 ? pausaBase : 0;
      if (pausa > 0) { piezas.push(await silencio(tmp, `p${j}`, pausa)); t += pausa; }
    }
    // inicio y fin de cada escena a partir de sus palabras (una sin texto toma 1.2 s de la anterior… solo si cabe)
    tiempos.forEach((x, k) => { x.ini = k ? Math.max(0, (x.palabras[0]?.t0 ?? (tiempos[k - 1].palabras.at(-1)?.t1 ?? 0)) - 0.06) : x.palabras[0]?.t0 ?? t; });
    tiempos.forEach((x, k) => { x.finVoz = x.palabras.at(-1)?.t1 ?? x.ini; x.fin = tiempos[k + 1]?.ini ?? t; });
  } else for (let k = 0; k < escenas.length; k++) {
    const e = escenas[k];
    const texto = textoEscena(e);
    const pal = palabrasCon(texto);
    if (!soloEsc || soloEsc.has(k)) avisar({ paso: "voz", progreso: k / escenas.length, msg: `Voz: escena ${k + 1} de ${escenas.length}` });
    let dur, palabras;
    if (dialogos) {
      const clip = HIS.clipDeEscena(id, k + 1);
      if (!clip || !/\.(mp4|mov|webm|m4v)$/i.test(clip)) throw new Error(`Modo diálogos: falta el clip de video de la escena ${k + 1}. La voz sale de los clips: primero genéralos en Flow.`);
      const wav = path.join(tmp, `e${k}.wav`);
      try { await ffmpeg(["-i", clip, "-vn", "-ar", String(SR), "-ac", "1", wav]); }
      catch { throw new Error(`El clip de la escena ${k + 1} no trae audio (Flow lo generó sin sonido). Vuélvelo a generar con un modelo Veo que incluya audio.`); }
      dur = await duracion(wav);
      piezas.push(wav);
      const util = Math.max(0.5, dur - 0.7), paso = util / Math.max(1, pal.length);
      palabras = pal.map((p, j) => ({ w: p.w, t0: t + 0.35 + j * paso, t1: t + 0.35 + (j + 1) * paso }));
    } else if (e.testimonio) {
      // testimonio (Corporativo · ráfaga): habla una persona real; su audio sale del video de material/ (desde/hasta) y sus palabras, de Speech to Text
      const { resolverMaterial } = await import("./corporativo.js");
      const T = e.testimonio, src = resolverMaterial(id, T.fuente);
      if (!src) throw new Error(`Falta el video del testimonio en material/: ${T.fuente}`);
      const a = +T.desde || 0, b = +T.hasta || a + 8;
      const fWav = path.join(dirCache, `e${k}.wav`), fJson = path.join(dirCache, `e${k}.json`);
      const clave = ["testimonio", T.fuente, a, b, T.texto || ""].join("|");
      let guardado = null; try { guardado = JSON.parse(fs.readFileSync(fJson, "utf8")); } catch {}
      if (!(guardado?.clave === clave && fs.existsSync(fWav))) {
        await ffmpeg(["-y", "-ss", a.toFixed(3), "-t", (b - a).toFixed(3), "-i", src, "-vn", "-af", "highpass=f=80,loudnorm=I=-16:TP=-1.5:LRA=11", "-ar", String(SR), "-ac", "1", fWav]);
        const d = await duracion(fWav);
        let pals = null;
        if (!T.texto) { const W = await import("./wan.js"); pals = await W.transcribir(fWav); }
        if (!pals?.length) { const pp = palabrasCon(T.texto || ""); const paso = Math.max(0.3, d - 0.4) / Math.max(1, pp.length); pals = pp.map((p, j) => ({ w: p.w, t0: 0.2 + j * paso, t1: 0.2 + (j + 1) * paso })); }
        guardado = { clave, dur: d, palabras: pals };
        fs.writeFileSync(fJson, JSON.stringify(guardado));
      } else reusadas++;
      dur = guardado.dur; piezas.push(fWav);
      palabras = guardado.palabras.map((p) => ({ w: p.w, t0: t + p.t0, t1: t + p.t1 }));
    } else if (!texto) {
      dur = e.duracion ?? 2.5;
      piezas.push(await silencio(tmp, `e${k}`, dur));
      palabras = [];
    } else if (prueba) {
      dur = Math.max(1.2, pal.length / lect.porSegundo + lect.extra);
      piezas.push(await silencio(tmp, `e${k}`, dur));
      const paso = (dur - lect.extra) / pal.length;
      palabras = pal.map((p, j) => ({ w: p.w, t0: t + j * paso, t1: t + (j + 1) * paso }));
    } else {
      const { dicho, mapa } = paraDecir(texto, dic);
      const clave = crypto.createHash("sha1").update([dicho, vozId, modeloBueno || modelo].join("|")).digest("hex").slice(0, 16);
      const fWav = path.join(dirCache, `e${k}.wav`), fJson = path.join(dirCache, `e${k}.json`);
      let guardado = null; try { guardado = JSON.parse(fs.readFileSync(fJson, "utf8")); } catch {}
      if (soloEsc && !soloEsc.has(k) && guardado?.clave === clave && fs.existsSync(fWav)) {
        // se queda la toma que ya estaba
        dur = guardado.dur; piezas.push(fWav); reusadas++;
        palabras = guardado.palabras.map((p) => ({ w: p.w, t0: t + p.t0, t1: t + p.t1 }));
      } else {
        if (soloEsc && !soloEsc.has(k)) avisar({ paso: "voz", progreso: k / escenas.length, msg: `Voz: escena ${k + 1} también (${guardado ? "su texto cambió" : "no estaba guardada"})` });
        const mp3 = path.join(tmp, `e${k}.mp3`);
        const al = await sintetizar(modelo, vozId, dicho, paraDecir(textoEscena(escenas[k - 1] || {}), dic).dicho, paraDecir(textoEscena(escenas[k + 1] || {}), dic).dicho, mp3);
        await ffmpeg(["-y", "-i", mp3, "-ar", String(SR), "-ac", "1", fWav]);
        dur = await duracion(fWav);
        piezas.push(fWav);
        const ini = al.character_start_times_seconds, fin = al.character_end_times_seconds;
        const rel = mapa.map((p) => ({ w: p.w, t0: ini[p.i] ?? 0, t1: fin[Math.min(p.f, fin.length - 1)] ?? dur }));
        fs.writeFileSync(fJson, JSON.stringify({ clave, texto, dicho, dur, palabras: rel }));
        palabras = rel.map((p) => ({ w: p.w, t0: t + p.t0, t1: t + p.t1 }));
      }
    }
    const pausa = dialogos ? 0 : (e.pausa ?? pausaBase);
    tiempos.push({ ini: t, finVoz: t + dur, fin: t + dur + pausa, palabras });
    t += dur;
    if (pausa > 0) { piezas.push(await silencio(tmp, `p${k}`, pausa)); t += pausa; }
  }
  const cola = guion.colaFinal ?? estilo.colaFinal ?? 2; // el guion puede acortarlos (Short que se pasa de 60 s)
  piezas.push(await silencio(tmp, "fin", cola)); t += cola;

  // unir todo y nivelar volumen
  const lista = path.join(tmp, "lista.txt");
  fs.writeFileSync(lista, piezas.map((p) => `file '${p.replace(/\\/g, "/").replace(/'/g, "'\\''")}'`).join("\n"));
  const unida = path.join(tmp, "unida.wav");
  await ffmpeg(["-f", "concat", "-safe", "0", "-i", lista, "-c", "copy", unida]);
  await ffmpeg(["-i", unida, ...(prueba ? [] : ["-af", "loudnorm=I=-16:TP=-1.5:LRA=11"]), "-ar", String(SR), "-b:a", "192k", path.join(dir, "voz.mp3")]);
  fs.rmSync(tmp, { recursive: true, force: true });

  guardar(id, "tiempos.json", { duracion: t, prueba, sinVoz, modelo: prueba ? null : (modeloBueno || modelo), escenas: tiempos });
  if (estilo.fondo) {
    const { prepararFondo } = await import("./fondos.js");
    await prepararFondo(id, avisar);
  }
  return { duracion: t, prueba, sinVoz, reusadas };
}

async function silencio(dir, nombre, seg) {
  const f = path.join(dir, `${nombre}.wav`);
  await ffmpeg(["-f", "lavfi", "-i", `anullsrc=r=${SR}:cl=mono`, "-t", seg.toFixed(3), f]);
  return f;
}

// Comparar modelos: el mismo texto con cada modelo disponible → listos/comparar-voces/<modelo>.mp3
export const TEXTO_COMPARAR = "Hay un tipo de silencio que no es vacío. Es el silencio del que camina solo y, por primera vez, escucha sus propios pasos. Nadie lo aplaude. Nadie lo espera. Y justo ahí, sin testigos, empieza a saber quién es.";
const COSTO = { eleven_v4: 1, eleven_v3: 1, eleven_multilingual_v2: 1, eleven_v4_turbo: 0.5, eleven_flash_v2_5: 0.5 };
export async function compararVoces({ texto, vozId, estiloId } = {}, avisar = () => {}) {
  const { MODELOS_VOZ } = await import("./ajustes.js");
  const { DIR_LISTOS } = await import("./config.js");
  texto = String(texto || TEXTO_COMPARAR).trim().slice(0, 1200);
  const voz = vozId || (estiloId ? vozPorDefecto(estiloId) : CFG.elevenVoz);
  const dir = path.join(DIR_LISTOS, "comparar-voces");
  fs.rmSync(dir, { recursive: true, force: true }); fs.mkdirSync(dir, { recursive: true });
  const out = [];
  const modelos = Object.keys(MODELOS_VOZ);
  for (let k = 0; k < modelos.length; k++) {
    const m = modelos[k];
    const r = { modelo: m, nombre: MODELOS_VOZ[m], letras: texto.length };
    if (!hayVozReal(m, voz)) { out.push({ ...r, error: esGoogle(m) ? "Falta GOOGLE_TTS_KEY en el .env" : "Falta la llave o la voz de ElevenLabs" }); continue; }
    avisar({ paso: "voz", progreso: k / modelos.length, msg: `Comparando voces: ${MODELOS_VOZ[m]}` });
    const f = path.join(dir, `${m}.mp3`);
    try {
      modeloBueno = esGoogle(m) ? null : m; // fija el modelo: si no existe, que falle en vez de gastar en otro
      let al;
      try { al = await sintetizar(m, voz, texto, null, null, f); } finally { modeloBueno = null; }
      const seg = await duracion(f);
      out.push({ ...r, archivo: `/listos/comparar-voces/${m}.mp3`, segundos: Math.round(seg * 10) / 10,
        costo: esGoogle(m) ? `~$${(texto.length * 30 / 1e6).toFixed(4)} USD (gratis el primer millón de letras al mes)` : `${Math.round(texto.length * (COSTO[m] ?? 1))} créditos`,
        tiempos: al?.estimado ? "estimados" : "exactos",
        // un video de 30 min ≈ 30 mil letras
        video30: esGoogle(m) ? "~$0.90 USD" : `~${Math.round(30000 * (COSTO[m] ?? 1) / 1000)} mil créditos` });
    } catch (e) { out.push({ ...r, error: /model_not_found|model with model id/i.test(e.message) ? "Tu cuenta no tiene este modelo" : e.message.slice(0, 200) }); }
  }
  fs.writeFileSync(path.join(dir, "comparacion.json"), JSON.stringify({ texto, voz, fecha: new Date().toISOString(), modelos: out }, null, 2));
  return { texto, modelos: out };
}

// Comparar VOCES (no modelos): la misma frase con cada Voice ID, con un solo modelo (24 nov 2026, video de SRYLED).
// node fabrica.js comparar-voces --voces id1,id2,… [--modelo eleven_v4] [--texto "…"] [--proyecto <id>]
export async function compararVozIds({ voces = [], modelo = "eleven_v4", texto, proyecto } = {}, avisar = () => {}) {
  const { DIR_LISTOS } = await import("./config.js");
  const g = proyecto ? leer(proyecto, "guion.json") : null;
  texto = String(texto || (g ? (g.escenas || []).map((e) => textoEscena(e)).filter(Boolean).join(" ") : TEXTO_COMPARAR)).trim().slice(0, 600);
  const { dicho } = paraDecir(texto, diccionario(g || {}));
  const dir = path.join(DIR_LISTOS, "comparar-voces");
  fs.mkdirSync(dir, { recursive: true });
  const out = [];
  // varias formas de decir algo en una sola corrida: --texto "ese erre i led México | eseerreiled México" → un audio por voz y por forma
  const formas = texto.includes(" | ") ? texto.split(" | ").map((x) => x.trim()).filter(Boolean) : [dicho];
  for (const [k, v] of voces.entries()) for (const [j, forma] of formas.entries()) {
    avisar({ paso: "voz", progreso: k / voces.length, msg: `Voz ${k + 1} de ${voces.length}: ${v}` });
    const f = path.join(dir, `voz-${k + 1}${formas.length > 1 ? `-forma${j + 1}` : ""}-${v}.mp3`);
    try {
      modeloBueno = modelo;
      try { await sintetizar(modelo, v, formas.length > 1 ? forma : dicho, null, null, f); } finally { modeloBueno = null; }
      out.push({ voz: v, forma: formas.length > 1 ? forma : undefined, archivo: f, segundos: Math.round((await duracion(f)) * 10) / 10 });
    } catch (e) { out.push({ voz: v, error: e.message.slice(0, 200) }); }
  }
  fs.writeFileSync(path.join(dir, "voces.json"), JSON.stringify({ texto, modelo, fecha: new Date().toISOString(), voces: out }, null, 2));
  return { texto, modelo, voces: out };
}
