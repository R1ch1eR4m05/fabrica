/* Lo que pasa dentro de un plano: efectos con nombre, texto que entra con la voz y el fondo vivo.

   No hay un repertorio cerrado. Un efecto es una función registrada con Doc.efecto(nombre, fn) que recibe las
   unidades que tiene que animar (el elemento, sus palabras, sus letras o sus renglones) y el segundo de cada una,
   y añade sus movimientos a la línea de tiempo. Los de serie están aquí abajo, hechos igual que los que escriba
   cada vídeo en su efectos.js, que puede añadir los suyos o sustituir cualquiera de estos (también «dice», que
   es como entra el texto que acompaña a la voz).

   Reglas para que un efecto salga igual en cada render: todo movimiento va a la línea de tiempo `tl` con su
   segundo absoluto y con estado de salida y de llegada (fromTo); nada de relojes, Math.random ni red; para
   variar, `azar(clave)` da siempre la misma serie para la misma clave. */
(function () {
  "use strict";
  var Doc = window.Doc, tl = null, efectos = {};
  var inicioDeSerie = Doc.inicio;
  Doc.inicio = function (linea) { tl = linea; inicioDeSerie(linea); };

  /* ───────── azar con semilla ───────── */
  function semilla(txt) {
    var h = 2166136261;
    for (var i = 0; i < txt.length; i++) { h ^= txt.charCodeAt(i); h = Math.imul(h, 16777619); }
    return h >>> 0;
  }
  function azar(clave) {
    var a = typeof clave === "number" ? clave >>> 0 : semilla(String(clave));
    return function () {
      a |= 0; a = (a + 0x6D2B79F5) | 0;
      var t = Math.imul(a ^ (a >>> 15), 1 | a);
      t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }

  /* ───────── partir un texto en unidades (sin cambiar por dónde parte el renglón) ───────── */
  function partir(el, por) {
    if (!por || por === "elemento") return [el];
    var hechas = el.querySelectorAll(":scope .u");
    var palabras = [];
    if (hechas.length) { for (var h = 0; h < hechas.length; h++) palabras.push(hechas[h]); }
    else {
      var paseo = document.createTreeWalker(el, NodeFilter.SHOW_TEXT, null), nodo, nodos = [];
      while ((nodo = paseo.nextNode())) if (/\S/.test(nodo.nodeValue) && !/^(script|style)$/i.test(nodo.parentNode.nodeName)) nodos.push(nodo);
      nodos.forEach(function (n) {
        var trozos = n.nodeValue.split(/(\s+)/), caja = document.createDocumentFragment();
        trozos.forEach(function (tz) {
          if (!tz) return;
          if (/^\s+$/.test(tz)) { caja.appendChild(document.createTextNode(" ")); return; }
          var sp = document.createElement("span");
          sp.className = "u"; sp.style.display = "inline-block"; sp.style.whiteSpace = "nowrap"; sp.textContent = tz;
          caja.appendChild(sp); palabras.push(sp);
        });
        n.parentNode.replaceChild(caja, n);
      });
    }
    if (por === "palabra") return palabras;
    if (por === "letra") {
      var letras = [];
      palabras.forEach(function (p, i) {
        var txt = p.textContent; p.textContent = "";
        for (var c = 0; c < txt.length; c++) {
          var l = document.createElement("span");
          l.className = "l"; l.style.display = "inline-block"; l.textContent = txt[c]; l.setAttribute("data-palabra", i);
          p.appendChild(l); letras.push(l);
        }
      });
      return letras;
    }
    if (por === "linea") {                          // renglones tal como han caído: cada uno, un grupo de palabras
      var grupos = [], alto = null;
      palabras.forEach(function (p, i) {
        var y = p.offsetTop;
        if (alto === null || Math.abs(y - alto) > 4) { grupos.push([]); alto = y; }
        p.setAttribute("data-palabra", i);
        grupos[grupos.length - 1].push(p);
      });
      return grupos;
    }
    return [el];
  }

  /* ───────── el orden en que entran las unidades cuando no las marca la voz ───────── */
  function orden(n, tipo, clave) {
    var idx = [], i;
    for (i = 0; i < n; i++) idx.push(i);
    function rango(vals) {                       // el puesto de cada valor entre los distintos, de menor a mayor
      var unicos = vals.slice().sort(function (x, y) { return x - y; }).filter(function (v, k, a) { return k === 0 || v !== a[k - 1]; });
      return vals.map(function (v) { return unicos.indexOf(v); });
    }
    if (tipo === "inverso") return idx.map(function (k) { return n - 1 - k; });
    if (tipo === "centro") return rango(idx.map(function (k) { return Math.abs(k - (n - 1) / 2); }));
    if (tipo === "bordes") return rango(idx.map(function (k) { return Math.min(k, n - 1 - k); }));
    if (tipo === "azar") {
      var r = azar(clave), puestos = idx.slice();
      for (i = n - 1; i > 0; i--) { var j = Math.floor(r() * (i + 1)), x = puestos[i]; puestos[i] = puestos[j]; puestos[j] = x; }
      return puestos;
    }
    return idx;
  }

  /* ───────── registro de efectos ─────────
     fn({ tl, gsap, el, us, ts, dura, curva, desde, fuerza, azar, d })
       us: las unidades (elementos; con data-por="linea", cada una es un grupo de palabras)
       ts: el segundo absoluto en que entra cada unidad */
  function efecto(nombre, fn) { efectos[nombre] = fn; }
  function cada(c, fn) { c.us.forEach(function (u, i) { fn(u, c.ts[i], i); }); }
  function num(v, def) { var x = parseFloat(v); return isNaN(x) ? def : x; }

  efecto("aparece", function (c) { cada(c, function (u, t) { c.tl.fromTo(u, { opacity: 0 }, { opacity: 1, duration: c.dura || 0.35, ease: c.curva || "power1.out" }, t); }); });
  efecto("sube", function (c) { cada(c, function (u, t) { c.tl.fromTo(u, { opacity: 0, y: num(c.fuerza, 28) }, { opacity: 1, y: 0, duration: c.dura || 0.45, ease: c.curva || "power2.out" }, t); }); });
  efecto("baja", function (c) { cada(c, function (u, t) { c.tl.fromTo(u, { opacity: 0, y: -num(c.fuerza, 28) }, { opacity: 1, y: 0, duration: c.dura || 0.45, ease: c.curva || "power2.out" }, t); }); });
  efecto("izq", function (c) { cada(c, function (u, t) { c.tl.fromTo(u, { opacity: 0, x: -num(c.fuerza, 60) }, { opacity: 1, x: 0, duration: c.dura || 0.45, ease: c.curva || "power3.out" }, t); }); });
  efecto("der", function (c) { cada(c, function (u, t) { c.tl.fromTo(u, { opacity: 0, x: num(c.fuerza, 60) }, { opacity: 1, x: 0, duration: c.dura || 0.45, ease: c.curva || "power3.out" }, t); }); });
  efecto("escala", function (c) { cada(c, function (u, t) { c.tl.fromTo(u, { opacity: 0, scale: num(c.desde, 0.6) }, { opacity: 1, scale: 1, duration: c.dura || 0.4, ease: c.curva || "back.out(1.6)" }, t); }); });
  efecto("enfoca", function (c) { cada(c, function (u, t) { c.tl.fromTo(u, { opacity: 0, filter: "blur(" + num(c.fuerza, 14) + "px)" }, { opacity: 1, filter: "blur(0px)", duration: c.dura || 0.5, ease: c.curva || "power2.out" }, t); }); });
  efecto("gira", function (c) { cada(c, function (u, t) { c.tl.fromTo(u, { opacity: 0, rotation: num(c.desde, -12), transformOrigin: "0% 100%" }, { opacity: 1, rotation: 0, duration: c.dura || 0.5, ease: c.curva || "power3.out" }, t); }); });
  efecto("voltea", function (c) { cada(c, function (u, t) { c.tl.fromTo(u, { opacity: 0, rotationX: num(c.desde, -90), transformPerspective: 700, transformOrigin: "50% 100%" }, { opacity: 1, rotationX: 0, duration: c.dura || 0.5, ease: c.curva || "power3.out" }, t); }); });
  // recorta: la unidad se descubre por una máscara que se abre desde un lado (data-desde: izq, der, arriba, abajo, centro)
  efecto("recorta", function (c) {
    var de = { izq: "inset(0% 100% 0% 0%)", der: "inset(0% 0% 0% 100%)", arriba: "inset(0% 0% 100% 0%)", abajo: "inset(100% 0% 0% 0%)", centro: "inset(0% 50% 0% 50%)" }[c.desde || "izq"] || "inset(0% 100% 0% 0%)";
    cada(c, function (u, t) { c.tl.fromTo(u, { clipPath: de }, { clipPath: "inset(0% 0% 0% 0%)", duration: c.dura || 0.5, ease: c.curva || "power3.inOut" }, t); });
  });
  // golpe: cae de golpe y un poco antes de su palabra, para que el impacto coincida con ella
  efecto("golpe", function (c) { cada(c, function (u, t) { c.tl.fromTo(u, { opacity: 0, scale: num(c.desde, 2.2) }, { opacity: 1, scale: 1, duration: c.dura || 0.16, ease: c.curva || "power4.in" }, Math.max(0, t - 0.14)); }); });
  efecto("crece", function (c) { cada(c, function (u, t) { c.tl.fromTo(u, { scaleX: 0 }, { scaleX: 1, duration: c.dura || 0.6, ease: c.curva || "power3.out", transformOrigin: (c.desde === "der" ? "100%" : c.desde === "centro" ? "50%" : "0%") + " 50%" }, t); }); });
  efecto("alza", function (c) { cada(c, function (u, t) { c.tl.fromTo(u, { scaleY: 0 }, { scaleY: 1, duration: c.dura || 0.6, ease: c.curva || "power3.out", transformOrigin: "50% " + (c.desde === "arriba" ? "0%" : "100%") }, t); }); });
  efecto("dibuja", function (c) {
    var trazos = "path,line,circle,polyline,polygon,rect,ellipse";
    cada(c, function (u, t) {
      var caminos = ("," + trazos + ",").indexOf("," + u.tagName.toLowerCase() + ",") >= 0 ? [u] : u.querySelectorAll(trazos);
      for (var k = 0; k < caminos.length; k++) {
        caminos[k].setAttribute("pathLength", "1"); caminos[k].setAttribute("stroke-dasharray", "1 1.2");
        c.tl.fromTo(caminos[k], { strokeDashoffset: 1.1 }, { strokeDashoffset: 0, duration: c.dura || 0.6, ease: c.curva || "power2.inOut" }, t + k * 0.12);
      }
    });
  });
  // escribe: letra a letra, como tecleado (parte el texto por letras si no se le dio ya partido)
  efecto("escribe", function (c) {
    cada(c, function (u, t) {
      var letras = u.classList && u.classList.contains("l") ? [u] : partir(u, "letra");
      if (!letras.length) return;
      c.tl.fromTo(letras, { opacity: 0 }, { opacity: 1, duration: 0.01, ease: "none", stagger: (c.dura || Math.min(1.6, 0.04 * letras.length)) / letras.length }, t);
    });
  });
  // descifra: las letras bailan entre signos hasta dar con la suya (los signos salen de una semilla: siempre los mismos)
  efecto("descifra", function (c) {
    var signos = "ABCDEFGHJKLMNPQRSTUVWXYZ0123456789#%&/+=";
    cada(c, function (u, t, i) {
      var final = u.textContent, r = c.azar("descifra" + i + final), pasos = Math.max(3, Math.round((c.dura || 0.5) / 0.05)), cuadros = [];
      for (var k = 0; k < pasos; k++) {
        var s = "";
        for (var j = 0; j < final.length; j++) s += /\s/.test(final[j]) ? final[j] : (j < (k / pasos) * final.length ? final[j] : signos[Math.floor(r() * signos.length)]);
        cuadros.push(s);
      }
      cuadros.push(final);
      var estado = { k: 0 };
      c.tl.fromTo(u, { opacity: 0 }, { opacity: 1, duration: 0.05, ease: "none" }, t);
      c.tl.fromTo(estado, { k: 0 }, { k: cuadros.length - 1, duration: c.dura || 0.5, ease: "none", onUpdate: function () { u.textContent = cuadros[Math.round(estado.k)]; } }, t);
    });
  });
  // cuenta: un número que sube hasta su valor (data-desde: de dónde parte; conserva puntos de millar y decimales)
  efecto("cuenta", function (c) {
    cada(c, function (u, t) {
      var txt = u.textContent.trim(), m = txt.match(/-?\d[\d.]*(?:,\d+)?/);
      if (!m) return;
      var crudo = m[0], dec = (crudo.split(",")[1] || "").length, fin = parseFloat(crudo.replace(/\./g, "").replace(",", ".")), ini = num(c.desde, 0);
      var antes = txt.slice(0, m.index), despues = txt.slice(m.index + crudo.length), millar = /\d\.\d{3}/.test(crudo), estado = { v: ini };
      function pinta() {
        var v = estado.v.toFixed(dec).split("."), ent = v[0];
        if (millar) ent = ent.replace(/\B(?=(\d{3})+(?!\d))/g, ".");
        u.textContent = antes + ent + (dec ? "," + v[1] : "") + despues;
      }
      c.tl.fromTo(u, { opacity: 0 }, { opacity: 1, duration: 0.12, ease: "none" }, t);
      c.tl.fromTo(estado, { v: ini }, { v: fin, duration: c.dura || 1.0, ease: c.curva || "power2.out", onUpdate: pinta }, t);
    });
  });
  // barre: una franja de color pasa por detrás del texto, como un rotulador (el color, en --resalte)
  efecto("barre", function (c) {
    cada(c, function (u, t) {
      u.style.backgroundImage = "linear-gradient(var(--resalte), var(--resalte))";
      u.style.backgroundRepeat = "no-repeat"; u.style.backgroundPosition = "0 60%";
      c.tl.fromTo(u, { backgroundSize: "0% 78%" }, { backgroundSize: "100% 78%", duration: c.dura || 0.5, ease: c.curva || "power2.inOut" }, t);
    });
  });
  // dice: cómo entra, de serie, el texto que acompaña a la voz. Cada vídeo puede registrar el suyo con este nombre
  efecto("dice", function (c) { cada(c, function (u, t) { c.tl.fromTo(u, { opacity: 0, y: num(c.fuerza, 18), filter: "blur(8px)" }, { opacity: 1, y: 0, filter: "blur(0px)", duration: c.dura || 0.26, ease: c.curva || "power3.out" }, t); }); });

  /* ───────── animar un elemento según sus atributos ─────────
     data-efecto (nombre) · data-por (palabra | letra | linea) · data-con="voz" · data-paso (s entre unidades) ·
     data-orden (normal | inverso | centro | bordes | azar) · data-dura · data-curva · data-desde · data-fuerza
     t: cuándo empieza; voz: los segundos absolutos de cada palabra, si el texto repite al narrador; d: fin del plano */
  function animar(el, t, voz, fin) {
    var nombre = el.getAttribute("data-efecto") || "aparece", por = el.getAttribute("data-por");
    var fn = efectos[nombre];
    if (!fn) { console.warn("efecto desconocido: " + nombre); fn = efectos.aparece; }
    var us = partir(el, por), n = us.length, ts = [], i;
    var conVoz = el.getAttribute("data-con") === "voz" && voz && voz.length;
    if (conVoz) {
      if (por === "letra") {                                         // cada letra, dentro del hueco de su palabra
        var cuenta = {};
        us.forEach(function (l) { var p = +l.getAttribute("data-palabra"); cuenta[p] = (cuenta[p] || 0) + 1; });
        var visto = {};
        us.forEach(function (l) {
          var p = +l.getAttribute("data-palabra"), a = voz[Math.min(p, voz.length - 1)], b = voz[p + 1] !== undefined ? voz[p + 1] : a + 0.3;
          var k = visto[p] || 0; visto[p] = k + 1;
          ts.push(a + Math.min(0.03, Math.max(0, b - a) * 0.6 / cuenta[p]) * k);
        });
      } else if (por === "linea") {
        us.forEach(function (g) { ts.push(voz[Math.min(+g[0].getAttribute("data-palabra"), voz.length - 1)]); });
      } else {
        for (i = 0; i < n; i++) ts.push(voz[Math.min(Math.round(i * (voz.length - 1) / Math.max(1, n - 1)), voz.length - 1)]);
        if (n === voz.length) ts = voz.slice();
      }
    } else {
      var paso = num(el.getAttribute("data-paso"), por === "letra" ? 0.03 : por ? 0.09 : 0);
      var puestos = orden(n, el.getAttribute("data-orden"), el.textContent);
      for (i = 0; i < n; i++) ts.push(t + puestos[i] * paso);
    }
    fn({ tl: tl, gsap: gsap, el: el, us: us, ts: ts, dura: num(el.getAttribute("data-dura"), 0), curva: el.getAttribute("data-curva") || "",
      desde: el.getAttribute("data-desde") || "", fuerza: el.getAttribute("data-fuerza") || "", azar: azar, fin: fin });
    return ts.length ? Math.max.apply(null, ts) : t;
  }

  /* ───────── salir: lo que tiene que irse antes de que acabe el plano (data-sale="frase" o "fin") ───────── */
  function salir(el, t, tipo) {
    // sobre un envoltorio propio no hace falta: se anima la opacidad del elemento, que es otra propiedad o llega ya a 1
    var de = { opacity: 1 }, a = { opacity: 0, duration: 0.24, ease: "power1.in", immediateRender: false };
    if (tipo === "sube") { de.yPercent = 0; a.yPercent = -40; } else if (tipo === "baja") { de.yPercent = 0; a.yPercent = 40; }
    tl.fromTo(el, de, a, t);
  }

  /* ───────── texto que acompaña a la voz sobre el metraje ─────────
     sel: la capa .dice · palabras: segundos (desde t0) de cada palabra · op: { marco, nitido, hasta, quedan } */
  function dice(sel, t0, d, palabras, op) {
    var el = document.querySelector(sel);
    if (!el) return;
    op = op || {};
    var voz = palabras && palabras.length ? palabras.map(function (x) { return t0 + x; }) : null;
    // una voz propia del vídeo (`dice: … #apunte` pide el efecto "dice-apunte"); si el vídeo no la ha escrito en su
    // efectos.js, entra como la de serie y solo cambia de aspecto (.dice-apunte en estilo.css)
    if (!el.getAttribute("data-efecto") || !efectos[el.getAttribute("data-efecto")]) el.setAttribute("data-efecto", "dice");
    if (!el.getAttribute("data-por")) el.setAttribute("data-por", "palabra");
    if (voz) el.setAttribute("data-con", "voz"); else if (!el.getAttribute("data-paso")) el.setAttribute("data-paso", "0.14");
    animar(el, t0, voz, t0 + d);
    var fin = t0 + (op.hasta !== undefined ? op.hasta : d), seVa = op.hasta !== undefined || d >= 1.7;
    if (seVa) tl.fromTo(el, { opacity: 1 }, { opacity: 0, duration: 0.2, ease: "power1.in", immediateRender: false }, Math.max(t0 + 0.3, fin - 0.22));
    if (op.marco && !op.nitido) {
      // el metraje se vela y se desenfoca mientras el texto está delante, y vuelve si el plano sigue después
      var velo = sel + "-v", dentro = op.marco + " > .inner", px = "blur(" + (op.desenfoque === undefined ? 7 : op.desenfoque) + "px)";
      tl.fromTo(velo, { opacity: 0 }, { opacity: 1, duration: 0.3, ease: "power1.out" }, t0);
      tl.fromTo(dentro, { filter: "blur(0px)" }, { filter: px, duration: 0.3, ease: "power1.out", immediateRender: op.primera !== false }, t0);
      if (op.quedan > 0.5 && fin - 0.2 > t0 + 0.32) {
        tl.fromTo(velo, { opacity: 1 }, { opacity: 0, duration: 0.25, ease: "power1.in", immediateRender: false }, fin - 0.2);
        tl.fromTo(dentro, { filter: px }, { filter: "blur(0px)", duration: 0.25, ease: "power1.in", immediateRender: false }, fin - 0.2);
      }
    }
  }

  /* ───────── fondo vivo: el metraje anterior sigue debajo del gráfico, velado ─────────
     cfg: { mov, dMov } del plano del que viene, para que la foto nítida de arranque case con su último fotograma */
  function finCamara(mov, d) {
    var f = Math.max(0.05, Math.min(0.16, 0.028 * d));
    return ({ push: { scale: 1.02 + f }, pull: { scale: 1.02 }, "pan-izq": { scale: 1.14, xPercent: -4.5 }, "pan-der": { scale: 1.14, xPercent: 4.5 },
      "tilt-arriba": { scale: 1.14, yPercent: 4.5 }, "tilt-abajo": { scale: 1.14, yPercent: -4.5 }, "push-izq": { scale: 1.06 + f, xPercent: -2.5, yPercent: -1 },
      "push-der": { scale: 1.06 + f, xPercent: 2.5, yPercent: -1 }, quieto: { scale: 1.055 }, fijo: { scale: 1 } })[mov] || { scale: 1 };
  }
  function fondoVivo(sel, t0, d, cfg) {
    cfg = cfg || {};
    var vid = sel + " .fondo-vid", nit = sel + " .fondo-nitido";
    if (document.querySelector(vid)) tl.fromTo(vid, { scale: 1.04 }, { scale: 1.1, duration: d, ease: "none" }, t0);
    if (document.querySelector(nit)) {
      var fin = finCamara(cfg.mov, cfg.dMov || d);
      gsap.set(nit, { scale: fin.scale || 1, xPercent: fin.xPercent || 0, yPercent: fin.yPercent || 0 });
      tl.fromTo(nit, { opacity: 1, filter: "blur(0px)" }, { opacity: 0, filter: "blur(16px)", duration: Math.min(0.45, d * 0.4), ease: "power1.inOut" }, t0);
    }
  }

  /* ───────── foto o documento real, como objeto ───────── */
  function archivo(sel, t0, d, tPie) {
    var tarjeta = sel + " .archivo-tarjeta";
    tl.fromTo(tarjeta, { opacity: 0, scale: 0.9, rotation: -2.2 }, { opacity: 1, scale: 1, rotation: -0.5, duration: 0.5, ease: "power3.out" }, t0);
    tl.fromTo(tarjeta + " img", { scale: 1.0 }, { scale: 1.07, duration: d, ease: "none" }, t0);
    if (document.querySelector(sel + " .archivo-pie")) tl.fromTo(sel + " .archivo-pie", { opacity: 0, y: 14 }, { opacity: 1, y: 0, duration: 0.35, ease: "power2.out" }, t0 + (tPie === undefined ? 0.45 : tPie));
  }

  Doc.efecto = efecto; Doc.efectos = efectos; Doc.animar = animar; Doc.salir = salir; Doc.partir = partir; Doc.azar = azar;
  Doc.dice = dice; Doc.fondoVivo = fondoVivo; Doc.archivo = archivo;
})();
