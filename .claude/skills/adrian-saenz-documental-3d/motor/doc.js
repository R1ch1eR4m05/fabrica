/* Motor de montaje documental: animaciones de cada tipo de plano.
   El generador (construir.py) escribe el HTML de cada plano y una llamada a Doc.<tipo>(…)
   con sus tiempos. Todo va en una única línea de tiempo en pausa, con estados de salida
   y de llegada explícitos (fromTo), para que cada fotograma dependa solo de su instante.
   Cada gráfico tiene una duración "cómoda"; si el plano es más corto, su animación se
   comprime (z) para que le dé tiempo a terminar. */
(function () {
  "use strict";
  var tl = null;
  var z = 1;

  function inicio(linea) {
    tl = linea;
    // GSAP redondea a píxeles enteros los valores en px mientras anima. Un trazo que se dibuja va de 1 a 0
    // (su longitud está normalizada a 1), así que con el redondeo no se dibuja: salta de golpe a mitad de camino
    gsap.defaults({ autoRound: false });
  }
  function compas(d, comoda) { z = Math.max(0.5, Math.min(1, d / comoda)); }

  // primer tween de una propiedad: fromTo normal; los siguientes sobre la misma, sin pintar al crearse
  function ft(obj, de, a, pos, luego) {
    if (luego) a.immediateRender = false;
    tl.fromTo(obj, de, a, pos);
  }
  function q(sel, hijo) { return hijo ? sel + " " + hijo : sel; }
  function hay(sel) { return document.querySelector(sel) !== null; }

  /* ───────── cámara sobre vídeo o foto (envoltorio .inner) ───────── */
  function camara(sel, t0, d, mov, fuerza) {
    var f = fuerza || Math.max(0.05, Math.min(0.16, 0.028 * d));
    var el = q(sel, ".inner");
    var base = 1.02;
    var m = {
      push:        [{ scale: base, xPercent: 0, yPercent: 0 }, { scale: base + f, xPercent: 0, yPercent: 0 }],
      pull:        [{ scale: base + f, xPercent: 0, yPercent: 0 }, { scale: base, xPercent: 0, yPercent: 0 }],
      "pan-izq":   [{ scale: 1.14, xPercent: 4.5, yPercent: 0 }, { scale: 1.14, xPercent: -4.5, yPercent: 0 }],
      "pan-der":   [{ scale: 1.14, xPercent: -4.5, yPercent: 0 }, { scale: 1.14, xPercent: 4.5, yPercent: 0 }],
      "tilt-arriba": [{ scale: 1.14, xPercent: 0, yPercent: -4.5 }, { scale: 1.14, xPercent: 0, yPercent: 4.5 }],
      "tilt-abajo":  [{ scale: 1.14, xPercent: 0, yPercent: 4.5 }, { scale: 1.14, xPercent: 0, yPercent: -4.5 }],
      "push-izq":  [{ scale: 1.06, xPercent: 2.5, yPercent: 0 }, { scale: 1.06 + f, xPercent: -2.5, yPercent: -1 }],
      "push-der":  [{ scale: 1.06, xPercent: -2.5, yPercent: 0 }, { scale: 1.06 + f, xPercent: 2.5, yPercent: -1 }],
      quieto:      [{ scale: 1.03, xPercent: 0, yPercent: 0 }, { scale: 1.055, xPercent: 0, yPercent: 0 }]
    }[mov] || null;
    if (!m) return;
    var a = m[1]; a.duration = d; a.ease = "none";
    tl.fromTo(el, m[0], a, t0);
  }
  // punch: golpe corto de zoom dentro del plano (sobre .golpeo, envoltorio propio)
  function punch(sel, t, cuanto) {
    tl.fromTo(q(sel, ".golpeo"), { scale: 1 }, { scale: 1 + (cuanto || 0.12), duration: 0.16, ease: "power3.out" }, t);
  }

  /* ───────── transiciones (sobre el envoltorio .marco) ───────── */
  function entrada(sel, t0, tipo) {
    if (tipo === "zoom") {
      tl.fromTo(sel, { scale: 1.42, filter: "blur(14px)" }, { scale: 1, filter: "blur(0px)", duration: 0.36, ease: "power3.out" }, t0);
    } else if (tipo === "barrido") {
      tl.fromTo(sel, { xPercent: 100, filter: "blur(18px)" }, { xPercent: 0, filter: "blur(0px)", duration: 0.3, ease: "power4.out" }, t0);
    } else if (tipo === "barrido-izq") {
      tl.fromTo(sel, { xPercent: -100, filter: "blur(18px)" }, { xPercent: 0, filter: "blur(0px)", duration: 0.3, ease: "power4.out" }, t0);
    } else if (tipo === "fundido") {
      tl.fromTo(sel, { opacity: 0 }, { opacity: 1, duration: 0.45, ease: "power1.inOut" }, t0);
    } else if (tipo === "glitch") {
      tl.fromTo(sel, { xPercent: -3, skewX: 6, filter: "contrast(1.8) saturate(2.4) hue-rotate(40deg)" },
        { keyframes: { xPercent: [-3, 2.2, -1.2, 0.6, 0], skewX: [6, -4, 2, -1, 0],
          filter: ["contrast(1.8) saturate(2.4) hue-rotate(40deg)", "contrast(1.5) saturate(0.2) hue-rotate(-30deg)",
            "contrast(1.3) saturate(1.8) hue-rotate(12deg)", "contrast(1.1) saturate(1.1) hue-rotate(0deg)", "contrast(1) saturate(1) hue-rotate(0deg)"],
          easeEach: "steps(1)" }, duration: 0.24, ease: "none" }, t0);
    }
  }
  function salida(sel, t1, tipo) {
    if (tipo === "barrido") {
      ft(sel, { xPercent: 0, filter: "blur(0px)" }, { xPercent: -100, filter: "blur(18px)", duration: 0.14, ease: "power2.in" }, t1 - 0.14, true);
    } else if (tipo === "barrido-izq") {
      ft(sel, { xPercent: 0, filter: "blur(0px)" }, { xPercent: 100, filter: "blur(18px)", duration: 0.14, ease: "power2.in" }, t1 - 0.14, true);
    } else if (tipo === "zoom") {
      ft(sel, { scale: 1, filter: "blur(0px)" }, { scale: 0.86, filter: "blur(10px)", duration: 0.12, ease: "power2.in" }, t1 - 0.12, true);
    }
  }
  // destello y fundido a negro usan las cortinas globales de la capa de acabado
  function flash(t0, fuerza) {
    tl.fromTo("#cortina-blanca", { opacity: fuerza || 0.8 }, { opacity: 0, duration: 0.28, ease: "power2.out", immediateRender: false }, t0);
  }
  function negro(t0, antes, despues) {
    var a = antes === undefined ? 0.22 : antes, b = despues === undefined ? 0.32 : despues;
    if (a > 0) tl.fromTo("#cortina-negra", { opacity: 0 }, { opacity: 1, duration: a, ease: "power1.in", immediateRender: false }, t0 - a);
    tl.fromTo("#cortina-negra", { opacity: 1 }, { opacity: 0, duration: b, ease: "power1.out", immediateRender: false }, t0);
  }

  /* ───────── capas sobre el metraje ───────── */
  function fuera(sel, t0, d, margen) {
    if (d >= (margen || 1.7)) ft(sel, { opacity: 1 }, { opacity: 0, duration: 0.22, ease: "power1.in" }, t0 + d - 0.24, true);
  }
  function rotulo(sel, t0, d) {
    compas(d, 1.6);
    var t = t0 + 0.1 * z;
    tl.fromTo(q(sel, ".raya"), { scaleX: 0 }, { scaleX: 1, duration: 0.34 * z, ease: "power3.out" }, t);
    tl.fromTo(q(sel, ".a"), { yPercent: 112 }, { yPercent: 0, duration: 0.46 * z, ease: "power3.out" }, t + 0.05 * z);
    if (hay(q(sel, ".b"))) tl.fromTo(q(sel, ".b"), { yPercent: 130 }, { yPercent: 0, duration: 0.46 * z, ease: "power3.out" }, t + 0.14 * z);
    fuera(sel, t0, d);
  }
  function nombre(sel, t0, d) {
    compas(d, 1.6);
    var t = t0 + 0.12 * z;
    tl.fromTo(q(sel, ".punto"), { scale: 0 }, { scale: 1, duration: 0.3 * z, ease: "back.out(2.4)" }, t);
    tl.fromTo(q(sel, ".a"), { yPercent: 112 }, { yPercent: 0, duration: 0.42 * z, ease: "power3.out" }, t + 0.05 * z);
    if (hay(q(sel, ".b"))) tl.fromTo(q(sel, ".b"), { yPercent: 130 }, { yPercent: 0, duration: 0.42 * z, ease: "power3.out" }, t + 0.13 * z);
    fuera(sel, t0, d);
  }
  function cifra(sel, t0, d) {
    var t = t0 + 0.06;
    tl.fromTo(q(sel, ".n"), { scale: 1.28, opacity: 0 }, { scale: 1, opacity: 1, duration: 0.3, ease: "power4.out" }, t);
    if (hay(q(sel, ".e"))) tl.fromTo(q(sel, ".e"), { y: 18, opacity: 0 }, { y: 0, opacity: 0.9, duration: 0.36, ease: "power2.out" }, t + 0.14);
    fuera(sel, t0, d);
  }
  function lineaV(sel, t0, d, yDesde, yHasta) {
    tl.fromTo(q(sel, ".eje"), { scaleY: 0 }, { scaleY: 1, duration: 0.4, ease: "power2.out" }, t0 + 0.03);
    tl.fromTo(q(sel, ".carril"), { y: yDesde, opacity: 0 }, { y: yHasta, opacity: 1, duration: 0.7, ease: "power3.inOut" }, t0 + 0.06);
    fuera(sel, t0, d);
  }
  function aparece(sel, t0, d, retraso) {
    tl.fromTo(sel, { opacity: 0 }, { opacity: 1, duration: 0.3, ease: "power1.out" }, t0 + (retraso || 0.2));
  }

  /* ───────── títulos ───────── */
  function titulo(sel, t0, d) {
    compas(d, 3.0);
    var t = t0 + 0.04;
    if (hay(q(sel, ".fondo-img"))) tl.fromTo(q(sel, ".fondo-img"), { scale: 1.12 }, { scale: 1, duration: d, ease: "none" }, t0);
    if (hay(q(sel, ".pre"))) tl.fromTo(q(sel, ".pre"), { opacity: 0, letterSpacing: "0.9em" }, { opacity: 1, letterSpacing: "0.5em", duration: 0.7 * z, ease: "power2.out" }, t);
    tl.fromTo(q(sel, ".pal b"), { yPercent: 108 }, { yPercent: 0, duration: 0.6 * z, ease: "power4.out", stagger: 0.06 * z }, t + 0.06 * z);
    tl.fromTo(q(sel, ".raya"), { scaleX: 0 }, { scaleX: 1, duration: 0.6 * z, ease: "power3.inOut" }, t + 0.4 * z);
    if (hay(q(sel, ".sub"))) tl.fromTo(q(sel, ".sub"), { opacity: 0, y: 14 }, { opacity: 0.78, y: 0, duration: 0.5 * z, ease: "power2.out" }, t + 0.65 * z);
    tl.fromTo(q(sel, ".bloque"), { scale: 1 }, { scale: 1.045, duration: d, ease: "none" }, t0);
    if (d >= 2.2) tl.fromTo(q(sel, ".bloque"), { opacity: 1 }, { opacity: 0, duration: 0.26, ease: "power1.in" }, t0 + d - 0.28);
  }
  function capitulo(sel, t0, d) {
    compas(d, 2.6);
    var t = t0 + 0.03;
    if (hay(q(sel, ".fondo-img"))) tl.fromTo(q(sel, ".fondo-img"), { scale: 1.1 }, { scale: 1, duration: d, ease: "none" }, t0);
    tl.fromTo(q(sel, ".num"), { xPercent: -14, opacity: 0 }, { xPercent: 0, opacity: 1, duration: 0.55 * z, ease: "power3.out" }, t);
    if (hay(q(sel, ".eti"))) tl.fromTo(q(sel, ".eti"), { opacity: 0 }, { opacity: 1, duration: 0.4 * z, ease: "power1.out" }, t + 0.16 * z);
    tl.fromTo(q(sel, "h2"), { yPercent: 108 }, { yPercent: 0, duration: 0.55 * z, ease: "power4.out" }, t + 0.2 * z);
    if (hay(q(sel, ".pasos i"))) tl.fromTo(q(sel, ".pasos i"), { scaleX: 0 }, { scaleX: 1, duration: 0.35 * z, ease: "power2.out", stagger: 0.06 * z, transformOrigin: "0 50%" }, t + 0.45 * z);
    tl.fromTo(q(sel, ".bloque"), { scale: 1 }, { scale: 1.04, duration: d, ease: "none" }, t0);
    if (d >= 2.2) tl.fromTo(q(sel, ".bloque"), { opacity: 1 }, { opacity: 0, duration: 0.24, ease: "power1.in" }, t0 + d - 0.26);
  }
  function golpe(sel, t0, d) {
    if (hay(q(sel, ".fondo-img"))) tl.fromTo(q(sel, ".fondo-img"), { scale: 1.1 }, { scale: 1, duration: d, ease: "none" }, t0);
    tl.fromTo(q(sel, ".t"), { scale: 1.6, opacity: 0 }, { scale: 1, opacity: 1, duration: 0.2, ease: "power4.out" }, t0);
    tl.fromTo(q(sel, ".destello"), { opacity: 0.55 }, { opacity: 0, duration: 0.34, ease: "power2.out" }, t0);
    if (hay(q(sel, ".s"))) tl.fromTo(q(sel, ".s"), { opacity: 0, y: 16 }, { opacity: 0.82, y: 0, duration: 0.4, ease: "power2.out" }, t0 + 0.26);
    tl.fromTo(q(sel, ".bloque"), { scale: 1 }, { scale: 1.06, duration: d, ease: "none" }, t0);
  }
  function fecha(sel, t0, d) {
    compas(d, 2.4);
    if (hay(q(sel, ".fondo-img"))) tl.fromTo(q(sel, ".fondo-img"), { scale: 1.1 }, { scale: 1, duration: d, ease: "none" }, t0);
    var tiras = document.querySelectorAll(q(sel, ".rueda .tira"));
    for (var i = 0; i < tiras.length; i++) {
      var n = tiras[i].children.length;
      tl.fromTo(tiras[i], { y: 0 }, { y: -(n - 1) * 330, duration: (0.6 + i * 0.13) * z, ease: "power3.out" }, t0 + 0.02);
    }
    if (hay(q(sel, ".lugar"))) tl.fromTo(q(sel, ".lugar"), { opacity: 0, letterSpacing: "0.8em" }, { opacity: 1, letterSpacing: "0.42em", duration: 0.6 * z, ease: "power2.out" }, t0 + 0.45 * z);
    tl.fromTo(q(sel, ".bloque"), { scale: 1 }, { scale: 1.05, duration: d, ease: "none" }, t0);
  }

  /* ───────── cita / documento ───────── */
  function cita(sel, t0, d, tResalte) {
    compas(d, 3.2);
    if (hay(q(sel, ".fondo-img"))) tl.fromTo(q(sel, ".fondo-img"), { scale: 1.12 }, { scale: 1, duration: d, ease: "none" }, t0);
    tl.fromTo(q(sel, ".hoja"), { opacity: 0 }, { opacity: 1, duration: 0.16, ease: "power1.out" }, t0);
    tl.fromTo(q(sel, ".hoja"), { rotationX: 16, rotationY: -10, scale: 0.9, y: 40 },
      { rotationX: 5, rotationY: -2.5, scale: 1.035, y: 0, duration: d, ease: "power2.out" }, t0);
    var marcas = document.querySelectorAll(q(sel, "mark i"));
    var t = t0 + (tResalte === undefined ? Math.min(1.0, d * 0.35) : Math.min(tResalte, d - 0.7));
    for (var i = 0; i < marcas.length; i++) {
      tl.fromTo(marcas[i], { scaleX: 0 }, { scaleX: 1, duration: 0.5 * z, ease: "power2.inOut" }, t + i * 0.42 * z);
    }
    if (hay(q(sel, ".pie"))) tl.fromTo(q(sel, ".pie"), { opacity: 0 }, { opacity: 1, duration: 0.5 * z, ease: "power1.out" }, t0 + 0.4 * z);
  }

  /* ───────── dato: número de ruedas ───────── */
  function dato(sel, t0, d, alto) {
    compas(d, 2.6);
    var t = t0 + 0.02;
    if (hay(q(sel, ".fondo-img"))) tl.fromTo(q(sel, ".fondo-img"), { scale: 1.1 }, { scale: 1, duration: d, ease: "none" }, t0);
    if (hay(q(sel, ".pre"))) tl.fromTo(q(sel, ".pre"), { opacity: 0, y: -12 }, { opacity: 1, y: 0, duration: 0.35 * z, ease: "power2.out" }, t);
    tl.fromTo(q(sel, ".fila"), { opacity: 0, scale: 0.94 }, { opacity: 1, scale: 1, duration: 0.22 * z, ease: "power3.out" }, t);
    var tiras = document.querySelectorAll(q(sel, ".rd .tira"));
    for (var k = 0; k < tiras.length; k++) {
      var n = tiras[k].children.length;
      tl.fromTo(tiras[k], { y: 0 }, { y: -(n - 1) * alto, duration: (0.7 + k * 0.12) * z, ease: "power3.out" }, t + 0.04);
    }
    if (hay(q(sel, ".u"))) tl.fromTo(q(sel, ".u"), { opacity: 0, x: -20 }, { opacity: 1, x: 0, duration: 0.4 * z, ease: "power2.out" }, t + 0.45 * z);
    if (hay(q(sel, ".eti"))) tl.fromTo(q(sel, ".eti"), { opacity: 0, y: 16 }, { opacity: 0.86, y: 0, duration: 0.45 * z, ease: "power2.out" }, t + 0.55 * z);
    if (hay(q(sel, ".barra i"))) tl.fromTo(q(sel, ".barra i"), { scaleX: 0 }, { scaleX: 1, duration: 0.9 * z, ease: "power3.inOut" }, t + 0.25 * z);
    var filas = document.querySelectorAll(q(sel, ".comparar .f"));
    for (var i = 0; i < filas.length; i++) {
      var r = parseFloat(filas[i].getAttribute("data-r") || "1");
      tl.fromTo(filas[i], { opacity: 0, x: -24 }, { opacity: 1, x: 0, duration: 0.4 * z, ease: "power2.out" }, t + (0.45 + i * 0.16) * z);
      tl.fromTo(filas[i].querySelector(".pista i"), { scaleX: 0 }, { scaleX: r, duration: 0.8 * z, ease: "power3.out" }, t + (0.55 + i * 0.16) * z);
    }
    tl.fromTo(q(sel, ".bloque"), { scale: 1 }, { scale: 1.04, duration: d, ease: "none" }, t0);
  }

  /* ───────── mapa ─────────
     cfg: { v0:[tx,ty,s], v1:[tx,ty,s], tZoom, dZoom, pins:[{id,x,y,t}], rutas:[{id,t,d,pts:[[x,y],…]}], paises:[{id,t,de,a}] }
     (los tiempos de cfg ya vienen ajustados a la duración del plano) */
  function mapa(sel, t0, d, cfg) {
    var v0 = cfg.v0, v1 = cfg.v1 || cfg.v0;
    var tz = t0 + (cfg.tZoom || 0), dz = cfg.dZoom || d;
    var mueve = v1[0] !== v0[0] || v1[1] !== v0[1] || v1[2] !== v0[2];
    tl.fromTo(q(sel, ".lienzo"), { x: v0[0], y: v0[1], scale: v0[2], svgOrigin: "0 0" },
      { x: v1[0], y: v1[1], scale: v1[2], svgOrigin: "0 0", duration: mueve ? dz : 0.01, ease: cfg.tZoom ? "power2.inOut" : "none" }, tz);
    function pos(p, v) { return { x: v[0] + v[2] * p.x, y: v[1] + v[2] * p.y }; }
    var i;
    for (i = 0; i < (cfg.pins || []).length; i++) {
      var p = cfg.pins[i], id = "#" + p.id, a = pos(p, v0), b = pos(p, v1);
      tl.fromTo(id, { x: a.x, y: a.y }, { x: b.x, y: b.y, duration: mueve ? dz : 0.01, ease: cfg.tZoom ? "power2.inOut" : "none" }, tz);
      var tp = t0 + p.t;
      if (hay(id + " .punto")) {
        tl.fromTo(id + " .punto", { scale: 0 }, { scale: 1, duration: 0.3, ease: "back.out(2.6)" }, tp);
        tl.fromTo(id + " .anillo", { scale: 0.3, opacity: 0.95 }, { scale: 1.9, opacity: 0, duration: 0.8, ease: "power2.out", repeat: 1 }, tp + 0.04);
      }
      if (hay(id + " .nom")) tl.fromTo(id + " .nom", { opacity: 0 }, { opacity: 1, duration: 0.3, ease: "power1.out" }, tp + 0.08);
      if (hay(id + " .foto")) tl.fromTo(id + " .foto", { scale: 0, rotation: -5 }, { scale: 1, rotation: -1.5, duration: 0.42, ease: "back.out(1.5)" }, tp + 0.16);
      if (hay(id + " .rot")) tl.fromTo(id + " .rot", { opacity: 0 }, { opacity: 0.5, duration: 0.6, ease: "power1.out" }, tp);
      if (hay(id + " .distancia")) tl.fromTo(id + " .distancia", { opacity: 0 }, { opacity: 1, duration: 0.3, ease: "power1.out" }, tp);
    }
    for (i = 0; i < (cfg.rutas || []).length; i++) {
      var r = cfg.rutas[i], rid = "#" + r.id, tr = t0 + r.t;
      tl.fromTo(rid + " .ruta", { strokeDashoffset: 1 }, { strokeDashoffset: 0, duration: r.d, ease: "power1.inOut" }, tr);
      if (hay(rid + "-m") && r.pts) {
        var xs = [], ys = [];
        for (var k = 0; k < r.pts.length; k++) { xs.push(r.pts[k][0]); ys.push(r.pts[k][1]); }
        tl.fromTo(rid + "-m", { opacity: 0 }, { opacity: 1, duration: 0.12, ease: "none" }, tr);
        tl.fromTo(rid + "-m", { x: xs[0], y: ys[0] }, { keyframes: { x: xs, y: ys, easeEach: "none" }, duration: r.d, ease: "power1.inOut" }, tr);
      }
    }
    for (i = 0; i < (cfg.paises || []).length; i++) {
      var pa = cfg.paises[i];
      tl.fromTo("#" + pa.id, { fill: pa.de }, { fill: pa.a, duration: 0.4, ease: "power1.inOut" }, t0 + pa.t);
    }
    if (hay(q(sel, ".leyenda"))) {
      tl.fromTo(q(sel, ".leyenda .raya"), { scaleX: 0 }, { scaleX: 1, duration: 0.36, ease: "power3.out" }, t0 + 0.06);
      tl.fromTo(q(sel, ".leyenda .a"), { opacity: 0, x: -16 }, { opacity: 1, x: 0, duration: 0.4, ease: "power2.out" }, t0 + 0.1);
      if (hay(q(sel, ".leyenda .b"))) tl.fromTo(q(sel, ".leyenda .b"), { opacity: 0, x: -16 }, { opacity: 0.78, x: 0, duration: 0.4, ease: "power2.out" }, t0 + 0.18);
    }
  }

  /* ───────── tablero ───────── cfg: { cam0:[x,y,s], cam1:[x,y,s], nodos:[{id,t,rot}], hilos:[{id,t}] } */
  function tablero(sel, t0, d, cfg) {
    tl.fromTo(q(sel, ".mesa"), { x: cfg.cam0[0], y: cfg.cam0[1], scale: cfg.cam0[2] },
      { x: cfg.cam1[0], y: cfg.cam1[1], scale: cfg.cam1[2], duration: d, ease: "power1.out" }, t0);
    var i;
    for (i = 0; i < cfg.nodos.length; i++) {
      var n = cfg.nodos[i];
      tl.fromTo("#" + n.id, { scale: 0.5, opacity: 0, rotation: n.rot - 9 }, { scale: 1, opacity: 1, rotation: n.rot, duration: 0.3, ease: "back.out(1.8)" }, t0 + n.t);
    }
    for (i = 0; i < cfg.hilos.length; i++) {
      var h = cfg.hilos[i];
      tl.fromTo("#" + h.id, { strokeDashoffset: 1 }, { strokeDashoffset: 0, duration: 0.45, ease: "power2.inOut" }, t0 + h.t);
      if (hay("#" + h.id + "-r")) tl.fromTo("#" + h.id + "-r", { opacity: 0 }, { opacity: 1, duration: 0.3, ease: "power1.out" }, t0 + h.t + 0.3);
    }
  }

  /* ───────── cronología ───────── cfg: { x0, x1, hitos:[{id,t}] } */
  function cronologia(sel, t0, d, cfg) {
    if (hay(q(sel, ".fondo-img"))) tl.fromTo(q(sel, ".fondo-img"), { scale: 1.1 }, { scale: 1, duration: d, ease: "none" }, t0);
    tl.fromTo(q(sel, ".pista"), { x: cfg.x0 }, { x: cfg.x1, duration: Math.min(d, Math.max(1.0, d * 0.6)), ease: "power2.inOut" }, t0 + 0.04);
    tl.fromTo(q(sel, ".eje"), { scaleX: 0 }, { scaleX: 1, duration: 0.7, ease: "power2.out" }, t0);
    for (var i = 0; i < cfg.hitos.length; i++) {
      var h = cfg.hitos[i];
      tl.fromTo("#" + h.id, { opacity: 0, y: 26 }, { opacity: 1, y: 0, duration: 0.4, ease: "power2.out" }, t0 + h.t);
    }
  }

  /* ───────── split y ficha ───────── */
  function partido(sel, t0, d) {
    tl.fromTo(q(sel, ".panel"), { clipPath: "inset(100% 0% 0% 0%)" }, { clipPath: "inset(0% 0% 0% 0%)", duration: 0.42, ease: "power3.out", stagger: 0.1 }, t0);
    tl.fromTo(q(sel, ".panel img"), { scale: 1.16 }, { scale: 1.02, duration: d, ease: "none" }, t0);
    tl.fromTo(q(sel, ".pie"), { opacity: 0, y: 20 }, { opacity: 1, y: 0, duration: 0.36, ease: "power2.out", stagger: 0.1 }, t0 + 0.3);
  }
  function ficha(sel, t0, d) {
    compas(d, 2.8);
    if (hay(q(sel, ".fondo-img"))) tl.fromTo(q(sel, ".fondo-img"), { scale: 1.1 }, { scale: 1, duration: d, ease: "none" }, t0);
    tl.fromTo(q(sel, ".retrato .caja-img"), { clipPath: "inset(0% 0% 100% 0%)" }, { clipPath: "inset(0% 0% 0% 0%)", duration: 0.42 * z, ease: "power3.out" }, t0);
    tl.fromTo(q(sel, ".retrato img"), { scale: 1.2 }, { scale: 1.03, duration: d, ease: "none" }, t0);
    tl.fromTo(q(sel, ".esq"), { opacity: 0 }, { opacity: 1, duration: 0.2 * z, ease: "none", stagger: 0.05 * z }, t0 + 0.3 * z);
    if (hay(q(sel, ".eti"))) tl.fromTo(q(sel, ".eti"), { opacity: 0 }, { opacity: 1, duration: 0.3 * z, ease: "none" }, t0 + 0.12 * z);
    tl.fromTo(q(sel, "h2"), { yPercent: 108 }, { yPercent: 0, duration: 0.5 * z, ease: "power4.out" }, t0 + 0.16 * z);
    if (hay(q(sel, ".rol"))) tl.fromTo(q(sel, ".rol"), { opacity: 0 }, { opacity: 0.8, duration: 0.4 * z, ease: "power1.out" }, t0 + 0.4 * z);
    if (hay(q(sel, ".filas .f"))) tl.fromTo(q(sel, ".filas .f"), { opacity: 0, x: 24 }, { opacity: 1, x: 0, duration: 0.4 * z, ease: "power2.out", stagger: 0.14 * z }, t0 + 0.55 * z);
  }

  /* ───────── piezas y gráficos libres ─────────
     El director escribe HTML; lo que lleve data-cuando="frase" se anima cuando la narración la dice
     (T trae los segundos), con data-efecto: aparece (por defecto), sube, golpe, crece, dibuja, escribe.
     Un <script type="text/x-doc"> recibe (tl, raiz, t0, d, T, gsap) para animar a mano. */
  function libre(sel, t0, d, tiempos) {
    var raiz = document.querySelector(sel);
    if (!raiz) return;
    var T = function (frase) { return tiempos && tiempos[frase] !== undefined ? tiempos[frase] : t0; };
    // una pieza puesta como objeto sobre el fondo del plano (G con ancho y alto): llega, no está ya ahí
    var caja = raiz.querySelector(":scope > .libre.caja");
    if (caja) tl.fromTo(caja, { opacity: 0, scale: 0.95, y: 26 }, { opacity: 1, scale: 1, y: 0, duration: 0.42, ease: "power3.out" }, t0);
    var els = raiz.querySelectorAll("[data-cuando],[data-efecto],[data-con],[data-por]"), n = 0;
    var vozDe = (tiempos && tiempos.__voz) || {};
    for (var i = 0; i < els.length; i++) {
      var el = els[i], frase = el.getAttribute("data-cuando");
      // un elemento opcional de una plantilla que esta vez viene vacío: ni se anima ni ocupa sitio
      if (frase === "" && !el.textContent.trim() && !el.children.length) { el.style.display = "none"; continue; }
      var deVoz = el.getAttribute("data-con") === "voz" ? vozDe[el.textContent.replace(/\s+/g, " ").trim()] : null;
      var t = frase && tiempos && tiempos[frase] !== undefined ? tiempos[frase] : (deVoz ? deVoz[0] : t0 + 0.3 + (n++) * 0.35);
      var ef = el.getAttribute("data-efecto") || "aparece", dur = parseFloat(el.getAttribute("data-dura") || "0");
      if (window.Doc.animar) {
        // los efectos son funciones con nombre (motor/vivo.js y el efectos.js de cada vídeo): se parte el texto en
        // palabras, letras o renglones (data-por) y, con data-con="voz", cada palabra entra cuando el narrador la dice
        window.Doc.animar(el, t, deVoz, t0 + d);
        var sale = el.getAttribute("data-sale");
        if (sale) {
          var tSale = sale === "fin" ? t0 + d - 0.3 : (tiempos && tiempos[sale] !== undefined ? tiempos[sale] : null);
          if (tSale !== null && tSale > t + 0.3) window.Doc.salir(el, tSale, el.getAttribute("data-salida"));
        }
        continue;
      }
      if (ef === "sube") tl.fromTo(el, { opacity: 0, y: 28 }, { opacity: 1, y: 0, duration: dur || 0.45, ease: "power2.out" }, t);
      else if (ef === "golpe") tl.fromTo(el, { opacity: 0, scale: 2.2 }, { opacity: 1, scale: 1, duration: dur || 0.16, ease: "power4.in" }, Math.max(0, t - 0.14));
      else if (ef === "crece") tl.fromTo(el, { scaleX: 0 }, { scaleX: 1, duration: dur || 0.6, ease: "power3.out", transformOrigin: "0 50%" }, t);
      else if (ef === "dibuja") {
        var trazos = "path,line,circle,polyline,polygon,rect,ellipse";
        var caminos = ("," + trazos + ",").indexOf("," + el.tagName.toLowerCase() + ",") >= 0 ? [el] : el.querySelectorAll(trazos);
        for (var k = 0; k < caminos.length; k++) {
          caminos[k].setAttribute("pathLength", "1"); caminos[k].setAttribute("stroke-dasharray", "1 1.2");
          tl.fromTo(caminos[k], { strokeDashoffset: 1.1 }, { strokeDashoffset: 0, duration: dur || 0.6, ease: "power2.inOut" }, t + k * 0.12);
        }
      } else if (ef === "escribe") {
        var trozos = el.textContent.split(/(\s+)/); el.textContent = "";
        var letras = [];
        for (var w = 0; w < trozos.length; w++) {                       // por palabras, para que el renglón parta donde debe
          if (!trozos[w]) continue;
          if (/^\s+$/.test(trozos[w])) { el.appendChild(document.createTextNode(" ")); continue; }
          var pal = document.createElement("span"); pal.style.display = "inline-block"; pal.style.whiteSpace = "nowrap"; el.appendChild(pal);
          for (var c = 0; c < trozos[w].length; c++) { var sp = document.createElement("span"); sp.textContent = trozos[w][c]; pal.appendChild(sp); letras.push(sp); }
        }
        if (letras.length) tl.fromTo(letras, { opacity: 0 }, { opacity: 1, duration: 0.01, ease: "none", stagger: (dur || Math.min(1.6, 0.04 * letras.length)) / letras.length }, t);
      } else tl.fromTo(el, { opacity: 0 }, { opacity: 1, duration: dur || 0.35, ease: "power1.out" }, t);
    }
    // Lo que se lee y no lleva data-cuando no se queda a la vista antes de tiempo: entra cuando se dice el texto de
    // la pieza (tiempos.__texto). data-fijo en un elemento lo deja puesto desde el principio
    var hora = tiempos ? tiempos.__texto : undefined;
    if (hora !== undefined && hora > t0 + 0.08) {
      var sueltos = [], paseo = document.createTreeWalker(raiz, NodeFilter.SHOW_TEXT, null), nodo;
      while ((nodo = paseo.nextNode())) {
        var dueno = nodo.parentNode;
        if (!/\S/.test(nodo.nodeValue) || /^(script|style)$/i.test(dueno.nodeName)) continue;
        if (dueno.closest("[data-cuando],[data-efecto],[data-con],[data-por],[data-fijo]")) continue;
        if (sueltos.indexOf(dueno) < 0) sueltos.push(dueno);
      }
      if (sueltos.length) tl.fromTo(sueltos, { opacity: 0 }, { opacity: 1, duration: 0.28, ease: "power1.out" }, Math.max(0, hora - 0.05));
    }
    var guiones = raiz.querySelectorAll('script[type="text/x-doc"]');
    for (var g = 0; g < guiones.length; g++) {
      // P("texto"): los segundos de cada palabra de un texto que repite al narrador (o null); Doc.partir, Doc.azar y
      // Doc.animar están a mano para escribir efectos propios sin perder el determinismo
      var P = function (texto) { return vozDe[String(texto).replace(/\s+/g, " ").trim()] || null; };
      new Function("tl", "raiz", "t0", "d", "T", "gsap", "P", "Doc", guiones[g].textContent)(tl, raiz, t0, d, T, gsap, P, window.Doc);
    }
  }

  /* ───────── acabado: grano que cambia en cada fotograma ───────── */
  function grano(total, fps) {
    var cuadro = 1 / fps;
    tl.fromTo("#grano", { x: 0 }, { x: -150, duration: cuadro * 5, ease: "steps(5)", repeat: Math.max(0, Math.floor(total / (cuadro * 5)) - 1) }, 0);
    tl.fromTo("#grano", { y: 0 }, { y: -154, duration: cuadro * 7, ease: "steps(7)", repeat: Math.max(0, Math.floor(total / (cuadro * 7)) - 1) }, 0);
  }

  /* ───────── revisión del montaje: textos y cifras cortados o fuera de cuadro ─────────
     No interviene en el render. scripts/revision.py abre la composición con ?revisar en el navegador sin ventana;
     aquí se lleva la línea de tiempo al momento en que cada plano ya está entero y se mide la tinta de cada texto:
     (1) en plano, sin cámara ni giros, contra lo que la recorta dentro de su pieza y contra el borde de la pieza;
     (2) con la cámara puesta, contra el borde de la pantalla.
     Lo que un diseño saque de cuadro a propósito se marca con data-sangra y no se mira. */
  function revisar(linea, puntos) {
    var ANCHO = 1920, ALTO = 1080, hallazgos = [], dichos = {};
    var lienzo = document.createElement("canvas").getContext("2d"), todo = document.getElementById("root") || document.body;
    function seVe(el, tope) {
      for (var a = el; a && a.nodeType === 1; a = a.parentNode) {
        var cs = getComputedStyle(a);
        if (cs.display === "none" || cs.visibility === "hidden" || parseFloat(cs.opacity) < 0.05) return false;
        if (a === tope) break;
      }
      return true;
    }
    function textos(raiz, filtro) {
      var w = document.createTreeWalker(raiz, NodeFilter.SHOW_TEXT, null), n, salida = [];
      while ((n = w.nextNode())) {
        var padre = n.parentNode;
        if (!/\S/.test(n.nodeValue) || /^(script|style)$/i.test(padre.nodeName)) continue;
        if (padre.closest(".sello, .apunte, .falso, .hud, [data-sangra]")) continue;
        if (filtro && !padre.closest(filtro)) continue;
        if (seVe(padre, raiz)) salida.push(n);
      }
      return salida;
    }
    function cajas(nodo) {
      var r = document.createRange();
      r.selectNodeContents(nodo);
      var cs = r.getClientRects(), salida = [];
      for (var i = 0; i < cs.length; i++) if (cs[i].width >= 2 && cs[i].height >= 2) salida.push(cs[i]);
      return salida;
    }
    function tinta(nodo) {
      // de la caja de línea a la tinta: la caja mide lo que la fuente reserva, no lo que ocupa el dibujo de las letras
      var cs = getComputedStyle(nodo.parentNode), texto = nodo.nodeValue.trim();
      if (cs.textTransform === "uppercase") texto = texto.toUpperCase();
      lienzo.font = cs.fontStyle + " " + cs.fontWeight + " " + cs.fontSize + " " + cs.fontFamily;
      var m = lienzo.measureText(texto), reserva = m.fontBoundingBoxAscent + m.fontBoundingBoxDescent;
      return cajas(nodo).map(function (c) {
        var k = reserva > 0 ? c.height / reserva : 1, base = c.top + m.fontBoundingBoxAscent * k;
        return { x0: c.left, x1: c.right, y0: base - m.actualBoundingBoxAscent * k, y1: base + m.actualBoundingBoxDescent * k };
      });
    }
    function sobra(t, c) {
      return [Math.max(0, c.top - t.y0), Math.max(0, t.y1 - c.bottom), Math.max(0, c.left - t.x0), Math.max(0, t.x1 - c.right)];
    }
    // lo que una caja con desborde oculto le hace a un texto: null si no lo toca, "oculto" si lo esconde entero
    // (las otras cifras de una rueda), o lo que le recorta por cada lado
    function recorte(t, nodo, raiz) {
      var alto = t.y1 - t.y0, ancho = t.x1 - t.x0, peor = null;
      for (var a = nodo.parentNode; a && a.nodeType === 1 && a !== raiz; a = a.parentNode) {
        var cs = getComputedStyle(a);
        if (cs.overflowX !== "visible" || cs.overflowY !== "visible") {
          var c = a.getBoundingClientRect();
          if (t.y1 <= c.top || t.y0 >= c.bottom || t.x1 <= c.left || t.x0 >= c.right) return "oculto";
          var s = sobra(t, c);
          if (s[0] + s[1] > Math.max(3, alto * 0.06) || s[2] + s[3] > Math.max(4, ancho * 0.03)) peor = peor || s;
        }
      }
      return peor;
    }
    function apunta(p, nodo, clase, s) {
      // un texto tecleado o una cifra van letra a letra: se nombra el renglón entero, no la letra suelta
      var dueno = nodo.parentNode;
      for (var sube = 0; sube < 4 && dueno.parentNode && dueno.parentNode !== document.body && dueno.textContent.trim().length < 3; sube++) dueno = dueno.parentNode;
      var texto = (nodo.nodeValue.trim().length < 3 ? dueno.textContent : nodo.nodeValue).replace(/\s+/g, " ").trim().slice(0, 48);
      var rueda = nodo.parentNode.closest(".n");
      if (rueda && rueda.querySelector(".rd")) {          // un contador: se nombra por el número que acaba enseñando
        texto = "";
        for (var q = 0; q < rueda.children.length; q++) {
          var col = rueda.children[q], tira = col.querySelector(".tira");
          texto += tira ? tira.lastElementChild.textContent : col.textContent;
        }
        texto = "la cifra " + texto;
      }
      var clave = p.ln + "|" + clase + "|" + texto;
      if (dichos[clave]) return;
      dichos[clave] = 1;
      hallazgos.push({ ln: p.ln, id: p.id, t: p.t, clase: clase, texto: texto,
        arriba: Math.round(s[0]), abajo: Math.round(s[1]), izquierda: Math.round(s[2]), derecha: Math.round(s[3]) });
    }
    var pantalla = { top: 0, left: 0, bottom: ALTO, right: ANCHO };
    puntos.forEach(function (p) {
      var raiz = document.querySelector(p.sel);
      if (!raiz) return;
      linea.seek(p.t, false);
      // 1. en plano: lo que recorta la propia pieza y lo que se sale de ella
      todo.classList.add("rev-plano");
      var marco = p.pieza ? (raiz.querySelector(".cuerpo") || raiz).getBoundingClientRect() : pantalla;
      textos(raiz).forEach(function (nodo) {
        tinta(nodo).forEach(function (t) {
          var r = recorte(t, nodo, raiz);
          if (r === "oculto") return;
          if (r) apunta(p, nodo, "recortado", r);
          var f = sobra(t, marco);
          if (Math.max(f[0], f[1], f[2], f[3]) > 8) apunta(p, nodo, p.pieza ? "se sale de su pieza" : "se sale de la pantalla", f);
        });
      });
      todo.classList.remove("rev-plano");
      // 2. con la cámara: lo que queda fuera de cuadro (de un documento solo se exige lo marcado).
      //    En el tablero se mira con la cámara donde se para sobre la pieza (tc), no cuando ya viaja a la siguiente,
      //    pero con todo el contenido de la pieza ya aparecido (t)
      var escena = raiz.closest(".escena"), mundo = escena && escena.querySelector(".mundo"), giro = escena && escena.querySelector(".tilt");
      if (p.tc !== undefined && mundo && giro) {
        linea.seek(p.tc, false);
        var camara = [mundo.style.transform, giro.style.transform];
        linea.seek(p.t, false);
        mundo.style.transform = camara[0]; giro.style.transform = camara[1];
      }
      var documento = p.pieza === "papel" || p.pieza === "recorte";
      textos(raiz, null).forEach(function (nodo) {
        var entero = !documento || !!nodo.parentNode.closest(".mk");
        cajas(nodo).forEach(function (c) {
          var t = { x0: c.left, x1: c.right, y0: c.top + c.height * 0.18, y1: c.bottom - c.height * 0.18 };
          if (recorte(t, nodo, raiz) === "oculto") return;
          var f = sobra(t, pantalla);
          if (!entero) {
            // de un documento se encuadra un trozo: lo que queda fuera por arriba o por abajo es normal;
            // un renglón que sí se ve y al que el encuadre le come un lado, no
            if (Math.min(t.y1, ALTO) - Math.max(t.y0, 0) < (t.y1 - t.y0) * 0.6) return;
            f[0] = f[1] = 0;
            if (Math.max(f[2], f[3]) > 14) apunta(p, nodo, "se ve partido por el encuadre", f);
            return;
          }
          if (Math.max(f[0], f[1], f[2], f[3]) > 6) apunta(p, nodo, "queda fuera de cuadro", f);
        });
      });
    });
    linea.seek(0, false);
    var s = document.createElement("script");
    s.type = "application/json"; s.id = "revision";
    s.textContent = JSON.stringify(hallazgos).replace(/</g, "\\u003c");
    document.body.appendChild(s);
  }

  window.Doc = {
    revisar: revisar,
    inicio: inicio, camara: camara, punch: punch, entrada: entrada, salida: salida, flash: flash, negro: negro,
    rotulo: rotulo, nombre: nombre, cifra: cifra, lineaV: lineaV, aparece: aparece,
    titulo: titulo, capitulo: capitulo, golpe: golpe, fecha: fecha, cita: cita, dato: dato,
    mapa: mapa, tablero: tablero, cronologia: cronologia, partido: partido, ficha: ficha, grano: grano, libre: libre
  };
})();
