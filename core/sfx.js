// Efectos de sonido del banco de earshot (MIT, ver core/extras.js): golpe en el gancho, whoosh en cada cambio de
// escena y un swell al cierre, alineados al corte (el punto más fuerte del sonido cae justo en el cambio).
// Se renderizan una vez y quedan en cache/sfx/. Sin earshot instalado no pasa nada: el video sale sin estos efectos.
import fs from "node:fs";
import path from "node:path";
import { spawn } from "node:child_process";
import { RAIZ, CFG } from "./config.js";
import { ffmpeg } from "./ff.js";
import { hayExtra, PY } from "./extras.js";

const DIR = path.join(RAIZ, "cache", "sfx");
const nombre = (id, o) => `${id.replace(/[^\w]+/g, "_")}${o.dur ? `-d${o.dur}` : ""}${o.apex ? `-a${o.apex}` : ""}.wav`;

// ---- Efectos de ElevenLabs (15 dic 2026, Richie: «se escucha mal en los cambios de escena, tenemos ElevenLabs») ----
// Un id «eleven:<clave>» usa el prompt de PROMPTS_ELEVEN (o el texto después de «eleven:» si no es una clave).
// Se generan UNA vez por clave y duración (Text to Sound Effects, unos pocos créditos) y quedan en cache/sfx/eleven/.
export const PROMPTS_ELEVEN = {
  // cambios de escena: aire grave y corto, sin siseo agudo (los whooshes de earshot sonaban ásperos)
  "cambio-1": "Soft deep cinematic whoosh transition, low warm air swoosh passing by, smooth, gentle tail, no high hiss, no metallic sound",
  "cambio-2": "Subtle low cinematic swish transition, airy fabric-like movement with a soft deep body, smooth and warm, no harsh high frequencies",
  "cambio-3": "Gentle cinematic page-turn air transition, soft low whoosh with light reverb, calm and elegant",
  // golpe del gancho y cierre
  gancho: "Deep cinematic impact hit with a low sub boom and short dark reverb tail, dramatic trailer hit, clean, no music",
  cierre: "Dark cinematic reverse swell rising slowly into a soft deep low hit, emotional, no music",
  // Papel y recorte: un golpe por palabra clave, del material de lo que se ve
  "paso-1": "Very short fast cinematic camera zoom whoosh, punchy airy swoosh, tight, no tail, no music",
  "paso-2": "Short deep zoom-through transition whoosh with a soft sub drop, fast, clean, no music",
  "impacto-1": "Tight cinematic trailer hit, deep punchy low drum with short dark tail, single hit, no music",
  "impacto-2": "Single taiko style trailer impact, dry and heavy, short tail, no music",
  "impacto-3": "Dark sub bass drop hit with a sharp click transient, cinematic, single hit, no music",
  papel: "Single sheet of thick paper torn quickly by hand, close microphone, crisp, dry room",
  metal: "Heavy iron gate slammed shut once, metallic clang with short reverb",
  madera: "Wooden beam cracking and snapping once, close, dry and loud",
  monedas: "Handful of metal coins dropping and scattering on a stone floor, close, bright, short",
  vidrio: "Glass breaking once, sharp shatter, close, short tail",
  apagon: "Old television switching off, electric power down click with falling tone, short",
  puerta: "Heavy old wooden door shutting once, deep thud, short room reverb",
  carta: "Single playing card flipped and slapped on a table, crisp and close",
  subida: "Short tense cinematic riser building to a sudden stop, one and a half seconds, no music",
};
const DIR_EL = path.join(DIR, "eleven");
// segundo de lo más fuerte del audio (para que caiga justo en el corte)
export async function picoDe(f) {
  const raw = f + ".pcm";
  await ffmpeg(["-i", f, "-ac", "1", "-ar", "8000", "-f", "s16le", raw]);
  const b = fs.readFileSync(raw); fs.rmSync(raw, { force: true });
  let max = 0, at = 0; for (let i = 0; i + 1 < b.length; i += 2) { const v = Math.abs(b.readInt16LE(i)); if (v > max) { max = v; at = i / 2; } }
  return at / 8000;
}
export async function sonidoEleven(clave, { dur } = {}) {
  const texto = PROMPTS_ELEVEN[clave] || clave;
  const nom = `${clave.replace(/[^\w]+/g, "_").slice(0, 60)}${dur ? `-d${dur}` : ""}`;
  fs.mkdirSync(DIR_EL, { recursive: true });
  const f = path.join(DIR_EL, nom + ".wav"), meta = path.join(DIR_EL, nom + ".json");
  if (fs.existsSync(f) && fs.existsSync(meta)) return { archivo: f, ...JSON.parse(fs.readFileSync(meta, "utf8")) };
  if (!CFG.elevenKey) { console.warn("  · Efecto de ElevenLabs: falta ELEVENLABS_API_KEY"); return null; }
  const r = await fetch("https://api.elevenlabs.io/v1/sound-generation?output_format=mp3_44100_128", {
    method: "POST", headers: { "xi-api-key": CFG.elevenKey, "content-type": "application/json" },
    body: JSON.stringify({ text: texto, duration_seconds: dur || null, prompt_influence: 0.6 }), signal: AbortSignal.timeout(120000),
  });
  if (!r.ok) { console.warn(`  · Efecto de ElevenLabs ${clave}: ${r.status} ${(await r.text()).slice(0, 200)}`); return null; }
  const mp3 = path.join(DIR_EL, nom + ".mp3"); fs.writeFileSync(mp3, Buffer.from(await r.arrayBuffer()));
  // a wav, sin silencio al inicio, con un fundido corto al final y a un nivel parejo
  await ffmpeg(["-i", mp3, "-af", "silenceremove=start_periods=1:start_threshold=-50dB,afade=t=out:st=" + Math.max(0.1, (dur || 1.5) - 0.25) + ":d=0.25,loudnorm=I=-16:TP=-2", "-ar", "48000", "-ac", "2", f]);
  const pico = await picoDe(f);
  fs.writeFileSync(meta, JSON.stringify({ pico, texto }));
  return { archivo: f, pico };
}

// un sonido del banco → { archivo, pico } (pico = segundos desde el inicio hasta lo más fuerte)
export async function sonido(id, { dur, apex } = {}) {
  if (String(id).startsWith("eleven:")) return sonidoEleven(String(id).slice(7), { dur });
  fs.mkdirSync(DIR, { recursive: true });
  const f = path.join(DIR, nombre(id, { dur, apex })), meta = f.replace(/\.wav$/, ".json");
  if (fs.existsSync(f) && fs.existsSync(meta)) return { archivo: f, ...JSON.parse(fs.readFileSync(meta, "utf8")) };
  if (!(await hayExtra("earshot"))) return null;
  const args = ["-m", "earshot", "sfx", "render", id, "-o", f, "--json", "--peak", "-3", ...(dur ? ["--dur", String(dur)] : []), ...(apex ? ["--apex", String(apex)] : [])];
  const salida = await new Promise((ok) => {
    const p = spawn(PY(), args, { env: { ...process.env, PYTHONIOENCODING: "utf-8" } });
    let o = ""; p.stdout.on("data", (d) => (o += d)); p.stderr.on("data", (d) => (o += d));
    p.on("error", (e) => ok({ c: -1, o: e.message })); p.on("close", (c) => ok({ c, o }));
  });
  if (salida.c !== 0 || !fs.existsSync(f)) { console.warn(`  · Efecto ${id}: ${salida.o.trim().split("\n").pop()}`); return null; }
  // el JSON de earshot trae onset/peak/end en segundos; si no se puede leer, se usa el apex pedido
  let pico = apex ?? 0;
  try { const j = JSON.parse(salida.o.slice(salida.o.indexOf("{"))); pico = j.peak_s ?? j.meta?.peak_s ?? j.take?.peak_s ?? pico; } catch {}
  fs.writeFileSync(meta, JSON.stringify({ pico }));
  return { archivo: f, pico };
}

// plan de efectos de un video: [{ archivo, inicio (s), volumen }]
// plan = estilo.sonido.earshot: { gancho, cambios: [ids], cierre, volumen, volumenCambio }
export async function planEfectos(plan, tiempos, { golpeEn = 0, extra = [] } = {}) {
  if (!plan) return [];
  const ids = [plan.gancho, plan.cierre, ...[].concat(plan.cambios || []), ...extra.map((x) => x.id)].filter(Boolean);
  if (!ids.every((x) => String(x).startsWith("eleven:")) && !(await hayExtra("earshot"))) {
    // sin earshot solo quedan los de ElevenLabs
    plan = { ...plan, gancho: /^eleven:/.test(plan.gancho || "") ? plan.gancho : null, cierre: /^eleven:/.test(plan.cierre || "") ? plan.cierre : null, cambios: [].concat(plan.cambios || []).filter((x) => /^eleven:/.test(x)) };
    extra = extra.filter((x) => /^eleven:/.test(x.id));
  }
  const out = [], esc = tiempos.escenas || [], vol = plan.volumen ?? 0.45;
  const poner = async (id, enCorte, o = {}, v = vol) => {
    const s = await sonido(id, o); if (!s) return;
    out.push({ archivo: s.archivo, inicio: Math.max(0, enCorte - (s.pico || 0)), volumen: v });
  };
  // gancho: el golpe arranca con el video (lo más fuerte en el primer cuadro)
  if (plan.gancho) await poner(plan.gancho, golpeEn, { dur: plan.durGancho ?? 1.8 });
  if (golpeEn > 2 && plan.cierre) await poner(plan.cierre, golpeEn, { dur: 2.2 }, vol * 0.8); // subida que remata en el golpe
  // cambios de escena: se alternan los whooshes; el pico cae en el corte. El último cambio lleva el swell de cierre.
  const cambios = [].concat(plan.cambios || []);
  for (let k = 1; k < esc.length; k++) {
    const corte = esc[k].ini;
    if (golpeEn && Math.abs(corte - golpeEn) < 0.05) continue; // ahí ya está el golpe
    if (k === esc.length - 1 && plan.cierre) { await poner(plan.cierre, corte, { dur: plan.durCierre ?? 1.6 }, vol * 0.9); continue; }
    if (!cambios.length) continue;
    await poner(cambios[(k - 1) % cambios.length], corte, { dur: plan.durCambio ?? 1.2, apex: plan.apexCambio ?? 0.8 }, plan.volumenCambio ?? vol * 0.6);
  }
  // golpes extra (ráfaga: cada número que cuenta, el logo del cierre)
  for (const x of extra) await poner(x.id, x.t, { dur: x.dur ?? 1.4 }, x.volumen ?? vol);
  return out;
}
