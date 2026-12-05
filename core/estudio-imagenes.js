// Estudio de imágenes (dic 2026): para CUALQUIER marca (nicho), de una investigación → N imágenes con fondo de Flow y
// el texto encima, cada una con su copy y su hora, listas para programarse en GHL con la cuenta de esa marca.
// Es la versión general de «Imágenes del día» (core/imagenes-dia.js, solo Monarca y solo del informe de la mañana).
//
// Todo vive en estudio-imagenes/<marca>/<lote>/ (lote = AAAA-MM-DD-HHMM):
//   lote.json → { id, marca, creado, fuente: { investigacion }, formato, cantidad, look, referencias, pedido,
//                 imagenes: [{ n, hora, frase, autor, fuente, clave, tema, inspiradaEn, flowPrompt, copy, hashtags,
//                              instagram, grupos, fondo, archivo, hash, ghl }] }
//   fondos/   → la imagen que dio Flow
//   img-NN.jpg → la imagen final con el texto, en el formato del lote
//   textos.txt → todos los copys
//
// Flujo: crearLote (lee la investigación y arma el «pedido para Claude»; con IA en el servidor lo escribe solo)
//        → respuesta (Richie pega lo que le dio Claude) → generarEnFlow (gasta Flow) → componer (gratis)
//        → GHL: programarLote en simulación y luego de verdad (core/ghl.js), con la subcuenta de la marca.
import fs from "node:fs";
import path from "node:path";
import crypto from "node:crypto";
import { RAIZ } from "./config.js";
import * as INV from "./investigador.js";
import { hayIA, pedir, jsonDe } from "./llm.js";
import { leerAjustes } from "./ajustes.js";

export const DIR = path.join(RAIZ, "estudio-imagenes");
const FUENTES = path.join(RAIZ, "estilos", "_comun", "fuentes");
export const FORMATOS = { "4:5": [1080, 1350], "1:1": [1080, 1080], "9:16": [1080, 1920] };
const TONOS = { turquesa: "#3fb2a3", ambar: "#d49a5a", plata: "#9a9a9a", rojo: "#b5473a" };
const limpio = (s) => String(s || "").replace(/[^a-z0-9-]/gi, "");
export const dirLote = (marca, lote) => path.join(DIR, limpio(marca), limpio(lote));
const fLote = (marca, lote) => path.join(dirLote(marca, lote), "lote.json");
const ahoraCDMX = () => new Date(Date.now() - 6 * 3600e3).toISOString();

// ---------- el look de cada marca ----------
// investigacion/nichos/<marca>.json → "imagenes": { fuente: "romana"|"moderna", tonos: ["turquesa",…] o [], acento: "#hex",
//   sello: "M", firma: "@cuenta", estiloFlow: "inglés", formato: "4:5", cantidad: 6 }. Sin eso, estos valores:
const LOOKS = {
  monarca: { fuente: "romana", tonos: ["turquesa", "ambar", "plata", "rojo"], acento: "#d49a5a", sello: "M", firma: "", formato: "4:5", cantidad: 10,
    estiloFlow: "Dark cinematic photo of ancient Greek or Roman marble statues fully clothed in long draped robes, or misty classical landscapes, dramatic moody low light, high contrast, monochrome, shallow depth of field" },
  _otra: { fuente: "moderna", tonos: [], acento: "#f2b84b", sello: "", firma: "", formato: "4:5", cantidad: 6,
    estiloFlow: "Warm cinematic lifestyle photo, natural window light, soft focus background, candid and tender moment, Hispanic family at home in Mexico or the US, realistic, gentle colors" },
};
export function lookDe(marca) {
  const cfg = INV.leerConfig(marca), base = LOOKS[cfg.id] || LOOKS._otra, propio = cfg.imagenes || {};
  return { ...base, ...Object.fromEntries(Object.entries(propio).filter(([, v]) => v !== "" && v != null)), firma: propio.firma ?? (cfg.canal ? `@${String(cfg.canal).replace(/^@/, "")}` : base.firma) };
}

// horas de publicación: las de «Imágenes del día» (ajustes.json → imagenesDia.horas), repartidas si son menos imágenes
export function horas(cantidad) {
  const a = leerAjustes().imagenesDia || {};
  const todas = Array.isArray(a.horas) && a.horas.length ? a.horas : ["08:00", "09:30", "11:00", "12:00", "14:30", "16:00", "17:30", "18:30", "20:30", "21:30"];
  if (cantidad >= todas.length) return Array.from({ length: cantidad }, (_, i) => todas[i % todas.length]);
  return Array.from({ length: cantidad }, (_, i) => todas[Math.round((i * (todas.length - 1)) / Math.max(1, cantidad - 1))]);
}

// ---------- lotes ----------
export function leerLote(marca, lote) { try { return JSON.parse(fs.readFileSync(fLote(marca, lote), "utf8")); } catch { return null; } }
export function guardarLote(l) { fs.mkdirSync(dirLote(l.marca, l.id), { recursive: true }); fs.writeFileSync(fLote(l.marca, l.id), JSON.stringify(l, null, 2)); return l; }
export function listarLotes(marca) {
  const d = path.join(DIR, limpio(marca)); if (!fs.existsSync(d)) return [];
  return fs.readdirSync(d).filter((f) => fs.existsSync(fLote(marca, f))).sort().reverse().map((f) => {
    const l = leerLote(marca, f), im = l?.imagenes || [];
    return { id: f, creado: l?.creado, investigacion: l?.fuente?.investigacion, formato: l?.formato, cantidad: l?.cantidad, escritas: im.length, conFondo: im.filter((x) => x.fondo).length, listas: im.filter((x) => x.archivo).length };
  });
}

// publicaciones que sirven de referencia: las del informe (si la investigación salió de un informe de Muse) o las
// recolectadas con Apify, más los enlaces de las propuestas. Sin las de riesgo de marca.
export function referencias(inv) {
  let pubs = [];
  const md = inv.informe && [path.join(RAIZ, "investigacion", "informes", inv.informe), path.join(RAIZ, "investigacion", "informes", String(inv.informe).replace(/\.md$/, ".hecho.md"))].find((f) => fs.existsSync(f));
  if (md) {
    try { const D = imagenesDia(); pubs = D ? D.referencias(fs.readFileSync(md, "utf8")).publicaciones : []; } catch { pubs = []; }
  }
  if (!pubs.length) pubs = (inv.publicaciones || []).filter((p) => p.url || p.link).map((p) => ({
    link: p.url || p.link, cuenta: p.autor || p.cuenta || "", idea: String(p.idea || p.texto || p.caption || "").replace(/\s+/g, " ").slice(0, 300),
    seVe: p.seVe || p.tipo || p.red || "", likes: p.likes ?? null, pico: p.rebase ?? p.pico ?? null, imagen: /instagram\.com\/p\//i.test(p.url || p.link || "") }));
  const vistos = new Set(pubs.map((p) => p.link));
  for (const p of inv.propuestas || []) {
    if (p.descartada) continue;
    for (const u of p.inspiradaEn || []) if (u && !vistos.has(u)) { vistos.add(u); pubs.push({ link: u, cuenta: "", idea: String(p.idea || p.frase || "").replace(/\*/g, "").slice(0, 300), seVe: p.estilo || "", likes: null, pico: null, imagen: /instagram\.com\/p\//i.test(u) }); }
  }
  pubs.sort((a, b) => (b.imagen - a.imagen) || ((b.pico ?? 0) - (a.pico ?? 0)) || ((b.likes ?? 0) - (a.likes ?? 0)));
  return {
    publicaciones: pubs.slice(0, 25),
    patrones: (inv.patrones || []).map((x) => (typeof x === "string" ? x : x.patron || x.texto || JSON.stringify(x))).slice(0, 10),
    propuestas: (inv.propuestas || []).filter((p) => !p.descartada).slice(0, 12).map((p) => ({ frase: String(p.frase || "").replace(/\*/g, ""), idea: p.idea || "", tema: p.tema || "", inspiradaEn: p.inspiradaEn || [] })),
  };
}
let _D = null; const imagenesDia = () => _D; import("./imagenes-dia.js").then((m) => { _D = m; }).catch(() => {});

// el pedido: el mismo texto sirve para la IA del servidor y para «Copiar pedido para Claude»
export function pedido(l) {
  const cfg = INV.leerConfig(l.marca), look = l.look, refs = l.referencias, cierre = (cfg.cierres || [])[0] || "";
  return `Escribe ${l.cantidad} imágenes de frase para la marca «${cfg.nombre || cfg.id}» (formato ${l.formato}, para Facebook e Instagram).
QUIÉN ES LA MARCA: ${cfg.marca || cfg.descripcion || cfg.nombre}
PÚBLICO: ${cfg.descripcion || "hispanos de México y EE. UU."}
${cfg.adaptacion ? `ADAPTACIÓN: ${cfg.adaptacion}\n` : ""}${cfg.reglas ? `REGLAS DE LA MARCA: ${cfg.reglas}\n` : ""}
Cada imagen nace de UNA publicación de las REFERENCIAS que ya funcionó: toma su IDEA, nunca su texto. Pon su enlace exacto en "inspiradaEn" (solo enlaces de la lista). Una misma referencia sirve para 2 imágenes como máximo, con ángulos distintos.
- "frase": original, 6 a 18 palabras, se entiende sola sin contexto, en español natural de México; verdad que se siente o consuelo firme, con una escena concreta de la vida diaria cuando se pueda. Nada de clichés, promesas, política ni religión polémica. Nunca copies frases de otras cuentas.
- "autor": vacío, salvo que la frase sea una cita REAL verificada con 2 fuentes; en ese caso la frase es la cita exacta y en "fuente" pones obra y capítulo. Ante la duda, sin autor.
- "clave": la palabra más fuerte de la frase (sale en color).
- "tema": 2 a 4 palabras.
- "flowPrompt": en inglés, la imagen de fondo que diga lo mismo que la frase: ${look.fuente === "romana" ? "una estatua clásica VESTIDA o un paisaje" : "una escena real y concreta"}, ${l.formato === "1:1" ? "cuadrada" : "vertical"}, sujeto en el centro con espacio libre ${look.fuente === "romana" ? "arriba y abajo" : "en el tercio de abajo"} para el texto, sin texto ni letras. Estilo: ${look.estiloFlow}.
- "copy": 50 a 90 palabras: primera línea gancho (no repitas la frase tal cual), luego qué significa con un ejemplo de la vida diaria, una acción pequeña para hoy y ${cierre ? `el cierre "${cierre}"` : "al final una pregunta genuina del tema para contestar desde su vida. NUNCA pidas compartir, enviar, etiquetar ni «comenta SÍ»: Meta baja el alcance de eso"}. Máximo 2 emojis. Separa renglones con \\n.
- "hashtags": 3 a 5, en español.
Varía los temas: no ${l.cantidad} veces lo mismo.
Devuelve SOLO este JSON, sin texto antes ni después:
{"imagenes":[{"frase":"","autor":"","fuente":"","clave":"","tema":"","inspiradaEn":["url"],"flowPrompt":"","copy":"","hashtags":["#…"]}]}

REFERENCIAS (las de imagen o carrusel primero):
${refs.publicaciones.slice(0, 18).map((p, i) => `${i + 1}. ${p.link} ${p.cuenta || ""} · ${p.imagen ? "IMAGEN/CARRUSEL" : "video"}${p.pico ? ` · ${p.pico}x su normal` : ""}${p.likes ? ` · ${p.likes} likes` : ""}\n   Idea: ${p.idea || ""}${p.seVe ? `\n   Qué se ve: ${p.seVe}` : ""}`).join("\n")}
${refs.patrones.length ? `\nPATRONES: ${refs.patrones.join(" | ")}` : ""}${refs.propuestas.length ? `\nIDEAS YA PROPUESTAS EN LA INVESTIGACIÓN (puedes usarlas como punto de partida): ${refs.propuestas.map((p) => p.frase || p.idea).filter(Boolean).join(" | ")}` : ""}`;
}

export async function crearLote({ marca, investigacion, cantidad, formato, conIA = true } = {}) {
  const cfg = INV.leerConfig(marca); marca = cfg.id;
  const lista = INV.listarInvestigaciones(marca);
  investigacion = investigacion || lista[0]?.archivo;
  if (!investigacion) throw new Error(`No hay investigaciones de ${cfg.nombre || marca} en este equipo.`);
  const inv = INV.leerInvestigacion(investigacion), look = lookDe(marca);
  const l = {
    id: ahoraCDMX().slice(0, 16).replace(/[T:]/g, "-").replace(/-(\d\d)-(\d\d)$/, "-$1$2"), marca, creado: new Date().toISOString(),
    fuente: { investigacion }, formato: FORMATOS[formato] ? formato : (FORMATOS[look.formato] ? look.formato : "4:5"),
    cantidad: Math.max(1, Math.min(20, Number(cantidad) || look.cantidad || 6)), look, referencias: referencias(inv), imagenes: [],
  };
  while (fs.existsSync(dirLote(marca, l.id))) l.id += "b";
  if (!l.referencias.publicaciones.length) throw new Error("Esa investigación no trae publicaciones con enlace que sirvan de referencia.");
  l.pedido = pedido(l);
  if (conIA && hayIA()) {
    try { l.imagenes = normalizar(l, jsonDe((await pedir(l.pedido, "Escribe las imágenes.", { maxTokens: 12000 })).texto).imagenes || []); l.escritoPor = "ia"; }
    catch (e) { l.errorIA = e.message === "SIN_IA" ? "no hay IA conectada" : e.message; }
  }
  return guardarLote(l);
}

// lo escrito (IA, Claude en el chat o Claude Code) se valida y se reparte en las horas del día
function normalizar(l, lista) {
  const validos = new Set(l.referencias.publicaciones.map((p) => p.link)), hs = horas(Math.min(lista.length, l.cantidad)), tonos = l.look.tonos || [];
  return lista.slice(0, l.cantidad).map((x, i) => {
    const previo = l.imagenes?.[i], insp = (x.inspiradaEn || []).filter((u) => validos.has(u));
    const mismo = previo && previo.frase === String(x.frase || "").trim() && previo.flowPrompt === String(x.flowPrompt || "").trim();
    return {
      ...(mismo ? previo : {}), // misma frase y fondo: conserva lo ya generado
      n: i + 1, hora: hs[i],
      frase: String(x.frase || "").trim(), autor: String(x.autor || "").trim(), fuente: String(x.fuente || "").trim(),
      clave: String(x.clave || "").trim(), tema: String(x.tema || "").trim(), inspiradaEn: insp,
      flowPrompt: String(x.flowPrompt || "").trim(), copy: String(x.copy || "").replace(/\\n/g, "\n").trim(),
      hashtags: (x.hashtags || []).map((t) => (String(t).startsWith("#") ? t : "#" + t)).slice(0, 5),
      instagram: previo?.instagram ?? true, grupos: previo?.grupos ?? true,
      tono: tonos.length ? tonos[i % tonos.length] : null, sinReferencia: !insp.length,
    };
  });
}

// «Pegar la respuesta de Claude»: acepta el JSON tal cual (también con comillas curvas del celular o con ```json)
export function respuesta(marca, lote, texto) {
  const l = leerLote(marca, lote); if (!l) throw new Error("No encuentro ese lote.");
  let j; const t = String(texto || "");
  try { j = jsonDe(t); } catch { try { j = jsonDe(t.replace(/[“”„«»]/g, '"')); } catch { throw new Error("No entendí la respuesta: pega el JSON completo que te dio Claude."); } }
  const lista = Array.isArray(j) ? j : j.imagenes;
  if (!Array.isArray(lista) || !lista.length) throw new Error("La respuesta no trae «imagenes». Pega el JSON completo que te dio Claude.");
  l.imagenes = normalizar(l, lista); l.escritoPor = "claude";
  const malas = l.imagenes.filter((x) => !x.frase || !x.flowPrompt || !x.copy);
  if (malas.length) throw new Error(`A la${malas.length > 1 ? "s" : ""} ${malas.map((x) => x.n).join(", ")} le${malas.length > 1 ? "s" : ""} falta frase, flowPrompt o copy.`);
  return guardarLote(l);
}

export function editar(marca, lote, n, cambios = {}) {
  const l = leerLote(marca, lote), x = l?.imagenes?.find((i) => i.n === Number(n));
  if (!x) throw new Error("No encuentro esa imagen.");
  const antes = `${x.frase}|${x.autor}|${x.clave}`, fondoAntes = x.flowPrompt;
  for (const k of ["frase", "autor", "clave", "copy", "hora", "flowPrompt"]) if (typeof cambios[k] === "string") x[k] = cambios[k].trim();
  if (Array.isArray(cambios.hashtags)) x.hashtags = cambios.hashtags.map((t) => (String(t).startsWith("#") ? t : "#" + t));
  for (const k of ["instagram", "grupos"]) if (typeof cambios[k] === "boolean") x[k] = cambios[k];
  if (x.flowPrompt !== fondoAntes) { delete x.fondo; delete x.archivo; }
  if (antes !== `${x.frase}|${x.autor}|${x.clave}`) delete x.archivo; // hay que volver a componerla
  return guardarLote(l);
}

export function ajustarLote(marca, lote, cambios = {}) { // formato del lote (vuelve a componer)
  const l = leerLote(marca, lote); if (!l) throw new Error("No encuentro ese lote.");
  if (cambios.formato && FORMATOS[cambios.formato] && cambios.formato !== l.formato) { l.formato = cambios.formato; for (const x of l.imagenes) delete x.archivo; }
  return guardarLote(l);
}

const fondoDe = (l, x) => (x.fondo && fs.existsSync(path.join(dirLote(l.marca, l.id), x.fondo)) ? path.join(dirLote(l.marca, l.id), x.fondo) : null);
const ratioFlow = (formato) => (formato === "1:1" ? "1:1" : "9:16");

// fondos en Flow (solo los que falten). Gasta créditos de Flow.
export async function generarEnFlow(marca, lote, avisar = () => {}) {
  const l = leerLote(marca, lote); if (!l?.imagenes?.length) throw new Error("Todavía no están escritas las imágenes de ese lote.");
  const { lote: loteFlow } = await import("./flowskill.js");
  const dir = dirLote(marca, lote), dirF = path.join(dir, "fondos"); fs.mkdirSync(dirF, { recursive: true });
  const esp = l.look.fuente === "romana" ? "subject centered in the middle third, empty dark space above and below" : "subject in the upper two thirds, calm empty space in the lower third";
  let faltan = l.imagenes.filter((x) => x.flowPrompt && !fondoDe(l, x)), fallos = [], hechas = 0;
  for (let vuelta = 1; vuelta <= 2 && faltan.length; vuelta++) {
    const jobs = faltan.map((x) => ({ type: "image", name: `img-${String(x.n).padStart(2, "0")}`, prompt: `${l.look.estiloFlow}, ${ratioFlow(l.formato) === "1:1" ? "square" : "vertical 9:16"}, ${esp}. ${x.flowPrompt} One single continuous image, no collage, no text, no letters, no logos, no watermark.` }));
    avisar({ progreso: 0.02, msg: `Flow: ${jobs.length} fondos${vuelta > 1 ? " (segunda vuelta)" : ""}…` });
    let r;
    try { r = await loteFlow(`estudio-${marca}-${lote}`, `fondos-${Date.now()}`, jobs, avisar, { ratio: ratioFlow(l.formato), minutos: Math.max(40, jobs.length * 3), dir: path.join(dir, "flow") }); }
    catch (e) { fallos = [e.message]; if (hechas) break; throw e; }
    fallos = r.fallos;
    const l2 = leerLote(marca, lote);
    for (const x of l2.imagenes) {
      const f = r.archivos[`img-${String(x.n).padStart(2, "0")}`]; if (!f) continue;
      const nombre = `img-${String(x.n).padStart(2, "0")}${path.extname(f).toLowerCase() || ".png"}`;
      fs.copyFileSync(f, path.join(dirF, nombre)); x.fondo = `fondos/${nombre}`; delete x.archivo; hechas++;
    }
    guardarLote(l2);
    faltan = l2.imagenes.filter((x) => x.flowPrompt && !fondoDe(l2, x));
  }
  return { hechas, faltan: faltan.map((x) => x.n), fallos };
}

// ---------- la imagen final: fondo + texto ----------
const esc = (t) => String(t ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const b64 = (f) => fs.readFileSync(f).toString("base64");
const mime = (f) => (/\.png$/i.test(f) ? "png" : /\.webp$/i.test(f) ? "webp" : "jpeg");
// la palabra clave en color (sin distinguir mayúsculas ni acentos)
function conClave(texto, clave, color) {
  const base = (s) => s.toLowerCase().normalize("NFD").replace(/[̀-ͯ]/g, "");
  const k = base(String(clave || "").trim()); let usada = false;
  return String(texto).split(/(\s+)/).map((w) => {
    if (!usada && k && base(w).replace(/[^a-z0-9ñ]/g, "") === k.replace(/[^a-z0-9ñ]/g, "")) { usada = true; return `<span style="color:${color}">${esc(w)}</span>`; }
    return esc(w);
  }).join("");
}
export function html({ fondo, frase, autor, clave, formato = "4:5", look, tono }) {
  const [W, H] = FORMATOS[formato] || FORMATOS["4:5"], romana = look.fuente === "romana";
  const fuente = romana ? b64(path.join(FUENTES, "cinzel-latin-800-normal.woff2")) : b64(path.join(FUENTES, "montserrat-latin-800-normal.woff2"));
  const tinte = romana && tono ? `<div class="capa" style="background:${tono};mix-blend-mode:color"></div>` : "";
  const filtro = romana && tono ? "grayscale(1) contrast(1.15) brightness(1.02)" : "contrast(1.04) brightness(.97) saturate(1.05)";
  // en la romana la imagen ya va pintada del tono: la palabra en color va en ese tono pero mucho más claro, para que resalte
  const aclarar = (hex, k) => { const n = parseInt(String(hex).replace("#", ""), 16); if (isNaN(n)) return hex; const c = [n >> 16, (n >> 8) & 255, n & 255].map((v) => Math.round(v + (255 - v) * k)); return `rgb(${c.join(",")})`; };
  const acento = romana ? aclarar(tono || look.acento, 0.55) : look.acento;
  const caja = romana ? `left:50%;top:44%;transform:translate(-50%,-50%);width:${Math.round(W * 0.86)}px;text-align:center`
    : `left:${Math.round(W * 0.08)}px;right:${Math.round(W * 0.08)}px;bottom:${Math.round(H * (look.firma || look.sello ? 0.13 : 0.08))}px;text-align:left`;
  const letra = romana ? "font:800 88px/1.14 F,serif;text-transform:uppercase;letter-spacing:.01em;-webkit-text-stroke:8px rgba(0,0,0,.85);paint-order:stroke fill;text-shadow:0 0 26px rgba(255,255,255,.28),0 4px 18px rgba(0,0,0,.8)"
    : "font:800 76px/1.12 F,sans-serif;letter-spacing:-.01em;text-shadow:0 3px 18px rgba(0,0,0,.55)";
  const sombra = romana ? "radial-gradient(ellipse at 50% 42%,rgba(0,0,0,.34) 0%,rgba(0,0,0,.1) 50%,rgba(0,0,0,.4) 100%)"
    : "linear-gradient(180deg,rgba(0,0,0,0) 35%,rgba(0,0,0,.35) 58%,rgba(0,0,0,.82) 100%)";
  const maxAlto = Math.round(H * (romana ? 0.56 : 0.42));
  return `<!doctype html><meta charset="utf-8"><style>
@font-face{font-family:F;font-weight:800;src:url(data:font/woff2;base64,${fuente}) format("woff2")}
*{margin:0;box-sizing:border-box}html,body{width:${W}px;height:${H}px;overflow:hidden;background:#06090a}
.capa{position:absolute;inset:0}
#bg{position:absolute;inset:0;background:${fondo ? `url(data:image/${mime(fondo)};base64,${b64(fondo)})` : "#0d1517"} center/cover;filter:${filtro};transform:scale(1.03)}
#t{position:absolute;${caja};${letra};color:#f6f5f2}
#autor{font-size:.42em;letter-spacing:.12em;margin-top:.6em;opacity:.9;${romana ? "" : "font-weight:800;text-transform:uppercase"}}
#sello{position:absolute;left:50%;bottom:${look.firma ? 112 : 80}px;transform:translateX(-50%);width:68px;height:68px;border-radius:50%;border:3px solid #f2f2f2;
  box-shadow:inset 0 0 0 6px rgba(0,0,0,.35),inset 0 0 0 7.5px #f2f2f2;background:rgba(0,0,0,.35);display:flex;align-items:center;justify-content:center;font:800 30px F,serif;color:#f2f2f2}
#firma{position:absolute;left:0;right:0;bottom:56px;text-align:${romana ? "center" : "left"};padding:0 ${Math.round(W * 0.08)}px;font:800 28px F,sans-serif;color:rgba(246,245,242,.85);letter-spacing:.06em}
</style><div id="bg" class="capa"></div>${tinte}<div class="capa" style="background:${sombra}"></div>
<div id="t">${conClave(frase, clave, acento)}${autor ? `<div id="autor">— ${esc(autor)}</div>` : ""}</div>
${romana && look.sello ? `<div id="sello">${esc(look.sello)}</div>` : ""}${look.firma ? `<div id="firma">${esc(look.firma)}</div>` : ""}
<script>document.fonts.load("800 80px F").then(()=>{const t=document.getElementById("t");let s=${romana ? 96 : 84};t.style.fontSize=s+"px";
while((t.scrollHeight>${maxAlto}||t.scrollWidth>t.clientWidth+2)&&s>40){s-=3;t.style.fontSize=s+"px"}document.body.dataset.listo="1"})</script>`;
}

// pone cada frase sobre su fondo. Gratis; las que no tienen fondo de Flow no se componen.
export async function componer(marca, lote, avisar = () => {}) {
  const l = leerLote(marca, lote); if (!l?.imagenes?.length) throw new Error("Todavía no están escritas las imágenes de ese lote.");
  const { abrirNavegador } = await import("./render.js");
  const [W, H] = FORMATOS[l.formato] || FORMATOS["4:5"], dir = dirLote(marca, lote), hechas = [];
  const nav = await abrirNavegador();
  try {
    for (const x of l.imagenes) {
      const fondo = fondoDe(l, x); if (!fondo || !x.frase) continue;
      avisar({ progreso: x.n / l.imagenes.length, msg: `Componiendo ${x.n} de ${l.imagenes.length}…` });
      const pag = await nav.newPage({ viewport: { width: W, height: H } });
      try {
        await pag.setContent(html({ fondo, frase: x.frase, autor: x.autor, clave: x.clave, formato: l.formato, look: l.look, tono: x.tono ? TONOS[x.tono] || x.tono : null }), { waitUntil: "load" });
        await pag.waitForSelector("body[data-listo]", { timeout: 15000 });
        const nombre = `img-${String(x.n).padStart(2, "0")}.jpg`;
        await pag.screenshot({ path: path.join(dir, nombre), type: "jpeg", quality: 90 });
        x.archivo = nombre; x.hash = crypto.createHash("sha1").update(fs.readFileSync(path.join(dir, nombre))).digest("hex").slice(0, 16); hechas.push(x.n);
      } finally { await pag.close(); }
    }
  } finally { await nav.close(); }
  guardarLote(l);
  fs.writeFileSync(path.join(dir, "textos.txt"), l.imagenes.map((x) => `${x.n}. ${x.hora} · ${x.frase}${x.autor ? ` — ${x.autor}` : ""}\n${x.copy}\n${(x.hashtags || []).join(" ")}\n`).join("\n"));
  return { hechas };
}

// texto por destino: página e Instagram con hashtags; en grupos, sin hashtags (allí se ven como spam)
export const textoPara = (x, destino) => (destino === "grupo" ? x.copy : `${x.copy}\n\n${(x.hashtags || []).join(" ")}`).trim();
export const fechaDe = (dia, hora) => new Date(`${dia}T${hora}:00-06:00`);
