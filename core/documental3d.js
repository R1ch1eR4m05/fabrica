// Documental 3D (skill adrian-saenz-documental-3d): documentales y videos corporativos de 10-20 min con el metraje de
// ComfyUI (MiniMax H3), la voz de ElevenLabs y toda la capa gráfica en 3D con Blender, como «Crackas With Attitude».
//
// La skill vive en .claude/skills/adrian-saenz-documental-3d (así Claude Code la ve al abrirse en la fábrica) y cada
// documental en documentales/<slug>/ (lo que la skill llama PROYECTO). Lo creativo (investigar, guion, dirección de
// arte, el mundo 3D y sus piezas) lo hace Claude Code con la skill: el panel le prepara el pedido de cada paso. Lo
// mecánico (comprobar, costo, generar con confirmación, cola de Blender, montaje y render) lo corre el panel con los
// scripts de la skill. Nada que gaste se manda sin confirmar en el panel.
import fs from "node:fs";
import path from "node:path";
import os from "node:os";
import { spawn } from "node:child_process";
import { createRequire } from "node:module";
import { RAIZ, CFG } from "./config.js";

export const SKILL = path.join(RAIZ, ".claude", "skills", "adrian-saenz-documental-3d");
export const DIR = path.join(RAIZ, "documentales");
const SCRIPTS = path.join(SKILL, "scripts");
const WIN = process.platform === "win32";
export const VOZ_DEFECTO = "y2LYi48sSxgK0hpAS0Io";

// ───────── entorno: la carpeta propia de la skill, su Python y las llaves ─────────
export function homeSkill() {
  if (process.env.DOCUMENTAL_HOME) return process.env.DOCUMENTAL_HOME;
  if (WIN) return path.join(process.env.LOCALAPPDATA || path.join(os.homedir(), "AppData", "Local"), "adrian-saenz-documental");
  if (process.platform === "darwin") return path.join(os.homedir(), "Library", "Application Support", "adrian-saenz-documental");
  return path.join(process.env.XDG_DATA_HOME || path.join(os.homedir(), ".local", "share"), "adrian-saenz-documental");
}

export function pythonSkill() {
  const h = homeSkill();
  const c = WIN ? path.join(h, ".venv", "Scripts", "python.exe") : path.join(h, ".venv", "bin", "python");
  return fs.existsSync(c) ? c : "";
}

function leerEnv() {
  try {
    const { parseEnv } = createRequire(import.meta.url)("node:util");
    return parseEnv(fs.readFileSync(path.join(RAIZ, ".env"), "utf8").replace(/^﻿/, ""));
  } catch { return {}; }
}

export function entorno() {
  const v = leerEnv(), env = { ...process.env, PYTHONIOENCODING: "utf-8", PYTHONUTF8: "1" };
  for (const k of ["COMFY_API_KEY", "COMFY_CLOUD_API_KEY", "COMFY_DESTINO", "COMFY_URL", "ELEVENLABS_API_KEY", "DOCUMENTAL_HOME", "DOCUMENTAL_STT_URL"])
    if (v[k]) env[k] = String(v[k]).trim();
  if (!env.ELEVENLABS_API_KEY && CFG.elevenKey) env.ELEVENLABS_API_KEY = CFG.elevenKey;
  return env;
}

export function configuracion() {
  const env = entorno(), py = pythonSkill();
  let inst = {}; try { inst = JSON.parse(fs.readFileSync(path.join(homeSkill(), "instalacion.json"), "utf8")); } catch {}
  return {
    skill: fs.existsSync(path.join(SKILL, "SKILL.md")), python: py, preparada: !!py,
    destino: env.COMFY_DESTINO || "cloud", url: env.COMFY_URL || "",
    llaveComfy: !!(env.COMFY_API_KEY || env.COMFY_CLOUD_API_KEY), llaveEleven: !!env.ELEVENLABS_API_KEY,
    blender: inst.blender || "", perfil: inst.perfil_3d || "normal", segPorFotograma: inst.blender_s_por_fotograma || null,
  };
}

// Un clip de MiniMax H3 por ComfyUI (Comfy Cloud o propio) con el conector de la skill. Lo usa el estilo Corporativo
// cuando el motor de sus tomas es «comfy» (core/wan.js → generarClip). La confirmación del gasto la pide quien llama.
export async function clipComfy({ prompt, segundos, vertical = true, refs = [], carpeta }, avisar = () => {}) {
  const py = pythonSkill();
  if (!py) throw new Error("Falta preparar la skill del Documental 3D (panel → 🎞️ Documental 3D → «Preparar la skill»).");
  const env = entorno();
  if (!(env.COMFY_API_KEY || env.COMFY_CLOUD_API_KEY) && (env.COMFY_DESTINO || "cloud") === "cloud") throw new Error("Falta COMFY_API_KEY en el .env (llave de platform.comfy.org).");
  const dir = path.join(carpeta, "comfy", "tandas"); fs.mkdirSync(dir, { recursive: true });
  const index = Date.now(), tanda = path.join(dir, `toma-${index}.json`), res = path.join(dir, `resultado-${index}.json`);
  escribir(tanda, { herramienta: "generate_video_batch", requests: [{ index, params: { model: "minimax_h3", duration: Math.min(15, Math.max(5, Math.round(segundos))),
    aspect_ratio: vertical ? "9:16" : "16:9", prompt, medias: refs.map((r) => ({ role: "image_references", value: r })) } }] });
  avisar({ progreso: 0.1, msg: `MiniMax H3 en ${env.COMFY_DESTINO === "local" ? "tu ComfyUI" : "Comfy Cloud"}: ${segundos} s. Tarda unos minutos…` });
  await new Promise((ok, mal) => {
    const p = spawn(py, [path.join(SCRIPTS, "comfy.py"), "enviar", "--tanda", tanda, "--resultados", res, "--confirmo"], { cwd: SCRIPTS, env, windowsHide: true });
    let err = ""; p.stderr.on("data", (d) => { err += d; const l = String(d).trim().split("\n").pop(); if (l) avisar({ progreso: 0.5, msg: l.slice(0, 160) }); });
    p.on("error", mal); p.on("close", (c) => (c === 0 ? ok() : mal(new Error("comfy.py: " + err.slice(-400)))));
  });
  const r = (leer(res, []) || []).find((x) => x.index === index);
  if (!r?.url) throw new Error("ComfyUI no devolvió el clip (mira " + path.relative(RAIZ, dir) + ").");
  const { fileURLToPath } = await import("node:url");
  return fs.readFileSync(fileURLToPath(r.url));
}
// costo aproximado en Comfy Cloud por segundo de clip (21 s de GPU por segundo × 4,54 US$/h); se corrige tras el piloto
export const USD_POR_SEGUNDO_COMFY = +(21 / 3600 * 4.54).toFixed(4);

// ───────── documentales ─────────
const slug = (t) => String(t || "").normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "").slice(0, 50) || "documental";
export const carpeta = (id) => {
  const c = path.join(DIR, path.basename(String(id || "")));
  if (!id || !fs.existsSync(path.join(c, "documental.json"))) throw new Error("No existe ese documental.");
  return c;
};
const leer = (f, d = null) => { try { return JSON.parse(fs.readFileSync(f, "utf8")); } catch { return d; } };
const escribir = (f, x) => { fs.mkdirSync(path.dirname(f), { recursive: true }); fs.writeFileSync(f, JSON.stringify(x, null, 2)); };

export function crear({ titulo, idea, marca = "", formato = "16:9", minutos = 12, referencia = "", voz = VOZ_DEFECTO, acento = "mx", notas = "" }) {
  if (!String(titulo || "").trim() || !String(idea || "").trim()) throw new Error("Pon el título y la idea (tema, artículo, guion o enlaces).");
  let id = slug(titulo), n = 2;
  while (fs.existsSync(path.join(DIR, id))) id = `${slug(titulo)}-${n++}`;
  const c = path.join(DIR, id);
  const doc = { id, titulo: titulo.trim(), idea: idea.trim(), marca: marca.trim(), formato, minutos: Number(minutos) || 12,
    referencia: referencia.trim(), voz: voz.trim() || VOZ_DEFECTO, acento, notas: notas.trim(), creado: new Date().toISOString() };
  escribir(path.join(c, "documental.json"), doc);
  fs.writeFileSync(path.join(c, "pedido.md"), pedidoMd(doc));
  return doc;
}

function pedidoMd(d) {
  return `# ${d.titulo}

- Marca / cliente: ${d.marca || "—"}${/sryled/i.test(d.marca) ? " (se escribe «SRYLED MÉXICO», nunca «SRYLED MX»; voz: «SRYLED México»)" : ""}
- Formato: ${d.formato} · duración objetivo: ~${d.minutos} min · 24 fps
- Voz: ElevenLabs \`${d.voz}\` (Eleven v4 Turbo), acento ${d.acento} → en plan.txt: \`@voz id=${d.voz} acento=${d.acento}\`
- Proveedor: ComfyUI + ElevenLabs (references/comfy.md). Nada que gaste sin enseñar el costo y tener el sí de Richie.
- Referencia de estilo: ${d.referencia || "«Crackas With Attitude» (ejemplos/crackas-3d de la skill): oscuro, acento amarillo, piezas 3D sobre mesa, mapas, documentos, recreaciones."}

## Idea / material
${d.idea}
${d.notas ? `\n## Notas\n${d.notas}\n` : ""}`;
}

export function lista() {
  if (!fs.existsSync(DIR)) return [];
  return fs.readdirSync(DIR).filter((x) => fs.existsSync(path.join(DIR, x, "documental.json")))
    .map((x) => ({ ...leer(path.join(DIR, x, "documental.json"), {}), ...estado(x) }))
    .sort((a, b) => String(b.creado).localeCompare(String(a.creado)));
}

const cuenta = (dir, re) => { try { return fs.readdirSync(dir).filter((f) => re.test(f)).length; } catch { return 0; } };

// Las etapas, mirando los archivos que deja la skill
export function estado(id) {
  const c = path.join(DIR, id), hf = path.join(c, "higgsfield"), t3 = path.join(c, "tresd");
  const plan = fs.existsSync(path.join(c, "plan.txt")) || cuenta(path.join(c, "partes"), /\.txt$/) > 0;
  const tomas = cuenta(path.join(c, "voz"), /^t\d+\.(mp3|wav)$/), clips = cuenta(path.join(hf, "clips"), /^k\d+\.mp4$/);
  const imagenes = cuenta(path.join(hf, "imagenes"), /\.(png|jpg|jpeg|webp)$/i) - (fs.existsSync(path.join(hf, "imagenes", "hoja.jpg")) ? 1 : 0);
  const trabajos = Object.values(leer(path.join(hf, "comfy", "trabajos.json"), {}) || {});
  const generando = trabajos.filter((x) => x.estado === "mandado").length;
  const encargos = leer(path.join(t3, "encargos.json"), null);
  const nEnc = Array.isArray(encargos) ? encargos.length : encargos ? Object.keys(encargos.encargos || encargos).length : 0;
  const clips3d = cuenta(path.join(hf, "clips"), /^x-.+\.mp4$/);
  const mundo = fs.existsSync(path.join(t3, "BIBLIA.md")) && fs.statSync(path.join(t3, "BIBLIA.md")).size > 400;
  const finales = (() => { try { return fs.readdirSync(c).filter((f) => /\.mp4$/i.test(f)).sort(); } catch { return []; } })();
  const terminado = finales.find((f) => !/borrador|parcial/i.test(f)) || "";
  const borrador = finales.find((f) => /borrador/i.test(f)) || "";
  const tarea = leer(path.join(c, ".panel", "tarea.json"), null);
  return {
    etapas: {
      encargo: true, guion: plan, produccion: tomas > 0 && (clips > 0 || imagenes > 0) && !generando,
      mundo, encargos: nEnc > 0, renders: nEnc > 0 && clips3d >= nEnc, montaje: !!borrador || !!terminado, final: !!terminado,
    },
    cifras: { tomas, clips, imagenes, generando, encargos: nEnc, clips3d },
    video: terminado || borrador, tarea: tarea && corriendo.has(id) ? { ...tarea, enMarcha: true } : tarea,
  };
}

// ───────── lo que hace Claude Code: el pedido de cada etapa ─────────
const RAIZ_TXT = () => RAIZ;
export function pedidoClaude(id, etapa) {
  const d = leer(path.join(carpeta(id), "documental.json"), {});
  const P = `documentales/${id}`;
  const base = `En la fábrica (${RAIZ_TXT()}), usa la skill adrian-saenz-documental-3d (está en .claude/skills) con PROYECTO = ${P}. Lee antes ${P}/pedido.md. Proveedor ComfyUI + ElevenLabs (references/comfy.md), 24 fps, voz \`${d.voz}\` con acento ${d.acento}. No gastes nada (Comfy Cloud, ElevenLabs, GPU rentada) sin enseñarme antes el costo y tener mi sí.`;
  const pasos = {
    guion: `Pasos 2-6 del recorrido: investiga (2 fuentes por dato), escribe el guion y enséñamelo; con mi OK, dirección de arte (el mundo de este video, con la referencia del pedido) y guion técnico + maqueta (${P}/plan.txt). Lo que lleve letras, cifras o interfaces se planifica como pieza 3D, no como clip. Termina enseñándome la maqueta y el costo de \`plan.py revisar\`.`,
    produccion: `Paso 7: \`plan.py produccion\` y \`comfy.py producir\` (sin --confirmo) para enseñarme el costo. Yo confirmo desde el panel de la fábrica (Documental 3D) o aquí. Después revisa las hojas (fichas, lugares, clips) y lo que no valga, una repetición.`,
    mundo: `Paso 7b: la carpeta 3D (\`tresd/iniciar.py\`), el mundo de este video (BIBLIA.md, mundo.json, lib/escenario.py) y la prueba con --demo. Mide el ordenador (\`blender.py --medir\`) y enséñame 2-3 fotogramas del mundo antes de seguir.`,
    encargos: `Paso 8 con la voz real: \`clips_hoja.py\` (auditar clips con texto → extras.json), \`encargos.py\`, y construir las familias de piezas (references/3d-pieza.md) probando cada plano; enséñame una selección de cada familia. Luego enlaces, sonidos y \`ensayo.py\` sin errores.`,
    renders: `Paso 9: revisa el ensayo y lanza la cola (\`lanzar.py cola -- --todos\`) diciéndome cuántas horas va a tardar; al acabar, \`revisa.py\`, \`recortes.py\` y \`luz_clips.py\`, y arregla lo que falle.`,
    montaje: `Paso 10: \`plan.py montar\` → \`sustituye.py\` → \`banda.py\` → \`render.py --calidad borrador\` y toda la revisión de la skill (flujo-base §8). Dime lo que no pudiste comprobar.`,
    final: `Paso 11: render final suelto (\`lanzar.py suelta --nombre final -- render.py --calidad final\`), entrega y lo que ocupan los renders (pregúntame antes de borrar nada).`,
  };
  if (!pasos[etapa]) throw new Error("Etapa desconocida.");
  return `${base}\n\n${pasos[etapa]}`;
}

// ───────── lo que corre el panel: una tarea a la vez por documental ─────────
const corriendo = new Map(); // id → proceso
const PY = (s) => path.join(SCRIPTS, s), T3 = (s) => path.join(SCRIPTS, "tresd", s);

function acciones(id, b = {}) {
  const P = id ? carpeta(id) : null;
  return {
    preparar: { pasos: [WIN ? ["powershell", ["-NoProfile", "-ExecutionPolicy", "Bypass", "-File", PY("preparar.ps1")]] : ["bash", [PY("preparar.sh")]]], sinPython: true },
    comprobar: { pasos: [[null, [PY("comfy.py"), "comprobar", ...(P ? ["--proyecto", P] : [])]], [null, [T3("blender.py"), "--comprobar"]]] },
    "instalar-blender": { pasos: [[null, [T3("blender.py"), "--instalar"]]], confirmar: "Bajar Blender 5.2.4 de blender.org (unos 400 MB, 1,5 GB en disco) a la carpeta de la skill" },
    perfil: { pasos: [[null, [T3("blender.py"), "--perfil", ["local-seguro", "nube-ultra", "normal"].includes(b.perfil) ? b.perfil : "local-seguro"]]] },
    "probar-gpu": { pasos: [[null, [T3("blender.py"), "--probar-gpu"]]] },
    revisar: { pasos: [[null, [PY("plan.py"), "revisar", "--proyecto", P]]] },
    costo: { pasos: [[null, [PY("plan.py"), "produccion", "--proyecto", P]], [null, [PY("comfy.py"), "producir", "--proyecto", P]]] },
    generar: { pasos: [[null, [PY("comfy.py"), "producir", "--proyecto", P, "--confirmo"]]], confirmar: "Generar en Comfy Cloud / ElevenLabs (gasta)" },
    "estado-generacion": { pasos: [[null, [PY("comfy.py"), "estado", "--proyecto", P]]] },
    ensayo: { pasos: [[null, [T3("encargos.py"), "--proyecto", P]], [null, [T3("ensayo.py"), "--proyecto", P]]] },
    cola: { pasos: [[null, [T3("lanzar.py"), "cola", "--proyecto", P, "--", "--todos"]]], confirmar: "Lanzar la cola de Blender (horas de gráfica en este equipo)" },
    "estado-cola": { pasos: [[null, [T3("lanzar.py"), "estado", "--proyecto", P]]] },
    "parar-cola": { pasos: [[null, [T3("lanzar.py"), "parar", "--proyecto", P]]] },
    "seguir-cola": { pasos: [[null, [T3("lanzar.py"), "seguir", "--proyecto", P]]] },
    montar: { pasos: [[null, [PY("plan.py"), "montar", "--proyecto", P]], [null, [T3("sustituye.py"), "--proyecto", P]], [null, [PY("banda.py"), "--proyecto", P]]] },
    borrador: { pasos: [[null, [PY("render.py"), "--proyecto", P, "--calidad", "borrador"]]] },
    final: { pasos: [[null, [T3("lanzar.py"), "suelta", "--proyecto", P, "--nombre", "final", "--", "render.py", "--proyecto", P, "--calidad", "final"]]] },
  };
}

const ultimoJSON = (texto) => { // el último objeto JSON que imprimió un script
  for (let i = texto.lastIndexOf("{"); i >= 0; i = texto.lastIndexOf("{", i - 1)) {
    try { const x = JSON.parse(texto.slice(i)); if (x && typeof x === "object") return x; } catch {}
    if (i === 0) break;
  }
  return null;
};

export function correr(id, accion, b = {}) {
  const lista = acciones(id, b), a = lista[accion];
  if (!a) throw new Error("Acción desconocida.");
  if (a.confirmar && b.confirmar !== true) return { pideConfirmar: a.confirmar };
  if (accion === "generar") { // solo después de ver el costo de esas mismas tandas
    const costo = leer(path.join(carpeta(id), ".panel", "costo.json"), null);
    if (!costo?.resultado?.estimacion) return { pideConfirmar: "Primero «Ver el costo»: la fábrica no manda nada sin enseñarlo." };
  }
  const py = pythonSkill();
  if (!a.sinPython && !py) throw new Error("Falta preparar la skill (botón «Preparar la skill»: Python, Node, FFmpeg y HyperFrames).");
  const clave = id || "_general";
  if (accion === "generar") fs.rmSync(path.join(carpeta(id), ".panel", "costo.json"), { force: true }); // un costo vale para UNA generación
  if (corriendo.has(clave)) throw new Error("Ya hay una tarea en marcha para este documental: espera a que termine.");
  const dir = id ? path.join(carpeta(id), ".panel") : path.join(DIR, ".panel");
  fs.mkdirSync(dir, { recursive: true });
  const log = path.join(dir, `${accion}.log`), tarea = { accion, inicio: new Date().toISOString(), log: path.relative(RAIZ, log) };
  escribir(path.join(dir, "tarea.json"), tarea);
  fs.writeFileSync(log, "");
  const salida = fs.createWriteStream(log, { flags: "a" });
  let texto = "";
  const env = entorno();
  const paso = (i) => {
    if (i >= a.pasos.length) return fin(0);
    const [cmd, args] = a.pasos[i];
    salida.write(`\n$ ${cmd || "python"} ${args.map((x) => (String(x).startsWith(RAIZ) ? path.relative(RAIZ, String(x)) : x)).join(" ")}\n`);
    const p = spawn(cmd || py, args, { cwd: SCRIPTS, env, windowsHide: true });
    corriendo.set(clave, p);
    p.stdout.on("data", (d) => { texto += d; salida.write(d); });
    p.stderr.on("data", (d) => salida.write(d));
    p.on("error", (e) => { salida.write(`\n[error] ${e.message}\n`); fin(1); });
    p.on("close", (code) => (code === 0 || (accion === "probar-gpu" && code === 1) ? paso(i + 1) : fin(code)));
  };
  const fin = (code) => {
    if (!corriendo.has(clave)) return;
    corriendo.delete(clave);
    const r = { ...tarea, fin: new Date().toISOString(), codigo: code, resultado: ultimoJSON(texto) };
    escribir(path.join(dir, "tarea.json"), r);
    escribir(path.join(dir, `${accion}.json`), r);
    salida.end();
  };
  paso(0);
  return { ok: true, tarea };
}

export function verTarea(id) {
  const dir = id ? path.join(carpeta(id), ".panel") : path.join(DIR, ".panel");
  const t = leer(path.join(dir, "tarea.json"), null);
  if (!t) return null;
  let log = ""; try { log = fs.readFileSync(path.join(RAIZ, t.log), "utf8"); } catch {}
  return { ...t, enMarcha: corriendo.has(id || "_general"), log: log.slice(-6000), costo: leer(path.join(dir, "costo.json"), null)?.resultado || null };
}

export function rutaVideo(id) {
  const e = estado(path.basename(id));
  return e.video ? path.join(carpeta(id), e.video) : "";
}
