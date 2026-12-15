// Panel de la fábrica (sin librerías)
const $ = (s, r = document) => r.querySelector(s);
const h = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const api = async (ruta, metodo = "GET", datos) => {
  const r = await fetch(ruta, { method: metodo, headers: datos ? { "content-type": "application/json" } : {}, body: datos ? JSON.stringify(datos) : undefined });
  const j = r.headers.get("content-type")?.includes("json") ? await r.json() : await r.text();
  if (!r.ok) throw new Error(j.error || j || r.statusText);
  return j;
};

const S = { info: null, proyectos: [], actual: null, guion: null, sucio: false, progreso: {}, reproductor: null };
const PASOS = { guion: "Guion", voz: "Voz", render: "Video", fondo: "Fondo", musica: "Música" };
const PRINCIPALES = ["guion", "voz", "render"];
const ESTADO_TXT = { pendiente: "Pendiente", "en-fila": "En fila", trabajando: "Trabajando…", listo: "Listo", error: "Error", desactualizado: "Hay que rehacerlo" };

function avisar(msg, error = false) {
  const a = $("#aviso"); a.textContent = msg; a.className = "aviso" + (error ? " error" : "");
  clearTimeout(avisar.t); avisar.t = setTimeout(() => a.classList.add("oculto"), error ? 9000 : 3500);
}

async function cargar() {
  S.info = await api("/api/info");
  S.proyectos = await api("/api/proyectos");
  $("#chips").innerHTML = [
    `<span class="chip ${S.info.ia ? "ok" : "am"}">${S.info.ia ? `Guion con ${S.info.motorIA} ✓` : "Guion: Claude Code o a mano"}</span>`,
    `<span class="chip ${S.info.voz ? "ok" : "am"}">${S.info.voz ? "Voz ElevenLabs ✓" : "Voz de prueba (sin llave)"}</span>`,
    `<span class="chip ${S.info.pexels ? "ok" : ""}">${S.info.pexels ? "Pexels ✓" : "Sin Pexels"}</span>`,
    `<span class="chip ${S.info.apify ? "ok" : ""}">${S.info.apify ? "Apify ✓" : "Sin Apify"}</span>`,
    S.info.flow || !S.info.laptopFlow
      ? `<span class="chip ${S.info.flow ? "ok" : ""}" title="${S.info.flowSkill ? "Google Flow Skill (en esta compu)" : "flow-mcp en " + location.hostname + ":8787"}">${S.info.flowSkill ? "Flow (skill) ✓" : S.info.flow ? "Flow conectado ✓" : "Flow cerrado"}</span>`
      : `<span class="chip ${S.info.laptopFlow.ok ? "ok" : ""}" title="${h(S.info.laptopFlow.ok ? "Flow corre en tu laptop: usa «Generar en la laptop (Flow)»" : S.info.laptopFlow.motivo)}">${S.info.laptopFlow.ok ? "Flow en la laptop ✓" : "Flow: laptop desconectada"}</span>`,
    `<span id="chipAct"></span>`,
  ].join("");
  // con la skill: el chip de Flow dice qué cuenta de Google se usa y al darle clic se cambia
  if (S.info.flowSkill && S.info.flowCuenta) {
    const ch = [...document.querySelectorAll("#chips .chip")].find((x) => /Flow/.test(x.textContent));
    const fc = S.info.flowCuenta, act = fc.cuentas[fc.actual - 1];
    if (ch) { ch.textContent = `Flow: ${act.nombre}${act.sesion ? " ✓" : " (sin sesión)"} ▾`; ch.style.cursor = "pointer"; ch.title = "Cambiar de cuenta de Google en Flow"; ch.onclick = ventanaCuentasFlow; if (!act.sesion) ch.classList.remove("ok"); }
  }
  pintarLista();
  revisarActualizacion();
}

// cuentas de Google para Flow: elegir cuál se usa, ponerles nombre e iniciar sesión (una vez por cuenta)
async function ventanaCuentasFlow() {
  const fc = await api("/api/flow/cuentas");
  let v = $("#vFlow"); if (!v) { v = document.createElement("div"); v.id = "vFlow"; document.body.appendChild(v); }
  v.style.cssText = "position:fixed;inset:0;background:rgba(0,0,0,.6);display:flex;align-items:center;justify-content:center;z-index:50";
  v.innerHTML = `<div class="card" style="min-width:420px;max-width:560px">
    <b>Cuenta de Google para Flow</b>
    <p class="estado">Cada cuenta tiene su propio Chrome con su sesión. Lo siguiente que se genere en Flow usa la cuenta elegida (lo que ya está generándose sigue en la suya).</p>
    ${fc.cuentas.map((c) => `<div class="fila" style="margin:8px 0;align-items:center">
      <input type="radio" name="fcta" value="${c.n}" ${c.n === fc.actual ? "checked" : ""} style="width:auto">
      <input data-fnom="${c.n}" value="${h(c.nombre)}" style="max-width:170px" title="Nombre (p. ej. el correo o «la de créditos»)">
      <span class="estado" style="min-width:90px">${c.sesion ? "con sesión ✓" : "sin sesión"}</span>
      <button class="btn peq" data-flogin="${c.n}" ${fc.iniciando ? "disabled" : ""}>${c.sesion ? "Volver a iniciar sesión" : "Iniciar sesión"}</button></div>`).join("")}
    ${fc.iniciando ? `<p class="nota">Hay una ventana de Chrome abierta para iniciar sesión en la cuenta ${fc.iniciando}. Entra con tu cuenta de Google en Flow; se cierra sola al detectar la sesión.</p>` : ""}
    <div class="fila" style="margin-top:12px;justify-content:flex-end"><button class="btn peq" id="fCerrar">Cerrar</button><button class="btn primario peq" id="fUsar">Guardar y usar la elegida</button></div></div>`;
  $("#fCerrar").onclick = () => v.remove();
  v.onclick = (e) => { if (e.target === v) v.remove(); };
  const nombres = () => Object.fromEntries([...v.querySelectorAll("[data-fnom]")].map((i) => [i.dataset.fnom, i.value.trim() || `Cuenta ${i.dataset.fnom}`]));
  $("#fUsar").onclick = async () => {
    const n = Number(v.querySelector("input[name=fcta]:checked")?.value || 1), c = fc.cuentas[n - 1];
    if (!c.sesion && !confirm(`La ${c.nombre} todavía no tiene sesión: lo que mandes a Flow va a fallar hasta que inicies sesión. ¿Usarla de todos modos?`)) return;
    try { await api("/api/flow/cuentas", "PUT", { actual: n, nombres: nombres() }); avisar(`Flow va a usar: ${nombres()[n]}.`); v.remove(); cargar(); } catch (e) { avisar(e.message, true); }
  };
  for (const b of v.querySelectorAll("[data-flogin]")) b.onclick = async () => {
    try { await api("/api/flow/cuentas", "PUT", { nombres: nombres() }); await api(`/api/flow/cuentas/${b.dataset.flogin}`, "POST"); avisar("Se abrió Chrome: inicia sesión en Google y entra a Flow. Se cierra solo cuando detecta la sesión."); ventanaCuentasFlow(); }
    catch (e) { avisar(e.message, true); }
  };
}

// botón de actualizar: aparece solo cuando hay versión nueva en GitHub
async function revisarActualizacion() {
  const r = await api("/api/actualizacion").catch(() => null);
  const el = $("#chipAct"); if (!el) return;
  el.innerHTML = r?.nueva ? `<button class="chip am" id="btnAct" style="cursor:pointer" title="${h(r.cambios.slice(0, 8).join("\n"))}">Hay versión nueva · Actualizar ↻</button>`
    : r && !r.error ? `<span class="chip ok" title="Revisa GitHub al abrir y cada 30 min">Al día ✓</span>` : r?.error ? `<span class="chip" title="${h(r.error)}">No pude revisar versión</span>` : "";
  if (!r?.nueva) return;
  $("#btnAct").onclick = async () => {
    if (!confirm(`Novedades:\n• ${r.cambios.slice(0, 8).join("\n• ")}\n\nTus videos, proyectos y el .env no se tocan. ¿Actualizar ahora?`)) return;
    $("#btnAct").textContent = "Actualizando…"; $("#btnAct").disabled = true;
    try { await api("/api/actualizacion", "POST"); } catch (e) { avisar(e.message, true); return revisarActualizacion(); }
    avisar("Actualizado. Reiniciando la fábrica…");
    await new Promise((ok) => setTimeout(ok, 2500));
    for (let i = 0; i < 60; i++) { try { const x = await fetch("/api/info"); if (x.ok) break; } catch {} await new Promise((ok) => setTimeout(ok, 1000)); }
    location.reload();
  };
}
setInterval(() => revisarActualizacion(), 30 * 60000);

// ---------- teléfono ----------
const esMovil = () => matchMedia("(max-width: 860px)").matches;
document.addEventListener("click", (e) => {
  if (e.target.closest("#tituloLista") && esMovil()) { const a = document.querySelector("aside"); a.classList.toggle("cerrada"); $("#flechaLista").textContent = a.classList.contains("cerrada") ? "▸" : "▾"; }
  if (e.target.closest("#lista .item") && esMovil()) { document.querySelector("aside").classList.add("cerrada"); $("#flechaLista").textContent = "▸"; }
});
// en el teléfono no hay "pasar el mouse": las muestras se reproducen solas cuando están en pantalla
const vigia = "IntersectionObserver" in window ? new IntersectionObserver((es) => { for (const x of es) { if (!esMovil()) continue; x.isIntersecting ? x.target.play().catch(() => {}) : x.target.pause(); } }, { threshold: 0.6 }) : null;
new MutationObserver(() => { if (vigia) for (const v of document.querySelectorAll(".mot video:not([data-vigia])")) { v.dataset.vigia = "1"; v.preload = "metadata"; vigia.observe(v); } }).observe(document.body, { childList: true, subtree: true });
if (esMovil()) { document.querySelector("aside")?.classList.add("cerrada"); if ($("#flechaLista")) $("#flechaLista").textContent = "▸"; }

function pintarLista() {
  $("#lista").innerHTML = S.proyectos.map((p) => `
    <div class="item ${S.actual?.id === p.id ? "activo" : ""}" data-id="${h(p.id)}">
      <b>${h(p.titulo || p.id)}</b>
      <small>${h(estiloNombre(p.estilo))} · ${h(p.formato)}</small>
      <span class="puntos">${PRINCIPALES.map((k) => `<i class="punto ${p.estado[k]}" title="${PASOS[k]}: ${ESTADO_TXT[p.estado[k]]}"></i>`).join("")}</span>
    </div>`).join("") || `<small class="estado">Todavía no hay videos.</small>`;
  for (const el of document.querySelectorAll(".item")) el.onclick = () => abrir(el.dataset.id);
}

const estiloNombre = (id) => S.info.estilos.find((e) => e.id === id)?.nombre || id;
const estiloDe = (id) => S.info.estilos.find((e) => e.id === id);
// nombre del estilo de una propuesta del investigador ("motion:<id>" es un estilo del catálogo de motion graphics)
const esViral = (p) => p.viral ?? (p.inspiradaEn || []).length > 0;
function nombreEstiloProp(id) {
  if (String(id || "").startsWith("motion:")) { const c = (estiloDe("motion")?.catalogo || []).find((x) => x.id === id.slice(7)); return `Motion graphics · ${c?.nombre || id.slice(7)}`; }
  return estiloDe(id)?.nombre || "Frases · Fondo desenfocado";
}

// ---------- inicio: estilos ----------
function inicio() {
  S.actual = null; S.vista = null; parar(); pintarLista(); history.replaceState(null, "", "/");
  const tarjeta = (attrs, cls, video, poster, nombre, desc, pie, badge) => `
      <div class="card estilo mot ${cls}" ${attrs} style="padding:10px">
        ${badge ? `<span class="badge">${badge}</span>` : ""}
        ${video ? `<video src="${video}" poster="${poster}" muted loop playsinline preload="none" style="width:100%;border-radius:8px;height:190px;object-fit:cover;background:#000"></video>` : `<div style="height:190px;border-radius:8px;background:var(--f);display:flex;align-items:center;justify-content:center;color:var(--t2);font-size:13px">Sin vista previa</div>`}
        <h3 style="font-size:15px;margin:10px 0 4px;padding-right:0">${h(nombre)}</h3><p style="font-size:12.5px">${h(desc)}</p>
        ${pie ? `<p style="margin-top:8px;font-size:12px">${h(pie)}</p>` : ""}
      </div>`;
  let html = "";
  for (const e of S.info.estilos) {
    if (e.tipo === "motion" && e.listo) {
      const fams = [...new Set((e.catalogo || []).map((c) => c.familia))];
      html += fams.map((fa) => `<div class="estado" style="grid-column:1/-1;margin:14px 0 0;text-transform:uppercase;letter-spacing:1px;font-size:11px">Motion graphics · ${h(fa)}</div>` + e.catalogo.filter((c) => c.familia === fa).map((c) =>
        tarjeta(`data-id="${h(e.id)}" data-mot="${h(c.id)}"`, "", `/motion/galeria/videos/${h(c.id)}.mp4`, `/motion/galeria/portadas/${h(c.id)}.jpg`, c.nombre, c.que, `${(e.formatos || []).join(" · ")} · ${Math.round(c.seg)} s`)).join("")).join("");
    } else {
      html += tarjeta(`data-id="${h(e.id)}"`, e.listo ? "" : "pronto", e.preview ? `/estilos/${h(e.id)}/preview.mp4` : "", e.preview ? `/estilos/${h(e.id)}/preview.jpg` : "", e.nombre, e.descripcion, (e.formatos || []).join(" · "), e.listo ? "" : "Pronto");
    }
  }
  $("#main").innerHTML = `
    <h1>¿Qué video hacemos?</h1><p class="sub">Elige un estilo (${matchMedia("(max-width: 860px)").matches ? "las muestras se mueven solas" : "pasa el mouse para verlo moverse"}). Los que dicen "Pronto" los vamos agregando.</p>
    <div class="grid" style="grid-template-columns:repeat(auto-fill,minmax(210px,1fr))">${html}</div>`;
  for (const c of document.querySelectorAll(".mot")) {
    const v = c.querySelector("video"); if (v) { c.onmouseenter = () => v.play().catch(() => {}); c.onmouseleave = () => v.pause(); }
    if (!c.classList.contains("pronto")) c.onclick = () => nuevo(c.dataset.id, c.dataset.mot);
  }
}

// ---------- nuevo video ----------
function nuevo(estiloId, motionId = "") {
  parar();
  const listos = S.info.estilos.filter((e) => e.listo);
  const est = estiloDe(estiloId) || listos[0];
  const st = { formato: est.formatos?.[0] || "9:16", duracion: "corto" };
  $("#main").innerHTML = `
    <h1>Nuevo video</h1><p class="sub">Cuéntame la idea; el guion se escribe en el siguiente paso.</p>
    <div class="card" style="max-width:720px">
      <label>¿Para qué marca?</label>
      <div class="seg" id="nMarca"><button data-v="">Cargando…</button></div>
      <label>Estilo</label>
      <select id="nEstilo">${listos.map((e) => `<option value="${h(e.id)}" ${e.id === est.id ? "selected" : ""}>${h(e.nombre)}</option>`).join("")}</select>
      <label>Idea o tema</label>
      <textarea id="nIdea" placeholder="Ej.: Si escuchas que alguien te llama por tu nombre a las 3 de la mañana"></textarea>
      <div class="ideas" id="nIdeas"></div>
      <div class="fila" style="margin-top:6px">
        <div><label>Formato</label><div class="seg" id="nFormato"></div></div>
        <div><label>Duración</label><div class="seg" id="nDur"><button data-v="corto">Corto</button><button data-v="largo">Largo</button></div></div>
        <div><label>Segundos exactos (opcional)</label><input id="nSeg" type="number" min="15" max="600" step="5" placeholder="Ej.: 60" style="width:130px"></div>
      </div>
      <div id="nExtra"></div>
      <div id="nGaleria"></div>
      <label>Nombre o @ del canal (se ve como marca de agua; opcional)</label>
      <input id="nCanal" value="${h(localStorage.getItem("canal") || "")}" placeholder="@tucanal">
      <div style="margin-top:18px" class="fila"><button class="btn primario" id="nCrear">Crear</button><button class="btn" id="nCancelar">Cancelar</button></div>
    </div>`;
  const extra = () => {
    const e = estiloDe($("#nEstilo").value);
    $("#nExtra").innerHTML = `<div class="fila">${(e.opciones || []).map((o) => `<div><label>${h(o.nombre)}</label><select data-op="${h(o.clave)}">${Object.entries(o.valores).map(([k, v]) => `<option value="${h(k)}">${h(v)}</option>`).join("")}</select></div>`).join("")}
      ${e.vozOpcional ? `<div><label>Voz</label><div class="seg" id="nVoz"><button data-v="si" class="on">Con voz</button><button data-v="no">Solo música</button></div></div>` : ""}</div>`;
    for (const b of document.querySelectorAll("#nVoz button")) b.onclick = () => { for (const x of document.querySelectorAll("#nVoz button")) x.classList.toggle("on", x === b); };
  };
  const formatos = () => {
    const e = estiloDe($("#nEstilo").value), fs = e.formatos || Object.keys(S.info.formatos);
    if (!fs.includes(st.formato)) st.formato = fs[0];
    $("#nFormato").innerHTML = fs.map((k) => `<button data-v="${k}" title="${h(S.info.formatos[k]?.nombre || k)}">${k}</button>`).join("");
    seg("#nFormato", "formato");
    $("#nIdea").placeholder = e.tipo === "motion" ? "Ej.: 3 pasos para mañanas sin gritos (anuncio de Levania)" : "Ej.: Si escuchas que alguien te llama por tu nombre a las 3 de la mañana";
  };
  let motionElegido = motionId;
  const galeria = () => {
    const e = estiloDe($("#nEstilo").value), cat = e.tipo === "motion" ? e.catalogo || [] : [];
    if (!cat.length) { $("#nGaleria").innerHTML = ""; return; }
    if (!cat.some((c) => c.id === motionElegido)) motionElegido = cat[0].id;
    $("#nGaleria").innerHTML = `<label>Estilo de motion</label><select id="nMot">${cat.map((c) => `<option value="${h(c.id)}" ${c.id === motionElegido ? "selected" : ""}>${h(c.familia)} · ${h(c.nombre)}</option>`).join("")}</select>`;
    $("#nMot").onchange = () => (motionElegido = $("#nMot").value);
  };
  // marca → sugerencias de las investigaciones de esa marca (lo viral primero); "Otra idea" → las ideas del estilo
  let marca = null, sug = { sugerencias: [], config: null }, elegida = null, estiloAMano = false; // estiloAMano: Richie escogió el estilo; elegir una idea ya no lo cambia
  const nomEstilo = (id) => (id.startsWith("motion:") ? "Motion" : estiloDe(id)?.nombre || id);
  const ponerMarca = () => { // la marca elige sello/logo y canal si el estilo los tiene
    for (const sel of document.querySelectorAll("[data-op]")) if (/^(marca|logo)$/.test(sel.dataset.op) && marca) {
      const vs = [...sel.options].map((o) => o.value); // si el estilo no tiene sello de esta marca: el del canal o ninguno (nunca el de otra marca)
      sel.value = vs.includes(marca) ? marca : vs.find((v) => v === "canal") || vs.find((v) => /^(ninguna|no)$/.test(v)) || sel.value;
    }
    if (marca && sug.config?.canal && !$("#nCanal").value.trim()) $("#nCanal").value = sug.config.canal;
  };
  const ideas = () => {
    extra(); formatos(); galeria(); ponerMarca();
    const e = estiloDe($("#nEstilo").value);
    if (!marca) { $("#nIdeas").innerHTML = (e.ideas || []).map((i) => `<span class="idea">${h(i)}</span>`).join(""); for (const el of document.querySelectorAll(".idea")) el.onclick = () => { elegida = null; $("#nIdea").value = el.textContent; }; return; }
    const ls = sug.sugerencias;
    $("#nIdeas").innerHTML = ls.length
      ? `<div class="estado" style="width:100%;margin:2px 0 4px">Ideas para ${h(sug.config?.nombre || marca)}, de mayor a menor prioridad (0-100: viral comprobada, hueco en español y frescura). Al elegir una se pone su estilo.</div>` + ls.map((x, k) => `<span class="idea" data-sug="${k}" title="${h(x.idea || x.frase)}" style="${x.hecha ? "opacity:.5" : ""};display:block;width:100%;text-align:left"><b style="color:${x.prioridad >= 70 ? "var(--ok)" : x.prioridad >= 40 ? "var(--a)" : "var(--t2)"}">${x.prioridad}</b> ${x.viral ? `<b style="color:var(--ok)">●</b> ` : ""}${h(x.frase || x.idea || x.tema)} <span style="opacity:.6">· ${h(nomEstilo(x.estilo))}</span><br><span style="opacity:.6;font-size:12px">${h(x.porQue || "")}</span></span>`).join("")
      : `<div class="estado">Todavía no hay investigaciones de ${h(sug.config?.nombre || marca)}. Cuando llegue el informe diario aparecen aquí; mientras, escribe tu idea.</div>`;
    for (const el of document.querySelectorAll("[data-sug]")) el.onclick = () => {
      const x = ls[+el.dataset.sug]; elegida = x;
      $("#nIdea").value = [x.frase, x.idea].filter(Boolean).join("\n");
      const id = x.estilo.startsWith("motion:") ? "motion" : x.estilo;
      if (estiloAMano && $("#nEstilo").value !== id) { avisar(`Se hará en ${nomEstilo($("#nEstilo").value)}, el estilo que escogiste (el investigador la propuso para ${nomEstilo(x.estilo)}).`); return; }
      if (id && $("#nEstilo").querySelector(`option[value="${id}"]`) && $("#nEstilo").value !== id) { $("#nEstilo").value = id; if (id === "motion") motionElegido = x.estilo.slice(7); ideas(); $("#nIdea").value = [x.frase, x.idea].filter(Boolean).join("\n"); elegida = x; }
    };
  };
  const marcas = async (n) => {
    try { sug = await api(`/api/investigacion/sugerencias${n ? `?nicho=${encodeURIComponent(n)}` : ""}`); } catch { sug = { nichos: [], sugerencias: [] }; }
    if (marca === null) marca = sug.nicho || "";
    $("#nMarca").innerHTML = [...(sug.nichos || []).map((x) => `<button data-v="${h(x.id)}">${h(x.nombre || x.id)}</button>`), `<button data-v="">Otra idea</button>`].join("");
    for (const b of document.querySelectorAll("#nMarca button")) { b.classList.toggle("on", b.dataset.v === marca); b.onclick = async () => { marca = b.dataset.v; elegida = null; if (marca) await marcas(marca); else { for (const x of document.querySelectorAll("#nMarca button")) x.classList.toggle("on", x === b); ideas(); } }; }
    ideas();
  };
  const seg = (sel, k) => { for (const b of document.querySelectorAll(`${sel} button`)) { b.classList.toggle("on", b.dataset.v === st[k]); b.onclick = () => { st[k] = b.dataset.v; seg(sel, k); }; } };
  seg("#nDur", "duracion"); ideas(); marcas();
  $("#nEstilo").onchange = () => { estiloAMano = true; ideas(); }; // la idea elegida se conserva (con su referencia viral) aunque cambies de estilo
  $("#nCancelar").onclick = inicio;
  $("#nCrear").onclick = async () => {
    const idea = $("#nIdea").value.trim();
    if (!idea) return avisar("Escribe la idea del video.", true);
    const esMotion = estiloDe($("#nEstilo").value)?.tipo === "motion";
    localStorage.setItem("canal", $("#nCanal").value.trim());
    const opciones = {}; for (const sel of document.querySelectorAll("[data-op]")) opciones[sel.dataset.op] = sel.value;
    const conVoz = !$("#nVoz") || $("#nVoz button.on").dataset.v === "si";
    // idea elegida de la investigación y sin cambiar de estilo: se crea desde la propuesta (trae gancho, ángulo y la referencia viral)
    const estSel = $("#nEstilo").value, mismaProp = elegida && (elegida.estilo === estSel || (estSel === "motion" && elegida.estilo === `motion:${motionElegido}`) || (estiloAMano && estSel !== "motion" && !elegida.estilo.startsWith("motion:")));
    if (mismaProp && $("#nIdea").value.trim() === [elegida.frase, elegida.idea].filter(Boolean).join("\n")) {
      try {
        const q = await api(`/api/investigacion/${encodeURIComponent(elegida.archivo)}/crear`, "POST", { n: elegida.n, formato: st.formato, duracion: st.duracion, segundos: Number($("#nSeg")?.value) || null, estilo: estSel, canal: $("#nCanal").value.trim(), opciones: esMotion ? undefined : opciones, conVoz });
        if (q.guionPendiente) avisar(`Creado sin guion (${q.aviso}). En Claude Code di: escribe el guion de ${q.id}`, true);
        S.proyectos = await api("/api/proyectos"); abrir(q.id); return;
      } catch (e) { return avisar(e.message, true); }
    }
    if (marca) opciones.nicho = marca;
    const p = await api("/api/proyectos", "POST", { estilo: $("#nEstilo").value, idea, titulo: idea, conVoz, opciones, ...st, segundos: Number($("#nSeg")?.value) || null });
    if ($("#nCanal").value.trim()) await api(`/api/proyectos/${p.id}`, "PATCH", { canal: $("#nCanal").value.trim() });
    if (esMotion) { const c = (estiloDe("motion").catalogo || []).find((x) => x.id === motionElegido); await api(`/api/proyectos/${p.id}/brief`, "PUT", { estiloMotion: motionElegido, formato: st.formato, para: "Reels / TikTok", segundos: Math.round(c?.seg || 12), loop: false, textos: "", marca: "", medios: "ninguno, solo gráfico", notas: "" }); }
    S.proyectos = await api("/api/proyectos"); abrir(p.id);
  };
}

// ---------- un video ----------
async function abrir(id, { mantener = false } = {}) {
  S.vista = null;
  if (S.sucio && !mantener && S.actual?.id !== id && !confirm("Tienes cambios sin guardar en el guion. ¿Salir sin guardar?")) return;
  const d = await api(`/api/proyectos/${encodeURIComponent(id)}`);
  const mismo = S.actual?.id === id;
  S.actual = d;
  if (!mismo || !S.sucio) { S.guion = d.guion ? JSON.parse(JSON.stringify(d.guion)) : null; S.sucio = false; }
  history.replaceState(null, "", "#" + id);
  pintarLista(); pintarProyecto();
}

function pasoCab(n, clave, titulo, derecha = "") {
  const est = S.actual.estado[clave];
  return `<div class="cab"><div class="num ${est}">${n}</div><div><h2>${titulo}</h2><div class="estado" id="est-${clave}">${ESTADO_TXT[est] || ""}${est === "error" && S.actual.error ? ": " + h(S.actual.error) : ""}</div></div><div class="der">${derecha}</div></div>`;
}

function pintarProyecto() {
  parar();
  const p = S.actual, est = estiloDe(p.estilo), ocupado = (k) => ["trabajando", "en-fila"].includes(p.estado[k]);
  if (est?.tipo === "motion") return pintarMotion(p, est, ocupado);
  $("#main").innerHTML = `
    <div class="fila" style="justify-content:space-between">
      <div style="flex:1;min-width:260px"><input id="pTitulo" value="${h(p.titulo)}" style="font-size:20px;font-weight:700;background:none;border-color:transparent;padding-left:0"></div>
      <div class="fila">
        ${(est?.opciones || []).map((o) => `<select data-pop="${h(o.clave)}" style="width:auto" title="${h(o.nombre)}">${Object.entries(o.valores).map(([k, v]) => `<option value="${h(k)}" ${(p.opciones?.[o.clave] || Object.keys(o.valores)[0]) === k ? "selected" : ""}>${h(v)}</option>`).join("")}</select>`).join("")}
        <div class="seg" id="pFormato">${(est?.formatos || ["9:16"]).map((k) => `<button data-v="${k}" class="${p.formato === k ? "on" : ""}">${k}</button>`).join("")}</div>
      </div>
    </div>
    <p class="sub">${h(est?.nombre)} · ${p.duracion === "largo" ? "Largo" : "Corto"} · <span style="opacity:.7">${h(p.idea)}</span> · <label style="display:inline;font-size:12px">Segundos <input id="pSeg" type="number" min="15" max="600" step="5" value="${p.segundos || ""}" placeholder="auto" title="Duración que se le pide al guion (vale para el próximo guion que escribas)" style="width:80px;padding:2px 6px"></label> ${S.info.espejo ? `<button class="mini" id="pEnviarVPS" title="Manda este video (imágenes, voz, copy, portada y video final) al VPS para verlo desde el celular">Enviar al VPS</button>` : ""}</p>
    ${panelInspiracion(p)}

    <div class="pasos">
      <section class="paso">${pasoCab(1, "guion", "Guion", `
        ${S.sucio ? `<button class="btn primario peq" id="gGuardar">Guardar cambios</button>` : ""}
        <button class="btn peq" id="gIA" ${ocupado("guion") || !S.info.ia ? "disabled" : ""}>${S.guion ? "Pedir cambios a la IA" : "Escribir con IA"}</button>`)}
        <div class="cont">
          ${S.info.ia ? `<textarea id="gCambios" placeholder="${S.guion ? "Ej.: haz el gancho más fuerte y agrega una regla sobre las ventanas" : "Indicaciones extra (opcional): tono, número de reglas, un dato que quieras usar…"}" style="min-height:44px"></textarea>`
            : `<div class="nota">Para escribirlo con IA desde aquí, pon <code>GEMINI_API_KEY</code> (gratis en aistudio.google.com) en el archivo <code>.env</code>. O abre Claude Code en la carpeta de la fábrica y dile: <code>escribe el guion de ${h(p.id)}</code>. También puedes escribirlo tú abajo.</div>`}
          <div class="barra oculto" id="bar-guion"><div></div></div>
          <details style="margin-top:8px" ${!S.guion ? "open" : ""}><summary class="estado" style="cursor:pointer"><b>Sin cuota de Gemini (o sin IA): pídeselo a Claude</b> en su app o en claude.ai</summary>
            <div class="estado" style="margin:6px 0">1) Copia el pedido. 2) Pégalo en Claude y espera su respuesta. 3) Copia lo que te responda y pégalo aquí abajo.</div>
            <div class="fila"><button class="btn peq" id="gPedido">Copiar pedido para Claude</button>${S.guion ? `<label class="estado" style="display:flex;gap:6px;align-items:center"><input type="checkbox" id="gConActual" style="width:auto"> que cambie el guion actual (usa las indicaciones de arriba)</label>` : ""}</div>
            <textarea id="gPegado" placeholder="Pega aquí la respuesta de Claude (el JSON del guion)" style="min-height:70px;margin-top:6px;font:12px/1.4 ui-monospace,monospace"></textarea>
            <button class="btn primario peq" id="gUsarPegado" style="margin-top:6px">Usar este guion</button>
          </details>
          <div id="escenas" style="margin-top:8px"></div>
          <div class="fila" style="margin-top:10px"><button class="mini" id="gAgregar">+ Agregar escena</button>${!S.guion ? `<button class="mini" id="gVacio">Empezar a mano</button>` : ""}</div>
          ${S.guion?.fuentes?.length ? `<label>Fuentes del guion</label><div class="estado">${S.guion.fuentes.map((f) => `· ${h(f.dato)} — <a href="${h(f.url)}" target="_blank" style="color:var(--t2)">${h(f.url)}</a>`).join("<br>")}</div>` : ""}
        </div></section>

      <section class="paso">${pasoCab(2, "voz", est?.fondo ? "Voz y fondo" : "Voz", `<button class="btn peq ${p.estado.voz !== "listo" && p.estado.guion === "listo" ? "primario" : ""}" id="vHacer" ${p.estado.guion !== "listo" || S.sucio || ocupado("voz") ? "disabled" : ""}>${p.tieneVoz ? "Rehacer voz" : "Generar voz"}</button>`)}
        <div class="cont">
          <div class="fila" style="margin-bottom:10px">
            ${est?.vozOpcional ? `<div class="seg" id="vModo"><button data-v="si" class="${p.conVoz !== false ? "on" : ""}">Con voz</button><button data-v="no" class="${p.conVoz === false ? "on" : ""}">Solo música</button></div>` : ""}
            ${p.conVoz !== false ? `<input id="vId" placeholder="ID de voz de ElevenLabs para este video (opcional)" value="${h(p.vozId || "")}" style="max-width:380px">` : ""}
            ${p.conVoz !== false && S.info.voz ? `<button class="mini" id="vTodos" title="Guarda el ID de voz de arriba como la voz de todos los videos de este estilo">Usar esta voz en todos los de ${h(est?.nombre || "este estilo")}</button>` : ""}
            ${p.conVoz !== false && S.info.voz ? `<select id="vModelo" title="Modelo de voz para los videos de este estilo" style="max-width:340px"><option>Modelo de voz…</option></select><button class="mini" id="vComparar" title="Genera el mismo párrafo con cada modelo para oírlos y ver cuánto cuesta cada uno">Comparar modelos</button>` : ""}
          </div>
          <div id="vComparacion"></div>
          ${p.conVoz !== false && S.info.voz ? `<details style="margin:6px 0"><summary class="estado">Pronunciación (palabras que la voz lee mal)</summary><div class="estado" style="margin:4px 0">Una por renglón: <code>escrita = como se dice</code>. Los subtítulos siguen mostrando la escrita. Vale para todos los videos; luego usa 🎙 en la escena para rehacer solo esa.</div><textarea id="vPron" rows="3" style="width:100%;font:13px ui-monospace,monospace" placeholder="SRYLED = Ese-erre-i-led"></textarea><button class="mini" id="vPronG">Guardar pronunciación</button></details>` : ""}
          ${p.conVoz !== false && !S.info.voz ? `<div class="nota">Sin llave de ElevenLabs se genera una <b>voz de prueba muda</b> con tiempos estimados, para ensayar el video. Pon <code>ELEVENLABS_API_KEY</code> y <code>ELEVENLABS_VOICE_ID</code> en el <code>.env</code> para la voz real.${est?.vozSugerida ? "<br>Voz sugerida: " + h(est.vozSugerida) : ""}</div>` : ""}
          <div class="barra oculto" id="bar-voz"><div></div></div>
          ${p.tieneVoz ? `<div style="margin:6px 0 4px"><b>Voz</b></div><audio id="vAudio" controls src="/proyectos/${h(p.id)}/voz.mp3?v=${Date.now()}" style="width:100%"></audio><div class="estado">${p.tiempos ? `${p.tiempos.duracion.toFixed(1)} s${p.tiempos.sinVoz ? " · sin voz, solo música" : p.tiempos.prueba ? " · voz de prueba" : ""}` : ""}</div>` : `<div class="estado">Primero el guion.</div>`}
          ${est?.fondo ? panelFondo(p) : ""}
          ${est?.preparar === "historia" ? panelClips(p) : ""}
          ${est?.preparar === "corporativo" ? panelMaterial(p) : ""}
          ${est?.wan || est?.preparar === "corporativo" ? `<div id="wanPanel" class="card" style="margin:8px 0;padding:12px"><span class="estado">Cargando Wan…</span></div>` : ""}
          ${est?.preparar === "corporativo" && JSON.stringify(p.guion?.escenas || []).includes('"tresd"') ? `<div id="tresdPanel" class="card" style="margin:8px 0;padding:12px"><span class="estado">Cargando planos 3D…</span></div>` : ""}
        </div></section>

      <section class="paso">${pasoCab(3, "render", "Vista previa y video", `<button class="btn peq" id="rTodo" title="${est?.anuncios ? "Imágenes con APIMart (las que falten) y luego todas las medidas" : "Hace la voz y luego el video, sin esperar"}" ${p.estado.guion !== "listo" || S.sucio || ocupado("voz") || ocupado("render") ? "disabled" : ""}>${est?.anuncios ? "Hacer todo" : "Voz + video"}</button><button class="btn peq ${p.estado.voz === "listo" ? "primario" : ""}" id="rHacer" ${(est?.anuncios && p.opciones?.tipo !== "video" && p.opciones?.plantilla !== "avatar" ? p.estado.guion !== "listo" : p.estado.voz !== "listo") || ocupado("render") || ocupado("fondo") ? "disabled" : ""}>${est?.anuncios ? (p.opciones?.tipo === "video" || p.opciones?.plantilla === "avatar" ? "Sacar videos (todas las medidas)" : "Sacar imágenes (todas las medidas)") : p.tieneFinal ? "Volver a sacar el video" : "Sacar el video"}</button>`)}
        <div class="cont">
          <div class="vista">
            <div>
              <div class="pantalla" id="pantalla"></div>
              <div class="controles"><button class="btn peq" id="play">▶</button><input type="range" id="scrub" min="0" max="1000" value="0" style="width:100%"><span class="estado" id="reloj" style="min-width:86px;text-align:right">0:00</span></div>
              <div class="estado">La vista previa es en vivo (sin música ni efectos). ${S.sucio ? "Guarda el guion para ver los cambios." : ""}</div>
            </div>
            <div>
              <div class="barra oculto" id="bar-render"><div></div></div>
              ${est?.anuncios ? galeriaAnuncios(p) : ""}
              ${p.tieneFinal ? `
                <video controls src="/proyectos/${h(p.id)}/final.mp4?v=${Date.now()}"></video>
                <div class="fila" style="margin:10px 0"><a class="btn peq" href="/proyectos/${h(p.id)}/final.mp4" download="${h(p.id)}.mp4">Descargar video</a><a class="btn peq" href="/proyectos/${h(p.id)}/portada.jpg" download="${h(p.id)}.jpg">Portada</a></div>
                <div class="estado">También queda guardado en la carpeta <b>listos</b>.</div>
                ${p.guion?.escenas?.filter((e) => e.capitulo).length > 1 ? panelCortes(p) : ""}`
              : `<div class="estado">Cuando tengas la voz, revisa la vista previa y pulsa "Sacar el video".</div>`}
              ${p.tieneFinal ? panelRevision(p) : ""}
              ${est?.miniaturas && p.guion?.escenas?.length ? panelMiniaturas(p) : ""}
              ${est?.imagenesPost && p.guion?.escenas?.length ? panelImagenes(p) : ""}
            </div>
          </div>
        </div></section>
      ${est?.musicaIA ? panelMusica(p, est) : ""}
      ${p.tieneFinal ? panelCopys() : ""}
    </div>`;

  pintarEscenas();
  // eventos
  $("#pTitulo").onchange = async (e) => { await api(`/api/proyectos/${p.id}`, "PATCH", { titulo: e.target.value }); S.proyectos = await api("/api/proyectos"); pintarLista(); };
  for (const b of document.querySelectorAll("#pFormato button")) b.onclick = async () => { await api(`/api/proyectos/${p.id}`, "PATCH", { formato: b.dataset.v }); abrir(p.id, { mantener: true }); };
  $("#gIA").onclick = async () => {
    if (S.sucio && !confirm("La IA va a reescribir el guion y perderás tus cambios sin guardar. ¿Seguir?")) return;
    S.sucio = false;
    await api(`/api/proyectos/${p.id}/guion`, "POST", { cambios: $("#gCambios")?.value || "" }).catch((e) => avisar(e.message, true));
  };
  $("#gPedido").onclick = async () => {
    const r = await api(`/api/proyectos/${p.id}/pedido-guion`, "POST", { cambios: $("#gCambios")?.value || "", conActual: !!$("#gConActual")?.checked });
    try { await navigator.clipboard.writeText(r.texto); avisar("Pedido copiado. Pégalo en Claude (app o claude.ai)."); }
    catch { $("#gPegado").value = r.texto; $("#gPegado").select(); avisar("No pude copiar solo: selecciona el texto del cuadro y cópialo.", true); }
  };
  $("#gUsarPegado").onclick = async () => {
    const t = $("#gPegado").value.trim(); if (!t) return avisar("Pega primero la respuesta de Claude.", true);
    try { await api(`/api/proyectos/${p.id}/guion-pegado`, "POST", { texto: t }); S.sucio = false; avisar("Guion listo."); abrir(p.id); }
    catch (e) { avisar(e.message, true); }
  };
  $("#gAgregar").onclick = () => { S.guion = S.guion || { titulo: p.titulo, escenas: [] }; S.guion.escenas.push({ tipo: "narracion", texto: "", visual: est?.visuales?.[0] || "" }); marcarSucio(); };
  if ($("#gVacio")) $("#gVacio").onclick = () => { S.guion = { titulo: p.titulo, escenas: [{ tipo: "gancho", texto: "", visual: "oscuridad" }] }; marcarSucio(); };
  if ($("#gGuardar")) $("#gGuardar").onclick = guardarGuion;
  for (const sel of document.querySelectorAll("[data-pop]")) sel.onchange = async () => { await api(`/api/proyectos/${p.id}`, "PATCH", { opciones: { [sel.dataset.pop]: sel.value } }); abrir(p.id, { mantener: true }); };
  for (const b of document.querySelectorAll("#vModo button")) b.onclick = async () => { await api(`/api/proyectos/${p.id}`, "PATCH", { conVoz: b.dataset.v === "si" }); abrir(p.id, { mantener: true }); };
  if ($("#vTodos")) $("#vTodos").onclick = async () => { const v = $("#vId").value.trim(); if (!v) return avisar("Pega primero el ID de la voz (ElevenLabs → Voices → ⋯ → Copy voice ID).", true); await api("/api/ajustes", "PUT", { vozPorEstilo: { [p.estilo]: v } }); avisar(`Listo: los videos de ${est?.nombre} usarán esa voz.`); };
  if ($("#vModelo")) api("/api/ajustes").then((a) => {
    if ($("#vId") && !$("#vId").value && a.vozPorEstilo?.[p.estilo]) $("#vId").placeholder = `Voz del estilo: ${a.vozPorEstilo[p.estilo]} (pon otra solo para este video)`;
    const actual = a.modeloPorEstilo?.[p.estilo] || a.modeloVoz || String(a.modeloVozEnv).replace(/^eleven_multilingual_v(3|4)$/, "eleven_v$1");
    $("#vModelo").innerHTML = Object.entries(a.modelosVoz).map(([k, n]) => `<option value="${h(k)}" ${k === actual ? "selected" : ""}>Voz: ${h(n)}</option>`).join("");
    $("#vModelo").onchange = async () => { await api("/api/ajustes", "PUT", { modeloPorEstilo: { [p.estilo]: $("#vModelo").value } }); avisar(`Modelo de voz guardado para ${est?.nombre || "este estilo"}. Dale "Rehacer voz" para oírlo.`); };
  });
  if ($("#rMejorar")) $("#rMejorar").onclick = () => { const k = $("#rMejorar").dataset.k.split(","); api(`/api/proyectos/${p.id}/mejorar`, "POST", { brillo: k.includes("brillo"), volumen: k.includes("volumen"), recordar: $("#rRecordar")?.checked }).then(() => avisar("Aplicando mejoras… sale en la barra de la fila.")).catch((e) => avisar(e.message, true)); };
  if ($("#rRevisar")) $("#rRevisar").onclick = () => api(`/api/proyectos/${p.id}/revisar`, "POST", {}).then(() => avisar("Revisando… sale en la barra de la fila.")).catch((e) => avisar(e.message, true));
  if ($("#ghlImgCaja")) pintarGHLImagenes(p);
  if ($("#iReescribir")) $("#iReescribir").onclick = () => api(`/api/proyectos/${p.id}/imagenes`, "POST", { soloTexto: true }).then(() => avisar("Escribiendo descripciones… sale en la barra de la fila.")).catch((e) => avisar(e.message, true));
  if ($("#iSacar")) $("#iSacar").onclick = () => api(`/api/proyectos/${p.id}/imagenes`, "POST", {}).then(() => avisar("Sacando imágenes… sale en la barra de la fila.")).catch((e) => avisar(e.message, true));
  if ($("#iTexto")) $("#iTexto").onclick = async () => { const t = await (await fetch(`/proyectos/${p.id}/imagenes/texto.txt?v=${Date.now()}`)).text(); try { await navigator.clipboard.writeText(t); avisar("Texto copiado."); } catch { prompt("Copia el texto:", t); } };
  for (const b of document.querySelectorAll("[data-copiaimg]")) b.onclick = async () => { const c = p.imagenesPost?.copy || {}; const t = `${c[b.dataset.copiaimg] || ""}${c.hashtags?.length ? "\n\n" + c.hashtags.join(" ") : ""}`; try { await navigator.clipboard.writeText(t); avisar("Copy copiado."); } catch { prompt("Copia el texto:", t); } };
  if ($("#wanPanel")) pintarWan(p);
  if ($("#tresdPanel")) pintarTresd(p);
  if ($("#matSubir")) $("#matSubir").onclick = () => subir(p.id, "material", "video/*,image/*");
  for (const b of document.querySelectorAll("[data-quitarmat]")) b.onclick = async () => { if (!confirm(`¿Quitar ${b.dataset.quitarmat} del material?`)) return; await fetch(`/api/proyectos/${p.id}/archivo?tipo=material&nombre=${encodeURIComponent(b.dataset.quitarmat)}`, { method: "DELETE" }); abrir(p.id, { mantener: true }); };
  if ($("#mSubirMini")) $("#mSubirMini").onclick = () => subir(p.id, "miniatura", "image/jpeg,image/png,image/webp");
  if ($("#mCrear")) $("#mCrear").onclick = () => api(`/api/proyectos/${p.id}/miniatura`, "POST", { ia: $("#mIA").checked }).then(() => avisar("Creando miniaturas… sale en la barra de la fila.")).catch((e) => avisar(e.message, true));
  // los prompts se piden al abrir, para copiar en el mismo toque (en el celular, sin https, copiar después de esperar falla)
  const mPrompts = {};
  if (document.querySelector("[data-mprompt]")) api(`/api/proyectos/${p.id}/miniatura`).then((m) => { for (const o of m?.opciones || []) mPrompts[o.letra] = o.prompt || ""; }).catch(() => {});
  for (const b of document.querySelectorAll("[data-mprompt]")) b.onclick = () => {
    const t = mPrompts[b.dataset.mprompt];
    if (!t) return avisar("Todavía no llega el prompt (o esta miniatura es vieja: rehazla). Intenta otra vez en un segundo.", true);
    copiarTexto(t, "Prompt copiado. Pégalo en tu generador de imágenes (16:9).");
  };
  for (const b of document.querySelectorAll("[data-musar]")) b.onclick = () => api(`/api/proyectos/${p.id}/miniatura`, "POST", { usar: b.dataset.musar }).then(() => { avisar(`Miniatura ${b.dataset.musar} elegida: ya está en la carpeta listos.`); abrir(p.id, { mantener: true }); }).catch((e) => avisar(e.message, true));
  if ($("#cCortar")) $("#cCortar").onclick = () => api(`/api/proyectos/${p.id}/capitulos`, "POST", { reels: $("#cCortarReels").checked }).then(() => avisar("Cortando por capítulos… sale en la barra de la fila.")).catch((e) => avisar(e.message, true));
  for (const b of document.querySelectorAll("[data-copiacap]")) b.onclick = async () => {
    const t = await (await fetch(`/proyectos/${p.id}/capitulos/${b.dataset.copiacap}?v=${Date.now()}`)).text();
    try { await navigator.clipboard.writeText(t); avisar("Texto copiado."); } catch { prompt("Copia el texto:", t); }
  };
  if ($("#vComparar")) {
    const pintar = (r) => {
      if (!r?.modelos?.length) return;
      $("#vComparacion").innerHTML = `<div class="nota"><b>Mismo texto con cada modelo</b> (${r.modelos[0].letras} letras). Un video de 30 min son unas 30 mil letras.
        ${r.modelos.map((x) => `<div style="margin-top:8px"><b>${h(x.nombre)}</b>${x.error ? ` · <span style="opacity:.7">${h(x.error)}</span>` : `<br><audio controls preload="none" src="${h(x.archivo)}?v=${Date.now()}" style="width:100%;max-width:380px"></audio><br>${h(x.costo)} · video de 30 min: ${h(x.video30)} · subtítulos ${h(x.tiempos)}`}</div>`).join("")}</div>`;
    };
    api("/api/voces/comparar").then(pintar).catch(() => {});
    $("#vComparar").onclick = async () => {
      const b = $("#vComparar"); b.disabled = true; b.textContent = "Generando…";
      try { pintar(await api("/api/voces/comparar", "POST", { vozId: $("#vId")?.value.trim() || p.vozId || "", estiloId: p.estilo })); avisar("Listo: dale play a cada una."); }
      catch (e) { avisar(e.message, true); }
      b.disabled = false; b.textContent = "Comparar modelos";
    };
  }
  if ($("#vId")) $("#vId").onchange = (e) => api(`/api/proyectos/${p.id}`, "PATCH", { vozId: e.target.value.trim() });
  if ($("#flowCopiar")) {
    $("#flowCopiar").onclick = () => navigator.clipboard.writeText($("#flowPrompt").value).then(() => avisar("Prompt copiado. Pégalo en Flow en formato 9:16."));
    $("#flowPrompt").onchange = (e) => api(`/api/proyectos/${p.id}`, "PATCH", { flowPrompt: e.target.value });
    $("#flowGenerar").onclick = () => { if (confirm("Esto gasta créditos de tu cuenta de Flow y usa automatización no oficial (bajo tu riesgo). ¿Seguir?")) api(`/api/proyectos/${p.id}/flow`, "POST", { prompt: $("#flowPrompt").value, maxCreditos: $("#flowMax").value }).catch((e) => avisar(e.message, true)); };
  }
  if ($("#fBuscar")) {
    $("#fOtro").onclick = () => api(`/api/proyectos/${p.id}/fondo`, "POST", { buscar: $("#fBuscar").value.trim() }).catch((e) => avisar(e.message, true));
    $("#fSubir").onclick = () => subir(p.id, "fondo", "video/*,image/*");
    $("#mSubir").onclick = () => subir(p.id, "musica", "audio/*");
    for (const b of document.querySelectorAll("[data-quitar]")) b.onclick = async () => { await api(`/api/proyectos/${p.id}/archivo?tipo=${b.dataset.quitar}`, "DELETE"); abrir(p.id, { mantener: true }); };
  }
  if ($("#vPron")) {
    api("/api/voz/pronunciacion").then((d) => { $("#vPron").value = Object.entries(d.diccionario).map(([k, v]) => `${k} = ${v}`).join("\n"); });
    $("#vPronG").onclick = async () => {
      const dic = Object.fromEntries($("#vPron").value.split("\n").map((l) => l.split("=").map((x) => x.trim())).filter((x) => x.length === 2 && x[0] && x[1]));
      try { await api("/api/voz/pronunciacion", "PUT", { diccionario: dic }); avisar("Pronunciación guardada. Usa 🎙 en la escena que la dice para rehacer solo esa."); } catch (e) { avisar(e.message, true); }
    };
  }
  $("#vHacer").onclick = () => api(`/api/proyectos/${p.id}/voz`, "POST").catch((e) => avisar(e.message, true));
  eventoEnviarVPS(p);
  if (est?.preparar === "historia") eventosClips(p);
  if ($("#muGenerar")) eventosMusica(p, est);
  $("#rTodo").onclick = () => api(`/api/proyectos/${p.id}/todo`, "POST").catch((e) => avisar(e.message, true));
  $("#rHacer").onclick = () => api(`/api/proyectos/${p.id}/render`, "POST").catch((e) => avisar(e.message, true));
  if (p.tieneFinal) cargarCopys(p);
  for (const k of Object.keys(PASOS)) if (S.progreso[p.id]?.[k]) mostrarProgreso(k, S.progreso[p.id][k]);
  if (p.guion) montarVista();
}

// ---------- motion graphics ----------
const MARCA_LEVANIA = "Levania: rosa #C4837A, salvia #8FA58A, crema #F6EEE4, tinta #3D3230. Tipografías Cormorant Garamond (títulos) y Jost (texto). Logo en proyectos/<id>/motion/media si lo subo.";
function pintarMotion(p, est, ocupado) {
  const b = p.motion || {}, me = p.motionEstado || {}, cat = est.catalogo || [];
  const sel = b.estiloMotion || "";
  const familias = [...new Set(cat.map((c) => c.familia))];
  const cmd = "haz los pendientes";
  $("#main").innerHTML = `
    <div class="fila" style="justify-content:space-between">
      <div style="flex:1;min-width:260px"><input id="pTitulo" value="${h(p.titulo)}" style="font-size:20px;font-weight:700;background:none;border-color:transparent;padding-left:0"></div>
      <div class="seg" id="pFormato">${(est.formatos || ["9:16"]).map((k) => `<button data-v="${k}" class="${p.formato === k ? "on" : ""}">${k}</button>`).join("")}</div>
    </div>
    <p class="sub">${h(est.nombre)} · <span style="opacity:.7">${h(p.idea)}</span></p>
    ${panelInspiracion(p)}
    <div class="pasos">
      <section class="paso">${pasoCab(1, "guion", "Estilo y brief", `<button class="btn primario peq" id="mGuardar">Guardar brief</button>`)}
        <div class="cont">
          <label>Elige el estilo (pasa el mouse para verlo moverse)</label>
          ${familias.map((fa) => `<div class="estado" style="margin:12px 0 6px;text-transform:uppercase;letter-spacing:1px;font-size:11px">${h(fa)}</div>
            <div class="grid" style="grid-template-columns:repeat(auto-fill,minmax(210px,1fr))">${cat.filter((c) => c.familia === fa).map((c) => `
              <div class="card estilo mot ${c.id === sel ? "sel" : ""}" data-mot="${h(c.id)}" style="padding:10px;${c.id === sel ? "border-color:var(--a);box-shadow:0 0 0 2px var(--a) inset" : ""}">
                <video src="/motion/galeria/videos/${h(c.id)}.mp4" poster="/motion/galeria/portadas/${h(c.id)}.jpg" muted loop playsinline preload="none" style="width:100%;border-radius:8px;max-height:130px;object-fit:cover;background:#000"></video>
                <h3 style="font-size:14px;margin:8px 0 4px;padding-right:0">${h(c.nombre)}</h3><p style="font-size:12.5px">${h(c.que)}</p>
              </div>`).join("")}</div>`).join("")}
          <div class="fila" style="align-items:flex-start;margin-top:14px">
            <div style="flex:1;min-width:260px">
              <label>¿Para qué es?</label>
              <select id="mPara">${["Reels / TikTok", "Anuncio", "Intro de YouTube", "Explicación de un dato", "Lanzamiento de producto", "Vinheta / marca"].map((o) => `<option ${b.para === o ? "selected" : ""}>${o}</option>`).join("")}</select>
              <div class="fila"><div><label>Segundos</label><input id="mSeg" type="number" min="4" max="90" value="${h(b.segundos || cat.find((c) => c.id === sel)?.seg || 12)}" style="width:110px"></div>
                <div><label>Loop</label><label style="display:flex;gap:6px;align-items:center;color:var(--t)"><input id="mLoop" type="checkbox" style="width:auto" ${b.loop ? "checked" : ""}> termina como empieza</label></div></div>
              <label>Medios</label>
              <select id="mMedios">${["ninguno, solo gráfico", "mis fotos o clips (los pongo en proyectos/" + p.id + "/motion/media)", "un clip de Google Flow (con aprobación)"].map((o) => `<option ${b.medios === o ? "selected" : ""}>${h(o)}</option>`).join("")}</select>
            </div>
            <div style="flex:1;min-width:260px">
              <label>Texto en pantalla (opcional; si no, Claude lo escribe del tema)</label>
              <textarea id="mTextos" placeholder="Las palabras exactas, una idea por línea">${h(b.textos || "")}</textarea>
              <label>Marca: colores, fuentes, logo <button class="mini" id="mLevania" style="margin-left:6px">Usar Levania</button></label>
              <textarea id="mMarca" placeholder="Vacío = las del estilo">${h(b.marca || "")}</textarea>
              <label>Narración · voz en off (una línea por escena; vacío = sin voz)</label>
              <textarea id="mNarracion" placeholder="Lo que dice la voz en cada escena">${h(b.narracion || "")}</textarea>
              ${b.narracion ? `<div class="fila" style="margin:4px 0 8px">${S.info.voz ? `<button class="btn peq" id="mVoz">${p.motionVoz ? "Rehacer la voz" : "Hacer la voz"}</button>` : `<span class="estado">Pon tu llave de ElevenLabs para la voz.</span>`}${p.motionVoz ? `<audio controls src="/proyectos/${h(p.id)}/voz.mp3?v=${Date.now()}" style="flex:1;min-width:180px"></audio><span class="estado">${p.motionVoz.duracion.toFixed(1)} s</span>` : ""}</div>
                <div class="estado">Haz la voz <b>antes</b> de que Claude Code construya: así anima cada escena al ritmo de lo que se dice.</div>` : ""}
              <label>Notas para Claude</label><textarea id="mNotas" style="min-height:44px">${h(b.notas || "")}</textarea>
            </div>
          </div>
        </div></section>

      <section class="paso">${pasoCab(2, "voz", "Construir con Claude Code")}
        <div class="cont">
          ${!me.brief ? `<div class="estado">Primero elige el estilo y guarda el brief.</div>` : `
          ${b.narracion?.trim() && !p.motionVoz ? `<p class="estado" style="margin-top:0;color:var(--am)"><b>Primero la voz:</b> dale "Hacer la voz" en el brief (arriba). Cuando esté, pídele a Claude Code los pendientes.</p>` : `<p class="estado" style="margin-top:0">${p.motionVoz ? "<b style='color:var(--ok)'>✓ La voz ya está.</b> " : ""}Ya puede construirse. Abre <b>Claude Code</b> en la carpeta de la fábrica en tu laptop y escríbele:</p>`}
          <div class="fila"><code style="background:var(--f);border:1px solid var(--b);padding:8px 12px;border-radius:8px">${h(cmd)}</code><button class="btn peq" id="mCopiar">Copiar</button></div>
          <p class="estado">Te va a enseñar tarjetas y fotogramas para aprobar antes de renderizar. ${me.construido ? "<b style='color:var(--ok)'>✓ Ya está construido.</b>" : "Todavía no está construido."}</p>
          ${me.frames?.length ? `<div class="fila">${me.frames.slice(0, 6).map((f) => `<img src="/${h(f)}" style="height:140px;border-radius:8px;border:1px solid var(--b)">`).join("")}</div>` : ""}`}
        </div></section>

      <section class="paso">${pasoCab(3, "render", "Video", `<button class="btn peq ${me.construido ? "primario" : ""}" id="rHacer" ${!me.construido || ocupado("render") ? "disabled" : ""}>${p.tieneFinal ? "Volver a renderizar" : "Renderizar"}</button>`)}
        <div class="cont">
          <div class="barra oculto" id="bar-render"><div></div></div>
          ${p.tieneFinal ? `<video controls src="/proyectos/${h(p.id)}/final.mp4?v=${Date.now()}" style="max-height:520px"></video>
            <div class="fila" style="margin:10px 0"><a class="btn peq" href="/proyectos/${h(p.id)}/final.mp4" download="${h(p.id)}.mp4">Descargar video</a><button class="btn peq" id="mMezclar" title="Le pone la voz y la música (tuya, de ElevenLabs o de tu biblioteca) sin volver a renderizar">Poner audio (voz + música)</button></div>`
          : `<div class="estado">Cuando Claude Code termine, renderiza aquí (o él mismo te lo deja listo).</div>`}
        </div></section>
      ${est?.musicaIA ? panelMusica(p, est) : ""}
      ${p.tieneFinal ? panelCopys() : ""}
    </div>`;

  for (const v of document.querySelectorAll(".mot video")) { const c = v.closest(".mot"); c.onmouseenter = () => v.play().catch(() => {}); c.onmouseleave = () => { v.pause(); }; }
  let elegido = sel;
  for (const c of document.querySelectorAll("[data-mot]")) c.onclick = () => {
    elegido = c.dataset.mot;
    for (const x of document.querySelectorAll("[data-mot]")) { const on = x.dataset.mot === elegido; x.style.borderColor = on ? "var(--a)" : ""; x.style.boxShadow = on ? "0 0 0 2px var(--a) inset" : ""; }
    const s = cat.find((x) => x.id === elegido); if (s && !b.segundos) $("#mSeg").value = Math.round(s.seg);
  };
  $("#mLevania").onclick = () => ($("#mMarca").value = MARCA_LEVANIA.replace("<id>", p.id));
  $("#mGuardar").onclick = async () => {
    if (!elegido) return avisar("Elige un estilo de la galería.", true);
    await api(`/api/proyectos/${p.id}/brief`, "PUT", { estiloMotion: elegido, formato: p.formato, para: $("#mPara").value, segundos: Number($("#mSeg").value),
      loop: $("#mLoop").checked, textos: $("#mTextos").value, narracion: $("#mNarracion").value, marca: $("#mMarca").value, medios: $("#mMedios").value, notas: $("#mNotas").value });
    avisar("Brief guardado."); S.proyectos = await api("/api/proyectos"); abrir(p.id, { mantener: true });
  };
  if ($("#mCopiar")) $("#mCopiar").onclick = () => navigator.clipboard.writeText(cmd).then(() => avisar("Copiado. Pégalo en Claude Code."));
  $("#rHacer").onclick = () => api(`/api/proyectos/${p.id}/render`, "POST").catch((e) => avisar(e.message, true));
  $("#pTitulo").onchange = async (e) => { await api(`/api/proyectos/${p.id}`, "PATCH", { titulo: e.target.value }); S.proyectos = await api("/api/proyectos"); pintarLista(); };
  for (const bt of document.querySelectorAll("#pFormato button")) bt.onclick = async () => { await api(`/api/proyectos/${p.id}`, "PATCH", { formato: bt.dataset.v }); abrir(p.id, { mantener: true }); };
  if (S.progreso[p.id]?.render) mostrarProgreso("render", S.progreso[p.id].render);
  if ($("#muGenerar")) eventosMusica(p, est);
  if (p.tieneFinal) cargarCopys(p);
  if ($("#mMezclar")) $("#mMezclar").onclick = () => api(`/api/proyectos/${p.id}/remezclar`, "POST").then(() => avisar("Mezclando el audio…")).catch((e) => avisar(e.message, true));
  if ($("#mVoz")) $("#mVoz").onclick = async () => { await $("#mGuardar")?.onclick?.(); api(`/api/proyectos/${p.id}/voz-motion`, "POST").then(() => avisar("Haciendo la voz…")).catch((e) => avisar(e.message, true)); };
}

// ---------- copy para publicar (GoHighLevel) ----------
const REDES_COPY = [["instagram", "Instagram"], ["facebook", "Facebook"], ["tiktok", "TikTok"]];
function panelCopys() {
  return `<section class="paso"><div class="cab"><div class="num listo">✎</div><div><h2>Copy para publicar</h2><div class="estado" id="cpEstado">Para pegar en GoHighLevel (Social Planner): un texto por red</div></div>
      <div class="der"><button class="btn peq" id="cpIA" ${S.info.ia ? "" : "disabled title='Falta la llave de Gemini'"}>Mejorar con IA</button><button class="btn peq" id="cpGuardar">Guardar cambios</button><button class="mini" id="cpReset" title="Volver al texto armado con el guion">Restablecer</button></div></div>
    <div class="cont"><div class="grid" style="grid-template-columns:repeat(auto-fit,minmax(280px,1fr))">
      ${REDES_COPY.map(([k, n]) => `<div><div class="fila" style="justify-content:space-between"><label>${n}</label><button class="mini" data-cpcopiar="${k}">Copiar</button></div><textarea id="cp-${k}" style="min-height:170px;font-size:13.5px"></textarea><div class="estado" id="cpn-${k}"></div></div>`).join("")}
      <div><div class="fila" style="justify-content:space-between"><label>YouTube Shorts · título</label><button class="mini" data-cpcopiar="yt-titulo">Copiar</button></div><input id="cp-yt-titulo">
        <div class="fila" style="justify-content:space-between;margin-top:6px"><label>YouTube · descripción</label><button class="mini" data-cpcopiar="yt-desc">Copiar</button></div><textarea id="cp-yt-desc" style="min-height:110px;font-size:13.5px"></textarea></div>
      <div style="grid-column:1/-1;border-top:1px dashed var(--b);padding-top:12px" id="ghlCaja"></div>
    </div></div></section>`;
}
async function cargarCopys(p) {
  if (!$("#cp-instagram")) return;
  const poner = (c) => {
    for (const [k] of REDES_COPY) $("#cp-" + k).value = c[k] || "";
    $("#cp-yt-titulo").value = c.youtube?.titulo || ""; $("#cp-yt-desc").value = c.youtube?.descripcion || "";
    $("#cpEstado").textContent = c.hecho === "ia" ? "Escrito con IA (revísalo antes de publicar)" : c.editado ? "Editado por ti" : "Armado con el guion: dale \"Mejorar con IA\" para uno por red";
    contar();
  };
  const contar = () => { const lim = { instagram: 2200, facebook: 63206, tiktok: 2200 }; for (const [k] of REDES_COPY) { const n = $("#cp-" + k).value.length; $("#cpn-" + k).textContent = `${n} caracteres${n > lim[k] ? " · demasiado largo" : ""}`; } };
  const leerForm = () => ({ ...Object.fromEntries(REDES_COPY.map(([k]) => [k, $("#cp-" + k).value])), youtube: { titulo: $("#cp-yt-titulo").value, descripcion: $("#cp-yt-desc").value } });
  poner(await api(`/api/proyectos/${p.id}/copys`));
  for (const [k] of REDES_COPY) $("#cp-" + k).oninput = contar;
  for (const b of document.querySelectorAll("[data-cpcopiar]")) b.onclick = () => navigator.clipboard.writeText($("#cp-" + b.dataset.cpcopiar).value).then(() => avisar("Copiado. Pégalo en GHL."));
  $("#cpGuardar").onclick = async () => { poner(await api(`/api/proyectos/${p.id}/copys`, "PUT", leerForm())); avisar("Copy guardado."); };
  $("#cpReset").onclick = async () => { if (confirm("¿Volver al texto armado con el guion? Se pierden tus cambios.")) poner(await api(`/api/proyectos/${p.id}/copys`, "DELETE")); };
  pintarGHL(p, leerForm, async () => { await api(`/api/proyectos/${p.id}/copys`, "PUT", leerForm()); });
  $("#cpIA").onclick = async () => { $("#cpIA").disabled = true; $("#cpIA").textContent = "Escribiendo…"; try { poner(await api(`/api/proyectos/${p.id}/copys`, "POST")); } catch (e) { avisar(e.message, true); } $("#cpIA").disabled = false; $("#cpIA").textContent = "Mejorar con IA"; };
}

async function pintarGHL(p, leerForm, guardarAntes, forzar = false) {
  const caja = $("#ghlCaja"); if (!caja) return;
  const prog = (p.ghl?.programados || []).slice(-6).reverse();
  const hechos = prog.length ? `<div class="estado" style="margin-top:6px">Ya programado: ${prog.map((x) => `${h(x.plataforma)} · ${new Date(x.fecha).toLocaleString("es-MX", { dateStyle: "short", timeStyle: "short" })}`).join(" | ")}</div>` : "";
  // marca con su propia subcuenta de GHL (GHL_TOKEN_<MARCA> en el .env, p. ej. Trauma): sus cuentas salen de ahí y solo esa marca
  const pm = String(p.nicho || "").toLowerCase(), propia = (S.info.ghlMarcas || []).includes(pm);
  if (!S.info.ghl && !propia) { caja.innerHTML = `<b>Programar en GoHighLevel</b><div class="estado">Para programarlo desde aquí, pon <code>GHL_TOKEN</code> y <code>GHL_LOCATION_ID</code> en el .env (cómo sacarlos: .env.example) y reinicia la fábrica. Mientras, copia y pega cada texto en el Social Planner.</div>${hechos}`; return; }
  caja.innerHTML = `<b>Programar en GoHighLevel</b> <span class="estado" id="ghlEst">cargando tus cuentas…</span>${hechos}`;
  const qs = [forzar ? "forzar=1" : "", propia ? `marca=${encodeURIComponent(pm)}` : ""].filter(Boolean).join("&");
  let cs; try { cs = await api("/api/ghl/cuentas" + (qs ? "?" + qs : "")); } catch (e) { $("#ghlEst").textContent = e.message; return; }
  // marcas: cada cuenta pertenece a una marca. Por nombre: la que diga "monarca" es de Monarca; las demás, de Levania.
  // Se puede cambiar con "Asignar marcas" (queda guardado en este navegador).
  const MARCAS = propia ? { [pm]: pm[0].toUpperCase() + pm.slice(1) + " (su cuenta de GHL)" } : { levania: "Levania", monarca: "Monarca" };
  const asignadas = JSON.parse(localStorage.getItem("ghlMarcaDe") || "{}");
  const marcaDe = (a) => (propia ? pm : asignadas[a.id] || (/monarca/i.test(a.nombre) ? "monarca" : "levania"));
  const porDefecto = propia ? pm : p.estilo === "reflexion-estatuas" || /monarca/i.test(`${p.canal || ""} ${p.nicho || ""}`) ? "monarca" : "levania";
  // hora sugerida: el siguiente hueco libre (Shorts 13:00 y 19:00, día tras día; el largo, su hueco semanal). Se puede cambiar.
  let manana = new Date(Date.now() + 864e5); manana.setHours(19, 0, 0, 0);
  try { const hz = await api(`/api/proyectos/${encodeURIComponent(p.id)}/horario`); if (hz?.fecha) manana = new Date(hz.fecha); } catch {}
  const local = (d) => new Date(d.getTime() - d.getTimezoneOffset() * 6e4).toISOString().slice(0, 16);
  caja.innerHTML = `<b>Programar en GoHighLevel</b> <span class="estado">un post por red, cada uno con su texto de arriba</span> <button class="mini" id="ghlRecargar" title="Vuelve a pedir a GHL las cuentas conectadas (si acabas de conectar una)">Actualizar cuentas</button>${hechos}
    <div class="fila" style="margin:8px 0;align-items:center"><label class="estado">Marca</label><select id="ghlMarca" style="width:auto">${Object.entries(MARCAS).map(([k, n]) => `<option value="${k}" ${k === porDefecto ? "selected" : ""}>${n}</option>`).join("")}</select>
      <button class="mini" id="ghlAsignar" title="Cambia a qué marca pertenece cada cuenta">Asignar marcas</button></div>
    <div class="fila" id="ghlLista" style="margin:8px 0;flex-wrap:wrap"></div>
    <div class="fila"><label class="estado">Cuándo</label><input type="datetime-local" id="ghlFecha" value="${local(manana)}" style="width:auto"><button class="btn peq" id="ghlSim" ${cs.length ? "" : "disabled"} title="Arma lo que se mandaría a GHL sin publicar nada (obligatorio antes de programar)">1 · Simular</button><button class="btn primario peq" id="ghlIr" ${cs.length ? "" : "disabled"}>2 · Programar en GHL</button></div>
    <div class="estado" id="ghlQA" style="margin-top:6px"></div>
    <div id="ghlPlan"></div>
    <div id="ghlBloqueos"></div>
    <div class="fila" style="margin-top:10px"><span class="estado">Cola automática (L-V: 2 Shorts al día, 13:00 y 19:00; largo 1 por semana a las 16:00; hora CDMX):</span><button class="btn peq" id="colaSim">Simular cola</button><button class="btn peq" id="colaOk">Confirmar cola</button></div>
    <div id="colaPlan"></div>`;
  // QA: si sale rechazado, botón «Corregir» (arregla título, volumen, códec o vuelve a sacar el video) — 14 dic 2026
  const pintarQA = (qa, extra = "") => {
    const mal = qa && qa.estado && qa.estado !== "aprobado";
    $("#ghlQA").innerHTML = (qa ? `QA: <b>${h(qa.estado)}</b>${qa.motivos?.length ? " · " + h(qa.motivos.join(" | ")) : ""}` : "QA: se revisa al simular (formato, códec, duración, audio, subtítulos, título, descripción y serie).")
      + (qa?.corregido?.length ? `<div style="margin-top:4px">🛠 ${h(qa.corregido.join(" "))}</div>` : "") + extra
      + (mal ? `<div style="margin-top:6px"><button class="btn peq" id="ghlCorregir" title="Arregla solo lo que se puede: título, descripción, serie, volumen, códec; si el archivo está dañado o sin subtítulos, saca el video otra vez. Luego vuelve a pasar el QA.">🛠 Corregir y volver a revisar</button></div>` : "");
    if ($("#ghlCorregir")) $("#ghlCorregir").onclick = corregir;
  };
  const corregir = async () => {
    const b = $("#ghlCorregir"); if (b) { b.disabled = true; b.textContent = "Corrigiendo… (va en la fila)"; }
    const antes = p.qa?.fecha || "";
    try { await guardarAntes(); await api(`/api/proyectos/${encodeURIComponent(p.id)}/corregir-qa`, "POST", {}); }
    catch (e) { avisar(e.message, true); if (b) { b.disabled = false; b.textContent = "🛠 Corregir y volver a revisar"; } return; }
    for (let i = 0; i < 900; i++) { // hasta 1 h (puede tocar sacar el video otra vez)
      await new Promise((r) => setTimeout(r, 4000));
      if (!$("#ghlQA")) return; // se cerró el video
      let d; try { d = await api(`/api/proyectos/${encodeURIComponent(p.id)}`); } catch { continue; }
      const qa = d.qa || d.proyecto?.qa;
      if (qa?.fecha && qa.fecha !== antes && (qa.corregido || qa.estado === "aprobado")) {
        p.qa = qa; pintarQA(qa);
        avisar(qa.estado === "aprobado" ? "QA aprobado. Ya puedes simular y programar." : "Corregí lo que se podía; lo que falta está en el QA.", qa.estado !== "aprobado");
        return;
      }
    }
  };
  pintarQA(p.qa);
  let asignando = false;
  const pintarLista = () => {
    const m = $("#ghlMarca").value, xs = asignando ? cs : cs.filter((a) => marcaDe(a) === m);
    $("#ghlLista").innerHTML = !cs.length ? `<span class="estado">No hay redes conectadas en el Social Planner de esa subcuenta.</span>`
      : asignando ? xs.map((a) => `<label class="estado" style="display:flex;gap:6px;align-items:center">${h(a.plataforma)} · ${h(a.nombre)} <select data-ghlm="${h(a.id)}" style="width:auto">${Object.entries(MARCAS).map(([k, n]) => `<option value="${k}" ${marcaDe(a) === k ? "selected" : ""}>${n}</option>`).join("")}</select></label>`).join("") + `<button class="mini" id="ghlAsignarOk">Listo</button>`
      : xs.length ? xs.map((a) => `<label class="estado" style="display:flex;gap:6px;align-items:center;${a.caducada ? "opacity:.5" : ""}"><input type="checkbox" value="${h(a.id)}" data-ghlc style="width:auto" ${a.caducada ? "disabled title='Reconéctala en GHL'" : "checked"}>${h(a.plataforma)} · ${h(a.nombre)}</label>`).join("")
      : `<span class="estado">${MARCAS[m]} todavía no tiene redes conectadas en GHL (o asígnalas con «Asignar marcas»).</span>`;
    for (const sel of document.querySelectorAll("[data-ghlm]")) sel.onchange = () => { asignadas[sel.dataset.ghlm] = sel.value; localStorage.setItem("ghlMarcaDe", JSON.stringify(asignadas)); };
    if ($("#ghlAsignarOk")) $("#ghlAsignarOk").onclick = () => { asignando = false; pintarLista(); };
  };
  $("#ghlMarca").onchange = pintarLista;
  $("#ghlAsignar").onclick = () => { asignando = true; pintarLista(); };
  pintarLista();
  $("#ghlRecargar").onclick = () => pintarGHL(p, leerForm, guardarAntes, true);
  // ¿ya hay algo programado con este mismo archivo, guion o título (p. ej. una versión anterior del video)? Si lo borraste en GHL, se puede olvidar aquí
  api(`/api/proyectos/${encodeURIComponent(p.id)}/ghl-bloqueos`).then((r) => {
    const b = r.bloqueos || []; if (!b.length || !$("#ghlBloqueos")) return;
    const otros = [...new Set(b.map((x) => x.id))].filter((x) => x !== p.id);
    $("#ghlBloqueos").innerHTML = `<div class="aviso" style="margin-top:8px">Ya está programado ${otros.length ? `otro video con el mismo título o guion (<b>${h(otros.join(", "))}</b>)` : "este video"}: ${b.map((x) => `${h(x.plataforma)} · ${h(x.cuando)}`).join(" | ")}. Por eso no se repite.
      <div class="estado" style="margin-top:4px">Si quieres publicar esta versión en su lugar: primero borra esos posts en el Social Planner de GHL y luego dale aquí (la fábrica no borra nada en GHL).</div>
      <button class="btn peq" id="ghlOlvidar" style="margin-top:6px">Ya los borré en GHL: olvidarlos</button></div>`;
    $("#ghlOlvidar").onclick = () => { if (!confirm(`¿Ya borraste en GHL esos ${b.length} posts? Si siguen ahí, se publicaría dos veces.`)) return;
      api(`/api/proyectos/${encodeURIComponent(p.id)}/ghl-olvidar`, "POST", {}).then((r2) => { avisar(`Listo: olvidé ${r2.olvidados.length} posts. Ya puedes simular y programar esta versión.`); $("#ghlBloqueos").innerHTML = ""; }).catch((e) => avisar(e.message, true)); };
  }).catch(() => {});
  const marcaCola = () => $("#ghlMarca").value || "monarca";
  $("#colaSim").onclick = async () => {
    $("#colaSim").disabled = true; $("#colaSim").textContent = "Revisando QA y simulando…";
    try {
      const r = await api(`/api/cola/${marcaCola()}`, "POST", { accion: "simular", cuentas: [...document.querySelectorAll("[data-ghlc]")].filter((x) => !x.disabled).map((x) => x.value) });
      $("#colaPlan").innerHTML = `<div class="nota" style="margin-top:8px"><b>Simulación de la cola (no se publicó nada):</b><br>${r.plan.length ? r.plan.map((x) => `${h(x.cuando)} · ${x.tipo === "largo" ? "LARGO" : "Short"} · <i>${h(x.titulo)}</i>${x.serie ? " · " + h(x.serie) : ""}<br><span class="estado">${h(x.redes.join(" · "))}</span>`).join("<hr>") : "Nada que programar: no hay videos nuevos con QA aprobado."}${r.rechazados.length ? `<hr><b>No entran (QA rechazado):</b><br>${r.rechazados.map((x) => `${h(x.id)}: ${h(x.motivos.join(" | "))}`).join("<br>")}` : ""}<br>Si está bien, dale «Confirmar cola».</div>`;
    } catch (e) { $("#colaPlan").innerHTML = `<div class="nota" style="color:#f88">${h(e.message)}</div>`; }
    $("#colaSim").disabled = false; $("#colaSim").textContent = "Simular cola";
  };
  $("#colaOk").onclick = async () => {
    const plan = await api(`/api/cola/${marcaCola()}`); if (!plan.plan?.length) return avisar("Primero simula la cola.", true);
    if (!confirm(`Se programarán ${plan.plan.length} video(s) de ${marcaCola().toUpperCase()} en GHL tal como salieron en la simulación. ¿Seguir?`)) return;
    $("#colaOk").disabled = true; $("#colaOk").textContent = "Programando…";
    try { const r = await api(`/api/cola/${marcaCola()}`, "POST", { accion: "confirmar" }); $("#colaPlan").innerHTML = `<div class="nota">${r.hechos.map((x) => `${x.error ? "✗" : "✓"} ${h(x.id)} · ${h(x.cuando)}${x.error ? " · " + h(x.error) : ""}`).join("<br>")}</div>`; avisar("Cola programada. Revísala en el Social Planner de GHL."); }
    catch (e) { avisar(e.message, true); }
    $("#colaOk").disabled = false; $("#colaOk").textContent = "Confirmar cola";
  };
  $("#ghlSim").onclick = async () => {
    const ids = [...document.querySelectorAll("[data-ghlc]:checked")].map((x) => x.value);
    if (!ids.length) return avisar("Elige al menos una red.", true);
    const f = new Date($("#ghlFecha").value); if (!(f > Date.now() + 60000)) return avisar("Esa hora ya pasó o es en menos de un minuto: elige una hora futura.", true);
    $("#ghlSim").disabled = true; $("#ghlSim").textContent = "Revisando QA y simulando…";
    try {
      await guardarAntes(); const r = await api(`/api/proyectos/${p.id}/ghl`, "POST", { cuentas: ids, fecha: f.toISOString(), simular: true });
      $("#ghlPlan").innerHTML = r.programados.length ? `<div class="nota" style="margin-top:8px"><b>Simulación (no se publicó nada):</b><br>${r.programados.map((x) => `${h(x.plataforma)} · ${h(x.nombre || "")} · ${new Date(x.publica).toLocaleString("es-MX", { timeZone: "America/Mexico_City", dateStyle: "medium", timeStyle: "short" })}<br><i>${h(x.titulo)}</i>`).join("<hr>")}<br>Si se ve bien, dale «2 · Programar en GHL».</div>` : `<div class="nota">Ya estaba programado en esas redes: no se repite.</div>`;
      avisar("Simulación lista. QA aprobado.");
    } catch (e) {
      $("#ghlPlan").innerHTML = `<div class="nota" style="color:#f88">${h(e.message)}</div>`; avisar(e.message, true);
      if (/QA rechazado/.test(e.message)) pintarQA({ estado: "rechazado", motivos: e.message.replace(/^.*?no se programa:\s*/, "").split(" | ") });
    }
    $("#ghlSim").disabled = false; $("#ghlSim").textContent = "1 · Simular";
  };
  $("#ghlIr").onclick = async () => {
    const ids = [...document.querySelectorAll("[data-ghlc]:checked")].map((x) => x.value);
    if (!ids.length) return avisar("Elige al menos una red.", true);
    const f = new Date($("#ghlFecha").value); if (!(f > Date.now() + 60000)) return avisar("Esa hora ya pasó o es en menos de un minuto: elige una hora futura.", true);
    const redes = cs.filter((a) => ids.includes(a.id)).map((a) => `${a.plataforma} (${a.nombre})`).join(", ");
    if (!confirm(`Se programará este video de ${$("#ghlMarca").selectedOptions[0].text.toUpperCase()} en: ${redes}\nEl ${f.toLocaleString("es-MX", { dateStyle: "full", timeStyle: "short" })}\ncon el texto de cada red tal como está arriba. ¿Seguir?`)) return;
    $("#ghlIr").disabled = true; $("#ghlIr").textContent = "Subiendo y programando…";
    try { await guardarAntes(); const r = await api(`/api/proyectos/${p.id}/ghl`, "POST", { cuentas: ids, fecha: f.toISOString() }); avisar(`Listo: programado en ${r.programados.map((x) => x.plataforma).join(", ")}. Revísalo en el Social Planner de GHL.`); abrir(p.id, { mantener: true }); }
    catch (e) {
      avisar(e.message, true); $("#ghlIr").disabled = false; $("#ghlIr").textContent = "2 · Programar en GHL";
      if (/QA rechazado/.test(e.message)) pintarQA({ estado: "rechazado", motivos: e.message.replace(/^.*?no se programa:\s*/, "").split(" | ") });
    }
  };
}

// programar las imágenes del feed en GHL: elegir cuáles, descripción de cada una y de la publicación
async function pintarGHLImagenes(p) {
  const caja = $("#ghlImgCaja"); if (!caja) return;
  const im = p.imagenesPost || {}, tags = (im.copy?.hashtags || []).join(" ");
  const pm = String(p.nicho || "").toLowerCase(), propia = (S.info.ghlMarcas || []).includes(pm);
  if (!S.info.ghl && !propia) { caja.innerHTML = `<b>Programar imágenes en GoHighLevel</b><div class="estado">Pon <code>GHL_TOKEN</code> y <code>GHL_LOCATION_ID</code> en el .env y reinicia la fábrica. Mientras, usa «Copiar todo el texto».</div>`; return; }
  caja.innerHTML = `<b>Programar imágenes en GoHighLevel</b> <span class="estado" id="gimEst">cargando tus cuentas…</span>`;
  let cs; try { cs = await api("/api/ghl/cuentas" + (propia ? `?marca=${encodeURIComponent(pm)}` : "")); } catch (e) { $("#gimEst").textContent = e.message; return; }
  cs = cs.filter((a) => !/youtube/.test(a.plataforma));
  const MARCAS = propia ? { [pm]: pm[0].toUpperCase() + pm.slice(1) + " (su cuenta de GHL)" } : { levania: "Levania", monarca: "Monarca" };
  const asignadas = JSON.parse(localStorage.getItem("ghlMarcaDe") || "{}");
  const marcaDe = (a) => (propia ? pm : asignadas[a.id] || (/monarca/i.test(a.nombre) ? "monarca" : "levania"));
  const porDefecto = propia ? pm : p.estilo === "reflexion-estatuas" || /monarca/i.test(`${p.canal || ""} ${p.nicho || ""}`) ? "monarca" : "levania";
  const manana = new Date(Date.now() + 864e5); manana.setHours(19, 0, 0, 0);
  const local = (d) => new Date(d.getTime() - d.getTimezoneOffset() * 6e4).toISOString().slice(0, 16);
  caja.innerHTML = `<b>Programar imágenes en GoHighLevel</b> <span class="estado">marca las imágenes que quieras arriba y revisa su descripción</span>
    <div class="fila" style="margin:8px 0;align-items:center;gap:8px;flex-wrap:wrap"><label class="estado">Cómo</label>
      <select id="gimModo" style="width:auto"><option value="carrusel">Un carrusel con las marcadas (una sola publicación)</option><option value="separadas">Cada imagen por separado (una por día)</option></select>
      <label class="estado">Marca</label><select id="gimMarca" style="width:auto">${Object.entries(MARCAS).map(([k, n]) => `<option value="${k}" ${k === porDefecto ? "selected" : ""}>${n}</option>`).join("")}</select></div>
    <div id="gimTextoCaja"><div class="estado">Descripción de la publicación (carrusel o imagen sola)</div><textarea id="gimTexto" rows="5" style="width:100%"></textarea></div>
    <div class="fila" id="gimLista" style="margin:8px 0;flex-wrap:wrap"></div>
    <div class="fila"><label class="estado">Cuándo</label><input type="datetime-local" id="gimFecha" value="${local(manana)}" style="width:auto"><button class="btn primario peq" id="gimIr" ${cs.length ? "" : "disabled"}>Programar imágenes en GHL</button></div>`;
  const marcadas = () => [...document.querySelectorAll("[data-iSel]:checked")].map((x) => x.dataset.isel);
  const desc = (f) => document.querySelector(`[data-iDesc="${f}"]`)?.value.trim() || "";
  let editado = false;
  const textoAuto = () => { const m = marcadas(); return (m.length === 1 ? desc(m[0]) || im.copy?.suelta : im.copy?.carrusel || desc(m[0])) + (tags ? `\n\n${tags}` : ""); };
  const refrescar = () => { $("#gimTextoCaja").style.display = $("#gimModo").value === "carrusel" ? "" : "none"; if (!editado) $("#gimTexto").value = textoAuto().trim(); };
  $("#gimTexto").oninput = () => { editado = true; };
  for (const x of document.querySelectorAll("[data-iSel]")) x.onchange = refrescar;
  $("#gimModo").onchange = refrescar;
  const lista = () => { const m = $("#gimMarca").value, xs = cs.filter((a) => marcaDe(a) === m);
    $("#gimLista").innerHTML = xs.length ? xs.map((a) => `<label class="estado" style="display:flex;gap:6px;align-items:center;${a.caducada ? "opacity:.5" : ""}"><input type="checkbox" value="${h(a.id)}" data-gimc style="width:auto" ${a.caducada ? "disabled" : "checked"}>${h(a.plataforma)} · ${h(a.nombre)}</label>`).join("") : `<span class="estado">${MARCAS[m]} no tiene redes de imagen conectadas en GHL (se asignan en el cuadro de «Programar en GoHighLevel» del video).</span>`; };
  $("#gimMarca").onchange = lista; lista(); refrescar();
  $("#gimIr").onclick = async () => {
    const sel = marcadas(), ids = [...document.querySelectorAll("[data-gimc]:checked")].map((x) => x.value);
    if (!sel.length) return avisar("Marca al menos una imagen.", true);
    if (!ids.length) return avisar("Elige al menos una red.", true);
    const f = new Date($("#gimFecha").value), sep = $("#gimModo").value === "separadas"; if (!(f > Date.now() + 60000)) return avisar("Esa hora ya pasó o es en menos de un minuto: elige una hora futura.", true);
    const posts = sep ? sel.map((a) => ({ archivos: [a], texto: [desc(a), tags].filter(Boolean).join("\n\n") })) : [{ archivos: sel, texto: $("#gimTexto").value.trim() }];
    if (posts.some((x) => !x.texto)) return avisar("Falta la descripción de alguna publicación.", true);
    const redes = cs.filter((a) => ids.includes(a.id)).map((a) => `${a.plataforma} (${a.nombre})`).join(", ");
    if (!confirm(`Se programarán ${posts.length} publicación(es) con ${sel.length} imagen(es) de ${$("#gimMarca").selectedOptions[0].text.toUpperCase()} en: ${redes}\nDesde el ${f.toLocaleString("es-MX", { dateStyle: "full", timeStyle: "short" })}${sep && posts.length > 1 ? " (una por día)" : ""}. ¿Seguir?`)) return;
    $("#gimIr").disabled = true; $("#gimIr").textContent = "Subiendo y programando…";
    try { const r = await api(`/api/proyectos/${p.id}/ghlimagenes`, "POST", { cuentas: ids, fecha: f.toISOString(), posts }); avisar(`Listo: ${r.programados.length} publicación(es) programadas. Revísalas en el Social Planner de GHL.`); abrir(p.id, { mantener: true }); }
    catch (e) { avisar(e.message, true); $("#gimIr").disabled = false; $("#gimIr").textContent = "Programar imágenes en GHL"; }
  };
}

// ---------- historia con Flow: un clip por escena ----------
const ORIGEN_CLIP = { banco: "del banco", pexels: "Pexels" };
function galeriaAnuncios(p) {
  const xs = p.exportadas || []; if (!xs.length) return "";
  const grupos = {}; for (const x of xs) { const m = x.match(/-(\d+x\d+)-v(\d+)\.jpg$/); (grupos[m ? m[1] : "?"] ||= []).push(x); }
  return `<div class="estado" style="margin-bottom:6px"><b>${xs.length} imágenes</b> (también en <b>listos</b>, con el texto del anuncio). Toca una para descargarla.</div>
    ${Object.entries(grupos).map(([g, l]) => `<div class="estado">${g.replace("x", ":")}</div><div class="grid" style="grid-template-columns:repeat(auto-fill,minmax(90px,1fr));gap:6px;margin-bottom:8px">${l.map((x) => `<a href="/proyectos/${h(p.id)}/anuncios/${h(x)}" download="${h(x)}"><img src="/proyectos/${h(p.id)}/anuncios/${h(x)}?v=${Date.now()}" loading="lazy" style="width:100%;border-radius:6px"></a>`).join("")}</div>`).join("")}`;
}
function panelAvatar(p) {
  const a = p.avatar || {};
  return `<div class="card" style="margin:8px 0;padding:12px">
    <b>Cambiar avatar</b> <span class="estado">— tu video conserva movimiento, cámara y audio; cambia la persona (y el fondo, si quieres).</span>
    <div class="estado" style="margin:6px 0">Usa solo videos tuyos, con licencia o hechos con IA, y un personaje ficticio o de alguien que te dio permiso.</div>
    <div class="fila" style="gap:8px;align-items:center">
      ${a.fuente ? `<video src="/proyectos/${h(p.id)}/avatar/${h(a.fuente)}" muted playsinline preload="metadata" style="height:110px;border-radius:6px;background:#000" onmouseenter="this.play()" onmouseleave="this.pause()"></video>` : ""}
      <button class="mini" id="avFuente">${a.fuente ? "Cambiar video" : "Subir tu video (3-30 s)"}</button>
      ${a.imagen ? `<span style="position:relative"><img src="/proyectos/${h(p.id)}/avatar/${h(a.imagen)}?v=${Date.now()}" style="height:110px;border-radius:6px"><button class="mini" id="avQuitar" style="position:absolute;top:-6px;right:-6px">×</button></span>` : ""}
      <button class="mini" id="avImagen">${a.imagen ? "Cambiar personaje" : "Subir foto del personaje"}</button>
    </div>
    ${a.imagen ? "" : `<label>O descríbelo y APIMart crea la foto</label><input id="avDesc" value="${h(a.descripcion)}" placeholder="Mamá mexicana de 35 años, cabello castaño en cola, blusa blanca, jeans">`}
    <label>Fondo nuevo (opcional; vacío = el mismo de tu video)</label><input id="avFondo" value="${h(a.fondo || "")}" placeholder="Cocina mexicana luminosa por la mañana, plantas y azulejos">
    <div class="fila" style="margin-top:8px;align-items:center">
      <select id="avMotor" style="width:auto"><option value="kling" ${p.opciones?.motorAvatar !== "seedance" ? "selected" : ""}>Kling Motion Control</option><option value="seedance" ${p.opciones?.motorAvatar === "seedance" ? "selected" : ""}>Seedance 2.5</option></select>
      <select id="avCalidad" style="width:auto"><option value="std">Estándar</option><option value="pro">Pro (mejor, más caro)</option></select>
      <button class="btn peq primario" id="avHacer" ${p.apimart && a.fuente ? "" : "disabled"}>${a.resultado ? "Volver a cambiar el avatar" : "Cambiar avatar"}</button>
    </div>
    ${a.resultado ? `<video controls src="/proyectos/${h(p.id)}/avatar/resultado.mp4?v=${Date.now()}" style="width:220px;margin-top:8px;border-radius:8px"></video>` : ""}
  </div>`;
}
function panelProductoAPIMart(p, faltan) {
  const fs_ = p.fotosProducto || [], op = p.opciones || {};
  if (op.plantilla === "avatar") return panelAvatar(p);
  if (op.generador === "flow") return `<div class="estado" style="margin:8px 0">Imágenes con <b>Google Flow</b> (botón de abajo; solo en la laptop con la skill). ${op.tipo === "video" && op.animar === "si" ? "Como es video con clips, Flow hace video por escena." : ""}</div>`;
  return `<div class="fila" style="margin:8px 0;align-items:center">
      <button class="btn peq primario" id="cAPI" ${p.apimart && faltan ? "" : "disabled"} title="${p.apimart ? "Genera con APIMart (Nano Banana 2) las imágenes que faltan, usando la foto del producto de referencia" : "Pon APIMART_API_KEY en el .env"}">Generar con APIMart las que faltan</button>
      <span class="estado">máx.</span><input id="cAPImax" type="number" value="8" min="1" max="20" style="width:70px">
      <button class="btn peq" id="cAPItodas" ${p.apimart ? "" : "disabled"} title="Vuelve a generar todas (gasta créditos)">Rehacer todas</button>
      ${op.tipo === "video" ? `<button class="btn peq" id="cAnimar" ${p.apimart ? "" : "disabled"} title="Convierte cada foto en un clip de 5 s con Seedance 2.5 (gasta más créditos que una imagen)">Animar las fotos (clips de video)</button>` : ""}
    </div>
    <div class="fila" style="margin:4px 0 10px;align-items:center;gap:8px"><span class="estado"><b>Foto del producto</b> (referencia para que salga igual):</span>
      ${fs_.map((f) => `<span style="position:relative"><img src="/proyectos/${h(p.id)}/producto/${h(f)}?v=1" style="height:64px;border-radius:6px"><button class="mini" data-pdel="${h(f)}" style="position:absolute;top:-6px;right:-6px">×</button></span>`).join("")}
      <button class="mini" id="cProd">Subir foto</button></div>`;
}
function panelRevision(p) {
  const r = p.revision, ic = { verde: "🟢", amarillo: "🟡", rojo: "🔴" };
  const nombres = { formato: "Formato", gancho: "Gancho (primeros 2 s)", brillo: "Brillo", volumen: "Volumen", cortes: "Negros / congelados" };
  return `<div style="margin-top:14px;padding-top:12px;border-top:1px dashed var(--b)">
    <div class="fila" style="align-items:center"><b>Revisar antes de publicar</b> ${r ? `<span>${ic[r.estado]}</span>` : ""}<button class="mini" id="rRevisar">${r ? "Volver a revisar" : "Revisar"}</button></div>
    ${r ? `<div style="margin-top:6px">${Object.keys(nombres).map((k) => r[k] ? `<div class="estado">${ic[r[k].estado]} <b>${nombres[k]}:</b> ${h(r[k].msg)}${r[k].arreglo ? `<div style="opacity:.85;margin:2px 0 4px 22px">👉 ${h(r[k].arreglo.texto)}</div>` : ""}</div>` : "").join("")}</div>
    ${(() => { const au = ["brillo", "volumen"].filter((k) => r[k]?.arreglo?.auto); return au.length || r.mejoras ? `<div class="fila" style="margin-top:8px;align-items:center;gap:8px;flex-wrap:wrap">
      ${au.length ? `<button class="btn peq primario" id="rMejorar" data-k="${au.join(",")}">Arreglar ${au.join(" y ")} ahora</button>` : ""}
      ${r.mejoras ? `<span class="estado">Ya aplicado: ${[r.mejoras.brillo ? "más luz" : "", r.mejoras.volumen ? "volumen a -15 LUFS" : ""].filter(Boolean).join(" y ")}.</span>` : ""}
      <label class="estado"><input type="checkbox" id="rRecordar" checked> Aplicarlo también a los siguientes videos</label></div>` : ""; })()}
    <div class="estado" style="margin-top:6px">📱 ${h(r.celular?.msg || "")}</div>
    <img src="/proyectos/${h(p.id)}/revision-celular.jpg?v=${Date.now()}" style="width:100%;max-width:820px;border-radius:8px;margin-top:6px">` : `<div class="estado">Mide el gancho, el brillo, el volumen y cómo se ve en el celular. Se hace solo al terminar cada video.</div>`}
  </div>`;
}
function panelImagenes(p) {
  const im = p.imagenesPost, fs_ = im?.archivos || [], base = `/proyectos/${h(p.id)}/imagenes/`;
  return `<div style="margin-top:14px;padding-top:12px;border-top:1px dashed var(--b)">
    <div class="fila" style="align-items:center"><button class="btn peq primario" id="iSacar">${fs_.length ? "Rehacer imágenes" : "Sacar imágenes para el feed"}</button>
      ${fs_.length ? `<button class="mini" id="iTexto">Copiar todo el texto</button>` : ""}
      ${fs_.length ? `<button class="mini" id="iReescribir" title="Vuelve a escribir solo las descripciones con IA (no rehace las imágenes)">Reescribir descripciones</button>` : ""}</div>
    <div class="estado">Con las imágenes y frases de este video (sin gastar): la frase más fuerte como imagen suelta y un carrusel de una diapositiva por escena, en 4:5. También quedan en <b>listos/${h(p.id)}-imagenes</b>.</div>
    ${fs_.length ? `<div class="grid" style="grid-template-columns:repeat(auto-fill,minmax(150px,1fr));margin-top:8px">${fs_.map((f) => {
      const i = f === "frase.jpg" ? -1 : parseInt(f.replace(/\D/g, ""), 10) - 1, d = i < 0 ? null : im.copy?.diapositivas?.[i];
      const desc = i < 0 ? (im.copy?.suelta || "") : (d?.significado || "");
      return `<div><label style="display:flex;gap:6px;align-items:center;cursor:pointer"><input type="checkbox" data-iSel="${h(f)}" style="width:auto" checked><span class="estado">${f === "frase.jpg" ? "Imagen suelta" : h(f.replace(/\.jpg$/, ""))}</span></label>
        <a href="${base}${h(f)}" download="${h(p.id)}-${h(f)}"><img src="${base}${h(f)}?v=${Date.now()}" style="width:100%;border-radius:6px;margin-top:4px"></a>
        <textarea data-iDesc="${h(f)}" rows="3" placeholder="Sin descripción: dale a «Reescribir descripciones» o escríbela aquí" style="width:100%;margin-top:4px;font-size:12px">${h(desc)}</textarea></div>`;
    }).join("")}</div>
    <div id="ghlImgCaja" style="margin-top:12px;padding-top:10px;border-top:1px dashed var(--b)"></div>` : ""}
    ${im?.copy?.suelta || im?.copy?.carrusel ? `<div class="grid" style="grid-template-columns:repeat(auto-fit,minmax(280px,1fr));margin-top:10px">${[["suelta", "Copy de la imagen suelta"], ["carrusel", "Copy del carrusel"]].filter(([k]) => im.copy[k]).map(([k, t]) => `<div class="card" style="padding:10px"><div class="fila" style="align-items:center;justify-content:space-between"><b>${t}</b><button class="mini" data-copiaimg="${k}">Copiar</button></div><div class="estado" style="white-space:pre-wrap;margin-top:6px">${h(im.copy[k])}${im.copy.hashtags?.length ? "\n\n" + h(im.copy.hashtags.join(" ")) : ""}</div></div>`).join("")}</div>` : ""}
  </div>`;
}
// copia aunque el panel se abra por http desde el celular (ahí no existe navigator.clipboard)
function copiarTexto(t, msg = "Copiado.") {
  const ta = document.createElement("textarea"); ta.value = t; ta.setAttribute("readonly", ""); ta.style.cssText = "position:fixed;top:0;left:0;opacity:0;font-size:16px";
  document.body.appendChild(ta); ta.select(); ta.setSelectionRange(0, t.length);
  let ok = false; try { ok = document.execCommand("copy"); } catch {}
  ta.remove();
  if (ok) return avisar(msg);
  if (navigator.clipboard?.writeText) return navigator.clipboard.writeText(t).then(() => avisar(msg)).catch(() => prompt("Copia el texto:", t));
  prompt("Copia el texto:", t);
}
function panelMiniaturas(p) {
  const m = p.miniaturas, ops = m?.opciones || [];
  return `<div style="margin-top:14px;padding-top:12px;border-top:1px dashed var(--b)">
    <div class="fila" style="align-items:center"><button class="btn peq primario" id="mCrear">${ops.length ? "Rehacer miniaturas" : "Crear miniaturas de YouTube"}</button>
      <button class="btn peq" id="mSubirMini" title="Una que hiciste en ChatGPT, Nano Banana, Canva…">Subir mi miniatura</button>
      <label class="estado" style="display:flex;gap:6px;align-items:center"><input type="checkbox" id="mIA" style="width:auto"> fondo nuevo con APIMart (gasta créditos)</label></div>
    <div class="estado">3 opciones de 1280×720 con texto grande, hechas con lo que funciona en las miniaturas del nicho. Por defecto usan las imágenes de tu video.</div>
    ${m?.sinEstudio ? `<div class="nota">Usé una receta base. Para afinarla con miniaturas reales del nicho: <code>node fabrica.js miniatura-estudiar</code> (o pídeselo a Claude Code).</div>` : ""}
    ${ops.length ? `${ops.some((o) => !o.subida) ? `<img src="/proyectos/${h(p.id)}/miniaturas/comparativa.jpg?v=${Date.now()}" style="width:100%;max-width:900px;border-radius:8px;margin-top:8px">` : ""}
    <div class="grid" style="grid-template-columns:repeat(auto-fill,minmax(260px,1fr));margin-top:8px">${ops.map((o) => `<div class="card" style="padding:8px">
      <img src="/proyectos/${h(p.id)}/miniaturas/${h(o.archivo)}?v=${Date.now()}" style="width:100%;border-radius:6px">
      <div class="fila" style="margin-top:6px;align-items:center"><b>${o.subida ? "Tuya" : h(o.letra)}</b><span class="estado">${h(o.subida ? "subida por ti" : (o.lineas || []).join(" "))}</span></div>
      ${o.angulo || o.porque ? `<div class="estado" style="margin-top:2px">${o.angulo ? `<b>${h(o.angulo)}</b>` : ""}${o.angulo && o.porque ? " · " : ""}${h(o.porque || "")}</div>` : ""}
      <div class="fila" style="margin-top:4px"><button class="mini" data-musar="${h(o.letra)}">${m.elegida === o.letra ? "✓ Elegida" : "Usar esta"}</button><a class="mini" href="/proyectos/${h(p.id)}/miniaturas/${h(o.archivo)}" download="${h(p.id)}-miniatura-${h(o.letra)}.jpg">Descargar</a>${o.subida ? "" : `<button class="mini" data-mprompt="${h(o.letra)}" title="Prompt para hacerla en Nano Banana, ChatGPT, Midjourney…">Copiar prompt</button>`}</div>
      ${o.revisar ? `<div class="nota" style="margin-top:4px">${h(o.revisar)}</div>` : ""}
      ${o.conFondo === false ? `<div class="nota" style="margin-top:4px">Salió sin imagen: no encontré las imágenes de este video en este equipo. Rehazla o usa el prompt.</div>` : ""}</div>`).join("")}</div>
    <div class="estado" style="margin-top:6px">«Copiar prompt» trae todo lo de esa opción (figura, composición, halo, colores y el texto exacto) para pegarlo en un generador de imágenes en 16:9.</div>` : ""}
  </div>`;
}
function panelCortes(p) {
  const cs = p.cortes || [], caps = cs.filter((c) => c.tipo === "capitulo"), reels = cs.filter((c) => c.tipo === "reel");
  const tarjeta = (c) => `<div class="card" style="padding:8px">
      <video controls preload="none" poster="/proyectos/${h(p.id)}/capitulos/${h(c.archivo.replace(/\.mp4$/, ".jpg"))}?v=${Date.now()}" src="/proyectos/${h(p.id)}/capitulos/${h(c.archivo)}" style="width:100%;max-height:${c.tipo === "reel" ? 300 : 180}px;background:#000;border-radius:8px"></video>
      <div class="estado" style="margin-top:4px"><b style="color:var(--t)">${c.tipo === "reel" ? "Reel" : "Capítulo"} ${c.n}</b> · ${h(c.titulo || "")} · ${Math.floor(c.segundos / 60)}:${String(c.segundos % 60).padStart(2, "0")}</div>
      <div class="fila" style="margin-top:4px"><a class="mini" href="/proyectos/${h(p.id)}/capitulos/${h(c.archivo)}" download="${h(p.id)}-${h(c.archivo)}">Descargar</a><button class="mini" data-copiacap="${h(c.archivo.replace(/\.mp4$/, ".txt"))}">Copiar texto</button></div></div>`;
  return `<div style="margin-top:14px;padding-top:12px;border-top:1px dashed var(--b)">
    <div class="fila"><button class="btn peq primario" id="cCortar">${cs.length ? "Volver a cortar" : "Cortar por capítulos"}</button>
      <label class="estado" style="display:flex;gap:6px;align-items:center"><input type="checkbox" id="cCortarReels" style="width:auto" checked> con un Reel vertical de cada capítulo</label></div>
    <div class="estado">Cada capítulo sale como video propio para Facebook (título al inicio y cierre suave) y, si quieres, un Reel de 35-60 s en 9:16.</div>
    ${caps.length ? `<div class="grid" style="grid-template-columns:repeat(auto-fill,minmax(220px,1fr));margin-top:8px">${caps.map(tarjeta).join("")}</div>` : ""}
    ${reels.length ? `<div class="grid" style="grid-template-columns:repeat(auto-fill,minmax(150px,1fr));margin-top:8px">${reels.map(tarjeta).join("")}</div>` : ""}
  </div>`;
}
const faltanImg = (p) => (p.clips || []).filter((x) => x.tipo !== "cierre" && !x.archivo && !x.misma).length;
function panelClips(p) {
  const aud = p.auditoria?.escenas || {}, malas = Object.entries(aud).filter(([, r]) => r.ok === false).map(([n]) => +n);
  const cs = p.clips || [], faltan = cs.filter((x) => (x.tipo !== "cierre" || estiloDe(p.estilo)?.clipsFlow === "imagen") && !x.archivo && !x.misma).length, est = estiloDe(p.estilo) || {}, img = est.clipsFlow === "imagen";
  return `<div style="margin-top:14px;padding-top:12px;border-top:1px dashed var(--b)">
    <div class="estado" id="est-fondo">Clips por escena: ${cs.filter((x) => x.archivo).length} listos${cs.some((x) => x.misma) ? ` · ${cs.filter((x) => x.misma).length} siguen con la imagen anterior` : ""} · ${faltan} sin ${img ? "imagen" : "clip"} (${est.banco ? (est.sinPexels ? "al hacer el video se llenan solas: banco de videos anteriores (sin Pexels)" : "al hacer el video se llenan solas: banco de videos anteriores → Pexels → banco") : 'sin clip usa Pexels con "buscar" o un dibujo animado'})</div>
    <div class="barra oculto" id="bar-fondo"><div></div></div>
    ${est.anuncios ? panelProductoAPIMart(p, faltan) : ""}
    <div class="fila" style="margin:8px 0;${est.anuncios && p.opciones?.generador !== "flow" ? "display:none" : ""}">
      <button class="btn peq primario" id="cFlow" ${S.info.flow && faltan ? "" : "disabled"} title="${S.info.flow ? "Genera en Flow los que faltan" : "Flow solo funciona en la laptop con la skill instalada"}">Generar en Flow ${img ? "las imágenes" : "los"} que faltan</button>
      ${S.info.flowSkill && !img ? `<select id="cModelo" style="width:auto" title="Modelo de video de Flow (más caro = mejor)"></select>
        <label class="estado" style="display:flex;gap:6px;align-items:center" title="Primero hace una imagen de los personajes y el primer cuadro de cada escena con ella; luego anima. Gasta un poco más pero la familia sale igual en todas."><input type="checkbox" id="cCuadros" style="width:auto" checked> personajes iguales (imagen → video)</label>`
        : S.info.flowSkill ? "" : `<span class="estado">Tope de créditos por clip</span><input id="cMax" type="number" value="25" min="1" style="width:80px">`}
      ${S.info.ia && cs.some((x) => x.archivo) ? `<button class="btn peq" id="cAuditar" title="La IA mira cada clip (3 cuadros) contra el guion y los personajes y marca los que salieron mal. No gasta Flow.">Auditar escenas</button>` : ""}
      ${S.info.flowSkill && malas.length ? `<button class="btn peq primario" id="cRehacerMalas" title="Rehace en Flow solo las marcadas por el auditor, con su corrección">Rehacer las marcadas (${malas.length})</button>` : ""}
      ${S.info.flowSkill && img && est.animar ? `<button class="btn peq" id="cAnimar" title="Cuando ya estén las imágenes: elige ~1 de cada 3 (agua, vapor, pincel…; o las que marques con animar:true) y las anima en Flow, 8 s cada una">Animar las marcadas en Flow</button>` : ""}
      ${!S.info.flow && S.info.laptop ? `<button class="btn peq primario" id="cLaptop" ${faltan ? "" : "disabled"} title="La laptop (prendida, con la fábrica abierta y Tailscale) las hace en Flow y regresan solas">Generar en la laptop (Flow)</button>` : ""}
      ${!est.anuncios && S.info.apimart ? `<button class="btn peq" id="cAPIhist" ${faltan ? "" : "disabled"} title="Genera con APIMart (Nano Banana 2) las imágenes que faltan; cuesta unos centavos por imagen">Generar con APIMart</button>` : ""}
      ${S.info.flow || S.info.laptop ? "" : `<span class="estado">Flow solo está en la laptop: copia cada prompt, hazlo en Flow y súbelo aquí${S.info.apimart ? ", o usa APIMart" : ""}.</span>`}
      ${est.banco && S.info.espejo ? `<button class="btn peq" id="cEspejo" title="Manda al VPS las imágenes del banco y la música generada que aún no tenga">Enviar banco y música al VPS</button>` : ""}
    </div>
    <div class="grid" style="grid-template-columns:repeat(auto-fill,minmax(230px,1fr))">${cs.map((x) => `
      <div class="card" style="padding:10px">
        <div class="estado"><b style="color:var(--t)">Escena ${x.n}</b> · ${x.tipo === "cierre" && !img ? "cierre (sin clip)" : x.archivo ? `<span style="color:var(--ok)">✓ ${ORIGEN_CLIP[x.origen] || (img ? "imagen" : "clip")}</span>` : x.misma ? "<span class='estado'>misma imagen que la anterior</span>" : "<span style='color:var(--am)'>sin clip</span>"}</div>
        ${x.archivo && /\.(mp4|mov|webm|m4v)$/i.test(x.archivo) ? `<video src="/proyectos/${h(p.id)}/clips/${h(x.archivo)}" muted loop playsinline preload="metadata" style="width:100%;max-height:200px;border-radius:8px;background:#000;margin-top:6px" onmouseenter="this.play()" onmouseleave="this.pause()"></video>` : x.archivo ? `<img src="/proyectos/${h(p.id)}/clips/${h(x.archivo)}" style="width:100%;max-height:200px;object-fit:cover;border-radius:8px;margin-top:6px">` : ""}
        ${aud[x.n]?.ok === false ? `<div class="estado" style="color:var(--err,#e5534b);font-size:12px;margin-top:4px">⚠ ${h(aud[x.n].problema)}</div>` : aud[x.n]?.ok === null ? `<div class="estado" style="font-size:12px">${h(aud[x.n].problema)}</div>` : p.auditoria && x.archivo ? `<div class="estado" style="font-size:12px;color:var(--ok)">✓ auditada</div>` : ""}
        ${x.buscar ? `<div class="estado" style="font-size:12px">buscar: ${h(x.buscar)}</div>` : ""}
        ${x.tipo !== "cierre" || img ? `<div class="fila" style="margin-top:6px"><button class="mini" data-csub="${x.n}">${x.archivo ? "Cambiar" : "Subir"}</button>${S.info.flowSkill && x.archivo && !x.misma && x.flowPrompt ? `<button class="mini" data-crehacer="${x.n}" title="Vuelve a generar esta escena en Flow, imagen y animación (puedes escribir qué corregir)">Rehacer en Flow</button>` : ""}${S.info.flowSkill && x.archivo && x.cuadro && x.flowPrompt ? `<button class="mini" data-creanimar="${x.n}" title="La imagen está bien: solo vuelve a animarla (1 video)">Reanimar</button>` : ""}${est.banco ? `<button class="mini" data-cbanco="${x.n}" title="Imágenes de videos anteriores de este estilo">Banco</button>` : ""}<button class="mini" data-cpex="${x.n}" ${S.info.pexels ? "" : "disabled title='Pon PEXELS_API_KEY en el .env (gratis en pexels.com/api)'"}>Pexels</button>${x.flowPrompt ? `<button class="mini" data-cprom="${x.n}">Copiar prompt</button>` : ""}${x.archivo ? `<button class="mini" data-cdel="${x.n}">Quitar</button>` : ""}</div>` : ""}
      </div>`).join("")}</div>
    <div id="cBancoCaja"></div>
  </div>`;
}
async function abrirBanco(p, n) {
  const caja = $("#cBancoCaja"), x = (p.clips || []).find((c) => c.n === n) || {};
  caja.innerHTML = `<div class="card" style="margin-top:12px"><div class="estado">Cargando banco…</div></div>`;
  const { lista } = await api(`/api/banco?estilo=${encodeURIComponent(p.estilo)}`);
  const quiero = String(`${x.buscar} ${x.flowPrompt}`).toLowerCase().split(/[^a-z0-9]+/).filter((w) => w.length > 2);
  const pts = (b) => (b.etiquetas || []).filter((w) => quiero.includes(w)).length;
  lista.sort((a, b) => pts(b) - pts(a));
  caja.innerHTML = `<div class="card" style="margin-top:12px">
    <div class="fila" style="justify-content:space-between"><b>Banco · escena ${n}</b><button class="mini" id="cBancoCerrar">Cerrar</button></div>
    ${lista.length ? `<p class="estado">${lista.length} imágenes de videos anteriores (primero las que más se parecen a "${h(x.buscar || "")}"). Toca una para usarla.</p>
    <div class="grid" style="grid-template-columns:repeat(auto-fill,minmax(110px,1fr));gap:8px;max-height:420px;overflow:auto">${lista.map((b) => /\.(mp4|mov|webm|m4v)$/i.test(b.archivo)
      ? `<video src="/${h(b.ruta)}" muted preload="metadata" data-bsel="${h(b.archivo)}" title="${h(b.buscar || b.prompt)}" style="width:100%;aspect-ratio:9/16;object-fit:cover;border-radius:6px;cursor:pointer;background:#000"></video>`
      : `<img src="/${h(b.ruta)}" loading="lazy" data-bsel="${h(b.archivo)}" title="${h(b.buscar || b.prompt)}" style="width:100%;aspect-ratio:9/16;object-fit:cover;border-radius:6px;cursor:pointer">`).join("")}</div>`
    : `<p class="estado">El banco de este estilo está vacío. Se llena solo con las imágenes que generes con Flow (o subas) en cada video.</p>`}</div>`;
  $("#cBancoCerrar").onclick = () => (caja.innerHTML = "");
  for (const el of caja.querySelectorAll("[data-bsel]")) el.onclick = async () => { await api(`/api/proyectos/${p.id}/clip-banco`, "POST", { n, archivo: el.dataset.bsel }); avisar(`Escena ${n}: imagen del banco.`); abrir(p.id, { mantener: true }); };
  caja.scrollIntoView({ behavior: "smooth", block: "nearest" });
}
function eventoEnviarVPS(p) {
  if ($("#pSeg")) $("#pSeg").onchange = async (e) => { await api(`/api/proyectos/${p.id}`, "PATCH", { segundos: Number(e.target.value) || null }); avisar(e.target.value ? `El próximo guion se pide de ~${e.target.value} s.` : "Duración automática (corto/largo)."); };
  if ($("#pEnviarVPS")) $("#pEnviarVPS").onclick = async () => { const b = $("#pEnviarVPS"); b.disabled = true; avisar("Enviando al VPS…"); try { const r = await api("/api/banco/sincronizar", "POST", { id: p.id }); avisar(r.enviados ? `Listo: ${r.enviados} archivos enviados. Ya lo ves desde el celular.` : "El VPS ya tiene todo de este video."); } catch (e) { avisar(e.message, true); } b.disabled = false; };
}
function eventosClips(p) {
  if ($("#cLaptop")) $("#cLaptop").onclick = async () => {
    if (!confirm("La laptop va a generar en Flow las imágenes que faltan (gasta créditos de Flow). ¿Seguir?")) return;
    $("#cLaptop").disabled = true;
    try { await api(`/api/proyectos/${p.id}/flow-laptop`, "POST", {}); avisar("Listo, la laptop ya está generando. Cuando termine, las imágenes llegan solas: recarga en unos minutos."); }
    catch (e) { avisar(e.message, true); $("#cLaptop").disabled = false; }
  };
  if ($("#cAPIhist")) $("#cAPIhist").onclick = () => { const n = (p.clips || []).filter((x) => !x.archivo && !x.misma && (x.flowPrompt || x.buscar)).length; if (confirm(`Generar con APIMart ${n} imágenes (unos centavos cada una). ¿Seguir?`)) api(`/api/proyectos/${p.id}/apimart`, "POST", { max: Math.max(1, n) }).catch((e) => avisar(e.message, true)); };
  if ($("#cAPI")) $("#cAPI").onclick = () => api(`/api/proyectos/${p.id}/apimart`, "POST", { max: Number($("#cAPImax").value) || 8 }).catch((e) => avisar(e.message, true));
  if ($("#cAPItodas")) $("#cAPItodas").onclick = () => { if (confirm("Esto vuelve a generar TODAS las imágenes con APIMart (gasta créditos). ¿Seguir?")) api(`/api/proyectos/${p.id}/apimart`, "POST", { max: Number($("#cAPImax").value) || 8, todas: true }).catch((e) => avisar(e.message, true)); };
  if ($("#cProd")) $("#cProd").onclick = () => subir(p.id, "producto", "image/*");
  if ($("#cAuditar")) $("#cAuditar").onclick = () => api(`/api/proyectos/${p.id}/auditar`, "POST", {}).then(() => avisar("Auditando escenas… sale en la barra de clips.")).catch((e) => avisar(e.message, true));
  if ($("#cRehacerMalas")) $("#cRehacerMalas").onclick = () => { const aud = p.auditoria?.escenas || {}, ns = Object.keys(aud).filter((n) => aud[n].ok === false).map(Number); if (!confirm(`Rehacer en Flow ${ns.length} escena(s): ${ns.join(", ")}. Gasta créditos de Flow. ¿Seguir?`)) return; const notas = Object.fromEntries(ns.map((n) => [n, aud[n].correccion || ""])); api(`/api/proyectos/${p.id}/clips`, "POST", { escenas: ns, notas, conCuadros: $("#cCuadros") ? $("#cCuadros").checked : true }).then(() => avisar("Rehaciendo en Flow…")).catch((e) => avisar(e.message, true)); };
  for (const b of document.querySelectorAll("[data-creanimar]")) b.onclick = () => { const n = +b.dataset.creanimar; const nota = prompt(`Reanimar la escena ${n}: usa LA MISMA IMAGEN y solo cambia el movimiento (1 video de Flow).\nSi lo que está mal es la imagen (quién sale, el dibujo, la ropa, el lugar), cancela y usa «Rehacer en Flow».\n\nQué corregir del movimiento o de lo que dicen (opcional):`, ""); if (nota === null) return; api(`/api/proyectos/${p.id}/clips`, "POST", { escenas: [n], reanimar: true, notas: nota.trim() ? { [n]: nota.trim() } : {}, conCuadros: true }).then(() => avisar(`Reanimando la escena ${n}…`)).catch((e) => avisar(e.message, true)); };
  for (const b of document.querySelectorAll("[data-crehacer]")) b.onclick = () => { const n = +b.dataset.crehacer, sug = p.auditoria?.escenas?.[n]?.correccion || ""; const nota = prompt(`Rehacer la escena ${n} en Flow: imagen nueva + animación (gasta 2 créditos).\nQué corregir, en inglés o español (opcional; se suma al prompt):`, sug); if (nota === null) return; api(`/api/proyectos/${p.id}/clips`, "POST", { escenas: [n], notas: nota.trim() ? { [n]: nota.trim() } : {}, conCuadros: $("#cCuadros") ? $("#cCuadros").checked : true }).then(() => avisar(`Rehaciendo la escena ${n} en Flow…`)).catch((e) => avisar(e.message, true)); };
  if ($("#cAnimar")) $("#cAnimar").onclick = () => { if (confirm("Cada foto se convierte en un clip de video con Seedance 2.5 en APIMart (gasta créditos). ¿Seguir?")) api(`/api/proyectos/${p.id}/animar`, "POST", { max: Number($("#cAPImax")?.value) || 6 }).catch((e) => avisar(e.message, true)); };
  if ($("#avFuente")) $("#avFuente").onclick = () => subir(p.id, "avatar-fuente", "video/*");
  if ($("#avImagen")) $("#avImagen").onclick = () => subir(p.id, "avatar-imagen", "image/*");
  if ($("#avQuitar")) $("#avQuitar").onclick = async () => { await api(`/api/proyectos/${p.id}/archivo?tipo=avatar-imagen`, "DELETE"); abrir(p.id, { mantener: true }); };
  if ($("#avHacer")) $("#avHacer").onclick = () => { if (confirm("Esto manda tu video y el personaje a APIMart y gasta créditos de video. ¿Seguir?")) api(`/api/proyectos/${p.id}/avatar`, "POST", { motor: $("#avMotor").value, calidad: $("#avCalidad").value, descripcion: $("#avDesc")?.value, fondo: $("#avFondo")?.value }).catch((e) => avisar(e.message, true)); };
  for (const b of document.querySelectorAll("[data-pdel]")) b.onclick = async () => { await api(`/api/proyectos/${p.id}/archivo?tipo=producto&nombre=${encodeURIComponent(b.dataset.pdel)}`, "DELETE"); abrir(p.id, { mantener: true }); };
  if ($("#cEspejo")) $("#cEspejo").onclick = async () => { $("#cEspejo").disabled = true; avisar("Enviando al VPS…"); try { const r = await api("/api/banco/sincronizar", "POST"); avisar(r.enviados ? `Listo: ${r.enviados} archivos enviados al VPS.` : "El VPS ya tenía todo."); } catch (e) { avisar(e.message, true); } $("#cEspejo").disabled = false; };
  for (const b of document.querySelectorAll("[data-cbanco]")) b.onclick = () => abrirBanco(p, Number(b.dataset.cbanco));
  for (const b of document.querySelectorAll("[data-cpex]")) b.onclick = async () => {
    const x = (p.clips || []).find((c) => c.n == b.dataset.cpex) || {};
    const q = prompt("Buscar en Pexels (en inglés):", x.buscar || ""); if (!q?.trim()) return;
    b.disabled = true; b.textContent = "Buscando…";
    try { const r = await api(`/api/proyectos/${p.id}/clip-pexels`, "POST", { n: x.n, buscar: q.trim() }); avisar(`Escena ${x.n}: ${r.credito}`); abrir(p.id, { mantener: true }); }
    catch (e) { avisar(e.message, true); b.disabled = false; b.textContent = "Pexels"; }
  };
  if ($("#cModelo")) api("/api/ajustes").then((a) => { $("#cModelo").innerHTML = a.modelosFlowVideo.map((m) => `<option ${m === (a.flowVideo || "Veo 3.1 - Lite") ? "selected" : ""}>${h(m)}</option>`).join(""); $("#cModelo").onchange = () => api("/api/ajustes", "PUT", { flowVideo: $("#cModelo").value }); });
  if ($("#cAnimar")) $("#cAnimar").onclick = () => { if (faltanImg(p)) { if (!confirm(`Todavía faltan ${faltanImg(p)} imágenes. Conviene terminarlas antes. ¿Animar de todos modos las que ya tienen imagen?`)) return; } if (confirm("Esto gasta créditos de Flow (un video de 8 s por escena marcada; si no marcaste ninguna, la fábrica elige ~1 de cada 3). Solo pide las que aún no tienen animación. ¿Seguir?")) api(`/api/proyectos/${p.id}/animar-flow`, "POST", {}).then((r) => avisar(`Animando ${r.marcadas} escenas en Flow…`)).catch((e) => avisar(e.message, true)); };
  if ($("#cFlow")) $("#cFlow").onclick = () => { if (confirm("Esto gasta créditos de tu cuenta de Flow (un clip por escena que falte, más las imágenes si dejas 'personajes iguales') y usa automatización no oficial de la página de Flow. ¿Seguir?")) api(`/api/proyectos/${p.id}/clips`, "POST", { maxCreditos: $("#cMax")?.value, conCuadros: $("#cCuadros") ? $("#cCuadros").checked : true }).catch((e) => avisar(e.message, true)); };
  for (const b of document.querySelectorAll("[data-csub]")) b.onclick = () => subir(p.id, `clip&n=${b.dataset.csub}`, "video/*,image/*");
  for (const b of document.querySelectorAll("[data-cdel]")) b.onclick = async () => { await api(`/api/proyectos/${p.id}/archivo?tipo=clip&n=${b.dataset.cdel}`, "DELETE"); abrir(p.id, { mantener: true }); };
  for (const b of document.querySelectorAll("[data-cprom]")) b.onclick = () => { const g = S.guion || {}, e = g.escenas?.[b.dataset.cprom - 1] || {};
    const txt = [g.estiloVisual, g.personajes && `Characters (keep them identical in every shot): ${g.personajes}`, e.flowPrompt, "Vertical 9:16, cinematic, smooth camera, no text, no subtitles, no logos."].filter(Boolean).join(" ");
    navigator.clipboard.writeText(txt).then(() => avisar("Prompt copiado. En Flow: video 9:16.")); };
}

// ---------- de dónde salió la idea ----------
function panelInspiracion(p) {
  const i = p.inspiracion; if (!i) return "";
  const red = (u) => { try { const x = new URL(u); return x.hostname.replace(/^www\./, "").split(".")[0] + x.pathname.replace(/\/$/, "").slice(0, 40); } catch { return u.slice(0, 50); } };
  return `<details class="card" style="margin:0 0 14px;padding:12px 16px" ${i.enlaces.length ? "" : "open"}>
    <summary style="cursor:pointer;font-weight:600">Inspiración ${i.enlaces.length ? `· ${i.enlaces.length} enlace${i.enlaces.length > 1 ? "s" : ""}` : "· <span style='color:var(--am)'>sin enlace directo</span>"}${i.llegada ? ` · <span class="estado">${h(i.llegada)}</span>` : ""}</summary>
    ${i.enlaces.length ? `<ul style="margin:8px 0;padding-left:18px">${i.enlaces.map((u) => `<li><a href="${h(u)}" target="_blank" rel="noopener" style="color:var(--t)">${h(red(u))}</a></li>`).join("")}</ul>`
      : `<p class="estado">Esta idea no trae una publicación concreta que la respalde (salió de los patrones${i.fuente ? " del informe de " + h(i.fuente) : ""}). Tómala como hipótesis, no como algo que ya probó ser viral.</p>`}
    ${i.porque ? `<p class="estado"><b>Por qué debería funcionar:</b> ${h(i.porque)}</p>` : ""}
    ${i.porQueEstilo ? `<p class="estado"><b>Por qué este estilo:</b> ${h(i.porQueEstilo)}</p>` : ""}
    ${i.adaptacion ? `<p class="estado"><b>Adaptación:</b> ${h(i.adaptacion)}</p>` : ""}
  </details>`;
}

// ---------- música a la medida (ElevenLabs Music) ----------
const MU = {
  animo: { tierno: "tender, loving", esperanzador: "hopeful, uplifting", calmado: "calm, peaceful", alegre: "joyful, playful", nostalgico: "nostalgic, bittersweet", inspirador: "inspiring, cinematic build", curioso: "curious, light", epico: "epic, grand", misterioso: "mysterious, suspenseful", oscuro: "dark, unsettling" },
  instrumentos: { piano: "warm felt piano", cuerdas: "soft strings", guitarra: "acoustic guitar", marimba: "marimba and plucks", pads: "ambient synth pads", percusion: "light percussion", ukulele: "ukulele and claps", cello: "solo cello", drones: "low drones and textures", cajita: "music box" },
  ritmo: { lento: "slow tempo around 65-75 bpm", medio: "medium tempo around 90-100 bpm", rapido: "upbeat tempo around 115-125 bpm" },
  energia: { baja: "low energy, minimal and spacious", media: "moderate energy", alta: "high energy, rising build" },
};
const NOMBRES_MU = { animo: "Ánimo", instrumentos: "Instrumentos", ritmo: "Ritmo", energia: "Energía" };
function promptDeParametros(par, tema, conVoz) {
  const inst = (par.instrumentos || []).map((k) => MU.instrumentos[k]).filter(Boolean).join(", ") || "piano and soft strings";
  return `${MU.animo[par.animo] || "warm"} instrumental background music: ${inst}, ${MU.ritmo[par.ritmo] || ""}, ${MU.energia[par.energia] || ""}. For a short vertical social media video${tema ? ` about "${tema}"` : ""}.${conVoz ? " Sits low in the mix under a spoken voice, no busy melodies." : " Carries the video on its own (no voice), with a gentle arc."}${par.extra ? " " + par.extra + "." : ""} Instrumental only, no vocals, no lyrics. Clean ending.`;
}
function panelMusica(p, est) {
  const par = { ...(est.musicaIA.parametros || {}), ...(p.musicaParametros || {}) };
  const tiene = p.archivos?.find((n) => n.startsWith("musica."));
  const esMot = est.tipo === "motion", dur = p.tiempos?.duracion ?? (esMot && p.tieneFinal ? p.motion?.segundos : null);
  const sel = (k) => `<div><label>${NOMBRES_MU[k]}</label><select data-mu="${k}">${Object.keys(MU[k]).map((v) => `<option value="${v}" ${par[k] === v ? "selected" : ""}>${v[0].toUpperCase() + v.slice(1).replace("nostalgico", "nostálgico").replace("epico", "épico")}</option>`).join("")}</select></div>`;
  return `<section class="paso">${pasoCab(4, "musica", "Música a la medida (ElevenLabs)", `<button class="btn peq primario" id="muGenerar" ${!S.info.voz ? "disabled title='Pon ELEVENLABS_API_KEY en el .env'" : !dur ? `disabled title='${esMot ? "Primero renderiza el motion" : "Primero la voz"}: la música se hace del largo exacto'` : ""}>Generar e insertar</button>`)}
    <div class="cont">
      <div class="estado" id="est-musica">Ahora: ${tiene ? (p.musicaIA?.reusada ? "reutilizada de tu biblioteca" : p.musicaIA ? `a la medida (${p.musicaIA.segundos} s)` : "la que subiste") : "la de tu biblioteca musica/ (o el ambiente del estilo)"}</div>
      <div class="barra oculto" id="bar-musica"><div></div></div>
      <div id="muLibCaja" style="margin:10px 0"></div>
      ${tiene ? `<div class="fila" style="margin:8px 0"><audio controls src="/proyectos/${h(p.id)}/${h(tiene)}?v=${Date.now()}" style="flex:1"></audio><button class="mini" id="muQuitar">Quitar</button></div>` : ""}
      <div class="fila">${sel("animo")}${sel("ritmo")}${sel("energia")}</div>
      <label>Instrumentos</label>
      <div class="fila" id="muInst">${Object.keys(MU.instrumentos).map((k) => `<label class="estado" style="display:flex;gap:5px;align-items:center"><input type="checkbox" value="${k}" style="width:auto" ${(par.instrumentos || []).includes(k) ? "checked" : ""}>${{ cajita: "caja de música", percusion: "percusión" }[k] || k}</label>`).join("")}</div>
      <label>Algo más (opcional)</label><input id="muExtra" value="${h(par.extra || "")}" placeholder="p. ej. que termine en un acorde brillante, estilo lo-fi…">
      <label>Lo que se le pide a ElevenLabs (se arma solo con lo de arriba; puedes editarlo)</label>
      <textarea id="muPrompt" style="min-height:70px;font-size:13px"></textarea>
      <div class="fila" style="margin-top:6px">
        ${est.musicaIA.reusar ? `<label class="estado" style="display:flex;gap:6px;align-items:center"><input type="checkbox" id="muReusar" style="width:auto" checked> si ya hay una de este mismo tema, reutilizarla (no gasta)</label>` : ""}
        <span class="estado">Se hace del largo exacto${dur ? ` (unos ${Math.ceil(dur)} s)` : ""} y luego ${esMot ? "se mezcla con el video" : "se vuelve a sacar el video con ella"}.</span>
      </div>
    </div></section>`;
}
// pistas de la biblioteca: las generadas del nicho, las del estilo y las generales (se ajustan solas al largo del video)
async function bibliotecaMusica(p) {
  const caja = $("#muLibCaja"); if (!caja) return;
  let o; try { o = await api(`/api/proyectos/${p.id}/musicas`); } catch { return; }
  if (!o.lista.length) { caja.innerHTML = `<p class="estado">Aún no hay pistas para reutilizar en ${h(o.nicho)}. Las que generes aquí se guardan solas y aparecen en los demás videos de este nicho.</p>`; return; }
  const sel = o.elegida || o.recomendada, grupo = { generada: "Generadas en " + o.nicho, estilo: "Del estilo", general: "Biblioteca general" };
  const op = (x) => `<option value="${h(x.ruta)}" ${x.ruta === sel ? "selected" : ""}>${x.ruta === o.recomendada ? "★ " : ""}${h(x.nombre)}${x.segundos ? ` · ${x.segundos} s` : ""}${x.ruta === o.recomendada ? " (recomendada)" : ""}</option>`;
  caja.innerHTML = `<label>Reutilizar una pista (sin gastar): ${o.elegida ? "la que tiene este video" : "★ la que recomienda la fábrica"} viene seleccionada</label>
    <div class="fila"><select id="muLib" style="flex:1;min-width:220px">${Object.keys(grupo).map((g) => { const l = o.lista.filter((x) => x.origen === g); return l.length ? `<optgroup label="${h(grupo[g])}">${l.map(op).join("")}</optgroup>` : ""; }).join("")}</select>
      <button class="btn peq primario" id="muUsar">Usar esta en el video</button></div>
    <audio id="muEscuchar" controls preload="none" style="width:100%;margin-top:6px"></audio>
    <p class="estado" style="font-size:12px">Se ajusta sola al video: si es más corta se repite, si es más larga se corta con fundido. ${!o.elegida && !p.archivos?.find((n) => n.startsWith("musica.")) ? "Si no eliges, el video sale con la recomendada." : ""}</p>`;
  const lib = $("#muLib"), oir = $("#muEscuchar");
  oir.src = "/" + encodeURI(lib.value);
  lib.onchange = () => { oir.src = "/" + encodeURI(lib.value); oir.play().catch(() => {}); };
  $("#muUsar").onclick = async () => {
    const hay = !!p.tiempos;
    await api(`/api/proyectos/${p.id}/musica-elegir`, "POST", { ruta: lib.value, rehacer: hay && p.tieneFinal });
    avisar(p.tieneFinal ? "Pista puesta. Volviendo a sacar el video con ella…" : "Pista puesta: el video saldrá con ella.");
    abrir(p.id, { mantener: true });
  };
}
function eventosMusica(p, est) {
  const leer = () => ({ ...Object.fromEntries([...document.querySelectorAll("[data-mu]")].map((x) => [x.dataset.mu, x.value])),
    instrumentos: [...document.querySelectorAll("#muInst input:checked")].map((x) => x.value), extra: $("#muExtra").value.trim() });
  let editado = false, tocado = false;
  const armar = () => { if (!editado) $("#muPrompt").value = promptDeParametros(leer(), p.tema || p.titulo, p.conVoz !== false); };
  for (const x of document.querySelectorAll("[data-mu], #muInst input, #muExtra")) x.oninput = x.onchange = () => { tocado = true; armar(); };
  $("#muPrompt").oninput = () => (editado = true);
  // estilos con prompt propio (Corporativo, ráfaga): se parte del que arma el servidor, no del de piano suave; los selectores lo cambian solo si los mueves
  // (24 nov 2026: antes se saltaba si ya había selectores guardados y SRYLED salió con piano «tierno»; ahora siempre parte del del estilo)
  if (est.musicaIA?.prompt) api(`/api/proyectos/${p.id}/musica`).then((r) => { if (!editado && r?.prompt) $("#muPrompt").value = r.prompt; }).catch(() => armar());
  else armar();
  bibliotecaMusica(p);
  $("#muGenerar").onclick = async () => {
    const parametros = leer();
    await api(`/api/proyectos/${p.id}`, "PATCH", { musicaParametros: parametros });
    const reusar = $("#muReusar") ? $("#muReusar").checked && !editado : false;
    api(`/api/proyectos/${p.id}/musica`, "POST", { prompt: $("#muPrompt").value, propio: editado || tocado, reusar, insertar: true }).then(() => avisar("Componiendo la música… luego se vuelve a sacar el video.")).catch((e) => avisar(e.message, true));
  };
  if ($("#muQuitar")) $("#muQuitar").onclick = async () => { await api(`/api/proyectos/${p.id}/archivo?tipo=musica`, "DELETE"); if (est.tipo === "motion" && p.tieneFinal) await api(`/api/proyectos/${p.id}/remezclar`, "POST"); abrir(p.id, { mantener: true }); };
}

function panelFondo(p) {
  const f = p.fondo, propio = p.archivos?.find((n) => n.startsWith("fondo-propio.")), musica = p.archivos?.find((n) => n.startsWith("musica."));
  const sugerido = p.fondoBuscar || S.guion?.fondo?.buscar || "";
  return `<div style="margin-top:14px;padding-top:12px;border-top:1px dashed var(--b)">
    <div class="estado" id="est-fondo">Fondo: ${f ? (f.tipo === "degradado" ? "degradado animado" : `${f.tipo === "video" ? "video" : "foto"}${f.credito ? " · " + h(f.credito) : propio ? " · el tuyo" : ""}`) : "se prepara junto con la voz"}</div>
    <div class="barra oculto" id="bar-fondo"><div></div></div>
    <div class="fila" style="margin-top:8px">
      ${propio ? `<span class="chip">Tu fondo: ${h(propio)}</span><button class="mini" data-quitar="fondo">Quitar</button>`
        : `<input id="fBuscar" value="${h(sugerido)}" placeholder="${S.info.pexels ? "Buscar en Pexels (en inglés): rain window night" : "Pon PEXELS_API_KEY en el .env para buscar clips"}" style="max-width:340px">
           <button class="btn peq" id="fOtro" ${p.tiempos ? "" : "disabled"}>${f && f.tipo !== "degradado" ? "Buscar otro" : "Buscar fondo"}</button>`}
      <button class="btn peq" id="fSubir">Subir mi fondo</button>
      ${musica ? `<span class="chip">Música: ${h(musica)}</span><button class="mini" data-quitar="musica">Quitar</button>` : `<button class="btn peq" id="mSubir">Subir música</button>`}
    </div>
    <label>Clip con Google Flow (9:16, cámara lenta)</label>
    <textarea id="flowPrompt" style="min-height:58px;font-size:13px" placeholder="Prompt en inglés para Flow/Veo">${h(p.flowPrompt || S.guion?.fondo?.flowPrompt || "")}</textarea>
    <div class="fila" style="margin-top:6px">
      <button class="btn peq" id="flowCopiar">Copiar prompt</button>
      <button class="btn peq" id="flowGenerar" ${S.info.flow ? "" : "disabled title='Abre Flow Studio (flow-mcp) para usar esto'"}>Generar en Flow</button>
      <span class="estado">Tope de créditos</span><input id="flowMax" type="number" value="25" min="1" style="width:80px">
      ${!S.info.flow ? `<span class="estado">Flow no está abierto: copia el prompt, hazlo en Flow y súbelo con "Subir mi fondo".</span>` : ""}
    </div>
    ${propio ? `<input id="fBuscar" type="hidden"><button id="fOtro" class="oculto"></button>` : ""}${musica ? `<button id="mSubir" class="oculto"></button>` : ""}
  </div>`;
}

// ---------- Corporativo: material real de la marca (el guion lo nombra en "fuente") ----------
function panelMaterial(p) {
  const xs = p.material || [];
  const usados = new Set((p.guion?.escenas || []).map((e) => String(e.fuente || "").replace(/^material\//, "")).filter(Boolean));
  const faltan = [...usados].filter((u) => !xs.some((x) => x === u || x.replace(/\.[^.]+$/, "").toLowerCase() === u.replace(/\.[^.]+$/, "").toLowerCase()));
  return `<div class="card" style="margin:8px 0;padding:12px"><b>Material real</b> <span class="estado">— videos y fotos de la marca. Súbelos con el nombre que usa el guion (V1.mp4, I2.jpg…).</span>
    <div class="fila" style="margin-top:8px;gap:6px;flex-wrap:wrap">${xs.map((x) => `<span class="chip">${h(x)} <button class="mini" data-quitarmat="${h(x)}" title="Quitar">×</button></span>`).join("") || `<span class="estado">Todavía no hay material.</span>`}</div>
    ${faltan.length ? `<div class="nota" style="margin-top:6px">El guion usa y no está: ${faltan.map(h).join(", ")}. Esas escenas toman la imagen anterior.</div>` : ""}
    <button class="btn peq" id="matSubir" style="margin-top:8px">Subir video o foto</button></div>`;
}

// ---------- Short 3D (Corporativo con planos de Blender): los hace Claude Code con la skill del Documental 3D ----------
async function pintarTresd(p) {
  const caja = $("#tresdPanel"); if (!caja) return;
  let t; try { t = await api(`/api/proyectos/${p.id}/tresd`); } catch (e) { caja.innerHTML = `<span class="estado">${h(e.message)}</span>`; return; }
  caja.innerHTML = `<b>Planos 3D (Blender, vertical)</b> <span class="estado">— ${t.planos.length} plano(s), ${t.hechos} con clip. Los construye Claude Code con la skill del Documental 3D y quedan en material/ como 3D-eNN.mp4.</span>
    <div class="fila" style="margin-top:8px;gap:6px;flex-wrap:wrap">${t.planos.map((x) => `<span class="chip ${x.clip ? "ok" : ""}">${h(x.id)} · ${h(x.familia || "?")} · ${x.segundos || "?"} s${x.clip ? " ✓" : ""}</span>`).join("")}</div>
    <div class="fila" style="margin-top:8px"><button class="btn peq" id="tresdPedido">📋 Pedido para Claude Code (3D)</button>
    <span class="estado">${t.hechos === t.planos.length ? "Todo el 3D listo: «Sacar el video»." : "Renderiza en la laptop (horas de gráfica): Claude Code avisa antes."}</span></div>`;
  $("#tresdPedido").onclick = () => copiarTexto(t.pedido, "Copiado: pégalo en Claude Code abierto en la carpeta de la fábrica.");
}

// ---------- Cine · Toma continua (Wan 3.0): costo, referencias y botón que confirma el gasto ----------
async function pintarWan(p) {
  const caja = $("#wanPanel"); if (!caja) return;
  let w; try { w = await api(`/api/proyectos/${p.id}/wan`); } catch (e) { caja.innerHTML = `<span class="estado">${h(e.message)}</span>`; return; }
  const refs = Object.entries(w.refs || {});
  caja.innerHTML = `<b>Wan 3.0 · ${w.tomas ? `tomas de cine (${w.tomas.length} por generar${w.tomas.length ? ": escenas " + w.tomas.map((t) => t.n).join(", ") : ""})` : "toma continua"}</b> <span class="estado">— ${w.tomas ? "solo las escenas con «wan» en el guion; las demás usan tu material real." : "un solo plano con diálogo y sonido. Lo único que gasta es el clip."}</span>
    <div class="fila" style="margin-top:8px;align-items:center;gap:8px">
      <select id="wanMotor" style="width:auto"><option value="apimart" ${w.motor === "apimart" ? "selected" : ""}>APIMart (dólares)</option><option value="higgsfield" ${w.motor === "higgsfield" ? "selected" : ""}>Higgsfield (créditos de tu plan)${w.higgsfield?.ok ? "" : " · no listo aquí"}</option><option value="comfy" ${w.motor === "comfy" ? "selected" : ""}>MiniMax H3 · Comfy Cloud (dólares, estimado)</option></select>
      <select id="wanModelo" style="width:auto">${Object.entries(w.modelos).map(([k, n]) => `<option value="${k}" ${k === w.modelo ? "selected" : ""}>${h(n)}</option>`).join("")}</select>
      <select id="wanRes" style="width:auto">${w.resoluciones.map((r) => `<option ${r === w.resolucion ? "selected" : ""}>${r}</option>`).join("")}</select>
      ${w.tomas ? `<span class="estado">${w.segundos} s en total</span><input id="wanSeg" type="hidden" value="${w.segundos}">` : `<input id="wanSeg" type="number" min="2" max="30" value="${w.segundos}" style="width:70px"><span class="estado">s</span>`}
      <b id="wanCosto">${w.motor === "higgsfield" ? (w.creditos ? `${w.creditos} créditos` : "créditos: ver en Higgsfield") : `≈ US$ ${w.costo}`}</b><span class="estado">${w.motor === "higgsfield" ? (w.higgsfield?.ok ? `disponibles: ${h(w.higgsfield.creditos || "?")}` : h(w.higgsfield?.error || "")) : `(tope US$ ${w.tope})`}</span>
    </div>
    ${refs.length ? `<div class="fila" style="margin-top:8px;gap:6px">${refs.map(([k, f]) => `<figure style="margin:0;text-align:center"><img src="/proyectos/${h(p.id)}/refs/${h(f)}?v=${Date.now()}" style="height:70px;border-radius:6px"><figcaption class="estado">${h(k)}</figcaption></figure>`).join("")}</div>` : `<div class="estado" style="margin-top:6px">Las hojas de referencia de los personajes se hacen solas antes del clip (centavos).</div>`}
    <div class="fila" style="margin-top:8px"><button class="btn peq primario" id="wanIr" ${(w.tomas && !w.tomas.length) ? "disabled" : ""}>${w.tomas ? "Generar las tomas con Wan" : w.clip ? "Rehacer con Wan" : "Generar con Wan"}</button>
    ${w.clip ? `<span class="estado">Ya hay un clip: «Sacar el video» lo usa sin volver a gastar.</span>` : ""}</div>`;
  const recalcular = async (confirmar = false) => api(`/api/proyectos/${p.id}/wan`, "POST", { motor: $("#wanMotor").value, modelo: $("#wanModelo").value, resolucion: $("#wanRes").value, duracion: +$("#wanSeg").value, confirmar });
  const txtCosto = (c) => (c.motor === "higgsfield" ? (c.creditos ? `${c.creditos} créditos de Higgsfield` : "créditos de Higgsfield (no pude calcularlos)") : c.motor === "comfy" ? `≈ US$ ${c.costo} de GPU en Comfy Cloud (estimado: lo real lo dice el uso de Comfy)` : `≈ US$ ${c.costo} en APIMart`);
  $("#wanMotor").onchange = async () => { try { await recalcular(); pintarWan(p); } catch (e) { avisar(e.message, true); } };
  for (const sel of ["#wanModelo", "#wanRes", "#wanSeg"]) $(sel).onchange = async () => { try { const c = await recalcular(); $("#wanCosto").textContent = txtCosto(c); } catch (e) { avisar(e.message, true); } };
  $("#wanIr").onclick = async () => {
    try {
      const c = await recalcular();
      if (!confirm(`${c.motor === "comfy" ? "MiniMax H3 (Comfy Cloud)" : "Wan 3.0"} va a generar ${c.segundos} s${c.motor === "comfy" ? " (1080p)" : ` a ${c.resolucion}`}.\nCosto: ${txtCosto(c)} (se cobra aunque no te guste el resultado).\n¿Generar?`)) return;
      await recalcular(true); avisar("Wan en camino: tarda varios minutos."); abrir(p.id, { mantener: true });
    } catch (e) { avisar(e.message, true); }
  };
}

function subir(id, tipo, aceptar) {
  const inp = document.createElement("input"); inp.type = "file"; inp.accept = aceptar;
  inp.onchange = async () => {
    const f = inp.files[0]; if (!f) return;
    avisar(`Subiendo ${f.name}…`);
    const r = await fetch(`/api/proyectos/${id}/archivo?tipo=${tipo}`, { method: "POST", headers: { "x-nombre": encodeURIComponent(f.name) }, body: f });
    if (!r.ok) return avisar("No se pudo subir el archivo.", true);
    avisar("Archivo subido."); abrir(id, { mantener: true });
  };
  inp.click();
}

function marcarSucio() { S.sucio = true; pintarProyecto(); }

function pintarEscenas() {
  const cont = $("#escenas"); if (!cont) return;
  const est = estiloDe(S.actual.estilo) || {};
  const g = S.guion;
  if (!g) { cont.innerHTML = ""; return; }
  const opciones = (lista, v) => (lista || []).map((o) => `<option ${o === v ? "selected" : ""}>${h(o)}</option>`).join("") + (v && !(lista || []).includes(v) ? `<option selected>${h(v)}</option>` : "");
  cont.innerHTML = g.escenas.map((e, i) => `
    <div class="escena" data-i="${i}">
      <div class="n">${i + 1}</div>
      <select data-k="tipo" title="Tipo">${opciones(est.tipos, e.tipo)}</select>
      <select data-k="visual" title="Fondo" style="${est.visuales?.length ? "" : "visibility:hidden"}">${opciones(est.visuales, e.visual)}</select>
      <textarea data-k="texto" placeholder="Lo que dice la voz">${h(e.texto ?? e.voz ?? "")}</textarea>
      <div class="acc"><button class="mini" data-a="sube" title="Subir">↑</button><button class="mini" data-a="baja" title="Bajar">↓</button><button class="mini" data-a="borra" title="Quitar">✕</button>${S.actual.tieneVoz && S.actual.conVoz !== false && !est.wan ? `<button class="mini" data-voz="${i}" title="Rehacer solo la voz de esta escena (las demás se quedan como están) y volver a unirla">🎙</button>` : ""}</div>
      <div></div><div></div><div></div>
      <div class="extra">
        <select data-k="sfx" title="Efecto de sonido"><option value="">Sin efecto</option>${S.info.efectos.map((f) => `<option ${[].concat(e.sfx || [])[0] === f ? "selected" : ""}>${f}</option>`).join("")}</select>
        ${e.tipo === "dato" ? `<input data-k="cifra" placeholder="Cifra (37 %)" value="${h(e.cifra)}"><input data-k="fuente" placeholder="Fuente corta" value="${h(e.fuente)}">` : ""}
        ${["titulo", "regla"].includes(e.tipo) ? `<input data-k="etiqueta" placeholder="Etiqueta (${e.tipo === "regla" ? "REGLA" : "RELATO"})" value="${h(e.etiqueta)}">` : ""}
        ${["reloj", "telefono"].includes(e.visual) ? `<input data-k="hora" placeholder="Hora (3:00)" value="${h(e.hora)}">` : ""}
        ${e.visual === "imagen" ? `<input data-k="imagen" placeholder="img/archivo.jpg" value="${h(e.imagen)}">` : ""}
      </div>
      ${est.camposAvanzados ? `<div></div><div></div><div></div><textarea data-json="1" class="json" spellcheck="false" style="grid-column:4/5;font:12px/1.4 ui-monospace,monospace;min-height:54px" placeholder='{"mapa": {"enfocar": "MEX"}}'>${h(JSON.stringify(Object.fromEntries(est.camposAvanzados.filter((k) => e[k] !== undefined).map((k) => [k, e[k]]))) === "{}" ? "" : JSON.stringify(Object.fromEntries(est.camposAvanzados.filter((k) => e[k] !== undefined).map((k) => [k, e[k]]))))}</textarea>` : ""}
    </div>`).join("");
  for (const row of cont.querySelectorAll(".escena")) {
    const i = Number(row.dataset.i);
    for (const el of row.querySelectorAll("[data-k]")) {
      el.oninput = el.onchange = (ev) => {
        // escenas que solo traen "voz" (Estatuas, Historia): se edita y se guarda ahí mismo
        const k = el.dataset.k === "texto" && g.escenas[i].texto === undefined && g.escenas[i].voz !== undefined ? "voz" : el.dataset.k, v = el.value;
        // pegaste un guion completo (el JSON de Claude) dentro de una escena: se toma como el guion entero
        if (el.dataset.k === "texto" && /^\s*[{\[]/.test(v) && /escenas/.test(v)) {
          el.disabled = true;
          api(`/api/proyectos/${S.actual.id}/guion-pegado`, "POST", { texto: v })
            .then(() => { S.sucio = false; avisar("Pegaste un guion completo: lo tomé como el guion entero. Ahora dale Rehacer voz."); abrir(S.actual.id, { mantener: true }); })
            .catch((e) => { el.disabled = false; avisar(e.message, true); });
          return;
        }
        if (v === "" && k !== "texto" && k !== "voz") delete g.escenas[i][k]; else g.escenas[i][k] = v;
        if (!S.sucio) { S.sucio = true; const der = $(".paso .der"); if (der && !$("#gGuardar")) { der.insertAdjacentHTML("afterbegin", `<button class="btn primario peq" id="gGuardar">Guardar cambios</button>`); $("#gGuardar").onclick = guardarGuion; } }
        if (ev.type === "change" && ["tipo", "visual"].includes(k)) pintarEscenas();
      };
    }
    const js = row.querySelector("[data-json]");
    if (js) js.oninput = () => {
      try {
        const v = js.value.trim() ? JSON.parse(js.value) : {};
        for (const k of est.camposAvanzados) delete g.escenas[i][k];
        for (const k of est.camposAvanzados) if (v[k] !== undefined) g.escenas[i][k] = v[k];
        js.style.borderColor = "";
        if (!S.sucio) { S.sucio = true; const der = $(".paso .der"); if (der && !$("#gGuardar")) { der.insertAdjacentHTML("afterbegin", `<button class="btn primario peq" id="gGuardar">Guardar cambios</button>`); $("#gGuardar").onclick = guardarGuion; } }
      } catch { js.style.borderColor = "var(--a)"; }
    };
    for (const b of row.querySelectorAll("[data-voz]")) b.onclick = async () => {
      const p = S.actual, conVideo = !!p.tieneFinal;
      if (!confirm(`¿Rehago solo la voz de la escena ${i + 1}? Las demás se quedan como están${conVideo ? " y luego vuelvo a sacar el video" : ""}. Gasta solo esa escena de ElevenLabs.`)) return;
      try {
        if (S.sucio) await guardarGuion();
        await api(`/api/proyectos/${p.id}/voz`, "POST", { escenas: [i], render: conVideo });
        avisar(`Rehaciendo la voz de la escena ${i + 1}${conVideo ? " (luego el video)" : ""}.`);
      } catch (e) { avisar(e.message, true); }
    };
    for (const b of row.querySelectorAll("[data-a]")) b.onclick = () => {
      const a = b.dataset.a, es = g.escenas;
      if (a === "borra") es.splice(i, 1);
      if (a === "sube" && i > 0) [es[i - 1], es[i]] = [es[i], es[i - 1]];
      if (a === "baja" && i < es.length - 1) [es[i + 1], es[i]] = [es[i], es[i + 1]];
      marcarSucio();
    };
  }
}

async function guardarGuion() {
  S.guion.escenas = S.guion.escenas.filter((e) => (e.texto || e.voz || "").trim() || e.duracion);
  if (!S.guion.escenas.length) return avisar("El guion está vacío.", true);
  await api(`/api/proyectos/${S.actual.id}/guion`, "PUT", S.guion);
  S.sucio = false; avisar("Guion guardado."); S.proyectos = await api("/api/proyectos"); abrir(S.actual.id, { mantener: true });
}

// ---------- plan del día (informe de la mañana → 5 videos) ----------
function tarjetaPlan(plan) {
  const TIPO = { short: "Short", largo: "Largo 16:9", experimento: "Experimento" };
  if (!plan.videos?.length) return `<div class="card" style="margin-bottom:16px"><b>Plan del día</b><p class="estado">Todavía no hay plan. Se arma solo cuando llega el informe de la mañana de Muse (con PROPUESTAS_JSON).</p><div class="fila"><button class="btn peq" id="pdArmar">Armar con el último informe</button></div></div>`;
  const conGuion = plan.videos.filter((v) => v.guion?.escenas?.length).length;
  const filas = plan.videos.map((v, i) => {
    const s = v.guion?.subir || {}, titulo = s.titulos?.[0] || v.base?.frase || v.base?.idea || "";
    const estado = v.creado ? `<a href="#${h(v.creado)}" data-abrir="${h(v.creado)}" style="color:var(--a)">creado ✓</a>` : v.guion?.escenas?.length ? "guion listo" : `<span style="color:var(--rojo,#e66)" title="${h(v.errorGuion || "")}">sin guion</span>`;
    const insp = (v.inspiracion || [])[0];
    return `<tr><td>${i + 1}</td><td><b>${TIPO[v.tipo] || v.tipo}</b></td><td>${h(titulo)}${v.guion?.escenas?.[0]?.voz ? `<div class="estado">Gancho: ${h(v.guion.escenas[0].voz)}</div>` : ""}<div class="estado">${h(v.base?.motivo || "")}${insp ? ` · <a href="${h(insp)}" target="_blank" rel="noopener" style="color:var(--a)">inspiración</a>` : ""}</div></td><td style="white-space:nowrap">${h(v.horario?.cuando || "sin hueco")}</td><td style="white-space:nowrap">${estado}</td></tr>`;
  }).join("");
  return `<div class="card" style="margin-bottom:16px"><div class="fila" style="justify-content:space-between"><b>Plan del día · ${h(plan.dia || "")}</b><span class="estado">${h(plan.informe || "")}</span></div>
    ${(plan.avisos || []).map((a) => `<div class="nota" style="margin:6px 0">${h(a)}</div>`).join("")}
    <table style="width:100%;border-collapse:collapse;margin-top:6px;font-size:14px"><tbody>${filas}</tbody></table>
    ${plan.videos.some((v) => !v.guion) ? `<p class="estado">${plan.videos.find((v) => v.errorGuion) ? `La IA no pudo escribir los guiones (${h(plan.videos.find((v) => v.errorGuion).errorGuion)}). ` : ""}Para los que no tienen guion, dile a Claude Code: <code>escribe los guiones del plan</code> y recarga.</p>` : ""}
    <p class="estado">Estos 5 se crean con el botón de aquí. «Crear y hacer todas», más abajo, hace las propuestas de la investigación que tengas elegida, no las del plan.</p>
    <div class="fila" style="margin-top:8px">${conGuion ? `<button class="btn primario peq" id="pdCrear" title="Crea los que falten y manda a la fila los que aún no se han hecho (los terminados no se repiten)">Crear y hacer los ${conGuion} del plan</button>` : ""}<button class="btn peq" id="pdArmar" title="Vuelve a leer el último informe (no pisa los guiones ya escritos)">Rehacer con el último informe</button></div></div>`;
}

// ---------- imágenes del día (Monarca) ----------
function tarjetaImagenes(d) {
  const im = d.imagenes || [], hechas = im.filter((x) => x.archivo).length, conFondo = im.filter((x) => x.fondo).length;
  const cab = `<div class="fila" style="justify-content:space-between"><b>Imágenes del día${d.fecha ? ` · ${h(d.fecha)}` : ""}</b><span class="estado">${h(d.informe || "")}</span></div>`;
  if (!d.fecha) return `<div class="card" style="margin-bottom:16px">${cab}<p class="estado">10 imágenes de frase con fondo de Flow, copy y hora, para la página de Facebook, grupos e Instagram. Se arman solas cuando llega el informe de Muse.</p><div class="fila"><button class="btn peq" id="imArmar">Armar con el último informe</button></div></div>`;
  if (!im.length) return `<div class="card" style="margin-bottom:16px">${cab}<p class="estado">${d.errorIA ? `La IA no pudo escribirlas (${h(d.errorIA)}). ` : ""}Faltan las frases: dile a Claude Code <code>escribe las imágenes del día</code> y recarga.</p><div class="fila"><button class="btn peq" id="imArmar">Volver a leer el último informe</button></div></div>`;
  const red = (x) => ["Página de FB", x.instagram ? "Instagram" : "", x.grupos ? "grupos de FB" : ""].filter(Boolean).join(" + ");
  const tarjetas = im.map((x) => `<div style="width:190px;flex:0 0 auto">
      ${x.archivo ? `<img src="/imagenes-dia/${h(d.fecha)}/${h(x.archivo)}?v=${h(x.hash || "")}" style="width:190px;border-radius:8px;display:block">` : `<div style="width:190px;height:237px;border-radius:8px;background:var(--b);display:flex;align-items:center;justify-content:center;text-align:center;padding:10px;font-size:13px">${x.fondo ? "falta componer" : "sin fondo de Flow"}<br><br>${h(x.frase)}</div>`}
      <div class="estado" style="margin-top:4px"><b>${x.n}. ${h(x.hora)}</b> · ${h(red(x))}${x.sinReferencia ? ` · <span style="color:var(--rojo,#e66)">sin referencia</span>` : ""}${x.inspiradaEn?.[0] ? ` · <a href="${h(x.inspiradaEn[0])}" target="_blank" rel="noopener" style="color:var(--a)">inspiración</a>` : ""}</div>
      <details><summary class="estado" style="cursor:pointer">copy y editar</summary>
        <textarea data-imf="${x.n}" style="min-height:60px;font-size:12px" title="Frase de la imagen">${h(x.frase)}</textarea>
        <input data-ima="${x.n}" value="${h(x.autor || "")}" placeholder="Autor (solo cita real)" style="font-size:12px">
        <textarea data-imc="${x.n}" style="min-height:120px;font-size:12px" title="Copy">${h(x.copy)}</textarea>
        <input data-imh="${x.n}" value="${h((x.hashtags || []).join(" "))}" style="font-size:12px" title="Hashtags (los grupos van sin ellos)">
        <div class="fila" style="gap:6px;font-size:12px"><input data-imhora="${x.n}" value="${h(x.hora)}" style="width:70px;font-size:12px" title="Hora (CDMX)"><span class="estado" title="La página de Facebook lleva todas">Página de Facebook ✓</span></div>
        <div class="fila" style="gap:10px;font-size:12px"><label><input type="checkbox" data-imig="${x.n}" ${x.instagram ? "checked" : ""}> también Instagram</label><label><input type="checkbox" data-imgr="${x.n}" ${x.grupos ? "checked" : ""}> también grupos de Facebook</label></div>
        <button class="mini" data-imguardar="${x.n}">Guardar</button></details></div>`).join("");
  return `<div class="card" style="margin-bottom:16px">${cab}
    <p class="estado">${im.length} escritas · ${conFondo} con fondo de Flow · ${hechas} listas. La página de Facebook lleva todas; Instagram y los grupos, las marcadas. Cada copy cierra invitando a compartir; en los grupos van sin hashtags.</p>
    <div style="display:flex;gap:12px;overflow-x:auto;padding:6px 0">${tarjetas}</div>
    <div class="fila" style="margin-top:8px">
      ${conFondo < im.length ? `<button class="btn primario peq" id="imFlow" title="Pide a Flow los fondos que falten (gasta créditos de la cuenta elegida) y pone la frase">Generar en Flow los ${im.length - conFondo} fondos que faltan</button>` : ""}
      ${conFondo ? `<button class="btn peq" id="imComponer" title="Vuelve a poner las frases sobre los fondos (gratis)">Componer de nuevo</button>` : ""}
      <button class="btn peq" id="imArmar" title="Vuelve a leer el último informe (no pisa lo escrito)">Releer informe</button>
      <a class="btn peq" href="/imagenes-dia/${h(d.fecha)}/textos.txt" target="_blank">Ver todos los textos</a></div>
    ${hechas && S.info.ghl ? `<div style="margin-top:12px"><b>Programar en GoHighLevel</b> <span class="estado">cada imagen a su hora del día que elijas (hora CDMX); las que ya pasaron se saltan</span>
      <div class="fila" style="margin-top:8px"><span class="estado">Publicar el día</span> <input type="date" id="imPublicar" value="${h(diaParaPublicar(d))}" style="width:auto"></div>
      <div class="fila" id="imCuentas" style="margin:8px 0;flex-wrap:wrap"><span class="estado">cargando cuentas…</span></div>
      <div class="fila"><button class="btn peq" id="imSim">1 · Simular</button><button class="btn peq" id="imProg" style="background:var(--rojo,#e66);color:#fff">2 · Programar en GHL</button></div>
      <div id="imRes" class="estado" style="margin-top:6px"></div></div>` : hechas ? `<p class="estado">Para programarlas pon GHL_TOKEN y GHL_LOCATION_ID en el .env.</p>` : ""}
  </div>`;
}

// el primer día cuyas horas todavía no pasan: hoy si aún no es la primera hora, si no mañana (nunca antes del día de las imágenes)
function diaParaPublicar(d) {
  const ahora = new Date(Date.now() - 6 * 3600e3), hoy = ahora.toISOString().slice(0, 10), hm = ahora.toISOString().slice(11, 16);
  const primera = (d.imagenes || []).map((x) => x.hora).sort()[0] || "08:00";
  let dia = hm < primera ? hoy : new Date(Date.parse(hoy) + 864e5).toISOString().slice(0, 10);
  return d.fecha > dia ? d.fecha : dia;
}
async function conectarImagenes(d, recargar) {
  const post = (cuerpo) => api("/api/imagenes-dia", "POST", { fecha: d.fecha, publicar: $("#imPublicar")?.value || "", ...cuerpo });
  if ($("#imArmar")) $("#imArmar").onclick = async () => { avisar("Leyendo el último informe…"); try { const r = await post({ accion: "armar" }); avisar(r.imagenes?.length ? `${r.imagenes.length} imágenes escritas.` : "Informe leído. Faltan las frases: dile a Claude Code «escribe las imágenes del día»."); recargar(); } catch (e) { avisar(e.message, true); } };
  if ($("#imFlow")) $("#imFlow").onclick = async () => { if (!confirm("Esto pide los fondos a Google Flow y GASTA créditos de la cuenta de Flow elegida. ¿Seguir?")) return; try { await post({ accion: "flow" }); avisar("En la fila: fondos de Flow y luego las frases encima. Recarga cuando termine."); } catch (e) { avisar(e.message, true); } };
  if ($("#imComponer")) $("#imComponer").onclick = async () => { try { await post({ accion: "componer" }); avisar("Componiendo… recarga en un momento."); } catch (e) { avisar(e.message, true); } };
  for (const b of document.querySelectorAll("[data-imguardar]")) b.onclick = async () => {
    const n = b.dataset.imguardar, v = (k) => document.querySelector(`[data-${k}="${n}"]`);
    try {
      await post({ accion: "editar", n: Number(n), cambios: { frase: v("imf").value, autor: v("ima").value, copy: v("imc").value, hashtags: v("imh").value.split(/[\s,]+/).filter(Boolean), hora: v("imhora").value, instagram: v("imig").checked, grupos: v("imgr").checked } });
      avisar(`Imagen ${n} guardada${d.imagenes.find((x) => x.n === Number(n))?.frase !== v("imf").value ? ": dale «Componer de nuevo» para que salga la frase nueva" : ""}.`);
    } catch (e) { avisar(e.message, true); }
  };
  if (!$("#imCuentas")) return;
  let cs = [], aj = {};
  try { [cs, aj] = await Promise.all([api("/api/ghl/cuentas"), api("/api/ajustes")]); } catch (e) { $("#imCuentas").textContent = e.message; return; }
  const sirven = cs.filter((a) => !a.caducada && (/facebook|instagram/.test(a.plataforma) || /group/i.test(a.tipo)));
  const antes = aj.ghlImagenes?.monarca || aj.ghlCuentas?.monarca || [];
  const tipo = (a) => (/group/i.test(`${a.tipo} ${a.plataforma}`) ? "grupo" : a.plataforma);
  $("#imCuentas").innerHTML = sirven.length ? sirven.map((a) => `<label style="margin-right:12px"><input type="checkbox" data-imcta="${h(a.id)}" ${antes.includes(a.id) || (!antes.length && /monarca/i.test(a.nombre)) ? "checked" : ""}> ${h(a.nombre)} <span class="estado">(${h(tipo(a))})</span></label>`).join("")
    + (sirven.some((a) => tipo(a) === "grupo") ? "" : `<div class="estado" style="width:100%">No veo grupos de Facebook conectados: en GHL → Social Planner → Settings → conecta los grupos donde eres admin y dale «Actualizar cuentas» en un video.</div>`)
    : "No hay cuentas de Facebook ni Instagram conectadas en GHL.";
  const elegidas = () => [...document.querySelectorAll("[data-imcta]")].filter((x) => x.checked).map((x) => x.dataset.imcta);
  const pintar = (r, sim) => { $("#imRes").innerHTML = `${sim ? "<b>Simulación</b> (no se publicó nada): " : "<b>Programado:</b> "}${r.hechos.map((x) => `${x.n} ${h(x.hora)} → ${h(x.destino)} (${h(x.cuentas.join(", "))})`).join(" · ") || "nada nuevo"}${r.saltadas.length ? `<br>Se saltan: ${h(r.saltadas.join(" · "))}` : ""}`; };
  $("#imSim").onclick = async () => { try { pintar(await post({ accion: "simular", cuentas: elegidas() }), true); } catch (e) { avisar(e.message, true); } };
  $("#imProg").onclick = async () => { if (!confirm(`Se programan en GHL las imágenes para el ${$("#imPublicar").value} en las cuentas elegidas, cada una a su hora. ¿Seguir?`)) return; $("#imProg").disabled = true;
    try { pintar(await post({ accion: "programar", cuentas: elegidas() }), false); avisar("Imágenes programadas en GHL."); } catch (e) { avisar(e.message, true); } finally { $("#imProg").disabled = false; } };
}

// ---------- investigador ----------
const marcarAcento = (t) => h(t).replace(/\*([^*]+)\*/g, "<em style='color:var(--a)'>$1</em>");
const lista = (v) => String(v || "").split(/[,\n]/).map((x) => x.trim()).filter(Boolean);

async function investigador(archivo) {
  S.actual = null; S.vista = "inv"; parar(); pintarLista(); history.replaceState(null, "", "#investigador");
  const d = await api("/api/investigacion");
  const c = d.config, nq = `nicho=${encodeURIComponent(c.id)}`;
  const estilosBase = S.info.estilos.filter((e) => e.listo); // para elegir cuáles puede proponer este nicho
  const permitidos = c.estilos || [];
  archivo = archivo || d.lista[0]?.archivo;
  const inv = archivo ? await api(`/api/investigacion/${archivo}`) : null;
  const plan = c.id === "monarca" ? await api("/api/plan-dia").catch(() => ({})) : null;
  const imgDia = c.id === "monarca" ? await api("/api/imagenes-dia").catch(() => null) : null;
  $("#main").innerHTML = `
    <h1>Investigador de virales</h1>
    <div class="fila" style="margin:-4px 0 10px"><label style="margin:0">Nicho</label><select id="iNicho" style="width:auto;font-weight:600">${d.nichos.map((n) => `<option value="${h(n.id)}" ${n.id === c.id ? "selected" : ""}>${h(n.nombre)}</option>`).join("")}</select><button class="btn peq" id="iNuevoNicho" title="Otra marca o página con sus propias cuentas, público y estilos">+ Nuevo nicho</button></div>
    <p class="sub">Revisa lo que está funcionando en <b>${h(c.nombre)}</b> y te propone videos originales en sus estilos. Cada nicho tiene sus cuentas, hashtags, público, cierres y estilos.</p>
    ${!d.ia ? `<div class="nota">Sin IA conectada: pon <code>GEMINI_API_KEY</code> (gratis en aistudio.google.com) en el <code>.env</code>, o pídeselo a <b>Claude Code</b> en la carpeta de la fábrica: <code>investiga mi nicho y dame frases virales</code> (o <code>convierte los informes pendientes</code>). Recarga esta página al terminar.</div>` : `<div class="estado" style="margin-bottom:8px">Motor: ${h(d.motor)}</div>`}
    ${d.pendientes?.length ? `<div class="nota">Informes guardados sin convertir: ${d.pendientes.map(h).join(", ")}. ${d.ia ? "Se reintentan solos cada 15 minutos (Gemini a veces está saturado)." : "Dile a Claude Code: <code>convierte los informes pendientes</code>."}</div>` : ""}
    ${plan ? tarjetaPlan(plan) : ""}
    ${imgDia ? tarjetaImagenes(imgDia) : ""}
    <details class="card" style="margin-bottom:16px"><summary style="cursor:pointer;font-weight:600">Importar un informe (Gemini Deep Research, muse.ai…)</summary>
      <p class="estado">1) Copia el prompt y pégalo en Gemini con <b>Deep Research</b>. 2) Copia el informe que te dé y pégalo abajo. También puedes soltar archivos .md/.txt/.csv en <code>investigacion/entrada/</code> o mandarlos desde n8n.</p>
      <div class="fila"><button class="btn peq" id="iPrompt">Copiar prompt para Deep Research</button></div>
      <textarea id="iInforme" placeholder="Pega aquí el informe completo" style="min-height:120px;margin-top:10px"></textarea>
      <div class="fila" style="margin-top:8px"><input id="iFuente" value="gemini" style="max-width:200px" title="De dónde viene"><button class="btn primario peq" id="iImportar">Importar y proponer</button></div>
    </details>
    ${!d.apify ? `<div class="nota">Sin <code>APIFY_TOKEN</code> investiga con búsqueda web: sirve, pero <b>sin métricas reales</b> (vistas, guardados, compartidos). Con Apify mide de verdad lo viral en TikTok e Instagram.</div>` : ""}
    <details class="card" ${inv ? "" : "open"} style="margin-bottom:16px"><summary style="cursor:pointer;font-weight:600">Nicho ${h(c.nombre)}: público, referencias y estilos</summary>
      <div class="fila" style="align-items:flex-start">
        <div style="flex:1;min-width:260px"><label>Nombre</label><input id="iNombre" value="${h(c.nombre)}">
          <label>Audiencia</label><textarea id="iDesc">${h(c.descripcion)}</textarea>
          <label>Sobre la marca (qué sí y qué no)</label><textarea id="iMarca">${h(c.marca)}</textarea>
          <label>Cierres que autorizas (uno por línea, tal cual se dirán; vacío = sin "comenta X")</label>
          <textarea id="iCierres" placeholder="Comenta RUTINA y te mando gratis tu checklist">${h((c.cierres || []).join("\n"))}</textarea>
          <label>Cómo adaptar al público (va tal cual a la IA)</label><textarea id="iAdapta">${h(c.adaptacion || "")}</textarea>
          <label>Reglas de tono (qué sí y qué no)</label><textarea id="iReglas">${h(c.reglas || "")}</textarea>
          <label>Canal con que nacen los videos</label><input id="iCanal" value="${h(c.canal || "")}" placeholder="@tucanal"></div>
        <div style="flex:1;min-width:260px"><label>Cuentas de TikTok de referencia (una por línea)</label><textarea id="iTk" placeholder="@cuenta">${h(c.cuentasTiktok.join("\n"))}</textarea>
          <label>Cuentas de Instagram de referencia</label><textarea id="iIg" placeholder="@cuenta">${h(c.cuentasInstagram.join("\n"))}</textarea>
          <label>Hashtags (sin #, separados por coma)</label><input id="iHash" value="${h(c.hashtags.join(", "))}">
          <label>Búsquedas</label><input id="iBus" value="${h(c.busquedas.join(", "))}">
          <div class="fila"><div><label>Últimos días</label><input id="iDias" type="number" value="${c.dias}" style="width:100px"></div><div><label>Por hashtag</label><input id="iPor" type="number" value="${c.porFuente}" style="width:100px"></div><div><label>Propuestas</label><input id="iProp" type="number" value="${c.propuestas}" style="width:100px"></div></div></div>
      </div>
      <label style="margin-top:12px">Estilos que puede proponer (ninguno marcado = todos)</label>
      <div class="fila" style="gap:4px 14px">${[...estilosBase.filter((e) => e.tipo !== "motion"), { id: "motion", nombre: "Motion graphics" }].map((e) => `<label class="estado" style="display:flex;gap:6px;align-items:center;margin:0"><input type="checkbox" data-iest="${h(e.id)}" style="width:auto" ${permitidos.includes(e.id) ? "checked" : ""}> ${h(e.nombre)}</label>`).join("")}</div>
      ${permitidos.filter((id) => estiloDe(id)?.opciones?.length).map((id) => `<div class="fila" style="margin-top:8px"><span class="estado">${h(estiloNombre(id))}:</span>${estiloDe(id).opciones.map((o) => `<select data-iop="${h(id)}|${h(o.clave)}" style="width:auto" title="${h(o.nombre)}">${Object.entries(o.valores).map(([k, v]) => `<option value="${h(k)}" ${(c.opciones?.[id]?.[o.clave] || Object.keys(o.valores)[0]) === k ? "selected" : ""}>${h(o.nombre)}: ${h(v)}</option>`).join("")}</select>`).join("")}</div>`).join("")}
      <label class="estado" style="display:flex;gap:6px;align-items:center;margin-top:8px"><input type="checkbox" id="iHistoria" style="width:auto" ${c.historia ? "checked" : ""}> Pedir al menos una historia con Flow por investigación</label>
      <div class="fila" style="margin-top:14px"><button class="btn" id="iGuardar">Guardar</button></div>
    </details>
    <div class="fila">${inv ? `<button class="btn" id="iRehacer" title="Vuelve a sacar las propuestas de esta misma investigación con los estilos y cierres de hoy (no gasta Apify)">Volver a proponer</button>` : ""}${inv && (S.proyectos || []).some((p) => p.desdeInvestigacion?.archivo === archivo && p.estado?.render !== "listo") ? `<button class="btn" id="iHacerCreados" title="Los videos que ya creaste desde esta investigación y tienen guion, pero aún no video: los manda a hacer uno tras otro (voz, imágenes de Flow y video)">Hacer los ya creados</button>` : ""}${inv ? `<button class="btn" id="iTodas" title="Crea un video por cada propuesta de la investigación elegida en la lista de al lado (no las del plan del día) y los manda a hacer">Crear y hacer todas (de esta investigación)</button>` : ""}<button class="btn primario" id="iCorrer" ${!d.ia || d.trabajando ? "disabled" : ""} title="${d.ia ? "" : "Necesita GEMINI_API_KEY o ANTHROPIC_API_KEY"}">Investigar ahora</button>
      ${d.lista.length ? `<select id="iHist" style="width:auto">${d.lista.map((x) => `<option value="${h(x.archivo)}" ${x.archivo === archivo ? "selected" : ""}>${new Date(x.fecha).toLocaleString()} · ${x.propuestas} propuestas${x.modo === "web" ? " · sin métricas" : ` · ${x.analizadas} analizadas`}</option>`).join("")}</select>` : ""}
      ${S.info.flow ? `<label class="estado" style="display:flex;gap:6px;align-items:center"><input type="checkbox" id="iFlow" style="width:auto" ${localStorage.getItem("invFlow") === "1" ? "checked" : ""}> Fondos con Google Flow (gasta créditos) · tope <input id="iFlowMax" type="number" min="1" value="${h(localStorage.getItem("invFlowMax") || "25")}" style="width:70px"></label>` : `<span class="estado" title="Abre Flow Studio (flow-mcp) para generar los fondos con Flow">Flow cerrado: los fondos salen de Pexels</span>`}
      ${S.info.voz ? `<label class="estado" style="display:flex;gap:6px;align-items:center"><input type="checkbox" id="iMusica" style="width:auto" ${localStorage.getItem("invMusica") === "1" ? "checked" : ""}> Música a la medida con ElevenLabs (gasta créditos; en frases reutiliza por tema)</label>` : ""}
      <span class="estado" id="est-investigar">${d.trabajando ? "Trabajando…" : ""}</span></div>
    <div class="barra ${d.trabajando ? "" : "oculto"}" id="bar-investigar"><div></div></div>
    ${inv ? `
      ${inv.errores?.length ? `<div class="nota">Avisos: ${inv.errores.map(h).join("<br>")}</div>` : ""}
      <div class="card" style="margin:16px 0"><h2>Lo que está funcionando</h2><ul style="margin:8px 0 0;padding-left:18px;color:var(--t2)">${(inv.patrones || []).map((x) => `<li>${h(x)}</li>`).join("")}</ul></div>
      <div class="grid" style="grid-template-columns:repeat(auto-fill,minmax(330px,1fr))">${inv.propuestas.map((p) => `
        <div class="card">
          <div class="estado">${esViral(p) ? `<b style="color:var(--ok)" title="Nace de una publicación que ya funcionó">● Viral</b>` : `<b style="color:var(--a)" title="No trae enlace a una publicación viral real: es solo una hipótesis">● Sin referencia viral</b>`} · <b style="color:var(--t)" title="${h(p.porQueEstilo || "")}">${h(nombreEstiloProp(p.estilo))}</b> · ${h(p.tema || "")}${p.origen === "en" ? ` · <span title="Tendencia en inglés">🇺🇸→🇲🇽</span>` : ""}${p.llegada ? ` · <b style="color:${p.llegada === "aún no llega" ? "var(--ok)" : p.llegada === "poco en español" ? "var(--am)" : "var(--t2)"}">${h(p.llegada)}</b>` : ""}</div>
          <div style="font-size:19px;line-height:1.35;margin:6px 0 8px;font-family:Georgia,serif">${marcarAcento(p.frase)}</div>
          ${p.autor ? `<div class="estado">— ${h(p.autor)}</div>` : ""}
          ${p.cierre ? `<div class="estado" style="margin-top:4px">Cierre: ${h(p.cierre)}</div>` : ""}
          <details style="margin-top:8px"><summary class="estado" style="cursor:pointer">Por qué y clip</summary>
            ${p.porQueEstilo ? `<p class="estado"><b>Por qué este estilo:</b> ${h(p.porQueEstilo)}</p>` : ""}
            ${p.idea ? `<p class="estado"><b>Idea:</b> ${h(p.idea)}</p>` : ""}
            <p class="estado">${h(p.porque || "")}</p>
            ${p.adaptacion ? `<p class="estado"><b>Adaptación:</b> ${h(p.adaptacion)}</p>` : ""}
            ${(p.inspiradaEn || []).length ? `<p class="estado">Inspirada en: ${p.inspiradaEn.map((u, i) => `<a href="${h(u)}" target="_blank" style="color:var(--t2)">[${i + 1}]</a>`).join(" ")}</p>` : ""}
            <pre class="subir" style="max-height:120px">${h(p.flowPrompt || "")}</pre>
          </details>
          <div class="fila" style="margin-top:10px"><button class="btn primario peq" data-hacer="${p.n}" title="Escribe el guion, hace la voz y renderiza el video completo">Crear y hacer 9:16</button><button class="btn peq" data-crear="${p.n}" title="Solo crea el proyecto para que lo revises antes">Solo crear</button><button class="btn peq" data-copiar="${p.n}">Copiar prompt Flow</button></div>
        </div>`).join("")}</div>
      ${inv.publicaciones?.length ? `<details class="card" style="margin-top:16px"><summary style="cursor:pointer;font-weight:600">Publicaciones analizadas (${inv.publicaciones.length})</summary>
        <div style="overflow:auto"><table style="width:100%;font-size:13px;border-collapse:collapse;margin-top:8px">${inv.publicaciones.map((x, i) => `<tr style="border-bottom:1px solid var(--b)"><td>${i + 1}</td><td>${h(x.red)}</td><td><a href="${h(x.url)}" target="_blank" style="color:var(--t)">@${h(x.autor)}</a></td><td>${(x.vistas || 0).toLocaleString()} vistas</td><td>${x.rebase ? x.rebase + "× seguidores" : ""}</td><td>${(x.guardados || 0).toLocaleString()} guard.</td><td>${(x.compartidos || 0).toLocaleString()} comp.</td><td style="color:var(--t2)">${h((x.texto || "").slice(0, 80))}</td></tr>`).join("")}</table></div></details>` : ""}`
    : `<p class="estado" style="margin-top:14px">Todavía no hay investigaciones.</p>`}`;
  $("#iGuardar").onclick = async () => {
    const opciones = {}; for (const sel of document.querySelectorAll("[data-iop]")) { const [e, k] = sel.dataset.iop.split("|"); (opciones[e] ||= {})[k] = sel.value; }
    await api("/api/investigacion", "PUT", { id: c.id, nombre: $("#iNombre").value, descripcion: $("#iDesc").value, marca: $("#iMarca").value,
      adaptacion: $("#iAdapta").value, reglas: $("#iReglas").value, canal: $("#iCanal").value.trim(), historia: $("#iHistoria").checked,
      estilos: [...document.querySelectorAll("[data-iest]")].filter((x) => x.checked).map((x) => x.dataset.iest), opciones: { ...(c.opciones || {}), ...opciones }, cierres: $("#iCierres").value.split("\n").map((x) => x.trim()).filter(Boolean),
      cuentasTiktok: lista($("#iTk").value), cuentasInstagram: lista($("#iIg").value), hashtags: lista($("#iHash").value).map((x) => x.replace(/^#/, "")),
      busquedas: lista($("#iBus").value), dias: Number($("#iDias").value), porFuente: Number($("#iPor").value), propuestas: Number($("#iProp").value) });
    avisar("Nicho guardado.");
  };
  $("#iCorrer").onclick = async () => { if (S.info.apify && !confirm("Esto trae publicaciones con Apify y GASTA de tu saldo (tope de unos $1.5 USD por investigación; tu plan gratis da $5 al mes). ¿Seguir?")) return; await $("#iGuardar").onclick(); api("/api/investigacion", "POST", { nicho: c.id }).catch((e) => avisar(e.message, true)); };
  for (const a of document.querySelectorAll("[data-abrir]")) a.onclick = (e) => { e.preventDefault(); abrir(a.dataset.abrir); };
  if (imgDia) conectarImagenes(imgDia, () => investigador(archivo));
  if ($("#pdArmar")) $("#pdArmar").onclick = async () => { avisar("Armando el plan con el último informe…"); try { await api("/api/plan-dia", "POST", { accion: "armar", nicho: "monarca" }); avisar("Plan del día listo."); investigador(archivo); } catch (e) { avisar(e.message, true); } };
  if ($("#pdCrear")) $("#pdCrear").onclick = async () => { try { const r = await api("/api/plan-dia", "POST", { accion: "crear", fecha: plan.dia, musica: conMusica(), flow: conFlow() }); const nuevos = r.hechos.filter((x) => x.id && !x.ya).length, enFila = r.hechos.filter((x) => x.enFila === true).length, malos = r.hechos.filter((x) => x.error), f = r.hechos.filter((x) => x.pendiente).length; avisar(`${nuevos} videos del plan creados; ${enFila} en la fila de trabajo (imágenes de Flow → voz → video, uno tras otro)${f ? `; ${f} esperan guion` : ""}${malos.length ? `. No entraron: ${malos.map((x) => `${x.id} (${x.error})`).join(" | ")}` : ""}.`, !!malos.length); S.proyectos = await api("/api/proyectos"); pintarLista(); investigador(archivo); } catch (e) { avisar(e.message, true); } };
  $("#iPrompt").onclick = async () => navigator.clipboard.writeText(await api(`/api/investigacion/prompt?${nq}`)).then(() => avisar("Prompt copiado. Pégalo en Gemini con Deep Research."));
  $("#iImportar").onclick = async () => {
    const texto = $("#iInforme").value.trim(); if (texto.length < 80) return avisar("Pega el informe completo.", true);
    $("#iImportar").disabled = true; avisar("Importando…");
    try { const r = await api("/api/investigacion/importar", "POST", { texto, nicho: c.id, fuente: $("#iFuente").value || "informe" }); avisar(r.pendiente ? "Guardado. Pídele a Claude Code que lo convierta." : "Recibido. Convirtiendo en propuestas… (aparecen aquí solas)"); investigador(); }
    catch (e) { avisar(e.message, true); $("#iImportar").disabled = false; }
  };
  const conFlow = () => { const c = $("#iFlow"); if (!c) return null; localStorage.setItem("invFlow", c.checked ? "1" : "0"); localStorage.setItem("invFlowMax", $("#iFlowMax").value); return c.checked ? { maxCreditos: Number($("#iFlowMax").value) || 25 } : null; };
  const conMusica = () => { const c = $("#iMusica"); if (!c) return false; localStorage.setItem("invMusica", c.checked ? "1" : "0"); return c.checked; };
  const hacerTodo = async (pid) => { const r = await api(`/api/proyectos/${pid}/todo`, "POST", { flow: conFlow(), musica: conMusica() }); return !r.motionPendiente; };
  if ($("#iHacerCreados")) $("#iHacerCreados").onclick = async () => {
    try {
      const r = await api(`/api/investigacion/${archivo}/hacer-creados`, "POST", { flow: conFlow() || undefined });
      avisar(r.enFila.length ? `En fila ${r.enFila.length} videos; se hacen uno tras otro.${r.sinGuion.length ? ` ${r.sinGuion.length} siguen sin guion: dile a Claude Code «escribe los guiones pendientes».` : ""}` : r.sinGuion.length ? `Ninguno tiene guion todavía (${r.sinGuion.length}). Dile a Claude Code «escribe los guiones pendientes».` : "No hay videos pendientes de esta investigación.", !r.enFila.length);
      S.proyectos = await api("/api/proyectos"); pintarLista();
    } catch (e) { avisar(e.message, true); }
  };
  if ($("#iTodas")) $("#iTodas").onclick = async () => {
    const f = conFlow();
    const virales = inv.propuestas.filter(esViral), sinRef = inv.propuestas.length - virales.length;
    if (!virales.length) return avisar("Ninguna propuesta trae una publicación viral real detrás. Investiga de nuevo (con Apify o un informe con enlaces) antes de hacer videos.", true);
    if (!confirm(`Se crearán ${virales.length} videos 9:16${sinRef ? ` (se saltan ${sinRef} sin referencia viral)` : ""}, cada uno en el estilo que el investigador eligió, y se harán completos uno tras otro.${f ? ` Los fondos se harán con Google Flow (gasta créditos, tope ${f.maxCreditos} por clip).` : " Los fondos salen de Pexels."} Los motion graphics quedan listos para que Claude Code los construya. ¿Seguir?`)) return;
    let ok = 0, motion = 0, sinGuion = 0; const fallos = [];
    for (const pr of virales) {
      try { const p = await api(`/api/investigacion/${archivo}/crear`, "POST", { n: pr.n, formato: "9:16", canal: c.canal || localStorage.getItem("canal") || "" }); if (p.guionPendiente) sinGuion++; else if (await hacerTodo(p.id)) ok++; else motion++; }
      catch (e) { fallos.push(`#${pr.n}: ${e.message}`); }
    }
    S.proyectos = await api("/api/proyectos"); pintarLista();
    avisar(`Quedaron en fila ${ok} de ${virales.length}. Míralos en la lista de la izquierda.${motion ? ` ${motion} motion graphics: la fábrica les hace la voz primero; cuando termine, dile a Claude Code "haz los pendientes".` : ""}${sinGuion ? ` ${sinGuion} quedaron creados sin guion (Gemini no respondió): dile a Claude Code "escribe los guiones pendientes".` : ""}${fallos.length ? " No se pudo: " + fallos.join(" | ") : ""}`, !!fallos.length);
  };
  if ($("#iRehacer")) $("#iRehacer").onclick = async () => { await $("#iGuardar").onclick(); api(`/api/investigacion/${archivo}/reproponer`, "POST").then(() => avisar("Volviendo a proponer… (aparecen aquí solas)")).catch((e) => avisar(e.message, true)); };
  if ($("#iHist")) $("#iHist").onchange = (e) => investigador(e.target.value);
  $("#iNicho").onchange = async (e) => { await api("/api/investigacion/activo", "PUT", { id: e.target.value }); investigador(); };
  $("#iNuevoNicho").onclick = async () => { const nombre = prompt("Nombre del nicho nuevo (p. ej. la página o marca):"); if (!nombre?.trim()) return; await api("/api/investigacion/nichos", "POST", { nombre }); avisar("Nicho creado: llénalo y dale Guardar."); investigador(); };
  for (const b of document.querySelectorAll("[data-copiar]")) b.onclick = () => navigator.clipboard.writeText(inv.propuestas.find((x) => x.n == b.dataset.copiar).flowPrompt || "").then(() => avisar("Prompt copiado."));
  for (const b of document.querySelectorAll("[data-crear],[data-hacer]")) b.onclick = async () => {
    const hacer = b.dataset.hacer != null; b.disabled = true; b.textContent = "Creando…";
    try {
      const p = await api(`/api/investigacion/${archivo}/crear`, "POST", { n: Number(b.dataset.crear ?? b.dataset.hacer), formato: "9:16", canal: c.canal || localStorage.getItem("canal") || "" });
      if (p.guionPendiente) avisar(`Creado sin guion (${p.aviso}). En Claude Code di: escribe el guion de ${p.id}`, true);
      else if (hacer && !(await hacerTodo(p.id))) avisar(`Brief listo. La fábrica está haciendo la voz; cuando termine (punto de voz en verde), dile a Claude Code: haz los pendientes`);
      S.proyectos = await api("/api/proyectos"); S.vista = null; abrir(p.id);
    } catch (e) { avisar(e.message, true); b.disabled = false; b.textContent = hacer ? "Crear y hacer 9:16" : "Solo crear"; }
  };
}

// ---------- vista previa en vivo ----------
function montarVista() {
  const p = S.actual, cont = $("#pantalla"); if (!cont) return;
  const [W, H] = ({ "16:9": [1920, 1080], "1:1": [1080, 1080], "4:5": [1080, 1350] })[p.formato] || [1080, 1920];
  const ancho = p.formato === "16:9" ? Math.min(560, cont.parentElement.clientWidth || 560) : p.formato === "1:1" || p.formato === "4:5" ? 380 : 300;
  const k = ancho / W;
  cont.style.width = ancho + "px"; cont.style.height = H * k + "px";
  cont.innerHTML = `<iframe src="/estilos/${p.estilo}/plantilla.html?p=${encodeURIComponent(p.id)}&f=${encodeURIComponent(p.formato)}&v=${Date.now()}" width="${W}" height="${H}" style="transform:scale(${k})"></iframe>`;
  const iframe = cont.querySelector("iframe"), audio = $("#vAudio");
  const R = (S.reproductor = { t: 0, jugando: false, raf: 0, ultimo: 0 });
  const dur = () => iframe.contentWindow?.__duracion || p.tiempos?.duracion || 1;
  const fmt = (s) => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, "0")}`;
  const pintar = () => { const w = iframe.contentWindow; if (w?.__listo) w.__seek(R.t); $("#scrub").value = Math.round((R.t / dur()) * 1000); $("#reloj").textContent = `${fmt(R.t)} / ${fmt(dur())}`; };
  const bucle = (ahora) => {
    if (!R.jugando) return;
    if (audio && !audio.paused && p.tieneVoz && !p.tiempos?.prueba) R.t = audio.currentTime; else R.t += (ahora - (R.ultimo || ahora)) / 1000;
    R.ultimo = ahora;
    if (R.t >= dur()) { R.t = dur(); alternar(false); }
    pintar(); R.raf = requestAnimationFrame(bucle);
  };
  const alternar = (on = !R.jugando) => {
    R.jugando = on; $("#play").textContent = on ? "❚❚" : "▶"; R.ultimo = 0;
    if (audio) { if (on) { audio.currentTime = R.t; audio.play().catch(() => {}); } else audio.pause(); }
    if (on) R.raf = requestAnimationFrame(bucle);
  };
  R.parar = () => { R.jugando = false; cancelAnimationFrame(R.raf); audio?.pause(); };
  $("#play").onclick = () => alternar();
  $("#scrub").oninput = (e) => { R.t = (e.target.value / 1000) * dur(); if (audio) audio.currentTime = R.t; pintar(); };
  iframe.onload = () => { const espera = setInterval(() => { const w = iframe.contentWindow; if (!w || !iframe.isConnected) return clearInterval(espera); if (w.__listo || w.__error) { clearInterval(espera); R.t = Math.min(1, dur()); pintar(); } }, 100); };
}
function parar() { S.reproductor?.parar?.(); }

// ---------- progreso en vivo ----------
function mostrarProgreso(paso, ev) {
  const b = $(`#bar-${paso}`), e = $(`#est-${paso}`);
  if (!b || !e) return;
  const activo = ["trabajando", "en-fila"].includes(ev.estado);
  b.classList.toggle("oculto", !activo);
  if (ev.progreso != null) b.firstElementChild.style.width = `${Math.round(ev.progreso * 100)}%`;
  if (activo) e.textContent = ev.msg || "Trabajando…";
}

// barra fija: qué está haciendo la fábrica y botón para soltar lo trabado
async function barraCola() {
  let b = $("#barraCola");
  if (!b) { b = document.createElement("div"); b.id = "barraCola"; b.style.cssText = "position:fixed;left:12px;right:12px;bottom:12px;z-index:50;display:none;gap:10px;align-items:center;justify-content:space-between;background:#1b1b22;border:1px solid #44444f;border-radius:10px;padding:8px 12px;font-size:13px;box-shadow:0 4px 18px #0008"; document.body.appendChild(b); }
  try {
    const c = await api("/api/cola");
    if (!c.actual && !c.esperando.length) { b.style.display = "none"; return; }
    const N = { guion: "guion", voz: "voz", fondo: "imágenes", musica: "música", render: "render" };
    b.innerHTML = `<span>${c.actual ? `Haciendo: <b>${h(N[c.actual.paso] || c.actual.paso)}</b> de «${h(c.actual.id)}» · ${c.actual.minutos} min` : "Nada en marcha"}${c.esperando.length ? ` · ${c.esperando.length} en fila (${c.esperando.map((t) => h(N[t.paso] || t.paso)).join(", ")})` : ""}</span><button class="btn peq" id="cancelarCola">Cancelar todo</button>`;
    b.style.display = "flex";
    $("#cancelarCola").onclick = async () => {
      if (!confirm("¿Cancelar lo que se está haciendo y vaciar la fila? Lo ya generado se queda.")) return;
      const r = await api("/api/cola/cancelar", "POST");
      avisar(`Cancelado (${r.cancelados}). Ya puedes volver a darle.`); barraCola();
      S.proyectos = await api("/api/proyectos"); pintarLista(); if (S.actual) abrir(S.actual.id, { mantener: true });
    };
  } catch {}
}
setInterval(barraCola, 5000);

function escuchar() {
  const es = new EventSource("/api/eventos");
  es.onmessage = async (m) => {
    const ev = JSON.parse(m.data);
    if (ev.id === "_flow") { avisar(ev.msg, ev.estado === "error"); cargar(); if ($("#vFlow")) ventanaCuentasFlow(); return; }
    if (ev.id === "_imagenes") { // fondos de Flow y composición de las imágenes del día
      if (ev.estado === "listo") avisar(ev.paso === "fondo" ? "Imágenes del día: fondos de Flow listos y frases puestas." : "Imágenes del día compuestas.");
      if (ev.estado === "error") avisar(ev.msg, true);
      if (S.vista === "inv" && ["listo", "error"].includes(ev.estado)) investigador();
      else if (S.vista === "inv" && ev.msg && ev.estado === "trabajando") avisar(ev.msg);
      return;
    }
    if (S.vista === "estudio" && ev.id === "_imagenes" && ["listo", "error"].includes(ev.estado)) { clearTimeout(S.relojEstudio); S.relojEstudio = setTimeout(() => estudioVista(S.estudio?.marca, S.estudio?.lote), 500); }
    if (S.vista === "trauma" && ev.id && !ev.id.startsWith("_")) { // Trauma: refresca la tarjeta al terminar cada paso
      const est = document.querySelector(`[data-trprog="${CSS.escape(ev.id)}"]`); if (est && ev.msg) est.textContent = ev.msg;
      if (["listo", "error"].includes(ev.estado)) { clearTimeout(S.relojTrauma); S.relojTrauma = setTimeout(traumaVista, 400); }
    }
    if (ev.id === "_ugc") { // Anuncios UGC por combinaciones
      if (ev.estado === "listo") { const r = ev.resultado || {}; avisar(`Listos ${r.hechos?.length || 0} anuncios${r.faltantes?.length ? ` (faltan escenas: ${r.faltantes.join(", ")})` : ""}.`, !!r.faltantes?.length); }
      if (ev.estado === "error") avisar(ev.msg, true);
      if (S.vista === "ugc") { if (["listo", "error"].includes(ev.estado)) anunciosUGC(); else if ($("#ugProg")) $("#ugProg").textContent = ev.msg || ""; }
      return;
    }
    if (ev.id === "_investigador") {
      if (S.vista === "inv") { mostrarProgreso("investigar", ev); if (ev.estado === "listo") { avisar(ev.msg); investigador(ev.resultado?.archivo); } if (ev.estado === "error") { avisar(ev.msg, true); investigador(); } }
      return;
    }
    (S.progreso[ev.id] ||= {})[ev.paso] = ev;
    if (S.actual?.id === ev.id) mostrarProgreso(ev.paso, ev);
    if (["listo", "error", "en-fila"].includes(ev.estado) || (ev.estado === "trabajando" && ev.progreso === 0)) {
      if (ev.estado === "listo") { delete S.progreso[ev.id][ev.paso]; avisar(`${PASOS[ev.paso]} listo.`); }
      if (ev.estado === "error") { delete S.progreso[ev.id][ev.paso]; avisar(ev.msg, true); }
      S.proyectos = await api("/api/proyectos"); pintarLista();
      if (S.actual?.id === ev.id && (ev.estado !== "trabajando" || !["listo"].includes(S.actual.estado[ev.paso]))) {
        if (ev.paso === "guion" && ev.estado === "listo") S.sucio = false;
        abrir(ev.id, { mantener: true });
      }
    }
  };
}

$("#btnNuevo").onclick = () => inicio();
$("#btnInv").onclick = () => investigador();
$("#btnClonar").onclick = () => clonador();
$("#btnTrauma").onclick = () => traumaVista();
$("#btnEstudio").onclick = () => estudioVista();
$("#btnDoc3d").onclick = () => documentalVista();

// ---------- Documental 3D (skill adrian-saenz-documental-3d): ComfyUI + ElevenLabs + Blender, como «Crackas With Attitude» ----------
// Lo creativo lo hace Claude Code con la skill (el panel copia el pedido de cada etapa); lo mecánico lo corre el panel.
const ETAPAS_DOC = [
  ["guion", "1 · Guion, dirección de arte y maqueta", "Claude Code"],
  ["produccion", "2 · Voz, imágenes y clips (ComfyUI + ElevenLabs)", "Panel"],
  ["mundo", "3 · El mundo 3D de este video", "Claude Code"],
  ["encargos", "4 · Piezas 3D, enlaces y ensayo", "Claude Code"],
  ["renders", "5 · Cola de Blender (horas)", "Panel"],
  ["montaje", "6 · Montaje y borrador", "Panel"],
  ["final", "7 · Render final", "Panel"],
];
async function documentalVista(abierto) {
  S.actual = null; S.vista = "doc3d"; parar(); pintarLista(); history.replaceState(null, "", "#doc3d");
  let d; try { d = await api("/api/documental"); } catch (e) { avisar(e.message, true); return; }
  const c = d.config, sel = abierto || S.docAbierto || d.lista[0]?.id; S.docAbierto = sel;
  const doc = d.lista.find((x) => x.id === sel);
  const chip = (ok, si, no) => `<span class="chip ${ok ? "ok" : "am"}">${ok ? si : no}</span>`;
  const botones = (id, xs) => xs.map(([acc, txt, extra = ""]) => `<button class="btn peq" data-dcacc="${acc}" data-dcid="${h(id)}" ${extra}>${txt}</button>`).join(" ");
  const etapaHtml = (x) => {
    const [k, nombre, quien] = x, hecho = doc.etapas[k];
    const panel = {
      produccion: botones(doc.id, [["revisar", "Revisar plan y costo"], ["costo", "Ver el costo"], ["generar", "Generar (gasta)"], ["estado-generacion", "¿Cómo va?"]]),
      encargos: botones(doc.id, [["ensayo", "Encargos + ensayo (sin render)"]]),
      renders: botones(doc.id, [["cola", "Lanzar la cola"], ["estado-cola", "Estado"], ["parar-cola", "Parar"], ["seguir-cola", "Seguir"]]),
      montaje: botones(doc.id, [["montar", "Montar + 3D + banda"], ["borrador", "Render borrador"]]),
      final: botones(doc.id, [["final", "Render final"]]),
    }[k] || "";
    return `<div class="card" style="margin:8px 0;padding:10px 12px">
      <b>${hecho ? "✅" : "⬜"} ${nombre}</b> <span class="estado">· ${quien}</span>
      <div style="margin-top:6px">${panel} <button class="btn peq" data-dcclaude="${k}">📋 Pedido para Claude Code</button></div></div>`;
  };
  const cif = doc?.cifras || {};
  $("#main").innerHTML = `
    <div class="card">
      <h2 style="margin-top:0">Documental 3D · corporativo</h2>
      <p class="estado">Videos de 10-20 min como «Crackas With Attitude»: metraje de MiniMax H3 (Comfy Cloud), voz de ElevenLabs (v4 Turbo) y cada gráfico como escena 3D de Blender. Claude Code hace lo creativo con la skill; aquí corres lo demás. Nada que gaste se manda sin que lo confirmes.</p>
      <div>${chip(c.skill, "Skill ✓", "Falta la skill")} ${chip(c.preparada, "Python de la skill ✓", "Sin preparar")} ${chip(c.llaveComfy, "Comfy Cloud ✓", "Falta COMFY_API_KEY en .env")} ${chip(c.llaveEleven, "ElevenLabs ✓", "Falta ELEVENLABS_API_KEY")} ${chip(!!c.blender, "Blender ✓", "Sin Blender")} <span class="chip">Perfil: ${h(c.perfil)}</span></div>
      <div style="margin-top:8px">${botones("_general", [["preparar", "Preparar la skill"], ["comprobar", "Comprobar todo"], ["instalar-blender", "Instalar Blender"], ["perfil", "Perfil laptop (local-seguro)", 'data-perfil="local-seguro"'], ["probar-gpu", "Probar GPU de EEVEE"]])}</div>
    </div>
    <div class="card" style="margin-top:16px">
      <b>Tus documentales</b>
      <div style="margin:8px 0">${d.lista.map((x) => `<button class="btn peq ${x.id === sel ? "primario" : ""}" data-dcver="${h(x.id)}">${h(x.titulo)}</button>`).join(" ") || '<span class="estado">Aún ninguno.</span>'}
        <button class="btn peq" id="dcNuevoBtn">+ Nuevo documental</button></div>
      <div id="dcNuevo" style="display:${d.lista.length ? "none" : "block"}">
        <input id="dcTitulo" placeholder="Título (p. ej. SRYLED MÉXICO: la pantalla detrás del show)" style="width:100%;margin:4px 0">
        <textarea id="dcIdea" rows="5" placeholder="La idea: tema, ángulo, artículo, guion, enlaces, datos de la empresa…" style="width:100%"></textarea>
        <div style="display:flex;gap:8px;flex-wrap:wrap;margin:6px 0">
          <input id="dcMarca" placeholder="Marca / cliente" value="SRYLED MÉXICO">
          <select id="dcFormato"><option>16:9</option><option>9:16</option></select>
          <input id="dcMin" type="number" min="3" max="25" value="12" style="width:80px" title="minutos">
          <input id="dcVoz" value="y2LYi48sSxgK0hpAS0Io" title="voice_id de ElevenLabs">
          <select id="dcAcento"><option value="mx">Acento México</option><option value="es">Castellano de España</option></select>
        </div>
        <input id="dcRef" placeholder="Referencia de estilo (vacío = Crackas With Attitude)" style="width:100%;margin:4px 0">
        <button class="btn primario" id="dcCrear">Crear documental</button>
      </div>
    </div>
    ${doc ? `<div class="card" style="margin-top:16px">
      <h3 style="margin-top:0">${h(doc.titulo)} <span class="estado">· documentales/${h(doc.id)}</span></h3>
      <p class="estado">Voz: ${cif.tomas || 0} tomas · imágenes: ${cif.imagenes || 0} · clips: ${cif.clips || 0}${cif.generando ? ` (${cif.generando} generándose)` : ""} · planos 3D: ${cif.clips3d || 0}/${cif.encargos || 0}</p>
      ${ETAPAS_DOC.map(etapaHtml).join("")}
      ${doc.video ? `<a class="btn primario" href="/api/documental/${encodeURIComponent(doc.id)}/video">⬇ Descargar ${h(doc.video)}</a>` : ""}
    </div>
    <div class="card" style="margin-top:16px"><b>Última tarea</b> <span id="dcTareaEst" class="estado"></span>
      <div id="dcCosto"></div><pre id="dcLog" style="white-space:pre-wrap;max-height:320px;overflow:auto;font-size:12px"></pre></div>` : ""}`;
  $("#dcNuevoBtn").onclick = () => { const x = $("#dcNuevo"); x.style.display = x.style.display === "none" ? "block" : "none"; };
  $("#dcCrear").onclick = async () => {
    try {
      const r = await api("/api/documental/nuevo", "POST", { titulo: $("#dcTitulo").value, idea: $("#dcIdea").value, marca: $("#dcMarca").value,
        formato: $("#dcFormato").value, minutos: $("#dcMin").value, voz: $("#dcVoz").value, acento: $("#dcAcento").value, referencia: $("#dcRef").value });
      avisar("Creado. Siguiente: «Pedido para Claude Code» de la etapa 1."); documentalVista(r.id);
    } catch (e) { avisar(e.message, true); }
  };
  for (const b of document.querySelectorAll("[data-dcver]")) b.onclick = () => documentalVista(b.dataset.dcver);
  for (const b of document.querySelectorAll("[data-dcclaude]")) b.onclick = async () => {
    try { const r = await api(`/api/documental/${encodeURIComponent(sel)}/pedido?etapa=${b.dataset.dcclaude}`); copiarTexto(r.texto, "Copiado: pégalo en Claude Code abierto en la carpeta de la fábrica."); } catch (e) { avisar(e.message, true); }
  };
  for (const b of document.querySelectorAll("[data-dcacc]")) b.onclick = async () => {
    const id = b.dataset.dcid, acc = b.dataset.dcacc, datos = { perfil: b.dataset.perfil };
    try {
      let r = await api(`/api/documental/${encodeURIComponent(id)}/${acc}`, "POST", datos);
      if (r.pideConfirmar) {
        const costo = acc === "generar" ? (await api(`/api/documental/${encodeURIComponent(id)}/tarea`).catch(() => ({}))).costo : null;
        const e = costo?.estimacion;
        if (acc === "generar" && !e) { avisar(r.pideConfirmar, true); return; }
        const msg = e ? `Generar ${e.imagenes} imágenes, ${e.segundos_de_video} s de clips y ${e.letras_de_voz} letras de voz.\n≈ ${e.horas_gpu} h de GPU ≈ US$ ${e.usd_gpu} (${e.destino}) + voz (dentro de tu plan de ElevenLabs o ≈ US$ ${e.usd_voz_si_no_entra_en_el_plan}).\n\n¿Confirmas?` : `${r.pideConfirmar}.\n\n¿Confirmas?`;
        if (!confirm(msg)) return;
        r = await api(`/api/documental/${encodeURIComponent(id)}/${acc}`, "POST", { ...datos, confirmar: true });
      }
      avisar("En marcha."); vigilarDoc(id === "_general" ? null : id);
    } catch (e) { avisar(e.message, true); }
  };
  if (doc) vigilarDoc(doc.id, true);
}
async function vigilarDoc(id, unaVez = false) {
  clearTimeout(S.relojDoc);
  if (S.vista !== "doc3d") return;
  let t;
  try { t = id ? await api(`/api/documental/${encodeURIComponent(id)}/tarea`) : (await api("/api/documental")).general; } catch { return; }
  if (!t || !$("#dcLog")) { if (!id && t) avisar(t.enMarcha ? "Trabajando…" : `Listo (${t.accion}).`); return; }
  $("#dcTareaEst").textContent = t.accion ? `${t.accion} · ${t.enMarcha ? "trabajando…" : t.codigo === 0 ? "listo" : `terminó con código ${t.codigo}`}` : "";
  $("#dcLog").textContent = t.log || "";
  $("#dcLog").scrollTop = 1e9;
  const e = t.costo?.estimacion;
  $("#dcCosto").innerHTML = e ? `<p>Costo de lo que falta: <b>≈ US$ ${e.usd_gpu}</b> de GPU (${e.horas_gpu} h, ${e.imagenes} imágenes, ${e.segundos_de_video} s de clips) + ${e.letras_de_voz} letras de voz. Si te parece, «Generar (gasta)».</p>` : "";
  if (t.enMarcha) S.relojDoc = setTimeout(() => vigilarDoc(id), 3000);
  else if (!unaVez) documentalVista(id);
}

// ---------- Trauma · subir videos 3D ya hechos (Higgsfield/Flow): gancho 0-3 s + subtítulos dinámicos en el área segura ----------
async function traumaVista() {
  S.actual = null; S.vista = "trauma"; parar(); pintarLista(); history.replaceState(null, "", "#trauma");
  let d; try { d = await api("/api/trauma"); } catch (e) { avisar(e.message, true); return; }
  const est = (x) => {
    const e = x.estado || {};
    if (x.error || [e.voz, e.render].includes("error")) return `<span style="color:#f88">⚠️ ${h(x.error || "Error (dale «Rehacer»)")}</span>`;
    if (e.render === "listo" && x.final) return x.qa === "aprobado" ? "✅ Listo" : `✅ Listo <span class="estado">(QA: ${h(x.qa || "sin revisar")})</span>`;
    if ([e.voz, e.render].some((v) => v === "trabajando" || v === "en-fila")) return "⏳ Procesando…";
    if (e.voz === "listo" && !x.gancho) return "✍️ Falta el gancho";
    return "⏳ En fila";
  };
  const tarjeta = (x) => `<div class="card" style="margin-bottom:12px;display:flex;gap:12px;flex-wrap:wrap">
      ${x.final ? `<video src="${x.final}?v=${Date.now()}" ${x.portada ? `poster="${x.portada}?v=${Date.now()}"` : ""} controls playsinline preload="metadata" style="width:160px;height:284px;border-radius:8px;background:#000"></video>` : `<div style="width:160px;height:284px;border-radius:8px;background:#111;display:flex;align-items:center;justify-content:center" class="estado">sin video aún</div>`}
      <div style="flex:1;min-width:220px">
        <div style="display:flex;justify-content:space-between;gap:8px"><b>${h(x.tema)}</b><span>${est(x)}</span></div>
        <div style="display:flex;gap:6px;align-items:center;margin:4px 0"><span class="estado">Gancho en pantalla:</span>
          <button class="btn peq ${x.conGancho ? "primario" : ""}" data-trop="${h(x.id)}" data-v="si">Con gancho</button>
          <button class="btn peq ${x.conGancho ? "" : "primario"}" data-trop="${h(x.id)}" data-v="no">Sin gancho</button></div>
        <div class="estado" data-trprog="${h(x.id)}" style="min-height:1.2em"></div>
        <label>Gancho (0-3 s · *palabra* = en amarillo)${x.ganchoPor === "ia" ? ' <span class="estado">· lo escribió la IA</span>' : ""}</label>
        <input data-trg="${h(x.id)}" value="${h(x.gancho)}" placeholder="Tragar chicle NO dura *7 años*" style="width:100%">
        <label>Títulos (uno por renglón, para YouTube y el QA)</label>
        <textarea data-trt="${h(x.id)}" rows="3" style="width:100%">${h(x.titulos.join("\n"))}</textarea>
        <div style="display:flex;gap:8px;flex-wrap:wrap;margin-top:8px">
          <button class="btn peq primario" data-trguardar="${h(x.id)}">Guardar y sacar el video</button>
          ${d.ia ? `<button class="btn peq" data-tria="${h(x.id)}">Que lo escriba la IA</button>` : ""}
          ${x.final && !x.descargado ? `<a class="btn peq" href="/api/trauma/${encodeURIComponent(x.id)}/descargar" data-trdesc="${h(x.id)}">⬇ Descargar</a>` : ""}
          ${x.descargado ? `<span class="estado">Descargado · se borra en ${x.borraEn} min</span><button class="btn peq" data-trdeshacer="${h(x.id)}">No borrar</button>` : ""}
          ${x.error || !x.final ? `<button class="btn peq" data-trrehacer="${h(x.id)}">Rehacer</button>` : ""}
          ${x.final ? `<button class="btn peq" data-trghl="${h(x.id)}">📅 Programar en GHL</button>` : ""}
          <button class="btn peq" data-trborrar="${h(x.id)}">Borrar</button>
        </div>
        <div style="display:flex;gap:8px;flex-wrap:wrap;margin-top:8px">
          <button class="btn peq" data-trclaude="${h(x.id)}" ${x.transcripcion ? "" : "disabled title='Espera la transcripción'"}>📋 Copiar para Claude</button>
        </div>
        <details style="margin-top:6px" ${x.transcripcion && !x.gancho ? "open" : ""}><summary class="estado">Pegar la respuesta de Claude</summary>
          <textarea data-trresp="${h(x.id)}" rows="4" style="width:100%" placeholder='{"gancho":"…","subir":{"titulos":[…],"descripcion":"…","hashtags":[…]}}'></textarea>
          <button class="btn peq primario" data-trusar="${h(x.id)}">Usar la respuesta y sacar el video</button></details>
        ${x.final && (x.tituloRec || x.copys) ? `<div style="margin-top:10px;border-top:1px solid #2a2d36;padding-top:8px">
          ${x.tituloRec ? `<label>Título recomendado</label><div style="display:flex;gap:8px;align-items:center"><b style="flex:1">${h(x.tituloRec)}</b><button class="btn peq" data-trcopiar="${h(x.tituloRec)}">Copiar</button></div>` : ""}
          ${x.copys ? `<label style="margin-top:6px">Texto para publicar</label>${[["instagram", "Instagram"], ["facebook", "Facebook"], ["tiktok", "TikTok"]].filter(([k]) => x.copys[k]).map(([k, n]) => `<details><summary class="estado">${n}</summary><p style="white-space:pre-wrap;margin:4px 0">${h(x.copys[k])}</p><button class="btn peq" data-trcopiar="${h(x.copys[k])}">Copiar ${n}</button></details>`).join("")}
            ${x.copys.youtube?.titulo ? `<details><summary class="estado">YouTube</summary><p style="white-space:pre-wrap;margin:4px 0"><b>${h(x.copys.youtube.titulo)}</b>\n${h(x.copys.youtube.descripcion || "")}</p><button class="btn peq" data-trcopiar="${h(x.copys.youtube.titulo)}">Copiar título</button> <button class="btn peq" data-trcopiar="${h(x.copys.youtube.descripcion || "")}">Copiar descripción</button></details>` : ""}` : ""}
        </div>` : ""}
        ${x.transcripcion ? `<details style="margin-top:6px"><summary class="estado">Lo que dice la narración</summary><p class="estado">${h(x.transcripcion)}</p></details>` : ""}
      </div></div>`;
  $("#main").innerHTML = `
    <div class="card" style="margin-bottom:16px">
      <h2 style="margin-top:0">Trauma · subir videos 3D</h2>
      <p class="estado">Sube los shorts ya hechos (Higgsfield, Flow…). La fábrica transcribe la narración, ${d.ia ? "la IA escribe el gancho y los títulos (puedes cambiarlos)" : "tú escribes el gancho (o Claude Code: «escribe los ganchos de Trauma»)"} y saca el video con el gancho de 0-3 s y subtítulos dinámicos dentro del área segura (810×1160). No gasta créditos de video. Al descargar, en ${d.minBorrar} min se borra todo de la fábrica.</p>
      <div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap;margin:8px 0"><span class="estado">Gancho en pantalla para los nuevos:</span>
        <select id="trModo">${[["si", "Siempre"], ["no", "Nunca (como Zack)"], ["alternar", "Alternar uno y uno (prueba A/B)"]].map(([v, n]) => `<option value="${v}" ${d.ganchoModo === v ? "selected" : ""}>${n}</option>`).join("")}</select></div>
      <p class="estado" style="margin-top:0">Para la prueba: el archivo que descargas dice «con-gancho» o «sin-gancho». Compara la retención de los primeros 3 s en TikTok y YouTube después de 1-2 semanas.</p>
      <label id="trZona" for="trArchivos" style="display:block;border:2px dashed #4a8cff;border-radius:10px;padding:22px;text-align:center;cursor:pointer">Arrastra aquí los videos o toca para elegirlos (también desde el celular)</label>
      <input type="file" id="trArchivos" accept="video/*,.mp4,.mov,.m4v,.webm,.3gp" multiple style="position:absolute;width:1px;height:1px;opacity:0;pointer-events:none">
      <div class="estado" id="trSubiendo" style="margin-top:8px"></div>
      <details style="margin-top:8px"><summary class="estado">…o pega enlaces (uno por renglón: enlace | tema | gancho)</summary>
        <textarea id="trEnlaces" rows="4" style="width:100%" placeholder="https://…/video.mp4 | murcielagos"></textarea><button class="btn peq" id="trImportar">Importar enlaces</button></details>
    </div>
    ${d.lista.length ? d.lista.map(tarjeta).join("") : `<p class="estado">Aún no hay videos.</p>`}
    <div class="card" id="trGHL" style="margin-top:16px"><b>Cuenta de GHL de Trauma</b> <span class="estado">revisando…</span></div>`;
  traumaGHL();
  // subida con avance (XHR): por datos del celular un video tarda; sin el avance parecía que no hacía nada
  const mandar = (f, alAvance) => new Promise((ok, mal) => {
    const x = new XMLHttpRequest(); x.open("POST", "/api/trauma/subir");
    x.setRequestHeader("x-nombre", encodeURIComponent(f.name || "video")); x.setRequestHeader("x-tipo", f.type || "");
    x.upload.onprogress = (e) => e.lengthComputable && alAvance(e.loaded / e.total);
    x.onload = () => { if (x.status >= 200 && x.status < 300) return ok(); let m = ""; try { m = JSON.parse(x.responseText).error; } catch {} mal(new Error(m || (x.status === 413 ? "El video es demasiado grande para el servidor." : `El servidor respondió ${x.status}.`))); };
    x.onerror = () => mal(new Error("Se cortó la conexión. Revisa la señal y vuelve a intentarlo."));
    x.send(f);
  });
  const subir = async (files) => {
    const todos = [...files], xs = todos.filter((f) => !f.type || /^video\//i.test(f.type) || /\.(mp4|mov|m4v|webm|3gp|mkv)$/i.test(f.name || ""));
    if (!xs.length) { if (todos.length) avisar("Eso no es un video: elige archivos de video.", true); return; }
    let bien = 0;
    for (const [i, f] of xs.entries()) {
      const mb = (f.size / 1048576).toFixed(0);
      const pinta = (r) => ($("#trSubiendo").textContent = `Subiendo ${i + 1} de ${xs.length}: ${f.name || "video"} (${mb} MB)… ${Math.round(r * 100)} %${r >= 1 ? " · preparando" : ""}`);
      pinta(0);
      try { await mandar(f, pinta); bien++; } catch (e) { avisar(`${f.name || "video"}: ${e.message}`, true); }
    }
    $("#trArchivos").value = "";
    $("#trSubiendo").textContent = ""; if (bien) avisar(`${bien} video(s) subidos: ya están en fila.`); traumaVista();
  };
  const zona = $("#trZona");
  $("#trArchivos").onchange = (e) => subir(e.target.files);
  zona.ondragover = (e) => { e.preventDefault(); zona.style.background = "rgba(74,140,255,.12)"; };
  zona.ondragleave = () => { zona.style.background = ""; };
  zona.ondrop = (e) => { e.preventDefault(); zona.style.background = ""; subir(e.dataTransfer.files); };
  $("#trImportar").onclick = async () => { try { const r = await api("/api/trauma/enlaces", "POST", { texto: $("#trEnlaces").value }); avisar(`Importados ${r.creados.length}${r.repetidos.length ? ` (ya estaban ${r.repetidos.length})` : ""}.`); traumaVista(); } catch (e) { avisar(e.message, true); } };
  const accion = (sel, fn) => { for (const b of document.querySelectorAll(`[${sel}]`)) b.onclick = (ev) => fn(b.getAttribute(sel), ev); };
  $("#trModo").onchange = async (e) => { try { await api("/api/trauma/ajuste", "POST", { gancho: e.target.value }); avisar("Guardado para los videos nuevos."); } catch (er) { avisar(er.message, true); } };
  accion("data-trop", async (id, ev) => { try { await api(`/api/trauma/${encodeURIComponent(id)}/opcion`, "POST", { gancho: ev.currentTarget.dataset.v }); avisar("Cambiado: sacando el video otra vez…"); traumaVista(); } catch (e) { avisar(e.message, true); } });
  accion("data-trguardar", async (id) => {
    const gancho = document.querySelector(`[data-trg="${CSS.escape(id)}"]`).value, titulos = document.querySelector(`[data-trt="${CSS.escape(id)}"]`).value.split("\n");
    try { await api(`/api/trauma/${encodeURIComponent(id)}/gancho`, "POST", { gancho, titulos }); avisar("Guardado: sacando el video…"); traumaVista(); } catch (e) { avisar(e.message, true); }
  });
  accion("data-tria", async (id) => { try { await api(`/api/trauma/${encodeURIComponent(id)}/ia`, "POST", {}); avisar("La IA lo escribió: sacando el video…"); traumaVista(); } catch (e) { avisar(e.message, true); } });
  accion("data-trdesc", () => setTimeout(traumaVista, 1500));
  accion("data-trcopiar", (t) => copiarTexto(t, "Copiado."));
  accion("data-trclaude", async (id) => { try { const r = await api(`/api/trauma/${encodeURIComponent(id)}/pedido`); copiarTexto(r.texto, "Copiado: pégalo en Claude y luego pega aquí su respuesta."); } catch (e) { avisar(e.message, true); } });
  accion("data-trusar", async (id) => {
    const texto = document.querySelector(`[data-trresp="${CSS.escape(id)}"]`).value;
    try { await api(`/api/trauma/${encodeURIComponent(id)}/respuesta`, "POST", { texto }); avisar("Listo: sacando el video con el gancho de Claude…"); traumaVista(); } catch (e) { avisar(e.message, true); }
  });
  accion("data-trrehacer", async (id) => { try { await api(`/api/trauma/${encodeURIComponent(id)}/rehacer`, "POST", {}); avisar("En fila otra vez."); traumaVista(); } catch (e) { avisar(e.message, true); } });
  accion("data-trdeshacer", async (id) => { await api(`/api/trauma/${encodeURIComponent(id)}/deshacer`, "POST", {}); traumaVista(); });
  accion("data-trghl", (id) => abrir(id));
  accion("data-trborrar", async (id) => { if (!confirm("¿Borrar este video de la fábrica (original y terminado)?")) return; await api(`/api/trauma/${encodeURIComponent(id)}/borrar`, "POST", {}); traumaVista(); });
}
// cuenta (subcuenta) de GHL de Trauma: se conecta desde aquí; las llaves se prueban y se guardan en el .env de ESTE equipo
async function traumaGHL(cambiar = false) {
  const caja = $("#trGHL"); if (!caja) return;
  const conectada = (S.info.ghlMarcas || []).includes("trauma");
  if (conectada && !cambiar) {
    let cs = []; try { cs = await api("/api/ghl/cuentas?marca=trauma"); } catch (e) { caja.innerHTML = `<b>Cuenta de GHL de Trauma</b><p style="color:#f88">${h(e.message)}</p><button class="btn peq" id="trGhlCambiar">Cambiar las llaves</button>`; $("#trGhlCambiar").onclick = () => traumaGHL(true); return; }
    caja.innerHTML = `<b>Cuenta de GHL de Trauma</b> <span>✅ Conectada</span>
      <p class="estado">Redes: ${cs.length ? cs.map((a) => `${h(a.plataforma)} · ${h(a.nombre)}${a.caducada ? " ⚠️ caducada" : ""}`).join(" | ") : "ninguna todavía: conéctalas en el Social Planner de esa subcuenta"}. Para programar un video, «📅 Programar en GHL» en su tarjeta.</p>
      <button class="btn peq" id="trGhlCambiar">Cambiar las llaves</button>`;
    $("#trGhlCambiar").onclick = () => traumaGHL(true); return;
  }
  caja.innerHTML = `<b>${conectada ? "Cambiar" : "Agregar"} la cuenta de GHL de Trauma</b>
    <p class="estado">En la subcuenta de Trauma de GoHighLevel: Settings → Private Integrations → crea una con permisos de Social Planner y Medios y copia el token. El Location ID está en Settings → Business Profile. Se prueban antes de guardarse en el .env de este equipo${S.info.laptop ? "" : " (si también usas la fábrica del otro equipo, conéctala ahí igual)"}.</p>
    <label>Token (Private Integration)</label><input id="trGhlTok" type="password" autocomplete="off" style="width:100%" placeholder="pit-…">
    <label>Location ID</label><input id="trGhlLoc" autocomplete="off" style="width:100%">
    <label>User ID (opcional)</label><input id="trGhlUsr" autocomplete="off" style="width:100%">
    <div style="display:flex;gap:8px;margin-top:8px"><button class="btn peq primario" id="trGhlOk">Probar y guardar</button>${conectada ? `<button class="btn peq" id="trGhlNo">Cancelar</button>` : ""}</div>`;
  if (conectada) $("#trGhlNo").onclick = () => traumaGHL();
  $("#trGhlOk").onclick = async () => {
    $("#trGhlOk").disabled = true; $("#trGhlOk").textContent = "Probando…";
    try {
      const r = await api("/api/ghl/conectar", "POST", { marca: "trauma", token: $("#trGhlTok").value.trim(), location: $("#trGhlLoc").value.trim(), usuario: $("#trGhlUsr").value.trim() });
      S.info = await api("/api/info"); avisar(`Conectada: ${r.cuentas.length} red(es) en esa subcuenta.`); traumaGHL();
    } catch (e) { avisar(e.message, true); $("#trGhlOk").disabled = false; $("#trGhlOk").textContent = "Probar y guardar"; }
  };
}
$("#btnUGC").onclick = () => anunciosUGC();

// ---------- Anuncios UGC por combinaciones (estilo UGCdrop): escenas ya hechas + gancho + cierre → MP4 terminados ----------
const NOMBRE_TEMA = { manana: "Mañanas", noche: "Noche", tarea: "Tarea", escuela: "Escuela", comida: "Comida", orden: "Orden", hermanos: "Hermanos", casa: "Tareas de casa", reto: "Reto 7 días", general: "General" };
async function anunciosUGC() {
  S.actual = null; S.vista = "ugc"; parar(); pintarLista(); history.replaceState(null, "", "#ugc");
  const d = await api("/api/ugc");
  const color = { entregado: "", publicado: "background:#2e7d32;color:#fff", ganador: "background:#f9a825;color:#000", descartado: "opacity:.5" };
  const tarjeta = (a) => `<div class="card" style="padding:8px;${a.estado === "descartado" ? "opacity:.55" : ""}">
      <video src="${a.url}" controls playsinline preload="metadata" style="width:100%;border-radius:8px;background:#000;aspect-ratio:9/16"></video>
      <div style="display:flex;justify-content:space-between;align-items:center;margin-top:6px;gap:6px"><b style="font-size:13px">${h(a.id)}</b><span class="estado" style="font-size:11px;padding:2px 6px;border-radius:6px;${color[a.estado] || ""}">${h(a.estado)}</span></div>
      <p style="font-size:12px;margin:4px 0">«${h(a.textoGancho)}»</p>
      <p class="estado" style="font-size:11px;margin:2px 0">${h(a.estilo)} · ${h(NOMBRE_TEMA[a.tema] || a.tema)} · ${a.duracion} s · ${h(a.escenas.join(" → "))}</p>
      <div style="display:flex;gap:4px;flex-wrap:wrap;margin-top:6px">
        <button class="btn" data-ugccopy="${h(a.id)}">Copiar copy</button>
        <a class="btn" href="${a.url}" download>Bajar</a>
        ${["publicado", "ganador", "descartado"].map((e) => `<button class="btn" data-ugcid="${h(a.id)}" data-ugcest="${e}">${e === "ganador" ? "🏆" : e === "publicado" ? "✅" : "✕"}</button>`).join("")}
      </div></div>`;
  $("#main").innerHTML = `
    <div class="card" style="margin-bottom:16px">
      <h2 style="margin-top:0">Anuncios UGC (combinaciones)</h2>
      <p class="estado">Une escenas ya generadas (gancho → demo → niños → cierre), les pone el texto del gancho y el cierre con CTA, y entrega cada anuncio terminado en 9:16 con su copy. Nunca repite: cada combinación sale con otro texto de gancho. Datos en <code>ugcdrop/</code>.</p>
      <p><b>${d.armables}</b> anuncios listos para armar con las escenas que encontré · <b>${d.entregados}</b> entregados · <b>${d.publicados}</b> publicados · <b>${d.ganadores.length}</b> ganadores · ${d.posibles} posibles con todas las escenas.</p>
      <p class="estado">Escenas: <b>${d.escenas.total - d.escenas.faltan.length}</b> de ${d.escenas.total} (${Object.entries(d.escenas.porDonde).filter(([k]) => k !== "falta").map(([k, v]) => `${h(k)}: ${v}`).join(" · ")}).
        ${d.escenas.faltan.length ? `<br>Faltan ${d.escenas.faltan.length}: ${h(d.escenas.faltan.join(" "))}. ${d.drive ? `Las busco en <code>${h(d.drive)}</code>: revisa que sea tu carpeta «Levania» de Google Drive.` : `Para usarlas pon <code>LEVANIA_DRIVE=G:/Mi unidad/Levania</code> en el .env (tu carpeta Levania de Google Drive para escritorio) y reinicia la fábrica, o suéltalas en <code>ugcdrop/escenas/</code> con el código al inicio del nombre.`}` : ""}</p>
      <div style="display:flex;gap:8px;flex-wrap:wrap;align-items:end">
        <div><label>¿Cuántos?</label><input id="ugN" type="number" min="1" max="30" value="5" style="width:80px"></div>
        <div><label>Estilo</label><select id="ugEstilo"><option value="">Mezcla (70 % realistas)</option><option value="realista">Solo realistas (UGC)</option><option value="animado">Solo animados 3D</option></select></div>
        <div><label>Tema</label><select id="ugTema"><option value="">Todos</option>${d.temas.map((t) => `<option value="${t}">${h(NOMBRE_TEMA[t] || t)}</option>`).join("")}</select></div>
        <button class="btn primario" id="ugIr" ${d.trabajando || !d.armables ? "disabled" : ""}>${d.trabajando ? "Armando…" : "Dame los anuncios"}</button>
      </div>
      <p class="estado" id="ugProg" style="margin-top:8px"></p>
    </div>
    ${d.lotes.length ? d.lotes.map((l) => `<h3 style="margin:18px 0 8px">${h(l.lote)} <a class="estado" style="font-size:12px" target="_blank" href="/listos/anuncios-ugc/${encodeURIComponent(l.lote)}/copys.txt">copys.txt</a></h3>
      ${l.faltantes?.length ? `<p class="estado">Se saltaron combinaciones porque faltan estas escenas: ${h(l.faltantes.join(", "))} (ponlas en ugcdrop/escenas/ o revisa LEVANIA_DRIVE en el .env).</p>` : ""}
      <div class="grid" style="grid-template-columns:repeat(auto-fill,minmax(200px,1fr))">${l.anuncios.map(tarjeta).join("")}</div>`).join("") : `<p class="estado">Aún no hay lotes. Dale «Dame los anuncios».</p>`}`;
  const todos = d.lotes.flatMap((l) => l.anuncios);
  $("#ugIr").onclick = async () => {
    try { await api("/api/ugc", "POST", { accion: "lote", n: Number($("#ugN").value) || 5, estilo: $("#ugEstilo").value, tema: $("#ugTema").value }); avisar("Armando los anuncios…"); $("#ugIr").disabled = true; $("#ugIr").textContent = "Armando…"; }
    catch (e) { avisar(e.message, true); }
  };
  for (const b of document.querySelectorAll("[data-ugcid]")) b.onclick = async () => {
    try { await api("/api/ugc", "POST", { accion: "marcar", id: b.dataset.ugcid, estado: b.dataset.ugcest }); anunciosUGC(); } catch (e) { avisar(e.message, true); }
  };
  for (const b of document.querySelectorAll("[data-ugccopy]")) b.onclick = () => {
    const a = todos.find((x) => x.id === b.dataset.ugccopy);
    copiarTexto(`${a.copy}\n\n${a.titular}\n${a.cta}`, "Copy copiado.");
  };
}

// ---------- Clonar el estilo de un video (medidas + rea-video toma por toma + prompt maestro) ----------
let relojClonar = null;
async function clonador() {
  S.actual = null; S.vista = "clonar"; parar(); pintarLista(); history.replaceState(null, "", "#clonar");
  clearTimeout(relojClonar);
  const d = await api("/api/referencias");
  const t = d.trabajo;
  const tarjeta = (r) => `<div class="card" style="margin-bottom:12px">
      <div style="display:flex;justify-content:space-between;gap:8px;flex-wrap:wrap"><b>${h(r.id)}</b><span class="estado">${h(r.medidas.relacion || "")} · ${Math.round(r.medidas.duracion || 0)} s · ${r.medidas.escenas || "?"} tomas (${r.medidas.cortesPorSegundo ?? "?"} cortes/s)</span></div>
      ${r.resumen ? `<p style="margin:6px 0">${h(r.resumen)}</p>` : `<p class="estado" style="margin:6px 0">${r.listo ? "" : "Medido; falta el análisis final (pídeselo a Claude Code: «termina el estilo de " + h(r.id) + "»)."}</p>`}
      <div style="display:flex;gap:4px;margin:6px 0">${r.medidas.paleta.map((c) => `<span title="${h(c.hex)} ${c.pct}%" style="width:26px;height:18px;border-radius:4px;background:${h(c.hex)}"></span>`).join("")}</div>
      <div style="display:flex;gap:4px;overflow-x:auto">${r.cuadros.map((c) => `<img src="/referencias/${encodeURIComponent(r.id)}/${c.split("/").map(encodeURIComponent).join("/")}" style="height:110px;border-radius:6px">`).join("")}</div>
      <div style="display:flex;gap:8px;flex-wrap:wrap;margin-top:8px">
        ${r.rea ? `<a class="btn" target="_blank" href="/referencias/${encodeURIComponent(r.id)}/rea/report.html">Desarme toma por toma (rea-video)</a>` : r.reaMd ? `<a class="btn" target="_blank" href="/referencias/${encodeURIComponent(r.id)}/rea/VIDEO.md">Desarme (VIDEO.md)</a>` : `<span class="estado">Sin desarme toma por toma (instala rea-video: node fabrica.js instalar-extras rea-video)</span>`}
        ${r.prompt ? `<a class="btn" target="_blank" href="/referencias/${encodeURIComponent(r.id)}/prompt-maestro.md">Prompt maestro</a><button class="btn" data-copiaprompt="${h(r.id)}">Copiar prompt</button>` : ""}
      </div></div>`;
  $("#main").innerHTML = `
    <div class="card" style="margin-bottom:16px">
      <h2 style="margin-top:0">Clonar el estilo de un video</h2>
      <p class="estado">Mide cortes, ritmo, brillo y colores, saca cuadros clave y, con rea-video, lo desarma toma por toma (qué es grabado, IA o animación, cámara y cómo rehacerlo). Solo se copia la forma, nunca textos, marcas ni personajes. Con Gemini en el .env, rea-video mira el video (gasta cuota de Gemini).</p>
      <label>Enlace del video (YouTube, TikTok, Instagram; Facebook casi nunca se deja bajar)</label>
      <input id="clEnlace" placeholder="https://…" style="width:100%">
      <div style="margin:8px 0">o sube el .mp4: <input type="file" id="clArchivo" accept="video/*"></div>
      <label>Nombre (opcional)</label><input id="clNombre" placeholder="reel-estatuas-29m" style="width:100%">
      <label>¿Qué quieres cambiar o lograr? (opcional)</label><input id="clPedido" placeholder="mismo ritmo, pero con nuestras estatuas y en español" style="width:100%">
      <div style="margin-top:10px"><button class="btn primario" id="clIr" ${t?.estado === "trabajando" ? "disabled" : ""}>Analizar el video</button></div>
      ${t ? `<p class="estado" style="margin-top:10px">${t.estado === "trabajando" ? "⏳ " : t.estado === "error" ? "⚠️ " : "✅ "}${h(t.msg || "")}${t.estado === "trabajando" && t.progreso ? ` (${Math.round(t.progreso * 100)} %)` : ""}</p>` : ""}
    </div>
    ${d.lista.length ? d.lista.map(tarjeta).join("") : `<p class="estado">Aún no has clonado ningún video.</p>`}`;
  $("#clIr").onclick = async () => {
    const f = $("#clArchivo").files[0], nombre = $("#clNombre").value.trim(), pedido = $("#clPedido").value.trim();
    try {
      if (f) {
        const r = await fetch(`/api/referencias/subir?nombre=${encodeURIComponent(nombre)}&pedido=${encodeURIComponent(pedido)}`, { method: "POST", headers: { "x-nombre": encodeURIComponent(f.name) }, body: f });
        if (!r.ok) throw new Error((await r.json().catch(() => ({}))).error || "No se pudo subir.");
      } else await api("/api/referencias", "POST", { enlace: $("#clEnlace").value.trim(), nombre, pedido });
      avisar("Analizando el video… (1-5 min)"); clonador();
    } catch (e) { avisar(e.message, true); }
  };
  for (const b of document.querySelectorAll("[data-copiaprompt]")) b.onclick = async () => {
    const txt = await (await fetch(`/referencias/${encodeURIComponent(b.dataset.copiaprompt)}/prompt-maestro.md?v=${Date.now()}`)).text();
    try { await navigator.clipboard.writeText(txt); avisar("Prompt copiado."); } catch { prompt("Copia el prompt:", txt); }
  };
  if (t?.estado === "trabajando") relojClonar = setTimeout(() => { if (S.vista === "clonar") clonador(); }, 4000);
}
$(".logo").onclick = inicio; $(".logo").style.cursor = "pointer";
// ---------- 🖼️ Estudio de imágenes: cualquier marca · investigación → frases (IA o «pedido para Claude») → fondo de Flow + texto → GHL ----------
async function estudioVista(marca, lote) {
  S.actual = null; S.vista = "estudio"; parar(); pintarLista(); history.replaceState(null, "", "#estudio");
  let d; try { d = await api(`/api/estudio${marca ? `?marca=${encodeURIComponent(marca)}` : ""}`); } catch (e) { avisar(e.message, true); return; }
  marca = d.marca; lote = lote && d.lotes.some((x) => x.id === lote) ? lote : d.lotes[0]?.id;
  const L = lote ? await api(`/api/estudio/${encodeURIComponent(marca)}/${encodeURIComponent(lote)}`).catch(() => null) : null;
  S.estudio = { marca, lote };
  const nomMarca = (id) => d.marcas.find((x) => x.id === id)?.nombre || id;
  const im = L?.imagenes || [], conFondo = im.filter((x) => x.fondo).length, listas = im.filter((x) => x.archivo).length;
  const red = (x) => ["Página de FB", x.instagram ? "Instagram" : "", x.grupos ? "grupos de FB" : ""].filter(Boolean).join(" + ");
  const ancho = 180, alto = (f) => Math.round(ancho * ({ "4:5": 1.25, "1:1": 1, "9:16": 1.778 }[f] || 1.25));
  const tarjeta = (x) => `<div style="width:${ancho}px;flex:0 0 auto">
      ${x.archivo ? `<img src="/estudio-imagenes/${h(L.marca)}/${h(L.id)}/${h(x.archivo)}?v=${h(x.hash || "")}" style="width:${ancho}px;border-radius:8px;display:block">`
        : `<div style="width:${ancho}px;height:${alto(L.formato)}px;border-radius:8px;background:var(--b);display:flex;align-items:center;justify-content:center;text-align:center;padding:10px;font-size:13px">${x.fondo ? "falta componer" : "sin fondo de Flow"}<br><br>${h(x.frase)}</div>`}
      <div class="estado" style="margin-top:4px"><b>${x.n}. ${h(x.hora)}</b> · ${h(red(x))}${x.sinReferencia ? ` · <span style="color:var(--rojo,#e66)">sin referencia</span>` : ""}${x.inspiradaEn?.[0] ? ` · <a href="${h(x.inspiradaEn[0])}" target="_blank" rel="noopener" style="color:var(--a)">inspiración</a>` : ""}</div>
      <details><summary class="estado" style="cursor:pointer">copy y editar</summary>
        <textarea data-esf="${x.n}" style="min-height:60px;font-size:12px" title="Frase de la imagen">${h(x.frase)}</textarea>
        <input data-esk="${x.n}" value="${h(x.clave || "")}" placeholder="Palabra en color" style="font-size:12px">
        <input data-esa="${x.n}" value="${h(x.autor || "")}" placeholder="Autor (solo cita real)" style="font-size:12px">
        <textarea data-esc="${x.n}" style="min-height:120px;font-size:12px" title="Copy">${h(x.copy)}</textarea>
        <input data-esh="${x.n}" value="${h((x.hashtags || []).join(" "))}" style="font-size:12px" title="Hashtags (los grupos van sin ellos)">
        <textarea data-esp="${x.n}" style="min-height:60px;font-size:11px" title="Prompt del fondo en Flow (si lo cambias, se pide otro fondo)">${h(x.flowPrompt || "")}</textarea>
        <div class="fila" style="gap:6px;font-size:12px"><input data-eshora="${x.n}" value="${h(x.hora)}" style="width:70px;font-size:12px" title="Hora (CDMX)"><span class="estado">Página de FB ✓</span></div>
        <div class="fila" style="gap:10px;font-size:12px"><label><input type="checkbox" data-esig="${x.n}" ${x.instagram ? "checked" : ""}> Instagram</label><label><input type="checkbox" data-esgr="${x.n}" ${x.grupos ? "checked" : ""}> grupos de FB</label></div>
        <button class="mini" data-esguardar="${x.n}">Guardar</button></details></div>`;
  const ghlCaja = listas ? (d.ghl ? `<div style="margin-top:14px;border-top:1px solid #2a2d36;padding-top:10px"><b>Programar en GoHighLevel</b> <span class="estado">${d.ghlPropia ? `cuenta de ${h(nomMarca(marca))}` : "cuenta principal de GHL"} · cada imagen a su hora (CDMX) del día que elijas; las horas que ya pasaron se saltan</span>
      <div class="fila" style="margin-top:8px"><span class="estado">Publicar el día</span> <input type="date" id="esPublicar" value="${h(diaParaPublicar({ fecha: "", imagenes: im }))}" style="width:auto"></div>
      <div class="fila" id="esCuentas" style="margin:8px 0;flex-wrap:wrap"><span class="estado">cargando cuentas…</span></div>
      <div class="fila"><button class="btn peq" id="esSim">1 · Simular</button><button class="btn peq" id="esProg" style="background:var(--rojo,#e66);color:#fff">2 · Programar en GHL</button></div>
      <div id="esRes" class="estado" style="margin-top:6px"></div></div>`
    : `<p class="estado" style="margin-top:12px">Para programarlas falta la cuenta de GHL (GHL_TOKEN y GHL_LOCATION_ID en el .env${marca !== "monarca" ? `, o GHL_TOKEN_${h(marca.toUpperCase())} / GHL_LOCATION_ID_${h(marca.toUpperCase())} si ${h(nomMarca(marca))} tiene su propia subcuenta` : ""}).</p>`) : "";
  const loteCaja = !L ? `<p class="estado">Todavía no hay imágenes de esta marca. Elige una investigación y dale «Crear».</p>` : `
    <div class="card" style="margin-bottom:16px">
      <div class="fila" style="justify-content:space-between;flex-wrap:wrap"><b>Lote ${h(L.id)} · ${h(nomMarca(L.marca))}</b>
        <span class="estado">de ${h(L.fuente?.investigacion || "")} · ${L.cantidad} imágenes ·
          <select id="esFormatoLote" style="width:auto;display:inline-block">${d.formatos.map((f) => `<option ${f === L.formato ? "selected" : ""}>${f}</option>`).join("")}</select></span></div>
      <p class="estado">${im.length ? `${im.length} escritas${L.escritoPor ? ` (por ${L.escritoPor === "ia" ? "la IA" : "Claude"})` : ""} · ${conFondo} con fondo de Flow · ${listas} listas.` : `${L.errorIA ? `La IA del servidor no pudo escribirlas (${h(L.errorIA)}). ` : ""}Faltan las frases: copia el pedido, pégalo en Claude y pega aquí su respuesta.`}</p>
      <div class="fila" style="gap:8px;flex-wrap:wrap">
        <button class="btn peq ${im.length ? "" : "primario"}" id="esCopiar">📋 Copiar pedido para Claude</button>
        ${im.length && conFondo < im.length ? `<button class="btn primario peq" id="esFlow" title="Pide a Flow los fondos que falten (gasta créditos de la cuenta elegida) y pone el texto encima">Generar en Flow los ${im.length - conFondo} fondos</button>` : ""}
        ${conFondo ? `<button class="btn peq" id="esComponer" title="Vuelve a poner los textos sobre los fondos (gratis)">Componer de nuevo</button>` : ""}
        ${listas ? `<a class="btn peq" href="/estudio-imagenes/${h(L.marca)}/${h(L.id)}/textos.txt" target="_blank">Ver todos los textos</a>` : ""}</div>
      <details style="margin-top:8px" ${im.length ? "" : "open"}><summary class="estado">Pegar la respuesta de Claude${im.length ? " (reemplaza las frases de este lote)" : ""}</summary>
        <textarea id="esResp" rows="5" style="width:100%" placeholder='{"imagenes":[{"frase":"…","clave":"…","flowPrompt":"…","copy":"…","hashtags":["#…"],"inspiradaEn":["https://…"]}]}'></textarea>
        <button class="btn peq primario" id="esUsar">Usar la respuesta</button></details>
      ${im.length ? `<div style="display:flex;gap:12px;overflow-x:auto;padding:10px 0">${im.map(tarjeta).join("")}</div>` : ""}
      ${ghlCaja}
    </div>`;
  $("#main").innerHTML = `
    <div class="card" style="margin-bottom:16px">
      <h2 style="margin-top:0">🖼️ Imágenes · crear y programar</h2>
      <p class="estado">De la investigación de una marca salen imágenes de frase: Claude escribe la frase, el copy y el fondo (con «Copiar pedido para Claude»${d.ia ? " o la IA del servidor" : ""}), Flow genera el fondo, la fábrica pone el texto encima y las programas en GHL con la cuenta de esa marca.</p>
      <div class="fila" style="gap:8px;flex-wrap:wrap;align-items:end">
        <label style="flex:1;min-width:160px">Marca<select id="esMarca">${d.marcas.map((x) => `<option value="${h(x.id)}" ${x.id === marca ? "selected" : ""}>${h(x.nombre || x.id)}</option>`).join("")}</select></label>
        <label style="flex:2;min-width:200px">Investigación<select id="esInv">${d.investigaciones.length ? d.investigaciones.map((x) => `<option value="${h(x.archivo)}">${h(x.archivo)} · ${x.propuestas} propuestas${x.analizadas ? ` · ${x.analizadas} publicaciones` : ""}</option>`).join("") : `<option value="">(no hay investigaciones de esta marca)</option>`}</select></label>
        <label style="width:90px">Cuántas<input id="esCant" type="number" min="1" max="20" value="${h(d.look.cantidad || 6)}"></label>
        <label style="width:90px">Formato<select id="esFormato">${d.formatos.map((f) => `<option ${f === d.look.formato ? "selected" : ""}>${f}</option>`).join("")}</select></label>
        <button class="btn primario" id="esCrear" ${d.investigaciones.length ? "" : "disabled"}>Crear</button></div>
      <p class="estado" style="margin-top:6px">Look de ${h(nomMarca(marca))}: letra ${d.look.fuente === "romana" ? "romana (Cinzel), imagen en un tono" : "moderna (Montserrat), foto a color"}${d.look.sello ? `, sello «${h(d.look.sello)}»` : ""}${d.look.firma ? `, firma ${h(d.look.firma)}` : ""}. Se cambia en el nicho (campo «imagenes»).</p>
      ${d.lotes.length > 1 ? `<div class="fila" style="gap:6px;flex-wrap:wrap;margin-top:6px"><span class="estado">Lotes:</span>${d.lotes.map((x) => `<button class="btn peq ${x.id === lote ? "primario" : ""}" data-eslote="${h(x.id)}" title="${x.escritas} escritas · ${x.listas} listas">${h(x.id)} (${x.listas}/${x.cantidad})</button>`).join("")}</div>` : ""}
    </div>${loteCaja}`;
  $("#esMarca").onchange = (e) => estudioVista(e.target.value);
  for (const b of document.querySelectorAll("[data-eslote]")) b.onclick = () => estudioVista(marca, b.dataset.eslote);
  $("#esCrear").onclick = async () => {
    $("#esCrear").disabled = true; avisar(d.ia ? "Leyendo la investigación y escribiendo las frases…" : "Leyendo la investigación…");
    try { const r = await api("/api/estudio", "POST", { accion: "crear", marca, investigacion: $("#esInv").value, cantidad: Number($("#esCant").value), formato: $("#esFormato").value });
      avisar(r.imagenes?.length ? `${r.imagenes.length} imágenes escritas.` : "Lote creado. Dale «Copiar pedido para Claude» y pega su respuesta."); estudioVista(marca, r.id); }
    catch (e) { avisar(e.message, true); $("#esCrear").disabled = false; }
  };
  if (!L) return;
  const post = (cuerpo) => api("/api/estudio", "POST", { marca: L.marca, lote: L.id, ...cuerpo });
  $("#esCopiar").onclick = () => copiarTexto(L.pedido, "Pedido copiado. Pégalo en Claude (app o claude.ai) y pega aquí su respuesta.");
  $("#esUsar").onclick = async () => { try { const r = await post({ accion: "respuesta", texto: $("#esResp").value }); avisar(`${r.imagenes.length} imágenes guardadas.${r.imagenes.some((x) => x.sinReferencia) ? " Ojo: alguna no trae un enlace de las referencias." : ""}`); estudioVista(marca, L.id); } catch (e) { avisar(e.message, true); } };
  $("#esFormatoLote").onchange = async (e) => { try { await post({ accion: "formato", formato: e.target.value }); avisar(conFondo ? "Formato cambiado: dale «Componer de nuevo»." : "Formato cambiado."); estudioVista(marca, L.id); } catch (er) { avisar(er.message, true); } };
  if ($("#esFlow")) $("#esFlow").onclick = async () => { if (!confirm("Esto pide los fondos a Google Flow y GASTA créditos de la cuenta de Flow elegida. ¿Seguir?")) return; try { await post({ accion: "flow" }); avisar("En la fila: fondos de Flow y luego el texto encima. Se actualiza sola al terminar."); } catch (e) { avisar(e.message, true); } };
  if ($("#esComponer")) $("#esComponer").onclick = async () => { try { await post({ accion: "componer" }); avisar("Componiendo… se actualiza sola al terminar."); } catch (e) { avisar(e.message, true); } };
  for (const b of document.querySelectorAll("[data-esguardar]")) b.onclick = async () => {
    const n = b.dataset.esguardar, v = (k) => document.querySelector(`[data-${k}="${n}"]`), x = im.find((y) => y.n === Number(n));
    try {
      await post({ accion: "editar", n: Number(n), cambios: { frase: v("esf").value, clave: v("esk").value, autor: v("esa").value, copy: v("esc").value, flowPrompt: v("esp").value, hashtags: v("esh").value.split(/[\s,]+/).filter(Boolean), hora: v("eshora").value, instagram: v("esig").checked, grupos: v("esgr").checked } });
      avisar(`Imagen ${n} guardada${x && v("esp").value.trim() !== (x.flowPrompt || "") ? ": el fondo cambió, dale «Generar en Flow»" : x && (v("esf").value.trim() !== x.frase || v("esk").value.trim() !== (x.clave || "") || v("esa").value.trim() !== (x.autor || "")) ? ": dale «Componer de nuevo»" : ""}.`);
      estudioVista(marca, L.id);
    } catch (e) { avisar(e.message, true); }
  };
  if (!$("#esCuentas")) return;
  let cs = [], aj = {};
  try { [cs, aj] = await Promise.all([api(`/api/ghl/cuentas?marca=${encodeURIComponent(marca)}`), api("/api/ajustes")]); } catch (e) { $("#esCuentas").textContent = e.message; return; }
  const tipo = (a) => (/group/i.test(`${a.tipo} ${a.plataforma}`) ? "grupo" : a.plataforma);
  const sirven = cs.filter((a) => !a.caducada && (/facebook|instagram/.test(a.plataforma) || /group/i.test(a.tipo)));
  const antes = aj.ghlImagenes?.[marca] || aj.ghlCuentas?.[marca] || [];
  $("#esCuentas").innerHTML = sirven.length ? sirven.map((a) => `<label style="margin-right:12px"><input type="checkbox" data-escta="${h(a.id)}" ${antes.includes(a.id) || (!antes.length && new RegExp(marca, "i").test(a.nombre)) ? "checked" : ""}> ${h(a.nombre)} <span class="estado">(${h(tipo(a))})</span></label>`).join("")
    : "No hay cuentas de Facebook ni Instagram conectadas en esa cuenta de GHL.";
  const elegidas = () => [...document.querySelectorAll("[data-escta]")].filter((x) => x.checked).map((x) => x.dataset.escta);
  const pintar = (r, sim) => { $("#esRes").innerHTML = `${sim ? "<b>Simulación</b> (no se publicó nada): " : "<b>Programado:</b> "}${r.hechos.map((x) => `${x.n} ${h(x.hora)} → ${h(x.destino)} (${h(x.cuentas.join(", "))})`).join(" · ") || "nada nuevo"}${r.saltadas.length ? `<br>Se saltan: ${h(r.saltadas.join(" · "))}` : ""}`; };
  $("#esSim").onclick = async () => { try { pintar(await post({ accion: "simular", cuentas: elegidas(), publicar: $("#esPublicar").value }), true); } catch (e) { avisar(e.message, true); } };
  $("#esProg").onclick = async () => { if (!confirm(`Se programan en GHL las imágenes para el ${$("#esPublicar").value} en las cuentas elegidas, cada una a su hora. ¿Seguir?`)) return; $("#esProg").disabled = true;
    try { pintar(await post({ accion: "programar", cuentas: elegidas(), publicar: $("#esPublicar").value }), false); avisar("Imágenes programadas en GHL."); } catch (e) { avisar(e.message, true); } finally { $("#esProg").disabled = false; } };
}

cargar().then(() => { escuchar(); const id = location.hash.slice(1); id === "investigador" ? investigador() : id === "clonar" ? clonador() : id === "trauma" ? traumaVista() : id === "estudio" ? estudioVista() : id === "doc3d" ? documentalVista() : id === "ugc" ? anunciosUGC() : id && S.proyectos.some((p) => p.id === id) ? abrir(id) : inicio(); })
  .catch((e) => avisar("No pude conectar con la fábrica: " + e.message, true));
