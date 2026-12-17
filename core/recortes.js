// Papel y recorte: prepara la imagen de cada pantalla (proyectos/<id>/recortes/) antes del render.
//   papel            → sujeto recortado (core/recorte.js), en blanco y negro, con el borde limpio y transparencia
//   foto/oscuro/…    → la imagen completa, sin recortar
//   clip de Flow     → si la pantalla se animó (clips/anim-N.mp4), se recorta cuadro por cuadro
// Si el recorte sale mal (casi nada o casi todo), la imagen se usa como foto instantánea. Sin imagen, queda papel + palabra.
// Se guarda por huella: volver a renderizar no repite recortes.
import fs from "node:fs";
import path from "node:path";
import crypto from "node:crypto";
import { spawn } from "node:child_process";
import { CFG } from "./config.js";
import { dirProyecto, leer, guardar } from "./proyectos.js";
import { leerEstilo } from "./estilos.js";
import { clipDeEscena, dirClips } from "./historia.js";
import { mascara } from "./recorte.js";
import { correr } from "./ff.js";
import "../estilos/papel-recorte/pantallas.js";

export const { armar, avisos } = globalThis.PANTALLAS;
const VERSION = 3, VIDEO = /\.(mp4|mov|webm|m4v)$/i, FPS = 24;

function tubo(args, entrada) {
  return new Promise((res, rej) => {
    const p = spawn(CFG.ffmpeg, ["-hide_banner", "-v", "error", ...args], { stdio: [entrada ? "pipe" : "ignore", "pipe", "pipe"] });
    const out = [], err = []; p.stdout.on("data", (d) => out.push(d)); p.stderr.on("data", (d) => err.push(d)); p.on("error", rej);
    p.on("close", (c) => (c === 0 ? res(Buffer.concat(out)) : rej(new Error("ffmpeg: " + Buffer.concat(err).toString().slice(-300)))));
    if (entrada) { p.stdin.on("error", () => {}); p.stdin.end(entrada); }
  });
}
async function medida(f) {
  const [w, h] = (await correr(CFG.ffprobe, ["-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height", "-of", "csv=p=0", f])).trim().split(/[,\s]+/).map(Number);
  return { w, h };
}
// promedio de caja separable (para suavizar bordes y afilar)
function caja(a, w, h, r) {
  const t = new Float32Array(w * h), o = new Float32Array(w * h), n = 2 * r + 1;
  for (let y = 0; y < h; y++) { let s = 0; for (let x = -r; x <= r; x++) s += a[y * w + Math.min(w - 1, Math.max(0, x))]; for (let x = 0; x < w; x++) { t[y * w + x] = s / n; s += a[y * w + Math.min(w - 1, x + r + 1)] - a[y * w + Math.max(0, x - r)]; } }
  for (let x = 0; x < w; x++) { let s = 0; for (let y = -r; y <= r; y++) s += t[Math.min(h - 1, Math.max(0, y)) * w + x]; for (let y = 0; y < h; y++) { o[y * w + x] = s / n; s += t[Math.min(h - 1, y + r + 1) * w + x] - t[Math.max(0, y - r) * w + x]; } }
  return o;
}
// quita manchas sueltas (menos del 6 % de la pieza mayor) y rellena agujeros chicos; trabaja a 1/4 de tamaño
function limpiarMascara(m, w, h) {
  const q = 4, W = Math.ceil(w / q), H = Math.ceil(h / q), b = new Uint8Array(W * H);
  for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) b[y * W + x] = m[Math.min(h - 1, y * q + 1) * w + Math.min(w - 1, x * q + 1)] > 110 ? 1 : 0;
  const piezas = (val) => { const e = new Int32Array(W * H), l = [null], pila = [];
    for (let i = 0; i < W * H; i++) { if (b[i] !== val || e[i]) continue; const id = l.length; let n = 0, borde = false; pila.push(i); e[i] = id;
      while (pila.length) { const j = pila.pop(), x = j % W, y = (j / W) | 0; n++; if (!x || !y || x === W - 1 || y === H - 1) borde = true;
        for (const k of [x && j - 1, x < W - 1 && j + 1, y && j - W, y < H - 1 && j + W]) if (k !== false && k !== 0 && b[k] === val && !e[k]) { e[k] = id; pila.push(k); } }
      l.push({ n, borde }); }
    return { e, l }; };
  const a = piezas(1), mayor = Math.max(0, ...a.l.slice(1).map((x) => x.n)), v = piezas(0), o = new Float32Array(w * h);
  const buena = new Uint8Array(W * H), llena = new Uint8Array(W * H);
  for (let i = 0; i < W * H; i++) { if (b[i] && a.l[a.e[i]].n >= mayor * 0.06) buena[i] = 1; if (!b[i]) { const z = v.l[v.e[i]]; if (z && !z.borde && z.n < mayor * 0.004) llena[i] = 1; } }
  const cerca = (x, y) => { for (let dy = -1; dy <= 1; dy++) for (let dx = -1; dx <= 1; dx++) { const X = x + dx, Y = y + dy; if (X >= 0 && Y >= 0 && X < W && Y < H && buena[Y * W + X]) return true; } return false; };
  const ok = new Uint8Array(W * H); for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) ok[y * W + x] = llena[y * W + x] ? 2 : cerca(x, y) ? 1 : 0;
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) { const c = ok[((y / q) | 0) * W + ((x / q) | 0)], i = y * w + x; o[i] = c === 2 ? 255 : c ? m[i] : 0; }
  return o;
}
// fondo liso (así se le pide a Flow): se «vierte» desde las orillas todo lo que se parece al color del borde. Es estable cuadro
// a cuadro, a diferencia del modelo, que a veces pierde un brazo. Devuelve 1 = fondo, o null si el fondo no es liso.
function fondoLiso(rgb, w, h, seguro) {
  const q = 2, W = (w / q) | 0, H = (h / q) | 0, at = (x, y) => (y * q * w + x * q) * 3, b = [];
  for (let x = 0; x < W; x += 3) for (const y of [1, 4]) b.push(at(x, y)); for (let y = 0; y < H * 0.6; y += 3) for (const x of [1, 4, W - 2, W - 5]) b.push(at(x, y));
  const med = [0, 1, 2].map((c) => { const v = b.map((i) => rgb[i + c]).sort((m, n) => m - n); return v[v.length >> 1]; });
  const dist = (i, r) => Math.max(Math.abs(rgb[i] - r[0]), Math.abs(rgb[i + 1] - r[1]), Math.abs(rgb[i + 2] - r[2]));
  if (b.filter((i) => dist(i, med) < 26).length < b.length * 0.8) return null;
  const o = new Uint8Array(W * H), pila = [], libre = (x, y) => !o[y * W + x] && seguro[Math.min(h - 1, y * q) * w + x * q] < 235;
  const entra = (x, y, de) => { if (x < 0 || y < 0 || x >= W || y >= H || !libre(x, y)) return; const i = at(x, y); if (dist(i, med) > 46 || (de >= 0 && dist(i, [rgb[de], rgb[de + 1], rgb[de + 2]]) > 11)) return; o[y * W + x] = 1; pila.push(x, y); };
  for (let x = 0; x < W; x++) { entra(x, 0, -1); entra(x, H - 1, -1); } for (let y = 0; y < H; y++) { entra(0, y, -1); entra(W - 1, y, -1); }
  while (pila.length) { const y = pila.pop(), x = pila.pop(), i = at(x, y); entra(x + 1, y, i); entra(x - 1, y, i); entra(x, y + 1, i); entra(x, y - 1, i); }
  return (i) => { const y = Math.min(H - 1, ((i / w) | 0) >> 1), x = Math.min(W - 1, (i % w) >> 1); return o[y * W + x]; };
}
const bordeFino = (m, w, h) => { // contrae ~2 px (se lleva el halo del fondo) y suaviza 1 px
  const s = caja(m, w, h, 2); for (let i = 0; i < s.length; i++) s[i] = Math.max(0, Math.min(255, (s[i] - 150) * 2.6)); return caja(s, w, h, 1); };
function niveles(g, m) { const hi = new Uint32Array(256); let n = 0; for (let i = 0; i < g.length; i += 3) if (!m || m[i] > 200) { hi[g[i] | 0]++; n++; }
  const per = (p) => { let s = 0; for (let v = 0; v < 256; v++) { s += hi[v]; if (s >= n * p) return v; } return 255; }; const lo = per(0.02), al = Math.max(lo + 40, per(0.992));
  // gamma según lo oscura que venga la imagen: todas terminan con una luz parecida sobre el papel
  const med = Math.max(0.12, Math.min(0.75, (per(0.5) - lo) / (al - lo))), ga = Math.max(0.55, Math.min(1.15, Math.log(0.46) / Math.log(med))); return { lo, al, ga }; }
function enGris(rgb, n) { const g = new Float32Array(n); for (let i = 0; i < n; i++) g[i] = 0.3 * rgb[i * 3] + 0.59 * rgb[i * 3 + 1] + 0.11 * rgb[i * 3 + 2]; return g; }
function tono(g, w, h, L) { const o = new Float32Array(g.length); for (let i = 0; i < g.length; i++) o[i] = 18 + 232 * Math.pow(Math.max(0, Math.min(1, (g[i] - L.lo) / (L.al - L.lo))), L.ga);
  const b = caja(o, w, h, 2); for (let i = 0; i < o.length; i++) o[i] = Math.max(0, Math.min(255, o[i] + (o[i] - b[i]) * 0.75)); return o; }

const leerRGB = (f, w, h) => tubo(["-i", f, "-vf", `scale=${w}:${h}:flags=lanczos,format=rgb24`, "-frames:v", "1", "-f", "rawvideo", "-"]);
const leerMascara = async (f, w, h) => Float32Array.from(await tubo(["-i", f, "-vf", `format=rgba,alphaextract,scale=${w}:${h}:flags=bicubic,format=gray`, "-frames:v", "1", "-f", "rawvideo", "-"]));
function rgba(rgb, g, m, w, c, color) { // recorta a la caja c = {x0,y0,x1,y1}
  const W = c.x1 - c.x0, H = c.y1 - c.y0, o = Buffer.alloc(W * H * 4);
  for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) { const i = (y + c.y0) * w + x + c.x0, j = (y * W + x) * 4;
    if (color) { const k = enGris1(rgb, i), f = k > 2 ? g[i] / k : 1; for (let q = 0; q < 3; q++) o[j + q] = Math.min(255, rgb[i * 3 + q] * (0.45 + 0.55 * f)); } else o[j] = o[j + 1] = o[j + 2] = g[i];
    o[j + 3] = m[i]; }
  return { b: o, W, H };
}
const enGris1 = (r, i) => 0.3 * r[i * 3] + 0.59 * r[i * 3 + 1] + 0.11 * r[i * 3 + 2];
const guardarPNG = (x, f) => tubo(["-f", "rawvideo", "-pix_fmt", "rgba", "-s", `${x.W}x${x.H}`, "-i", "-", "-compression_level", "3", "-y", f], x.b);
function cajaDe(m, w, h) { let x0 = w, y0 = h, x1 = 0, y1 = 0, n = 0; for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) if (m[y * w + x] > 24) { n++; if (x < x0) x0 = x; if (x > x1) x1 = x; if (y < y0) y0 = y; if (y > y1) y1 = y; } return { x0, y0, x1: x1 + 1, y1: y1 + 1, n }; }
const toca = (c, w, h) => ({ izq: c.x0 <= w * 0.012, der: c.x1 >= w * 0.988, arriba: c.y0 <= h * 0.008, abajo: c.y1 >= h * 0.985 });

async function recortarImagen(src, sal, { color, avisar }) {
  const d = await medida(src), s = Math.min(2, Math.max(1, 1900 / d.h)), w = Math.round(d.w * s), h = Math.round(d.h * s), fm = sal.replace(/\.png$/, "-m.png");
  if (!(await mascara(src, fm, { avisar }))) return { falla: "sin modelo de recorte" };
  const m = bordeFino(limpiarMascara(await leerMascara(fm, w, h), w, h), w, h); fs.rmSync(fm, { force: true });
  const c = cajaDe(m, w, h), cub = c.n / (w * h);
  if (cub < 0.012 || cub > 0.93) return { falla: `el recorte cubre ${Math.round(cub * 100)} % de la imagen` };
  const rgb = await leerRGB(src, w, h), g = enGris(rgb, w * h), x = rgba(rgb, tono(g, w, h, niveles(g, m)), m, w, c, color);
  await guardarPNG(x, sal);
  return { w: x.W, h: x.H, toca: toca(c, w, h) };
}

// clip de Flow → cuadros recortados. La acción de 8 s se aprieta un poco (1.5x) para que pase algo en 1.5-2.5 s de pantalla.
async function recortarClip(src, dir, dur, { color, avisar, n, entera }) {
  fs.mkdirSync(dir, { recursive: true });
  const d = await medida(src), H = 1280, W = Math.round((d.w * H) / d.h / 2) * 2, total = Math.max(12, Math.min(84, Math.ceil(dur * FPS)));
  await tubo(["-ss", "0.15", "-i", src, "-an", "-vf", `setpts=PTS/1.5,fps=${FPS},scale=${W}:${H}:flags=lanczos${entera ? ",format=gray" : ""}`, "-frames:v", String(total), "-q:v", "2", "-y", path.join(dir, entera ? "%04d.jpg" : "o%04d.jpg")]);
  if (entera) return { w: W, h: H, cuadros: fs.readdirSync(dir).filter((x) => /^\d+\.jpg$/.test(x)).length, fps: FPS, ext: "jpg" };
  const fs_ = fs.readdirSync(dir).filter((x) => /^o\d+\.jpg$/.test(x)).sort(), ms = [];
  for (const [k, f] of fs_.entries()) {
    if (k % 6 === 0) avisar({ paso: "render", msg: `Pantalla ${n}: recortando el clip, cuadro ${k + 1} de ${fs_.length}…` });
    const fm = path.join(dir, "m.png"); if (!(await mascara(path.join(dir, f), fm, { avisar, guardar: false }))) return { falla: "sin modelo de recorte" };
    ms.push(limpiarMascara(await leerMascara(fm, W, H), W, H)); fs.rmSync(fm, { force: true });
  }
  if (!ms.length) return { falla: "el clip no trae cuadros" };
  // con fondo liso: sujeto = lo que no es fondo, dentro de donde el modelo lo vio en los cuadros cercanos
  const N = W * H, cuenta = (m) => { let n = 0; for (let i = 0; i < N; i += 5) if (m[i] > 128) n++; return n * 5; }, lisos = [];
  for (const [k, f] of fs_.entries()) {
    const rgb = await leerRGB(path.join(dir, f), W, H), esFondo = fondoLiso(rgb, W, H, ms[k]); if (!esFondo) break;
    const cerca = new Float32Array(N); for (let j = Math.max(0, k - 5); j <= Math.min(ms.length - 1, k + 5); j++) { const m = ms[j]; for (let i = 0; i < N; i++) if (m[i] > cerca[i]) cerca[i] = m[i]; }
    const zona = caja(cerca, W, H, 9), o = new Float32Array(N); for (let i = 0; i < N; i++) o[i] = esFondo(i) ? 0 : zona[i] > 40 ? 255 : 0;
    lisos.push(limpiarMascara(o, W, H));
  }
  const listas = lisos.length === ms.length ? lisos : ms, areas = listas.map(cuenta);
  for (let k = 1; k < areas.length; k++) { const a = Math.min(areas[k], areas[k - 1]), b = Math.max(areas[k], areas[k - 1]); if (a < b * 0.8) return { falla: "el recorte del clip parpadea" }; }
  // la máscara se promedia con la de antes y la de después: el borde no «hierve»
  const suaves = listas.map((m, k) => { const a = listas[k - 1] || m, b = listas[k + 1] || m, o = new Float32Array(N); for (let i = 0; i < N; i++) o[i] = a[i] * 0.25 + m[i] * 0.5 + b[i] * 0.25; return bordeFino(o, W, H); });
  let c = null; for (const m of suaves) { const x = cajaDe(m, W, H); c = c ? { x0: Math.min(c.x0, x.x0), y0: Math.min(c.y0, x.y0), x1: Math.max(c.x1, x.x1), y1: Math.max(c.y1, x.y1), n: c.n + x.n } : x; }
  const cub = c.n / suaves.length / (W * H); if (cub < 0.012 || cub > 0.93) return { falla: `el recorte cubre ${Math.round(cub * 100)} %` };
  let L = null, r = null;
  for (const [k, f] of fs_.entries()) { const rgb = await leerRGB(path.join(dir, f), W, H), g = enGris(rgb, W * H); L ||= niveles(g, suaves[k]); r = rgba(rgb, tono(g, W, H, L), suaves[k], W, c, color); await guardarPNG(r, path.join(dir, `${String(k + 1).padStart(4, "0")}.png`)); fs.rmSync(path.join(dir, f), { force: true }); }
  return { w: r.W, h: r.H, toca: toca(c, W, H), cuadros: fs_.length, fps: FPS, ext: "png" };
}

export async function prepararRecortes(id, avisar = () => {}) {
  const p = leer(id, "proyecto.json"), g = leer(id, "guion.json"), t = leer(id, "tiempos.json"), est = leerEstilo(p.estilo), B = await import("./banco.js");
  const dir = path.join(dirProyecto(id), "recortes"); fs.mkdirSync(dir, { recursive: true });
  let viejo = {}; try { for (const x of JSON.parse(fs.readFileSync(path.join(dir, "pantallas.json"), "utf8")).pantallas) if (x.huella) viejo[x.huella] = x; } catch {}
  await B.guardarDeProyecto(id).catch(() => {});
  const nicho = await B.nichoDeProyecto(p), usos = B.usosBanco(est.id, id), usados = new Set(), P = armar(g, t), out = [];
  let ultima = null;
  for (const q of P) {
    const n = q.n;
    if (q.modo === "muro" || q.modo === "texto") { out.push({ n, tipo: q.modo }); continue; }
    let src = clipDeEscena(id, n), origen = src ? B.origenes(id)[n] || "tuyo/Flow" : "";
    if (!src && q.misma && ultima) { src = ultima.fija || ultima.src; origen = ultima.origen; } // «misma» usa la foto fija aunque la anterior se haya animado
    if (!src && q.buscar) { // del banco solo si coinciden 2 palabras de «buscar»: aquí una imagen que no viene al caso se nota mucho
      const x = B.delBanco(est.id, { buscar: q.buscar || "" }, usados, { minimo: 4, nicho, usos, apertura: n === 1 }); if (x) { src = B.archivoBanco(est.id, x.archivo); usados.add(x.archivo); origen = "banco"; } }
    if (!src) { out.push({ n, tipo: "texto", falta: true }); continue; } // sin imagen: papel + palabra, nunca una imagen que no viene al caso
    const fija_ = VIDEO.test(src) && fs.existsSync(dirClips(id)) ? fs.readdirSync(dirClips(id)).find((x) => x.startsWith(`escena-${n}.`) && !VIDEO.test(x)) : null;
    if (!q.misma || !ultima) ultima = { src, origen, fija: fija_ ? path.join(dirClips(id), fija_) : null };
    const video = VIDEO.test(src), color = q.color === "propio", entera = q.modo !== "papel", dur = q.fin - q.ini + 0.25, st = fs.statSync(src);
    const huella = crypto.createHash("sha1").update([VERSION, src, st.size, Math.round(st.mtimeMs), color, entera, video ? Math.ceil(dur * 4) : 0].join("|")).digest("hex").slice(0, 14);
    const rel = path.relative(dirProyecto(id), src), base = { n, origen, huella, fuente: rel.startsWith("..") ? src : rel };
    const previo = viejo[huella]; if (previo?.archivo && fs.existsSync(path.join(dir, previo.archivo))) { out.push({ ...previo, ...base }); continue; }
    avisar({ paso: "render", progreso: (n / P.length) * 0.1, msg: `Pantalla ${n} de ${P.length}: preparando la imagen…` });
    let r = null;
    if (video) r = await recortarClip(src, path.join(dir, huella), dur, { color, avisar, n, entera }).catch((e) => ({ falla: e.message }));
    else if (!entera) r = await recortarImagen(src, path.join(dir, huella + ".png"), { color, avisar }).catch((e) => ({ falla: e.message }));
    if (video && !entera && r?.falla) { // el clip no se pudo recortar: se usa su imagen fija, con el movimiento de la plantilla
      console.warn(`  · Pantalla ${n}: ${r.falla}; uso su imagen fija.`); fs.rmSync(path.join(dir, huella), { recursive: true, force: true });
      const fija = fs.readdirSync(dirClips(id)).find((x) => x.startsWith(`escena-${n}.`) && !VIDEO.test(x));
      if (fija) { const q2 = await recortarImagen(path.join(dirClips(id), fija), path.join(dir, huella + ".png"), { color, avisar }).catch((e) => ({ falla: e.message })); if (!q2.falla) { out.push({ ...base, tipo: "recorte", archivo: huella + ".png", ...q2 }); continue; } }
    }
    if (r && !r.falla) { out.push({ ...base, tipo: entera ? "entera" : "recorte", archivo: video ? `${huella}/0001.${r.ext}` : huella + ".png", carpeta: video ? huella : undefined, ...r }); continue; }
    // imagen completa (foto, oscuro, completa… o un recorte que no salió)
    if (r?.falla) console.warn(`  · Pantalla ${n}: ${r.falla}; va como foto.`);
    await tubo([...(video ? ["-ss", "0.5"] : []), "-i", src, "-vf", "scale='min(1440,iw*2)':-2:flags=lanczos", "-frames:v", "1", "-q:v", "2", "-y", path.join(dir, huella + ".jpg")]);
    const m = await medida(path.join(dir, huella + ".jpg"));
    out.push({ ...base, tipo: entera ? "entera" : "foto", archivo: huella + ".jpg", ...m, aviso: r?.falla });
  }
  // lo que ya no se usa se borra (recortes de imágenes que se rehicieron)
  const vivos = new Set(out.flatMap((x) => [x.archivo, x.carpeta]).filter(Boolean));
  for (const f of fs.readdirSync(dir)) if (f !== "pantallas.json" && !vivos.has(f)) fs.rmSync(path.join(dir, f), { recursive: true, force: true });
  const faltan = out.filter((x) => x.falta).map((x) => x.n), av = avisos(g);
  if (faltan.length) av.unshift(`Sin imagen (salen solo con texto): ${faltan.join(", ")}. Genera las que faltan en Flow y vuelve a sacar el video.`);
  for (const x of out) if (x.aviso) av.push(`Pantalla ${x.n}: no se pudo recortar (${x.aviso}); salió como foto. Rehazla con fondo liso.`);
  guardar(id, path.join("recortes", "pantallas.json"), { version: VERSION, marcas: est.marcas || {}, nicho, pantallas: out, avisos: av });
  // el panel muestra de dónde salió cada imagen con el mismo archivo que los demás estilos de historia
  fs.mkdirSync(dirClips(id), { recursive: true });
  guardar(id, path.join("clips", "historia.json"), out.map((x) => ({ n: x.n, tipo: x.archivo ? (x.cuadros ? "video" : "imagen") : "ninguno", origen: x.origen, archivo: x.fuente })));
  return out;
}
export function leerPantallas(id) { try { return JSON.parse(fs.readFileSync(path.join(dirProyecto(id), "recortes", "pantallas.json"), "utf8")); } catch { return null; } }
