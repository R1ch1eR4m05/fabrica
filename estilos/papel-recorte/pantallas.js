// Papel y recorte: qué se ve y cuándo. Lo usan la plantilla (navegador), la mezcla de audio y la preparación (Node),
// para que la palabra clave, el golpe y el corte salgan siempre del mismo cálculo. Cada escena del guion es una pantalla.
(function (g) {
  const limpia = (w) => String(w || "").toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "").replace(/[^a-z0-9ñ]/g, "");
  const MODOS = ["papel", "foto", "oscuro", "completa", "muro", "texto"];
  const ACTOS = ["aparece", "acerca", "cae", "voltea", "gira", "apaga", "llueve", "rompe"];
  const PIEZAS = ["monedas", "billetes", "papeles", "cartas", "estrellas", "hojas"];
  const TRAMOS = ["problema", "secreto", "pregunta", "revelacion", "nombre", "cierre"];
  const SONIDOS = ["impacto-1", "impacto-2", "impacto-3", "papel", "metal", "madera", "monedas", "vidrio", "apagon", "puerta", "carta", "subida", "nada"];

  // posición de la clave dentro de las palabras dichas: [desde, cuántas]. Si no aparece tal cual, la palabra más larga.
  function buscarClave(palabras, clave) {
    const ws = palabras.map((p) => limpia(p.w ?? p)), cs = String(clave || "").split(/\s+/).map(limpia).filter(Boolean);
    if (cs.length) for (let i = 0; i + cs.length <= ws.length; i++) if (cs.every((c, j) => ws[i + j] === c)) return [i, cs.length, true];
    let m = 0; ws.forEach((w, i) => { if (w.length >= (ws[m] || "").length) m = i; });
    return [m, ws.length ? 1 : 0, !cs.length];
  }

  function armar(guion, tiempos) {
    const P = (guion.escenas || []).map((e, i) => {
      const te = tiempos.escenas[i], ws = te.palabras || [], [k, n, hallada] = buscarClave(ws, e.clave);
      return { ...e, i, n: i + 1, ws, apoyo: ws.slice(0, k), clavew: ws.slice(k, k + n), resto: ws.slice(k + n), hallada,
        modo: MODOS.includes(e.modo) ? e.modo : "papel", acto: ACTOS.includes(e.acto) ? e.acto : "aparece", tramo: TRAMOS.includes(e.tramo) ? e.tramo : "problema",
        ini: i ? Math.max(0, (ws[0]?.t0 ?? te.ini) - 0.1) : 0, tk: ws[k]?.t0 ?? te.ini + 0.2 };
    });
    P.forEach((p, i) => { p.fin = i < P.length - 1 ? P[i + 1].ini : tiempos.duracion; });
    return P;
  }

  // avisos del guion (no bloquean: el video sale igual, pero conviene arreglarlos)
  function avisos(guion) {
    const out = [], es = guion.escenas || []; let antes = "";
    es.forEach((e, i) => {
      const txt = String(e.voz ?? e.texto ?? ""), ws = txt.split(/\s+/).filter(Boolean), n = `Pantalla ${i + 1}`;
      if (!buscarClave(ws, e.clave)[2]) out.push(`${n}: la clave «${e.clave}» no está en lo que dice la voz.`);
      if (ws.length > 12) out.push(`${n}: ${ws.length} palabras; pártela en dos (máximo 10).`);
      if (e.modo && !MODOS.includes(e.modo)) out.push(`${n}: modo «${e.modo}» no existe.`);
      if (e.acto && !ACTOS.includes(e.acto)) out.push(`${n}: acto «${e.acto}» no existe.`);
      if (e.sonido && e.sonido === antes && e.sonido !== "nada") out.push(`${n}: repite el sonido de la anterior (${e.sonido}).`);
      antes = e.sonido || "";
    });
    const osc = es.filter((e) => e.modo === "oscuro").length; if (osc > Math.max(2, es.length / 6)) out.push(`${osc} pantallas oscuras: pierden fuerza; deja 1 o 2 por video.`);
    return out;
  }

  // ---- color: un tono por video, con un valor oscuro (sobre papel) y uno claro (sobre imagen), sacados del color de la marca ----
  const rgb = (h) => { const x = String(h).replace("#", ""); const y = x.length === 3 ? [...x].map((c) => c + c).join("") : x; return [0, 2, 4].map((i) => parseInt(y.slice(i, i + 2), 16)); };
  const hex = (c) => "#" + c.map((v) => Math.max(0, Math.min(255, Math.round(v))).toString(16).padStart(2, "0")).join("");
  const mez = (a, b, k) => a.map((v, i) => v + (b[i] - v) * k);
  const lum = (c) => { const v = c.map((x) => { x /= 255; return x <= 0.04045 ? x / 12.92 : ((x + 0.055) / 1.055) ** 2.4; }); return 0.2126 * v[0] + 0.7152 * v[1] + 0.0722 * v[2]; };
  const contraste = (a, b) => { const [x, y] = [lum(a), lum(b)].sort((p, q) => q - p); return (x + 0.05) / (y + 0.05); };
  const PALETA = { purpura: "#6A2470", verde: "#1F6B45", azul: "#1D4E89", terracota: "#A8452C", rojo: "#A3202B", turquesa: "#12685F" };
  function colores(guion, proyecto, marcas) {
    const o = (proyecto.opciones || {}).color || "marca", esHex = (x) => /^#([0-9a-f]{3}|[0-9a-f]{6})$/i.test(x || "");
    const marca = (marcas || {})[proyecto.nicho]?.color;
    let base = PALETA[o] || (esHex(guion.color) && guion.color) || (esHex(marca) && marca) || PALETA.purpura;
    const papel = mez([222, 219, 215], rgb(base), 0.035);
    let osc = rgb(base), cla = rgb(base);
    for (let k = 0; k < 40 && contraste(osc, papel) < 5.2; k++) osc = osc.map((v) => v * 0.95);
    for (let k = 0; k < 40 && contraste(cla, [14, 10, 14]) < 9; k++) cla = mez(cla, [255, 255, 255], 0.07);
    return { base, oscuro: hex(osc), claro: hex(cla), papel: hex(papel) };
  }
  g.PANTALLAS = { armar, avisos, buscarClave, colores, PALETA, MODOS, ACTOS, PIEZAS, TRAMOS, SONIDOS };
})(globalThis);
