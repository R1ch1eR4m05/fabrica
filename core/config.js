// Configuración común: rutas y variables del archivo .env
import fs from "node:fs";
import path from "node:path";
import os from "node:os";
import { fileURLToPath } from "node:url";
import { createRequire } from "node:module";

export const RAIZ = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
export const DIR_ESTILOS = path.join(RAIZ, "estilos");
export const DIR_PROYECTOS = path.join(RAIZ, "proyectos");
export const DIR_LISTOS = path.join(RAIZ, "listos");

for (const d of [DIR_PROYECTOS, DIR_LISTOS]) fs.mkdirSync(d, { recursive: true });

// .env (Node 22 trae loadEnvFile; si no existe el archivo, seguimos con lo que haya)
try { process.loadEnvFile(path.join(RAIZ, ".env")); } catch {}

const e = process.env;
// ffmpeg: el del .env, si no el que se instala con npm (ffmpeg-static), si no el del sistema
const req = createRequire(import.meta.url);
const intenta = (fn) => { try { const r = fn(); return r && fs.existsSync(r) ? r : ""; } catch { return ""; } };
const ffmpegNpm = intenta(() => req("ffmpeg-static"));
const ffprobeNpm = intenta(() => req("ffprobe-static").path);
export const CFG = {
  host: e.HOST || "127.0.0.1",
  puerto: Number(e.PORT || 4870),
  clave: e.PANEL_CLAVE || "",
  anthropicKey: e.ANTHROPIC_API_KEY || "",
  anthropicModelo: e.ANTHROPIC_MODEL || "claude-sonnet-5-5",
  elevenKey: e.ELEVENLABS_API_KEY || "",
  elevenVoz: e.ELEVENLABS_VOICE_ID || "",
  elevenModelo: e.ELEVENLABS_MODEL || "eleven_multilingual_v2",
  googleTtsKey: e.GOOGLE_TTS_KEY || "",
  googleTtsVoz: e.GOOGLE_TTS_VOZ || "es-US-Chirp3-HD-Charon",
  googleTtsVelocidad: Number(e.GOOGLE_TTS_VELOCIDAD || 1),
  pexelsKey: e.PEXELS_API_KEY || "",
  pixabayKey: e.PIXABAY_API_KEY || "",
  geminiKey: e.GEMINI_API_KEY || "",
  // varios modelos separados por coma: si uno está saturado se prueba el siguiente
  geminiModelos: (e.GEMINI_MODEL || "gemini-flash-latest,gemini-flash-lite-latest,gemini-2.5-flash").split(",").map((x) => x.trim()).filter(Boolean),
  apimartKey: e.APIMART_API_KEY || "",
  apifyToken: e.APIFY_TOKEN || "",
  flowSkillDir: e.FLOW_SKILL_DIR || "", python: e.PYTHON || "",
  // laptop → VPS: cada imagen del banco y pista de música nueva se manda también al panel del VPS
  // con VPS_SSH (túnel automático, ver core/tunel.js) el VPS se ve en 127.0.0.1:4871
  espejoUrl: e.ESPEJO_URL || (e.VPS_SSH ? `http://127.0.0.1:${e.TUNEL_LOCAL || 4871}` : ""), espejoClave: e.ESPEJO_CLAVE || "",
  laptopUrl: e.LAPTOP_URL || "", laptopClave: e.LAPTOP_CLAVE || "", // en el VPS: para pedirle Flow a la laptop por Tailscale
  ghlToken: e.GHL_TOKEN || "", ghlLocation: e.GHL_LOCATION_ID || "", ghlUsuario: e.GHL_USER_ID || "", ytClientId: e.YOUTUBE_CLIENT_ID || "", ytClientSecret: e.YOUTUBE_CLIENT_SECRET || "",
  flowUrl: (e.FLOW_MCP_URL || "http://127.0.0.1:8787").replace(/\/$/, ""),
  hilos: Math.max(1, Number(e.RENDER_HILOS || Math.min(4, os.cpus().length))),
  fps: Number(e.FPS || 30),
  chrome: e.CHROME_PATH || "",
  ffmpeg: e.FFMPEG_PATH || ffmpegNpm || "ffmpeg",
  ffprobe: e.FFPROBE_PATH || ffprobeNpm || "ffprobe",
};

// Las llaves se vuelven a leer del .env sin reiniciar la fábrica (Richie pega una llave nueva y la usa de inmediato).
// Solo llaves de servicios: puerto, host y rutas siguen siendo las del arranque.
const LLAVES = { anthropicKey: "ANTHROPIC_API_KEY", elevenKey: "ELEVENLABS_API_KEY", elevenVoz: "ELEVENLABS_VOICE_ID", googleTtsKey: "GOOGLE_TTS_KEY",
  pexelsKey: "PEXELS_API_KEY", pixabayKey: "PIXABAY_API_KEY", geminiKey: "GEMINI_API_KEY", apimartKey: "APIMART_API_KEY", apifyToken: "APIFY_TOKEN",
  ghlToken: "GHL_TOKEN", ghlLocation: "GHL_LOCATION_ID", ghlUsuario: "GHL_USER_ID", ytClientId: "YOUTUBE_CLIENT_ID", ytClientSecret: "YOUTUBE_CLIENT_SECRET" };
let ultimaLectura = 0;
export function recargarLlaves({ forzar = false } = {}) {
  const f = path.join(RAIZ, ".env");
  try {
    const m = fs.statSync(f).mtimeMs;
    if (!forzar && m <= ultimaLectura) return;
    ultimaLectura = m;
    const { parseEnv } = createRequire(import.meta.url)("node:util");
    const v = parseEnv(fs.readFileSync(f, "utf8").replace(/^\uFEFF/, "")); // el Bloc de notas de Windows a veces guarda con BOM
    for (const [k, nombre] of Object.entries(LLAVES)) if (v[nombre] !== undefined) { process.env[nombre] = v[nombre]; CFG[k] = String(v[nombre]).trim(); }
    // cuentas de GHL por marca (GHL_TOKEN_TRAUMA, GHL_LOCATION_ID_TRAUMA, GHL_USER_ID_TRAUMA…): también sin reiniciar
    for (const [k, x] of Object.entries(v)) if (/^GHL_(TOKEN|LOCATION_ID|USER_ID)_[A-Z0-9_]+$/.test(k)) process.env[k] = String(x).trim();
  } catch {}
}
try { ultimaLectura = fs.statSync(path.join(RAIZ, ".env")).mtimeMs; } catch {}

// voz por estilo: VOZ_TERROR_LINTERNA=xxxx en el .env (si no, ELEVENLABS_VOICE_ID)
export const vozDeEstilo = (id) => process.env["VOZ_" + id.toUpperCase().replace(/[^A-Z0-9]/g, "_")] || CFG.elevenVoz;

export const FORMATOS = {
  "9:16": { w: 1080, h: 1920, nombre: "Vertical (TikTok, Reels, Shorts)" },
  "16:9": { w: 1920, h: 1080, nombre: "Horizontal (YouTube)" },
  "1:1": { w: 1080, h: 1080, nombre: "Cuadrado" },
  "4:5": { w: 1080, h: 1350, nombre: "Feed 4:5 (Instagram/Facebook)" },
};
