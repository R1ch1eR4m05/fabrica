#!/usr/bin/env node
// Órdenes de la fábrica (las usa Claude Code o el VPS para lotes):
//   node fabrica.js panel                         abre el panel
//   node fabrica.js estilos                       lista los estilos
//   node fabrica.js precargar                     crea los proyectos de ejemplo de los estilos (estilos/<id>/ejemplos/*.json) que aún no existen
//   node fabrica.js nuevo <estilo> "<idea>" [--formato 9:16|16:9] [--duracion corto|largo]
//   node fabrica.js guion <id>                    escribe el guion con la API de Claude
//   node fabrica.js listo <id>                    marca el guion.json (escrito a mano/Claude Code) como listo
//   node fabrica.js voz <id>                      genera la voz
//   node fabrica.js fotos <id> [seg,seg,…]        saca fotogramas para revisar (proyectos/<id>/revision/)
//   node fabrica.js render <id> [--formato 16:9]  saca el video final (también en listos/)
//   node fabrica.js todo <id>                     voz + render (anuncios: APIMart [--max N|--sin-apimart] + todas las medidas)
//   node fabrica.js pendientes                    (Claude Code) TODO lo que falta: propuestas sin crear, guiones, motion y videos sin sacar
//   node fabrica.js crear-propuesta <archivo> <n> [--sin-ia]   crea el video de una propuesta del investigador
//   node fabrica.js voz-motion <id>               voz en off de un motion (narración del brief)
//   node fabrica.js guiones-pendientes            (Claude Code) lista los videos que esperan guion
//   node fabrica.js motion-pendientes             (Claude Code) lista los motion graphics con brief que faltan por construir
//   node fabrica.js listo-motion <id>             (Claude Code) marca terminado un motion graphics y lo copia a listos/
//   node fabrica.js convertir                     convierte en propuestas los informes pendientes (Gemini o Claude)
//   node fabrica.js recolectar [--nicho id]       junta y puntúa publicaciones virales (Apify) para que Claude Code las analice
//   node fabrica.js nichos [id]                   lista los nichos (Levania, Monarca…) y, con id, deja ese activo
//   node fabrica.js investigaciones [--nicho id]  lista las investigaciones
//   node fabrica.js miniatura-estudiar [--estilo id] [enlaces de YouTube…]  estudia las miniaturas que mejor van en el nicho
//   node fabrica.js miniatura <id> [--ia]  3 miniaturas de YouTube (1280x720) para el video; --ia = fondo nuevo con APIMart
//   node fabrica.js instalar-extras [earshot|rea-video|huashu-motion|reanimate]   instala las herramientas externas (efectos de sonido, desarmar videos, videos de lanzamiento)
//   node fabrica.js clonar-estilo <archivo.mp4|enlace> [--nombre id] [--pedido "texto"]  saca el estilo de un video (cortes, ritmo, paleta HEX) y el prompt maestro → referencias/<id>/
//   node fabrica.js revisar <id>  revisión antes de publicar (formato, gancho, brillo, volumen, negros/congelados, vista de celular)
//   node fabrica.js imagenes <id>  imágenes 4:5 para el feed: la frase más fuerte + carrusel (sin gastar créditos)
//   node fabrica.js capitulos <id> [--sin-reels]  video largo → un video por capítulo (+ Reel vertical de cada uno)
//   node fabrica.js conectar-vps root@IP          (laptop, una vez) conecta laptop ⇄ VPS por SSH: investigaciones a la laptop y Flow desde el VPS
//   node fabrica.js metadatos <id>                  3 títulos con puntaje, el elegido, descripción por red (YouTube/Facebook) y serie
//   node fabrica.js qa <id>                         QA que bloquea: formato, códec, duración, audio, subtítulos, título, descripción, serie
//   node fabrica.js serie <id> ["nombre"]           asigna serie y número (sin nombre: la primera serie de su marca)
//   node fabrica.js relacionar <id> <url>           liga un Short con su video largo (sale en la descripción)
//   node fabrica.js cola [marca] [--confirmar]      cola automática: sin --confirmar SIMULA (no publica); con --confirmar programa el plan simulado
//   node fabrica.js estudio <marca> [--lote id] [--investigacion archivo] [--cantidad N] [--formato 4:5] [--escritas archivo.json] [--flow] [--componer]
//   node fabrica.js imagenes-dia [informe.md] [--fecha AAAA-MM-DD] [--escritas archivo.json] [--flow] [--componer] [--forzar]
//        10 imágenes de frase del informe (Monarca): arma el día; --escritas guarda las que escribió Claude Code; --flow genera los fondos (gasta Flow); --componer pone la frase
//   node fabrica.js plan-dia [informe.md] [--crear] [--forzar]   informe de la mañana → 5 videos (3 Shorts, 1 largo, 1 experimento) con horario; --crear los crea
//   node fabrica.js comparar-voces ["texto"] [--estilo id]   mismo texto con cada modelo de voz → listos/comparar-voces/
//   node fabrica.js ugc-lote [N] [--realista|--animado] [--tema noche] [--combo UG064,AN001] [--prueba]
//        Anuncios UGC por combinaciones (estilo UGCdrop): N anuncios TERMINADOS (MP4 + copy) → listos/anuncios-ugc/Lote …/
//   node fabrica.js ugc-escenas                     qué escenas encuentra (carpeta propia, Drive, Higgsfield) y cuáles faltan
//   node fabrica.js ugc-estado                      cuántos anuncios UGC van, ganadores y cuántos quedan
//   node fabrica.js ugc-marcar <id> <publicado|ganador|descartado>
//   node fabrica.js importar-videos <lista.txt|enlace…> [--marca trauma] [--hacer]   videos ya hechos (shorts 3D de Higgsfield/Flow) → un proyecto
//        cada uno (estilo trauma-zack): gancho 0-3 s + subtítulos dinámicos en el área segura; --hacer = bajar, transcribir y sacar el video
//   node fabrica.js ganchos-pendientes [--marca trauma]   (Claude Code) videos importados sin gancho/títulos, con su transcripción
import fs from "node:fs";
import { fileURLToPath } from "node:url";
import path from "node:path";
import { exec } from "node:child_process";
import { CFG } from "./core/config.js";
import { listarEstilos } from "./core/estilos.js";
import * as P from "./core/proyectos.js";

const [orden, ...args] = process.argv.slice(2);
const opc = (n, def) => { const i = args.indexOf(`--${n}`); return i >= 0 ? args[i + 1] : def; };
const libres = args.filter((a, i) => !a.startsWith("--") && !(args[i - 1] || "").startsWith("--"));
const avisar = (a) => process.stdout.write(`\r  ${a.msg}`.padEnd(80));

async function main() {
  switch (orden) {
    case "panel": case undefined: {
      // vigilante: corre el panel como proceso hijo y lo vuelve a levantar cuando se actualiza desde el panel (sale con código 3)
      if (!process.env.FABRICA_HIJO) {
        const { spawn } = await import("node:child_process");
        let extra = [];
        const lanzar = () => {
          const h = spawn(process.execPath, [process.argv[1], ...process.argv.slice(2), ...extra], { stdio: "inherit", env: { ...process.env, FABRICA_HIJO: "1" } });
          h.on("exit", (c) => {
            if (c === 3) { console.log("\n  Fábrica actualizada. Reiniciando…\n"); extra = ["--sin-abrir"]; lanzar(); }
            else if (c === 4) process.exit(4); // puerto ocupado: no reintentar en bucle
            else if (c && c !== 130) { console.log("\n  El panel se cayó (el error quedó en fabrica-errores.log). Lo vuelvo a levantar…\n"); extra = ["--sin-abrir"]; setTimeout(lanzar, 1500); }
            else process.exit(c ?? 0);
          });
        };
        lanzar(); return;
      }
      // un error suelto de un trabajo en segundo plano no debe tumbar el panel ("Failed to fetch"): se anota y se sigue
      const anotar = (tipo) => (e) => {
        const txt = `[${new Date().toLocaleString("es-MX")}] ${tipo}: ${e?.stack || e}\n`;
        console.error("  " + txt.trim());
        try { fs.appendFileSync(path.join(path.dirname(fileURLToPath(import.meta.url)), "fabrica-errores.log"), txt); } catch {}
      };
      process.on("unhandledRejection", anotar("Promesa sin atrapar"));
      process.on("uncaughtException", anotar("Error sin atrapar"));
      try { const { precargar } = await import("./core/precargar.js"); const n = precargar(); if (n.length) console.log(`  Proyectos de ejemplo creados: ${n.join(", ")}`); } catch (e) { console.error("  Precargar ejemplos:", e.message); }
      const { arrancar } = await import("./core/servidor.js");
      arrancar();
      if (!args.includes("--sin-abrir") && String(CFG.host).split(",")[0].trim() === "127.0.0.1") {
        const url = `http://127.0.0.1:${CFG.puerto}/`;
        const cmd = process.platform === "win32" ? `start "" "${url}"` : process.platform === "darwin" ? `open "${url}"` : `xdg-open "${url}"`;
        setTimeout(() => exec(cmd, () => {}), 600);
      }
      return;
    }
    case "metadatos": {
      const M = await import("./core/metadatos.js");
      const m = await M.generarMetadatos(libres[0], { conIA: !args.includes("--sin-ia") });
      console.log(`\nCriterio: ${m.criterio}\n`);
      for (const o of m.opciones) console.log(`${o.ok ? (o.texto === m.elegido ? "★" : "✓") : "✗"} ${o.puntos} · ${o.texto}\n    ${o.motivos.join(", ")}`);
      console.log(`\nElegido: ${m.elegido || "(ninguno pasa: escribe 3 títulos en guion.json → subir.titulos)"}\nSerie: ${m.serie ? m.serie.nombre + " #" + m.serie.numero : "—"}\n\nYouTube:\n${m.youtube.titulo}\n${m.youtube.descripcion}\n\nFacebook:\n${m.facebook.texto}`);
      return;
    }
    case "qa": {
      const { qaVideo } = await import("./core/qa.js");
      const q = await qaVideo(libres[0], { regenerarMetadatos: args.includes("--metadatos") });
      console.log(`\nQA ${q.estado.toUpperCase()} · ${q.titulo || "(sin título)"} · ${q.duracion} s · ${q.resolucion}`);
      for (const [k, x] of Object.entries(q.checks)) console.log(`  ${x.ok ? "✓" : "✗"} ${k}: ${x.msg}`);
      console.log(`\nReporte: listos/${libres[0]}-qa.txt${q.cuadro ? " · cuadro: proyectos/" + libres[0] + "/" + q.cuadro : ""}`);
      if (!q.aprobado) process.exitCode = 2;
      return;
    }
    case "serie": {
      const S = await import("./core/serie.js");
      const r = S.asignarSerie(libres[0], libres[1]);
      console.log(r ? `${libres[0]} → ${S.etiquetaSerie(r)}` : "Su marca no tiene series."); return;
    }
    case "relacionar": {
      const q = P.leer(libres[0], "proyecto.json"); if (!q) throw new Error("No existe ese video.");
      if (!/^https?:\/\//.test(libres[1] || "")) throw new Error("Uso: node fabrica.js relacionar <id-del-short> <url-del-video-largo>");
      q.relacionado = { url: libres[1] }; P.guardar(libres[0], "proyecto.json", q);
      const M = await import("./core/metadatos.js"); await M.generarMetadatos(libres[0], { conIA: false });
      console.log(`${libres[0]} enlaza a ${libres[1]} (ya está en su descripción de YouTube).`); return;
    }
    case "estudio": {
      const E = await import("./core/estudio-imagenes.js"), marca = libres[0];
      if (!marca) throw new Error("Uso: node fabrica.js estudio <marca> [--lote id] [--escritas archivo.json] [--flow] [--componer]");
      const lote = opc("lote") || E.listarLotes(marca)[0]?.id;
      if (opc("escritas")) { if (!lote) throw new Error("No hay lotes de esa marca."); const l = E.respuesta(marca, lote, fs.readFileSync(opc("escritas"), "utf8")); console.log(`Guardadas ${l.imagenes.length} imágenes en el lote ${lote}${l.imagenes.some((x) => x.sinReferencia) ? ` (sin referencia válida: ${l.imagenes.filter((x) => x.sinReferencia).map((x) => x.n).join(", ")})` : ""}.`); return; }
      if (args.includes("--flow")) { const r = await E.generarEnFlow(marca, lote, avisar); console.log(`Fondos: ${r.hechas} nuevos${r.faltan.length ? `; faltan ${r.faltan.join(", ")} (${r.fallos[0] || ""})` : ""}.`); }
      if (args.includes("--componer") || args.includes("--flow")) { const r = await E.componer(marca, lote, avisar); console.log(`Compuestas: ${r.hechas.join(", ") || "ninguna (faltan fondos)"} → estudio-imagenes/${marca}/${lote}/`); return; }
      if (opc("lote")) { const l = E.leerLote(marca, lote); console.log(l ? `Lote ${lote}: ${l.imagenes.length} escritas. Pedido en estudio-imagenes/${marca}/${lote}/lote.json → pedido.` : "No existe ese lote."); return; }
      const l = await E.crearLote({ marca, investigacion: opc("investigacion"), cantidad: opc("cantidad"), formato: opc("formato"), conIA: !args.includes("--sin-ia") });
      console.log(`Lote ${l.id} de ${l.marca} (${l.fuente.investigacion}): ${l.imagenes.length ? `${l.imagenes.length} escritas` : "sin escribir"}${l.errorIA ? ` (IA: ${l.errorIA})` : ""}.`);
      if (!l.imagenes.length) console.log(`Pedido en estudio-imagenes/${l.marca}/${l.id}/lote.json → pedido. Escribe el JSON y: node fabrica.js estudio ${l.marca} --lote ${l.id} --escritas <archivo.json>`);
      return;
    }
    case "imagenes-dia": {
      const D = await import("./core/imagenes-dia.js"), fecha = opc("fecha") || D.hoyCDMX();
      if (opc("escritas")) { const j = JSON.parse(fs.readFileSync(opc("escritas"), "utf8")); const d = D.guardarEscritas(fecha, j.imagenes || j); console.log(`Guardadas ${d.imagenes.length} imágenes de ${fecha}${d.imagenes.some((x) => x.sinReferencia) ? ` (sin referencia válida: ${d.imagenes.filter((x) => x.sinReferencia).map((x) => x.n).join(", ")})` : ""}.`); return; }
      if (args.includes("--flow")) { const r = await D.generarEnFlow(fecha, avisar); console.log(`Fondos: ${r.hechas} nuevos${r.faltan.length ? `; faltan ${r.faltan.join(", ")} (${r.fallos[0] || ""})` : ""}.`); }
      if (args.includes("--componer") || args.includes("--flow")) { const r = await D.componer(fecha, avisar); console.log(`Compuestas: ${r.hechas.join(", ") || "ninguna (faltan fondos)"} → imagenes-dia/${fecha}/`); return; }
      const d = await D.armarDia({ archivo: libres[0], fecha, forzar: args.includes("--forzar"), conIA: !args.includes("--sin-ia") });
      console.log(`Imágenes del día ${fecha} (informe ${d.informe}): ${d.imagenes.length ? `${d.imagenes.length} escritas` : "sin escribir"}${d.errorIA ? ` (IA: ${d.errorIA})` : ""}.`);
      if (!d.imagenes.length) console.log(`En Claude Code di «escribe las imágenes del día». Pedido en imagenes-dia/${fecha}/dia.json → pedido.`);
      return;
    }
    case "plan-dia": {
      const PD = await import("./core/plan-dia.js");
      if (args.includes("--crear")) { const r = await PD.crearDelPlan(opc("fecha")); for (const x of r) console.log(x.id ? `${x.ya ? "ya existía" : "creado"}: ${x.id}${x.tipo ? " · " + x.tipo : ""}` : `pendiente (${x.tipo}): ${x.pendiente}`); return; }
      const plan = await PD.armarPlanDia({ archivo: libres[0], forzar: args.includes("--forzar"), conIA: !args.includes("--sin-ia") });
      console.log(PD.resumen(plan));
      console.log(`\nPlan guardado en investigacion/${path.basename(PD.fPlan())} y listos/plan-*.md. ${plan.videos.some((v) => !v.guion) ? "Faltan guiones: en Claude Code di «escribe los guiones del plan»." : "Para crear los proyectos: node fabrica.js plan-dia --crear"}`);
      return;
    }
    case "cola": {
      const C = await import("./core/cola.js"), marca = libres[0] || "monarca";
      if (args.includes("--confirmar")) {
        const r = await C.confirmarCola(marca, avisar);
        for (const x of r) console.log(x.error ? `✗ ${x.id} · ${x.cuando}: ${x.error}` : `✓ ${x.id} · ${x.cuando} · ${x.programados.map((y) => y.plataforma).join(", ") || "ya estaba (no se repite)"}`);
        return;
      }
      const r = await C.simularCola(marca, { dias: Number(opc("dias", 14)), max: Number(opc("max", 20)) }, avisar);
      console.log(`\nSIMULACIÓN (no se publicó nada) · ${marca} · ${r.plan.length} video(s):`);
      for (const x of r.plan) console.log(`  ${x.cuando} · ${x.tipo === "largo" ? "LARGO" : "Short"} · ${x.titulo}${x.serie ? " · " + x.serie : ""}\n      ${x.redes.join(" · ")}`);
      if (r.rechazados.length) { console.log(`\nNo entran (QA rechazado):`); for (const x of r.rechazados) console.log(`  ${x.id}: ${x.motivos.join(" | ")}`); }
      console.log(`\nSi está bien: node fabrica.js cola ${marca} --confirmar`);
      return;
    }
    case "conectar-vps": {
      const { conectarVps } = await import("./core/tunel.js");
      try { conectarVps(libres[0]); } catch (e) { console.error("\n  " + e.message + "\n"); process.exitCode = 1; }
      return;
    }
    case "precargar": {
      const { precargar } = await import("./core/precargar.js"); const n = precargar();
      console.log(n.length ? `Proyectos de ejemplo creados: ${n.join(", ")}` : "No hay ejemplos nuevos por precargar."); return;
    }
    case "estilos":
      for (const e of listarEstilos()) console.log(`${e.listo ? "✓" : "·"} ${e.id.padEnd(20)} ${e.nombre}${e.listo ? "" : "  (pronto)"}`);
      return;
    case "nuevo": {
      const p = P.crearProyecto({ estilo: libres[0], idea: libres[1] || "", titulo: opc("titulo", libres[1]), formato: opc("formato", "9:16"), duracion: opc("duracion", "corto") });
      console.log(p.id); return;
    }
    case "guion": {
      const { escribirGuion } = await import("./core/ia.js");
      const p = P.leer(libres[0], "proyecto.json");
      P.guardar(p.id, "guion.json", await escribirGuion(p, { cambios: opc("cambios", "") }));
      P.marcar(p.id, "guion", "listo"); console.log("Guion listo."); return;
    }
    case "listo": P.marcar(libres[0], "guion", "listo"); console.log("Guion marcado como listo."); return;
    case "voz": {
      const { leerEstilo } = await import("./core/estilos.js");
      if (leerEstilo(P.leer(libres[0], "proyecto.json")?.estilo)?.importado) { // video ya hecho: bajarlo y transcribir su narración
        const I = await import("./core/importado.js"); const r = await I.prepararImportado(libres[0], avisar); P.marcar(libres[0], "voz", "listo");
        console.log(`\nListo: ${r.duracion.toFixed(1)} s, ${r.palabras} palabras (${r.origen})${r.gancho ? "" : " · falta el gancho"}`); return;
      }
      const { hacerVoz } = await import("./core/voz.js");
      const r = await hacerVoz(libres[0], avisar); P.marcar(libres[0], "voz", "listo");
      console.log(`\nVoz lista: ${r.duracion.toFixed(1)} s${r.prueba ? " (voz de prueba, muda)" : ""}`); return;
    }
    case "fotos": {
      const { fotogramas } = await import("./core/render.js");
      const t = P.leer(libres[0], "tiempos.json");
      const seg = libres[1] ? libres[1].split(",").map(Number) : t.escenas.map((e) => Math.min(e.finVoz, e.ini + 1.2));
      const fs = await fotogramas(libres[0], seg, path.join(P.dirProyecto(libres[0]), "revision"));
      console.log(fs.join("\n")); return;
    }
    case "render": case "todo": {
      const id = libres[0];
      if (opc("formato")) { const p = P.leer(id, "proyecto.json"); p.formato = opc("formato"); P.guardar(id, "proyecto.json", p); }
      const { leerEstilo } = await import("./core/estilos.js");
      if (leerEstilo(P.leer(id, "proyecto.json").estilo)?.anuncios) { // anuncios: APIMart (si hay llave y faltan) → imágenes o videos en todas las medidas
        const A = await import("./core/anuncios.js"), AM = await import("./core/apimart.js"), q = P.leer(id, "proyecto.json");
        if (orden === "todo" && AM.hayAPIMart() && !args.includes("--sin-apimart")) { const r = await AM.imagenesDeAPIMart(id, avisar, { max: Number(opc("max", 8)) }).catch((e) => ({ error: e.message })); console.log("APIMart:", JSON.stringify(r)); }
        if (q.opciones?.tipo === "video") { if (orden === "todo") { const { hacerVoz } = await import("./core/voz.js"); await hacerVoz(id, avisar); P.marcar(id, "voz", "listo"); } console.log(await A.renderMedidas(id, avisar)); }
        else console.log(await A.exportarImagenes(id, avisar));
        P.marcar(id, "render", "listo"); return;
      }
      if (orden === "todo" && leerEstilo(P.leer(id, "proyecto.json").estilo)?.wan) { // Cine · Toma continua: el clip de Wan gasta, solo con --confirmar-gasto
        const W = await import("./core/wan.js"), q = P.leer(id, "proyecto.json"), c = W.configWan(q);
        if (args.includes("--confirmar-gasto")) { q.wan = { ...(q.wan || {}), confirmado: true }; P.guardar(id, "proyecto.json", q); }
        else if (!fs.existsSync(W.clipWan(id))) { console.log(`Wan 3.0: ≈ US$ ${c.costo} (${c.segundos} s, ${c.resolucion}, ${W.MODELOS[c.modelo]}). Para generarlo: node fabrica.js todo ${id} --confirmar-gasto`); return; }
        console.log(JSON.stringify(await W.prepararWan(id, avisar))); P.marcar(id, "voz", "listo");
      } else if (orden === "todo" && leerEstilo(P.leer(id, "proyecto.json").estilo)?.importado) { // video ya hecho: bajar + transcribir (no gasta voz)
        const I = await import("./core/importado.js"); console.log(JSON.stringify(await I.prepararImportado(id, avisar))); P.marcar(id, "voz", "listo");
      } else if (orden === "todo") { const { hacerVoz } = await import("./core/voz.js"); await hacerVoz(id, avisar); P.marcar(id, "voz", "listo"); }
      const { render } = await import("./core/render.js");
      const { renderConQA } = await import("./core/qa.js");
      const r = await renderConQA(id, avisar, render); P.marcar(id, "render", "listo");
      console.log(`\nVideo listo en ${r.archivo} (${r.segundos} s) · QA: ${r.qa?.estado}${r.qa?.motivos?.length ? "\n  " + r.qa.motivos.join("\n  ") : ""}`); return;
    }
    case "importar-videos": {
      const I = await import("./core/importado.js");
      const lista = libres.flatMap((a) => (fs.existsSync(a) && /\.(txt|csv)$/i.test(a) ? I.leerLista(fs.readFileSync(a, "utf8")) : I.leerLista(a)));
      if (!lista.length) { console.log("Uso: node fabrica.js importar-videos <lista.txt | enlace.mp4 | archivo.mp4> [--marca trauma] [--hacer]"); return; }
      const r = I.importar(lista, { marca: opc("marca", "trauma") });
      console.log(`Importados: ${r.creados.length}${r.repetidos.length ? ` · ya estaban: ${r.repetidos.length}` : ""}`);
      if (!args.includes("--hacer")) { if (r.creados.length) console.log("Siguiente: node fabrica.js todo <id> (o «Hacer todo» en el panel). Antes, escribe los ganchos: node fabrica.js ganchos-pendientes"); return; }
      const { render } = await import("./core/render.js"), { renderConQA } = await import("./core/qa.js");
      for (const id of r.creados) {
        try { console.log(`\n${id}`); await I.prepararImportado(id, avisar); P.marcar(id, "voz", "listo"); await renderConQA(id, avisar, render); P.marcar(id, "render", "listo"); }
        catch (e) { console.log(`\n  ✗ ${id}: ${e.message}`); P.marcar(id, "render", "error", { error: e.message }); }
      }
      return;
    }
    case "ganchos-pendientes": { // los importados que esperan gancho y títulos (Claude Code los escribe leyendo la transcripción)
      const { leerEstilo } = await import("./core/estilos.js");
      const marca = opc("marca");
      const ps = P.listarProyectos().filter((p) => leerEstilo(p.estilo)?.importado && (!marca || p.nicho === marca));
      let n = 0;
      for (const p of ps) {
        const g = P.leer(p.id, "guion.json") || {};
        if (g.gancho && g.subir?.titulos?.length) continue;
        n++;
        const texto = (g.escenas || []).map((e) => e.voz || e.texto).join(" ");
        console.log(`\n${p.id} · ${p.idea}${g.gancho ? "" : " · SIN GANCHO"}${g.subir?.titulos?.length ? "" : " · SIN TÍTULOS"}\n  ${texto || "(sin transcripción: primero node fabrica.js voz " + p.id + ")"}`);
      }
      console.log(n ? `\n${n} por escribir. Formato en estilos/trauma-zack/GUION.md (gancho, subir.titulos, subir.descripcion, subir.hashtags).` : "Nada pendiente.");
      return;
    }
    case "pendientes": { // todo lo que falta, para que Claude Code lo termine con una sola orden: "haz los pendientes"
      const MOT = await import("./core/motion.js");
      const INV = await import("./core/investigador.js");
      const ps = P.listarProyectos();
      const sinGuion = ps.filter((p) => p.estilo !== "motion" && p.estado?.guion !== "listo");
      const motion = ps.filter((p) => p.estilo === "motion" && p.motion?.estiloMotion && p.estado?.render !== "listo" && !MOT.estadoMotion(p.id).construido);
      const sinVozM = motion.filter((p) => p.motion?.narracion?.trim() && !p.motionVoz);
      const sinVideo = ps.filter((p) => p.estilo !== "motion" && p.estado?.guion === "listo" && p.estado?.render !== "listo" && !["trabajando", "en-fila"].includes(p.estado?.render));
      // la última investigación de CADA nicho (Levania, Monarca…)
      let sinCrear = [];
      const base = (a) => String(a || "").split(/[\\/]/).pop(); // "investigacion/x.json" y "x.json" son la misma
      for (const ni of INV.listarNichos()) {
        const ultima = INV.listarInvestigaciones(ni.id)[0]; if (!ultima) continue;
        const inv = INV.leerInvestigacion(ultima.archivo);
        const hechas = new Set(ps.filter((p) => base(p.desdeInvestigacion?.archivo) === base(ultima.archivo)).map((p) => p.desdeInvestigacion.n));
        sinCrear.push(...(inv.propuestas || []).filter((x) => !hechas.has(x.n) && (x.viral ?? (x.inspiradaEn || []).length > 0)).map((x) => ({ archivo: ultima.archivo, nicho: ni.nombre, n: x.n, estilo: x.estilo || "frases-desenfocado", tema: x.tema || x.frase })));
      }
      const lin = (t, l, f) => console.log(`\n${t} (${l.length})` + (l.length ? "\n" + l.map(f).join("\n") : ""));
      lin("Propuestas sin crear (última investigación de cada nicho)", sinCrear, (x) => `  ${x.archivo} #${x.n} · ${x.nicho} · ${x.estilo} · ${x.tema}`);
      lin("Videos sin guion", sinGuion, (p) => `  ${p.id} · ${p.estilo} · ${p.titulo}`);
      lin("Motion que necesitan voz antes de construir (node fabrica.js voz-motion <id>)", sinVozM, (p) => `  ${p.id} · ${p.titulo}`);
      lin("Motion graphics sin construir", motion, (p) => `  ${p.id} · ${p.motion.estiloMotion} · ${p.titulo}${p.motionVoz ? " · con voz (" + p.motionVoz.duracion.toFixed(1) + " s)" : ""}`);
      lin("Con guion pero sin video (o con error)", sinVideo, (p) => `  ${p.id} · ${p.estilo} · voz ${p.estado.voz} · video ${p.estado.render}${p.error ? " · error: " + p.error : ""}`);
      return;
    }
    case "crear-propuesta": { // node fabrica.js crear-propuesta <archivo> <n> [--sin-ia]: lo mismo que "Solo crear" en el panel
      const { crearDesdePropuesta } = await import("./core/propuestas.js");
      const r = await crearDesdePropuesta(libres[0], Number(libres[1]), { formato: opc("formato", "9:16"), sinIA: args.includes("--sin-ia") });
      console.log(`${r.id}  ·  ${r.estilo}${r.guionPendiente ? "  ·  SIN GUION: escríbelo tú" : r.estilo === "motion" ? "  ·  brief listo: constrúyelo" : "  ·  guion listo"}`);
      return;
    }
    case "voz-motion": { // node fabrica.js voz-motion <id>: voz en off del motion (narración del brief) con sus tiempos
      const MOT = await import("./core/motion.js");
      const r = await MOT.vozMotion(libres[0], (a) => a.msg && console.log(a.msg));
      console.log(`Voz lista: ${r.duracion.toFixed(1)} s. Tiempos en proyectos/${libres[0]}/tiempos.json`);
      return;
    }
    case "guiones-pendientes": {
      const ps = P.listarProyectos().filter((p) => p.estado?.guion !== "listo" && p.estilo !== "motion");
      console.log(ps.length ? ps.map((p) => `${p.id}  ·  ${p.estilo}  ·  ${p.titulo}`).join("\n") : "No hay guiones pendientes.");
      return;
    }
    case "motion-pendientes": {
      const MOT = await import("./core/motion.js");
      const ps = P.listarProyectos().filter((p) => p.estilo === "motion" && p.motion?.estiloMotion && p.estado?.render !== "listo" && !MOT.estadoMotion(p.id).construido);
      console.log(ps.length ? ps.map((p) => `${p.id}  ·  ${p.motion.estiloMotion}  ·  ${p.titulo}`).join("\n") : "No hay motion graphics pendientes.");
      return;
    }
    case "instalar-extras": { // herramientas de código abierto que la fábrica usa si están (core/extras.js)
      const EX = await import("./core/extras.js");
      const cuales = libres.length ? libres : Object.keys(EX.EXTRAS);
      for (const id of cuales) { try { await EX.instalarExtra(id); } catch (e) { console.error(`✗ ${id}: ${e.message}`); process.exitCode = 1; } }
      console.log("\nEstado:", JSON.stringify(await EX.estadoExtras()));
      return;
    }
    case "listo-motion": {
      const MOT = await import("./core/motion.js");
      const r = await MOT.terminar(libres[0]); console.log(`Listo: ${r.archivo}`); return;
    }
    case "investigaciones": {
      const INV = await import("./core/investigador.js");
      for (const x of INV.listarInvestigaciones(opc("nicho"))) console.log(`${x.archivo}  ·  ${x.nicho}  ·  ${x.propuestas} propuestas  ·  ${x.modo}`);
      return;
    }
    case "convertir": {
      const INV = await import("./core/investigador.js");
      const pend = INV.informesPendientes();
      if (!pend.length) { console.log("No hay informes pendientes."); return; }
      for (const n of pend) {
        console.log(`Convirtiendo ${n}…`);
        const t0 = Date.now();
        let r; try { r = await INV.convertirInforme(n, n.replace(/^[\d-]+-/, "").replace(/\.md$/, ""), avisar); } catch (e) { console.log("  " + e.message); continue; }
        console.log(r.pendiente ? "\n  Sin IA configurada: queda pendiente." : `\n  Listo: ${r.propuestas} propuestas en ${Math.round((Date.now() - t0) / 1000)} s (${r.archivo})`);
      }
      return;
    }
    case "recolectar": {
      const { soloDatos } = await import("./core/investigador.js");
      const r = await soloDatos(avisar, opc("nicho"));
      console.log(`\nListo: ${r.total} publicaciones. Las 40 mejores están en ${r.archivo}`); return;
    }
    case "nichos": {
      const INV = await import("./core/investigador.js");
      if (libres[0]) INV.activarNicho(libres[0]);
      const act = INV.nichoActivo();
      for (const n of INV.listarNichos()) console.log(`${n.id === act ? "→" : " "} ${n.id}  ·  ${n.nombre}${n.canal ? "  ·  " + n.canal : ""}  (investigacion/nichos/${n.id}.json)`);
      return;
    }
    case "miniatura-estudiar": {
      const MIN = await import("./core/miniatura.js");
      const r = await MIN.investigarMiniaturas(opc("estilo") || "filosofia-larga", { enlaces: libres, avisar });
      console.log(r.pendiente ? `\nBajé ${r.videos} miniaturas a investigacion/miniaturas/<estilo>/ref/. Falta la receta (Claude Code las mira y guarda la receta).` : `\nListo: ${r.videos} miniaturas estudiadas, ${r.patrones} patrones.`); return;
    }
    case "miniatura": {
      const MIN = await import("./core/miniatura.js");
      const r = await MIN.crearMiniaturas(libres[0], { avisar, ia: args.includes("--ia") });
      console.log(`\nListo: ${r.opciones.length} miniaturas en proyectos/${libres[0]}/miniaturas/ (la A ya está en listos/). Texto: ${r.origen}.${r.sinEstudio ? " Usé la receta base: estudia el nicho para afinarla." : ""}`); return;
    }
    case "youtube-login": { // una vez: permiso para poner las portadas de los Shorts y videos en YouTube
      const Y = await import("./core/youtube.js"); const canal = await Y.login();
      console.log(`\nListo: la fábrica ya puede poner portadas en el canal «${canal}». Revisa cada 30 min con el panel abierto, o corre «node fabrica.js portadas-youtube».`); return;
    }
    case "portadas-youtube": { // pone ya las portadas de lo publicado (o de un solo proyecto: portadas-youtube <id>)
      const Y = await import("./core/youtube.js"); const r = await Y.ponerPortadas({ soloId: libres[0], todos: !!opc("todos") });
      if (r.nota) console.log(r.nota);
      for (const h of r.hechos) console.log(`✓ ${h.id} → https://youtu.be/${h.videoId} (${h.archivo})`);
      for (const p of r.pendientes) console.log(`· ${p.id}: ${p.motivo}`);
      if (!r.hechos.length && !r.pendientes.length && !r.nota) console.log("No hay videos de YouTube pendientes de portada.");
      return;
    }
    case "tierra": { // entrada «de la Tierra a tu ciudad» para el Corporativo → material/T1.mp4 (gratis)
      const T = await import("./core/tierra.js");
      if (!libres[0]) { console.log("Uso: node fabrica.js tierra <id> [--lugar MORELIA] [--detalle \"SHOWROOM · EUCALIPTO 238\"] [--lat 19.706] [--lon -101.195] [--estado mic] [--dur 6]   ·   con Google Earth Studio: --earth <zip|carpeta|mp4>"); return; }
      const P = await import("./core/proyectos.js"); const g = P.leer(libres[0], "guion.json") || {};
      const o = { ...(g.tierra || {}) }; for (const k of ["lugar", "detalle", "lat", "lon", "estado", "color", "dur", "nombre"]) if (opc(k)) o[k] = ["lat", "lon", "dur"].includes(k) ? +opc(k) : opc(k);
      if (opc("earth")) { const f = await T.desdeEarth(libres[0], opc("earth"), { nombre: o.nombre || "T1" }); console.log(`\nListo: ${f} (render de Google Earth Studio)`); return; }
      const f = await T.hacerTierra(libres[0], { ...o, avisar });
      console.log(`\nListo: ${f}\n${T.CREDITO_MAPA}`); return;
    }
    case "clonar-estilo": {
      const CL = await import("./core/clonar-estilo.js");
      if (!libres[0]) { console.log("Uso: node fabrica.js clonar-estilo <archivo.mp4|enlace> [--nombre id] [--pedido \"texto\"]"); return; }
      const r = await CL.sacarEstilo(libres[0], { nombre: opc("nombre"), pedido: opc("pedido", ""), avisar });
      const m = r.medidas;
      console.log(`\n\n${m.relacion} · ${m.duracion}s · ${m.escenas} escenas (${m.cortesPorSegundo} cortes/s) · brillo ${m.brillo} · movimiento ${m.energiaMovimiento}\nPaleta: ${m.paleta.map((c) => `${c.hex} ${c.pct}%`).join("  ")}`);
      console.log(r.pendiente ? `Medido en referencias/${r.id}/ (cuadros en cuadros/). Falta el análisis: Claude Code mira los cuadros y lo guarda con guardarEstilo().` : `Listo: referencias/${r.id}/prompt-maestro.md y estilo.json`); return;
    }
    case "revisar": {
      const REV = await import("./core/revision.js");
      const r = await REV.revisar(libres[0], { avisar });
      const ic = { verde: "🟢", amarillo: "🟡", rojo: "🔴" };
      console.log(`\nRevisión: ${ic[r.estado]} ${r.estado}`);
      for (const k of ["formato", "gancho", "brillo", "volumen", "cortes"]) console.log(`${ic[r[k].estado]} ${k}: ${r[k].msg}`);
      console.log(`📱 ${r.celular.msg} proyectos/${libres[0]}/${r.celular.archivo}`); return;
    }
    case "imagenes": {
      const IMG = await import("./core/imagenes-post.js");
      const r = await IMG.sacarImagenes(libres[0], { avisar });
      console.log(`\nListo: ${r.archivos.length} imágenes en proyectos/${libres[0]}/imagenes/ (y en listos/${libres[0]}-imagenes/). Frase: ${r.frase}`); return;
    }
    case "capitulos": {
      const CAP = await import("./core/capitulos.js");
      const r = await CAP.cortarCapitulos(libres[0], avisar, { reels: !args.includes("--sin-reels") });
      console.log(`\nListo: ${r.capitulos} capítulos y ${r.reels} reels en proyectos/${libres[0]}/capitulos/ (y en listos/)`); return;
    }
    case "comparar-voces": {
      const VOZ = await import("./core/voz.js");
      if (opc("voces")) {
        const r = await VOZ.compararVozIds({ voces: String(opc("voces")).split(/[,\s]+/).filter(Boolean), modelo: opc("modelo") || "eleven_v4", texto: opc("texto") || libres[0], proyecto: opc("proyecto") }, avisar);
        console.log(`\nTexto: ${r.texto}\nModelo: ${r.modelo}`);
        for (const x of r.voces) console.log(`${x.voz}${x.forma ? ` · «${x.forma}»` : ""}\n   ${x.error ? "✗ " + x.error : `${x.archivo} · ${x.segundos} s`}`);
        return;
      }
      const r = await VOZ.compararVoces({ texto: libres[0], estiloId: opc("estilo") }, avisar);
      console.log("");
      for (const x of r.modelos) console.log(`${x.nombre}\n   ${x.error ? "✗ " + x.error : `${x.archivo} · ${x.segundos} s · ${x.costo} · 30 min: ${x.video30}`}`);
      return;
    }
    case "ugc-lote": {
      const U = await import("./core/ugcdrop.js");
      const r = await U.armarLote(Number(libres[0]) || 5, {
        estilo: args.includes("--realista") ? "realista" : args.includes("--animado") ? "animado" : null,
        tema: opc("tema") || null, combos: opc("combo") ? String(opc("combo")).split(",") : null, prueba: args.includes("--prueba"),
      }, avisar);
      if (!r.lote) { for (const a of r.anuncios) console.log(`${a.id}  [${a.estilo}/${a.tema}]  ${a.escenas.join(" → ")}  |  «${a.textoGancho}»`); return; }
      console.log(`\n\nListo: ${r.hechos.length} anuncios en ${r.carpeta}`);
      for (const a of r.hechos) console.log(`  ✓ ${a.id}  ${a.duracion} s  «${a.textoGancho}»`);
      if (r.faltantes.length) console.log(`  (Se saltaron combinaciones porque faltan estas escenas: ${r.faltantes.join(", ")}. Ponlas en ugcdrop/escenas/ o revisa LEVANIA_DRIVE.)`);
      console.log("Copys para Meta/TikTok en copys.txt; resumen en resumen.csv.");
      return;
    }
    case "ugc-escenas": {
      const l = (await import("./core/ugcdrop.js")).revisarEscenas();
      const por = {};
      for (const e of l) (por[e.bloqueada ? "⛔ bloqueadas (tienen un error, rehacer)" : e.donde || "FALTA"] ||= []).push(e.codigo);
      for (const [d, c] of Object.entries(por)) console.log(`${d === "FALTA" ? "✗ Faltan" : d.startsWith("⛔") ? d : "✓ " + d} (${c.length}): ${c.join(" ")}`);
      if (por.FALTA) console.log(process.env.LEVANIA_DRIVE ? `\nNo están en ${process.env.LEVANIA_DRIVE}. Revisa la ruta o ponlas en ugcdrop/escenas/ ("U01 lo que sea.mp4").` : "\nPon LEVANIA_DRIVE=G:/Mi unidad/Levania en el .env (Google Drive para escritorio) o suelta las escenas en ugcdrop/escenas/.");
      return;
    }
    case "ugc-estado": {
      const c = (await import("./core/ugcdrop.js")).contar();
      console.log(`Escenas: ${c.escenas.total - c.escenas.faltan.length} de ${c.escenas.total} encontradas (${Object.entries(c.escenas.porDonde).map(([k, v]) => `${k}: ${v}`).join(", ")})`);
      console.log(`Anuncios que ya se pueden armar: ${c.armables} · posibles con todas las escenas: ${c.posibles}`);
      console.log(`Entregados: ${c.entregados} · publicados: ${c.publicados} · ganadores: ${c.ganadores.length}`);
      if (c.ganadores.length) console.log("Ganadores: " + c.ganadores.join(", "));
      return;
    }
    case "ugc-marcar": {
      const x = (await import("./core/ugcdrop.js")).marcar(libres[0], libres[1]);
      console.log(`${x.id} → ${x.estado}`);
      return;
    }
    default: console.log("Orden desconocida. Mira la cabecera de fabrica.js.");
  }
}
main().catch((e) => { console.error("\n✗ " + e.message); process.exit(1); });
