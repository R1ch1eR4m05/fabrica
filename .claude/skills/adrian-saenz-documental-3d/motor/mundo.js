/* El mundo: cámara continua sobre un tablero de piezas (fotos, documentos, recortes, notas…).
   construir.py coloca las piezas y pasa aquí las paradas de la cámara con su segundo; este
   archivo calcula el viaje (movimiento, deriva, foco, desenfoque de movimiento), hace aparecer
   cada pieza al llegar, tensa los hilos, dibuja las marcas a mano sobre el texto (midiendo
   dónde ha quedado cada palabra), teclea, tacha, sella y hace rodar las cifras.
   Todo con estados explícitos: cada fotograma depende solo de su instante. */
(function () {
  "use strict";
  var AN = 1920, AL = 1080;

  function azar(semilla) {                      // generador con semilla: mismas marcas en cada render
    var s = semilla % 2147483647; if (s <= 0) s += 2147483646;
    return function () { s = s * 16807 % 2147483647; return (s - 1) / 2147483646; };
  }

  function estado(caja, f, rot, cubrir) {
    var s = cubrir ? Math.max(AN * f / caja[2], AL * f / caja[3]) : Math.min(AN * f / caja[2], AL * f / caja[3]);
    s = Math.max(0.2, Math.min(cubrir ? 3.2 : 1.9, s));
    return { cx: caja[0], cy: caja[1], s: s, r: rot || 0 };
  }
  function aCss(e) { return { x: AN / 2 - e.s * e.cx, y: AL / 2 - e.s * e.cy, scale: e.s }; }

  // dónde ha quedado un trozo de texto dentro de su papel (píxeles de la pieza, sin transformaciones)
  function cajaDe(span, papel) {
    var x = 0, y = 0, el = span;
    while (el && el !== papel) { x += el.offsetLeft; y += el.offsetTop; el = el.offsetParent; }
    return { x: x, y: y, w: span.offsetWidth, h: span.offsetHeight };
  }

  function trazo(tipo, c, rnd) {
    var p = [], i, n;
    if (tipo === "circulo") {
      var rx = c.w / 2 + 26, ry = c.h / 2 + 12, cx = c.x + c.w / 2, cy = c.y + c.h / 2 + 2, f0 = rnd() * 0.6 + 3.5;
      n = 44;
      for (i = 0; i <= n; i++) {
        var a = f0 + (i / n) * Math.PI * 2.14, k = 1 + 0.045 * Math.sin(a * 2 + f0) + (i / n) * 0.05;
        p.push((cx + rx * k * Math.cos(a)).toFixed(1) + "," + (cy + ry * k * Math.sin(a)).toFixed(1));
      }
    } else {
      var yy = tipo === "subraya" ? c.y + c.h + 4 : c.y + c.h * 0.54, x0 = c.x - 10, x1 = c.x + c.w + 10;
      n = 14;
      for (i = 0; i <= n; i++) {
        p.push((x0 + (x1 - x0) * i / n).toFixed(1) + "," + (yy + Math.sin(i * 0.9 + rnd() * 2) * (tipo === "resalta" ? 1.5 : 3.2) - i * 0.25).toFixed(1));
      }
      if (tipo === "subraya") for (i = n; i >= 3; i--) p.push((x0 + (x1 - x0) * i / n).toFixed(1) + "," + (yy + 13 + Math.sin(i * 1.3) * 2.5).toFixed(1));
    }
    return "M" + p.join("L");
  }

  function construir(tl, cfg) {
    var raiz = document.querySelector(cfg.sel);
    var mundo = raiz.querySelector(".mundo"), tilt = raiz.querySelector(".tilt"), cam = raiz.querySelector(".cam3d");
    var piezas = {}, i, k;
    for (i = 0; i < cfg.piezas.length; i++) piezas[cfg.piezas[i].id] = cfg.piezas[i];
    var rnd = azar(cfg.semilla || 7);

    // 1. marcas: medir y dibujar; anotar su centro en el mundo para acercar la cámara
    var marcas = {};
    (cfg.marcas || []).forEach(function (m) {
      var pz = piezas[m.pieza], el = document.getElementById(m.pieza), papel = el.querySelector(".papel");
      var svg = papel.querySelector("svg.marcas"), spans = papel.querySelectorAll(".mk"), sx = 0, sy = 0;
      m.caminos = [];
      for (var j = 0; j < spans.length; j++) {
        var c = cajaDe(spans[j], papel), path = document.createElementNS("http://www.w3.org/2000/svg", "path");
        path.setAttribute("d", trazo(m.tipo, c, rnd));
        path.setAttribute("pathLength", "1"); path.setAttribute("stroke-dasharray", "1 1.2"); path.setAttribute("stroke-dashoffset", "1.1");
        if (m.tipo === "resalta") path.setAttribute("class", "resalta");
        svg.appendChild(path);
        m.caminos.push(path);
        sx += c.x + c.w / 2; sy += c.y + c.h / 2;
      }
      if (spans.length) {
        var lx = sx / spans.length - pz.w / 2, ly = sy / spans.length - pz.h / 2, a = pz.rot * Math.PI / 180;
        m.cx = pz.x + lx * Math.cos(a) - ly * Math.sin(a);
        m.cy = pz.y + lx * Math.sin(a) + ly * Math.cos(a);
        m.w = Math.max(420, spans[0].offsetWidth * 2.1);
      }
      marcas[m.parada] = marcas[m.parada] || [];
      marcas[m.parada].push(m);
    });

    // 2. claves de cámara: cada parada (y cada marca) es un destino con su hora de llegada
    var claves = [];
    cfg.paradas.forEach(function (p, n) {
      var e = estado(p.caja, p.f, p.rot, p.cubrir);
      e.tx = p.tx || 0; e.ty = p.ty || 0;
      claves.push({ t: p.t, e: e, foco: p.foco, n: n, entrar: p.entrar, corte: p.corte });
      (marcas[n] || []).forEach(function (m) {
        if (m.cx === undefined) return;
        var em = estado([e.cx + (m.cx - e.cx) * 0.7, e.cy + (m.cy - e.cy) * 0.7, Math.max(m.w, p.caja[2] * 0.62), 10], p.f, p.rot);
        em.s = Math.min(1.9, Math.max(em.s, e.s * 1.16)); em.tx = e.tx; em.ty = e.ty;
        claves.push({ t: m.t - 0.12, e: em, foco: p.foco, n: n, sub: true });
      });
    });
    claves.sort(function (a, b) { return a.t - b.t; });

    // 3. viaje: movimiento hasta cada clave y deriva lenta hasta la siguiente
    var previo = null, finPrevio = 0, enfoque = {}, visto = {};
    // las piezas que ya están en el tablero desde el principio: puestas y fuera de foco
    cfg.piezas.forEach(function (pz) {
      if (cfg.inicio && cfg.inicio[pz.id]) {
        visto[pz.id] = 1; enfoque[pz.id] = 0;
        tl.fromTo("#" + pz.id, { opacity: 1, rotation: pz.rot, z: pz.z }, { opacity: 1, rotation: pz.rot, z: pz.z, duration: 0.01 }, 0);
        tl.fromTo("#" + pz.id, { filter: "blur(7px) brightness(0.66)" }, { filter: "blur(7px) brightness(0.66)", duration: 0.01 }, 0);
      }
    });
    function deriva(e, seg) {
      var g = Math.min(0.1, 0.024 * seg), paso = Math.min(70, 24 * seg) / e.s;
      return { cx: e.cx + (rnd() - 0.5) * paso, cy: e.cy + (rnd() - 0.5) * paso * 0.6, s: e.s * (1 + g), r: e.r + (rnd() - 0.5) * 0.9,
        tx: e.tx + (rnd() - 0.5) * 1.6, ty: e.ty + (rnd() - 0.5) * 2.2 };
    }
    // sube hasta la mitad y vuelve a 0: (2p)² y su espejo
    function campana(p) { var q = p < 0.5 ? 2 * p : 2 - 2 * p; return q * q; }
    function pinta(desde, hasta, t0, d, ease) {
      var a = aCss(desde), b = aCss(hasta);
      tl.fromTo(mundo, { x: a.x, y: a.y, scale: a.scale }, { x: b.x, y: b.y, scale: b.scale, duration: d, ease: ease, immediateRender: t0 === 0 }, t0);
      tl.fromTo(tilt, { rotationZ: desde.r, rotationX: desde.tx, rotationY: desde.ty },
        { rotationZ: hasta.r, rotationX: hasta.tx, rotationY: hasta.ty, duration: d, ease: ease, immediateRender: t0 === 0 }, t0);
    }
    claves.forEach(function (c, n) {
      var sig = claves[n + 1], llegada = c.t, dm = 0, t0;
      if (previo === null) {
        // primera parada: la cámara ya está ahí, un poco abierta, y se acerca
        var ini = { cx: c.e.cx, cy: c.e.cy, s: c.e.s * 0.9, r: c.e.r + 0.8, tx: c.e.tx, ty: c.e.ty };
        t0 = 0;
        // siempre desde el fotograma 0, también cuando el vídeo empieza en el tablero (llegada = 0):
        // si no, la cámara no tiene sitio hasta su primer movimiento y los primeros fotogramas enseñan una esquina vacía
        var asiento = Math.max(0.7, llegada);
        pinta(ini, c.e, 0, asiento, "power2.out");
        previo = c.e;
        finPrevio = asiento;
      } else if (c.corte) {
        // vuelve de un plano a pantalla completa: la cámara ya está en su sitio
        // …medio fotograma antes del corte: los tiempos van con tres decimales y, puesta justo en el corte, la
        // cámara puede llegar un fotograma tarde y enseñar durante ese fotograma la parada anterior.
        // Y su deriva arranca en ese mismo instante (finPrevio = antes), mientras que la de la parada anterior
        // acaba un fotograma antes del corte (más abajo): así ningún instante tiene dos animaciones de cámara
        // a la vez, y lo que se ve no depende del orden en que el render visite los fotogramas
        t0 = c.t;
        var antes = Math.max(0, c.t - (cfg.cuadro || 1 / 24) / 2);
        tl.set(mundo, aCss(c.e), antes);
        tl.set(tilt, { rotationZ: c.e.r, rotationX: c.e.tx, rotationY: c.e.ty }, antes);
        previo = c.e; finPrevio = antes;
      } else {
        var dist = Math.hypot(c.e.cx - previo.cx, c.e.cy - previo.cy) * Math.min(previo.s, c.e.s);
        dm = c.sub ? 0.55 : Math.max(0.6, Math.min(1.1, 0.55 + dist / 3600));
        if (c.entrar) dm = Math.min(dm, 0.7);
        // el plano de una pieza empieza 0,3 s antes de su palabra: la cámara termina de llegar una décima después de
        // oírla (su texto ya se lee mientras frena), y así la pieza anterior no pierde ese tiempo de lectura
        t0 = c.entrar ? c.t - dm : (c.sub ? c.t - dm * 0.6 : c.t - dm + 0.4);
        t0 = Math.max(t0, finPrevio + 0.02);
        dm = Math.max(0.3, (c.entrar ? c.t : t0 + dm) - t0);
        pinta(previo, c.e, t0, dm, c.entrar ? "power3.in" : (c.sub ? "power2.inOut" : "power3.inOut"));
        // desenfoque de movimiento proporcional a la velocidad
        var b = c.sub ? 0 : Math.min(12, dist / 150);
        if (b > 1.5) {
          // un solo movimiento por viaje, que sube y vuelve a 0 (campana), y sin render perezoso: si fueran dos sobre
          // la misma propiedad, al volver atrás cada uno dejaría el valor que encontró al iniciarse, que depende de
          // por dónde se llegó
          tl.fromTo(cam, { filter: "blur(0px)" }, { filter: "blur(" + b.toFixed(1) + "px)", duration: dm, ease: campana, immediateRender: false, lazy: false }, t0);
        }
        previo = c.e; finPrevio = t0 + dm;
      }
      // foco: lo que se mira, nítido; el resto, desenfocado y más oscuro
      if (!c.sub) {
        var foco = {};
        c.foco.forEach(function (id) { foco[id] = 1; });
        cfg.piezas.forEach(function (pz, orden) {
          var el = "#" + pz.id, enf = foco[pz.id] ? 1 : 0;
          if (enf && !visto[pz.id]) {
            // la pieza cae sobre el tablero cuando llega la cámara
            visto[pz.id] = 1;
            var tr = Math.max(0, t0 + dm * 0.3) + c.foco.indexOf(pz.id) * 0.11;
            if (cfg.inicio && cfg.inicio[pz.id]) tr = 0;
            var ya = tr === 0;        // está desde que empieza el vídeo: sin fundido ni caída, o el fotograma 0 saldría vacío
            tl.fromTo(el, { opacity: ya ? 1 : 0 }, { opacity: 1, duration: ya ? 0.01 : 0.22, ease: "power1.out" }, tr);
            tl.fromTo(el, ya ? { scale: 1, rotation: pz.rot, y: 0, z: pz.z } : { scale: 1.16, rotation: pz.rot + (orden % 2 ? 6 : -6), y: -34, z: pz.z },
              { scale: 1, rotation: pz.rot, y: 0, z: pz.z, duration: ya ? 0.01 : 0.5, ease: "back.out(1.5)" }, tr);
            tl.fromTo(el, { filter: "blur(0px) brightness(1)" }, { filter: "blur(0px) brightness(1)", duration: 0.01 }, tr);
            enfoque[pz.id] = 1;
          } else if (visto[pz.id] && enfoque[pz.id] !== enf) {
            tl.fromTo(el, { filter: enf ? "blur(7px) brightness(0.66)" : "blur(0px) brightness(1)" },
              { filter: enf ? "blur(0px) brightness(1)" : "blur(7px) brightness(0.66)", duration: Math.max(0.3, dm), ease: "power2.inOut", immediateRender: false }, t0);
            enfoque[pz.id] = enf;
          }
        });
        if (c.entrar && cfg.fotoFiltro) tl.fromTo("#" + c.entrar + " .trat", { filter: cfg.fotoFiltro },
          { filter: cfg.fotoNeutro, duration: dm, ease: "power2.in", immediateRender: false }, t0);
      }
      // deriva hasta que arranque el siguiente movimiento
      var hasta = sig ? Math.max(finPrevio + 0.05, sig.t - 1.3) : cfg.fin;
      if (sig && sig.corte) hasta = Math.max(finPrevio + 0.05, sig.t - (cfg.cuadro || 1 / 24));
      if (hasta - finPrevio > 0.08 && !c.entrar) {
        var e2 = deriva(previo, hasta - finPrevio);
        pinta(previo, e2, finPrevio, hasta - finPrevio, "none");
        previo = e2; finPrevio = hasta;
      }
    });

    // 4. hilos, marcas, máquina de escribir, sellos, cifras, años y rutas
    (cfg.hilos || []).forEach(function (h) {
      tl.fromTo("#" + h.id, { strokeDashoffset: 1.1 }, { strokeDashoffset: 0, duration: h.d, ease: "power2.inOut" }, h.t);
    });
    (cfg.marcas || []).forEach(function (m) {
      (m.caminos || []).forEach(function (path, j) {
        tl.fromTo(path, { strokeDashoffset: 1.1 }, { strokeDashoffset: 0, duration: m.tipo === "circulo" ? 0.55 : 0.4, ease: "power2.inOut" }, m.t + j * 0.42);
      });
    });
    (cfg.maquinas || []).forEach(function (m) {
      var letras = document.querySelectorAll("#" + m.id + " .maq .l");
      if (letras.length && m.teclas && m.teclas.length) {
        // cada palabra se teclea en el momento en que se dice
        tl.fromTo(letras, { opacity: 0 }, { opacity: 0, duration: 0.01 }, 0);
        m.teclas.forEach(function (tk, j) {
          var hasta = j + 1 < m.teclas.length ? m.teclas[j + 1][0] : letras.length, trozo = [];
          for (var q2 = tk[0]; q2 < hasta && q2 < letras.length; q2++) trozo.push(letras[q2]);
          var hueco = j + 1 < m.teclas.length ? m.teclas[j + 1][1] - tk[1] : 0.4;
          if (trozo.length) tl.fromTo(trozo, { opacity: 0 }, { opacity: 1, duration: 0.01, ease: "none", stagger: Math.min(0.045, hueco * 0.6 / trozo.length), immediateRender: false }, tk[1]);
        });
      } else if (letras.length) tl.fromTo(letras, { opacity: 0 }, { opacity: 1, duration: 0.01, ease: "none", stagger: m.d / letras.length }, m.t);
      if (m.tachar !== null && m.tachar !== undefined) tl.fromTo("#" + m.id + " .maq .raya", { scaleX: 0 }, { scaleX: 1, duration: 0.3, ease: "power3.out" }, m.tachar);
      if (m.luego !== null && m.luego !== undefined) tl.fromTo("#" + m.id + " .luego", { clipPath: "inset(-20% 100% -20% 0%)" }, { clipPath: "inset(-20% -4% -20% 0%)", duration: 0.55, ease: "power2.out" }, m.luego);
    });
    (cfg.pies || []).forEach(function (pi) {
      tl.fromTo("#" + pi.id + " .pie", { clipPath: "inset(0% 100% 0% 0%)" }, { clipPath: "inset(0% 0% 0% 0%)", duration: 0.28, ease: "power3.out" }, pi.t);
      if (document.querySelector("#" + pi.id + " .apunte")) tl.fromTo("#" + pi.id + " .apunte", { opacity: 0 }, { opacity: 1, duration: 0.3, ease: "power1.out" }, pi.t + 0.35);
    });
    (cfg.sellos || []).forEach(function (s) {
      tl.fromTo("#" + s.id, { opacity: 0, scale: 2.6, rotation: s.rot }, { opacity: 0.9, scale: 1, rotation: s.rot, duration: 0.14, ease: "power4.in" }, s.t);
      tl.fromTo(raiz.querySelector(".temblor"), { x: 0, y: 0 }, { keyframes: { x: [0, -12, 9, -5, 2, 0], y: [0, 7, -6, 3, -1, 0], easeEach: "none" }, duration: 0.3, ease: "none", immediateRender: false }, s.t + 0.14);
    });
    // el texto de una pieza entra cuando se dice (el membrete y la cabecera del papel sí están desde el principio)
    (cfg.textos || []).forEach(function (x) {
      var partes = document.querySelectorAll("#" + x.id + " .papel > *:not(svg):not(.cabecera):not(.membrete):not(.regla):not(.falso), #" + x.id + " .caja > *");
      if (partes.length) tl.fromTo(partes, { opacity: 0 }, { opacity: 1, duration: 0.28, ease: "power1.out", stagger: 0.06 }, Math.max(0, x.t - 0.05));
    });
    (cfg.ruedas || []).forEach(function (r) {
      var pz = document.getElementById(r.id);
      var num = pz && pz.querySelector(".n"), fila = pz && pz.querySelector(".fila"), caja = pz && pz.querySelector(".caja");
      // una cifra nunca se recorta: si con la letra de este vídeo no cabe a lo ancho de su pieza, se reduce entera
      for (var v = 0; num && fila && caja && v < 5; v++) {
        var sobra = Math.max(caja.offsetWidth / Math.max(1, pz.clientWidth), fila.scrollWidth / Math.max(1, fila.clientWidth));
        if (sobra <= 1.004) break;
        num.style.fontSize = (parseFloat(getComputedStyle(num).fontSize) / sobra * 0.985).toFixed(1) + "px";
      }
      var tiras = document.querySelectorAll("#" + r.id + " .rd .tira");
      for (var j = 0; j < tiras.length; j++) {
        var cuantos = tiras[j].children.length;        // en porcentaje de la tira: vale para cualquier tamaño de letra
        tl.fromTo(tiras[j], { yPercent: 0 }, { yPercent: -100 * (cuantos - 1) / cuantos, duration: 0.7 + j * 0.12, ease: "power3.out" }, r.t);
      }
    });
    (cfg.anos || []).forEach(function (a) {
      tl.fromTo("#" + a.id + " .num span", { opacity: 0, y: 34, filter: "blur(14px)" }, { opacity: 1, y: 0, filter: "blur(0px)", duration: 0.5, ease: "power2.out", stagger: 0.09 }, a.t);
      tl.fromTo("#" + a.id + " .fila i", { scaleX: 0 }, { scaleX: 1, duration: 0.7, ease: "power3.out" }, a.t + 0.1);
      if (document.querySelector("#" + a.id + " .sub")) tl.fromTo("#" + a.id + " .sub", { opacity: 0 }, { opacity: 0.8, duration: 0.5, ease: "power1.out" }, a.t + 0.45);
    });
    (cfg.rutas || []).forEach(function (r) {
      tl.fromTo("#" + r.id, { strokeDashoffset: 1.1 }, { strokeDashoffset: 0, duration: r.d, ease: "power1.inOut" }, r.t);
      (r.pines || []).forEach(function (p) {
        tl.fromTo("#" + p.id + " b", { scale: 0 }, { scale: 1, duration: 0.3, ease: "back.out(2.6)" }, p.t);
        tl.fromTo("#" + p.id + " span", { opacity: 0 }, { opacity: 1, duration: 0.3, ease: "power1.out" }, p.t + 0.1);
      });
      if (r.km) tl.fromTo("#" + r.km, { opacity: 0 }, { opacity: 1, duration: 0.3, ease: "power1.out" }, r.t + r.d * 0.6);
    });
    (cfg.libres || []).forEach(function (l) { window.Doc.libre("#" + l.id, l.t, l.d, l.cuando || {}); });
    // la luz del foco respira muy despacio
    tl.fromTo(raiz.querySelector(".luz-foco"), { opacity: 0.86 }, { opacity: 1, duration: 3.1, ease: "sine.inOut", repeat: Math.max(0, Math.floor(cfg.fin / 3.1) - 1), yoyo: true }, 0);
  }

  window.Mundo = { construir: construir };
})();
