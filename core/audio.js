// Mezcla final de audio: voz + ambiente + efectos.
// Los sonidos se sintetizan aquí mismo con ffmpeg (sin licencias que citar).
// Un estilo puede traer su propia música en estilos/<id>/musica/ (y su CREDITOS.txt).
import fs from "node:fs";
import path from "node:path";
import { DIR_ESTILOS } from "./config.js";
import { ffmpeg, duracion } from "./ff.js";
import "../estilos/papel-recorte/pantallas.js";

const SR = 44100;

// Música por tramos (Papel y recorte): una sola pista cuyo volumen cambia con la historia. Devuelve una expresión de ffmpeg.
// En «pregunta» la música se corta; en «nombre» hay silencio hasta la palabra clave y ahí entra completa.
const NIVEL = { problema: 0.42, secreto: 0.16, pregunta: 0, revelacion: 0.8, nombre: 0.9, cierre: 0.7 };
export function tramosMusica(P, D) {
  const pts = [[0, NIVEL[P[0]?.tramo] ?? 0.42]], pon = (t, v) => { const a = pts.at(-1); if (Math.abs(a[1] - v) < 0.01) return; const t0 = Math.max(a[0] + 0.01, t - 0.06); pts.push([t0, a[1]], [Math.max(t0 + 0.02, t + 0.06), v]); };
  for (const p of P) { if (p.tramo === "nombre") { pon(Math.max(p.ini, p.tk - 0.45), 0); pon(p.tk, NIVEL.nombre); } else pon(p.ini, NIVEL[p.tramo]); }
  let x = String(pts.at(-1)[1]);
  for (let i = pts.length - 2; i >= 0; i--) { const [a, va] = pts[i], [b, vb] = pts[i + 1]; x = `if(lt(t,${b.toFixed(3)}),${va === vb ? va : `${va}+${(vb - va).toFixed(3)}*(t-${a.toFixed(3)})/${(b - a).toFixed(3)}`},${x})`; }
  return x;
}

const SINTE = {
  // ambientes (se generan con la duración del video)
  oscuro: (d) => [
    "-f", "lavfi", "-i", `aevalsrc='0.22*sin(2*PI*55*t)*(0.6+0.4*sin(2*PI*0.07*t))+0.15*sin(2*PI*82.41*t+0.8*sin(2*PI*0.13*t))+0.06*sin(2*PI*110.6*t)*(0.5+0.5*sin(2*PI*0.031*t))':s=${SR}:d=${d}`,
    "-f", "lavfi", "-i", `anoisesrc=c=brown:a=0.10:r=${SR}:d=${d}`,
    "-filter_complex", "[1]lowpass=f=300[n];[0][n]amix=inputs=2:normalize=0,afade=t=in:d=3,lowpass=f=1800[a]", "-map", "[a]",
  ],
  suave: (d) => [ // colchón tranquilo (para frases)
    "-f", "lavfi", "-i", `aevalsrc='(0.10*sin(2*PI*130.81*t)+0.08*sin(2*PI*164.81*t+0.3)+0.07*sin(2*PI*196.0*t)+0.05*sin(2*PI*246.94*t)+0.05*sin(2*PI*261.2*t))*(0.7+0.3*sin(2*PI*0.06*t))+0.03*sin(2*PI*392.4*t)*(0.5+0.5*sin(2*PI*0.11*t))':s=${SR}:d=${d}`,
    "-af", "lowpass=f=1400,aecho=0.8:0.7:420|780:0.25|0.18,afade=t=in:d=3",
  ],
  // efectos cortos
  golpe: () => [
    "-f", "lavfi", "-i", `aevalsrc='0.9*sin(2*PI*(34+46*exp(-7*t))*t)*exp(-2.4*t)':s=${SR}:d=2.6`,
    "-f", "lavfi", "-i", `anoisesrc=c=brown:a=0.6:r=${SR}:d=2.6`,
    "-filter_complex", "[1]lowpass=f=180,afade=t=out:st=0:d=1.2[n];[0][n]amix=inputs=2:normalize=0[a]", "-map", "[a]",
  ],
  estatica: () => ["-f", "lavfi", "-i", `anoisesrc=c=white:a=0.35:r=${SR}:d=0.7`, "-af", "highpass=f=1200,afade=t=in:d=0.03,afade=t=out:st=0.4:d=0.3"],
  latido: () => ["-f", "lavfi", "-i", `aevalsrc='0.9*sin(2*PI*48*t)*(exp(-18*t)+0.7*exp(-18*max(t-0.28\\,0))*gte(t\\,0.28))':s=${SR}:d=1.2`],
  susurro: () => ["-f", "lavfi", "-i", `anoisesrc=c=pink:a=0.25:r=${SR}:d=1.6`, "-af", "bandpass=f=3000:w=1800,tremolo=f=7:d=0.6,afade=t=in:d=0.4,afade=t=out:st=0.9:d=0.7"],
  whoosh: () => ["-f", "lavfi", "-i", `anoisesrc=c=pink:a=0.5:r=${SR}:d=0.9`, "-af", "bandpass=f=900:w=1400,afade=t=in:d=0.35:curve=exp,afade=t=out:st=0.35:d=0.55"],
  pop: () => ["-f", "lavfi", "-i", `aevalsrc='0.8*sin(2*PI*(520+900*exp(-30*t))*t)*exp(-14*t)':s=${SR}:d=0.35`],
  tic: () => ["-f", "lavfi", "-i", `aevalsrc='0.5*sin(2*PI*2400*t)*exp(-t*90)':s=${SR}:d=0.06`],
  tac: () => ["-f", "lavfi", "-i", `aevalsrc='0.45*sin(2*PI*1700*t)*exp(-t*90)':s=${SR}:d=0.06`],
  barrido: () => ["-f", "lavfi", "-i", `aevalsrc='0.4*sin(2*PI*(180*t+260*t*t))*sin(PI*t/1.2)':s=${SR}:d=1.2`],
  campana: () => ["-f", "lavfi", "-i", `aevalsrc='0.5*sin(2*PI*392*t)*exp(-1.4*t)+0.25*sin(2*PI*587.3*t)*exp(-2*t)+0.12*sin(2*PI*1046*t)*exp(-3*t)':s=${SR}:d=3.5`],
};
export const AMBIENTES = ["oscuro", "suave"];
export const EFECTOS = Object.keys(SINTE).filter((k) => !AMBIENTES.includes(k));

async function sintetizar(tmp, nombre, d) {
  const f = path.join(tmp, `${nombre}.wav`);
  if (!fs.existsSync(f)) await ffmpeg([...SINTE[nombre](d), "-ac", "1", "-ar", String(SR), f]);
  return f;
}

/**
 * @param estilo  objeto de estilo.json  (estilo.sonido: { ambiente, volumenAmbiente, golpesEn: [tipos] })
 * @param guion   guion.json   (escena.sfx opcional)
 * @param tiempos tiempos.json
 */
// Biblioteca de música: musica/<id del estilo>/ primero, si no musica/ (tus pistas libres de derechos; no aplica a terror).
// Cada video toma una distinta (se reparten por el nombre del proyecto, así no se repite seguido).
const DIR_MUSICA = path.join(path.dirname(DIR_ESTILOS), "musica");
const esAudio = (n) => /\.(mp3|m4a|wav|ogg)$/i.test(n);
export function musicaDeBiblioteca(estiloId, dirProyecto, ambiente) {
  // la carpeta general no aplica a estilos con ambiente propio oscuro (terror): esos solo usan su subcarpeta
  const dirs = [path.join(DIR_MUSICA, estiloId), ...(ambiente && ambiente !== "suave" ? [] : [DIR_MUSICA])];
  for (const d of dirs) {
    if (!fs.existsSync(d)) continue;
    const pistas = fs.readdirSync(d).filter(esAudio).sort();
    if (!pistas.length) continue;
    const id = path.basename(dirProyecto || "x");
    let h = 0; for (const c of id) h = (h * 31 + c.charCodeAt(0)) >>> 0;
    return path.join(d, pistas[h % pistas.length]);
  }
  return null;
}

// la pista seguida N veces en un solo archivo (WAV, sin -stream_loop), recortada a la duración del video
async function repetirPista(archivo, veces, D, tmp) {
  fs.mkdirSync(tmp, { recursive: true });
  const lista = path.join(tmp, "musica-lista.txt"), sal = path.join(tmp, "musica-repetida.wav");
  const linea = `file '${path.resolve(archivo).replace(/\\/g, "/").replace(/'/g, "'\\''")}'`;
  fs.writeFileSync(lista, Array(veces).fill(linea).join("\n") + "\n");
  await ffmpeg(["-f", "concat", "-safe", "0", "-i", lista, "-t", (D + 1).toFixed(2), "-ac", "2", "-ar", "48000", "-c:a", "pcm_s16le", sal]);
  return sal;
}

export async function mezclar({ estilo, guion, tiempos, voz, salida, tmp, dirProyecto, sugerida, opciones = {} }) {
  fs.mkdirSync(tmp, { recursive: true });
  const s = estilo.sonido || {};
  const D = tiempos.duracion;
  const entradas = ["-i", voz];
  // ráfaga (video de marca): la música manda y baja sola cuando habla la voz (sidechain)
  const pant = s.porPantalla ? globalThis.PANTALLAS.armar(guion, tiempos) : null; // Papel y recorte
  const duck = guion.modo === "rafaga" || !!pant;
  const filtros = [duck ? "[0]volume=1.0,asplit=2[v0][vsc]" : "[0]volume=1.0[v0]"];
  const etiquetas = ["[v0]"];
  let n = 1;

  // ambiente
  let amb = null;
  // música propia del video: proyectos/<id>/musica.mp3 (o .m4a/.wav) manda sobre la del estilo
  const propia = dirProyecto && ["musica.mp3", "musica.m4a", "musica.wav"].map((n) => path.join(dirProyecto, n)).find((f) => fs.existsSync(f));
  const deBiblioteca = !propia && (sugerida || musicaDeBiblioteca(estilo.id, dirProyecto, s.ambiente));
  if (propia) amb = propia;
  else if (deBiblioteca) amb = deBiblioteca;
  else if (s.ambiente && SINTE[s.ambiente]) amb = await sintetizar(tmp, s.ambiente, D.toFixed(2));
  else if (s.ambiente) amb = path.join(DIR_ESTILOS, estilo.id, s.ambiente); // archivo de música del estilo
  if (amb && fs.existsSync(amb)) {
    // bucle FINITO: con "-stream_loop -1" el ffmpeg de npm se queda colgado en "Preparando el audio"
    // 30 nov 2026: también con un número fijo de vueltas el ffmpeg de Windows se quedaba colgado al terminar en los
    // videos largos (la mezcla salía completa, pero el proceso no cerraba y el render no pasaba de "Preparando el audio").
    // Ahora la pista se repite ANTES, en un archivo aparte (concat sin -stream_loop), y la mezcla la toma tal cual.
    let veces = 0;
    try { const da = await duracion(amb); if (da > 0 && da < D) veces = Math.ceil(D / da); } catch {}
    if (veces > 1) amb = await repetirPista(amb, veces, D, tmp);
    entradas.push("-i", amb);
    const vol = duck ? (guion.volumenMusica ?? (pant ? s.volumenMusica : null) ?? 0.85) : (propia || deBiblioteca) ? (tiempos.sinVoz ? s.volumenMusicaSinVoz ?? 0.9 : s.volumenMusica ?? 0.16) : ((tiempos.sinVoz ? s.volumenSinVoz : null) ?? s.volumenAmbiente ?? 0.35);
    // las pistas reales vienen a volúmenes muy distintos (de -7 a -18 LUFS): se igualan antes de bajarlas
    const iguala = propia || deBiblioteca ? "loudnorm=I=-16:TP=-1.5:LRA=11,aresample=48000," : "";
    const tramos = pant && s.tramos !== false ? `volume='${tramosMusica(pant, D)}':eval=frame,` : "";
    if (duck) filtros.push(`[${n}]atrim=0:${D.toFixed(2)},${iguala}volume=${vol},${tramos}afade=t=out:st=${Math.max(0, D - 3).toFixed(2)}:d=3[m${n}]`, `[m${n}][vsc]sidechaincompress=threshold=0.03:ratio=6:attack=15:release=350:makeup=1[v${n}]`);
    else filtros.push(`[${n}]atrim=0:${D.toFixed(2)},${iguala}volume=${vol},afade=t=out:st=${Math.max(0, D - 3).toFixed(2)}:d=3[v${n}]`);
    etiquetas.push(`[v${n}]`); n++;
  }

  if (duck && !filtros.some((x) => x.includes("[vsc]sidechaincompress"))) filtros.push("[vsc]anullsink");
  // efectos: los que pide cada escena (sfx) + golpes automáticos por tipo
  const golpesEn = new Set(s.golpesEn || []);
  for (let k = 0; k < guion.escenas.length; k++) {
    const e = guion.escenas[k], t = tiempos.escenas[k];
    if (!t) continue;
    const lista = [].concat(e.sfx || []);
    if (golpesEn.has(e.tipo) && !lista.length) lista.push("golpe");
    if (s.efectosPorTipo?.[e.tipo] && !lista.length) lista.push(s.efectosPorTipo[e.tipo]);
    for (const fx of lista) {
      if (!SINTE[fx] || AMBIENTES.includes(fx)) continue;
      const f = await sintetizar(tmp, fx);
      entradas.push("-i", f);
      const ms = Math.max(0, Math.round((t.ini - 0.05) * 1000));
      filtros.push(`[${n}]volume=${s.volumenEfectos ?? 0.7},adelay=${ms}|${ms}[v${n}]`);
      etiquetas.push(`[v${n}]`); n++;
    }
  }

  // Papel y recorte: un golpe en cada palabra clave, un paso de cámara en cada corte, subida antes de los dos momentos grandes
  if (pant && opciones.efectos !== "no") {
    const { planEfectos } = await import("./sfx.js"), extra = [], grandes = pant.filter((p) => ["revelacion", "nombre"].includes(p.tramo) && p.i > 2);
    const subidas = new Set([grandes.find((p) => p.tramo === "revelacion"), grandes.find((p) => p.tramo === "nombre")].filter(Boolean).map((p) => p.i));
    let giro = 0;
    for (const p of pant) {
      if (p.i && pant[p.i - 1].tramo !== "pregunta") extra.push({ id: `eleven:paso-${(p.i % 2) + 1}`, t: p.ini, dur: 0.6, volumen: s.volumenPaso ?? 0.16 });
      if (subidas.has(p.i)) extra.push({ id: "eleven:subida", t: p.tk - 0.05, dur: 1.5, volumen: 0.22 });
      const son = p.sonido === "nada" ? null : globalThis.PANTALLAS.SONIDOS.includes(p.sonido) ? p.sonido : null, fuerte = ["nombre", "revelacion"].includes(p.tramo);
      if (p.sonido !== "nada") extra.push({ id: `eleven:impacto-${(giro++ % 3) + 1}`, t: p.tk, dur: 1.2, volumen: (s.volumenGolpe ?? 0.34) * (fuerte ? 1.5 : son && !/^impacto/.test(son) ? 0.6 : 1) });
      if (son && !/^(impacto|subida)/.test(son)) extra.push({ id: `eleven:${son}`, t: p.tk, dur: 1.2, volumen: s.volumenObjeto ?? 0.4 });
    }
    let puestos = []; try { puestos = await planEfectos({ volumen: 0.4 }, tiempos, { extra }); } catch (e) { console.warn("  · Efectos por pantalla:", e.message); }
    // sin ElevenLabs: el golpe sintetizado de la fábrica, para que nunca salga mudo
    if (!puestos.length) { const f = await sintetizar(tmp, "golpe"); puestos = pant.filter((p) => p.sonido !== "nada").map((p) => ({ archivo: f, inicio: Math.max(0, p.tk), volumen: 0.45 })); }
    for (const fx of puestos) { entradas.push("-i", fx.archivo); const ms = Math.max(0, Math.round(fx.inicio * 1000)); filtros.push(`[${n}]aresample=${SR},volume=${fx.volumen.toFixed(3)},adelay=${ms}|${ms}[v${n}]`); etiquetas.push(`[v${n}]`); n++; }
  }

  // efectos del banco de earshot (si está instalado): golpe en el gancho, whoosh en los cortes, swell al cierre
  if (s.earshot && opciones.efectos !== "no") {
    try {
      const { planEfectos } = await import("./sfx.js");
      // ráfaga con entrada de la Tierra: el golpe del gancho va en la caída (donde arrancan los cortes), con una subida antes
      let golpeEn = 0;
      if (guion.modo === "rafaga") for (const [k, e] of (guion.escenas || []).entries()) { if (!(e.tomas || []).length || !(e.tomas || []).every((t) => /^(T\d|EXT)/i.test(t.fuente || ""))) { golpeEn = k ? tiempos.escenas?.[k]?.ini || 0 : 0; break; } }
      // ráfaga: efectos más presentes (la música va alta) + golpe en cada número y en el logo
      let plan = s.earshot, extra = [];
      if (guion.modo === "rafaga") {
        plan = { ...s.earshot, ...(s.earshotRafaga || {}) };
        (guion.escenas || []).forEach((e, k) => {
          const t0 = tiempos.escenas?.[k]?.ini; if (t0 == null) return;
          if (e.numero && plan.numero) extra.push({ id: plan.numero, t: t0 + 0.05, volumen: plan.volumenNumero ?? 0.7 });
          if (e.cierre && plan.logo) extra.push({ id: plan.logo, t: t0 + 0.2, volumen: plan.volumenLogo ?? 0.8, dur: 2 });
        });
      }
      for (const fx of await planEfectos(plan, tiempos, { golpeEn, extra })) {
        entradas.push("-i", fx.archivo);
        const ms = Math.max(0, Math.round(fx.inicio * 1000));
        filtros.push(`[${n}]aresample=${SR},volume=${fx.volumen},adelay=${ms}|${ms}[v${n}]`);
        etiquetas.push(`[v${n}]`); n++;
      }
    } catch (e) { console.warn("  · Efectos de earshot:", e.message); }
  }

  // ráfaga: la mezcla se lleva a -14 LUFS (como los videos de marca; antes salía ~-21 y el QA la rechazaba)
  filtros.push(`${etiquetas.join("")}amix=inputs=${etiquetas.length}:normalize=0:duration=first,${duck ? "loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000," : ""}alimiter=limit=0.95[out]`);
  await ffmpeg([...entradas, "-filter_complex", filtros.join(";"), "-map", "[out]", "-ac", "2", "-ar", String(SR), "-c:a", "aac", "-b:a", "192k", "-t", D.toFixed(2), salida]);
  return salida;
}
