/* Verificación del montaje: lo que la revisión comprueba además de los textos cortados.
   En el render no hace nada. Actúa en dos casos, los dos lanzados por scripts/revision.py:

   A) Con ?revisar (el capítulo abierto tal cual en el navegador sin ventana). Envuelve Doc.revisar sin tocarlo y
      deja su resultado en un bloque JSON de la página (el elemento «verificacion»):
      1. guiones: las piezas propias cuyo guion (<script type="text/x-doc">) o cuyo efecto falla, con su error. Sin
         esto un fallo así deja la línea de tiempo sin registrar: el capítulo sale congelado y no se sabe por qué.
      2. determinismo (doble visita): lleva la línea de tiempo a una serie de instantes, toma la huella de todo lo
         animado (opacidad, transform, filter, clip-path, trazo, texto…), se va lejos, vuelve y compara. Lo que
         cambia depende del orden en que se visitan los fotogramas, y en el render saldrá distinto.
      3. reloj: con la línea de tiempo quieta, lo que cambia solo (una transición CSS, un setInterval, un
         requestAnimationFrame): depende del reloj y no del instante, así que el render lo pilla a medias.
      4. letra: los textos que, con la cámara puesta, se ven más pequeños de lo que se lee en un móvil.
      5. trazos: en cada plano ya entero, un trazo (una línea de SVG, una raya) que atraviesa un texto que no es el
         suyo: la palabra se lee tachada.
      6. pisados: dos textos de capas distintas del mismo plano (el crédito y el pie de una foto, un rótulo y un
         dice) que se ven a la vez y se pisan.
      7. asoma: un texto del que se ve un trozo antes de que le toque entrar (el efecto de entrada no lo esconde
         entero en su estado de salida: un recorte que deja libre la franja donde cae el rabo de una «j»).

   B) Con window.__docAuditar (lo pone revision.py en una copia del capítulo que abre `hyperframes check`, con el
      runtime de HyperFrames: solo ahí existen por dentro los montajes del catálogo, los <div class="hf">). Cada vez
      que la línea de tiempo se para en un instante, mira dentro de cada montaje visible: trazos que cruzan un texto,
      textos que se pisan, textos que se salen de la pantalla o de la caja del montaje y textos a los que una caja de
      dentro del montaje les come un trozo (un rótulo que no cabe en su nodo). Lo dice por la consola, con
      la marca [doc-auditoria], que es lo que `check` recoge y revision.py lee.

   Un trazo «es de» un texto cuando vive alrededor de él (el círculo, el subrayado o la tachadura de una palabra):
   eso es a propósito y no avisa. Lo demás que deba cruzar un texto adrede se marca con data-tacha (en el trazo o en
   el texto). Nada de esto dice cómo tiene que ser un diseño: solo qué no va a salir como se quiere. */
(function () {
  "use strict";
  var REVISAR = /[?&]revisar/.test(location.search), AUDITAR = window.__docAuditar === true;
  if (!REVISAR && !AUDITAR) return;
  var ANCHO = 1920, ALTO = 1080;
  var lienzo = document.createElement("canvas").getContext("2d");
  var A_PROPOSITO = "[data-tacha],[data-sangra],[data-layout-allow-overlap],[data-layout-ignore],.falso";

  /* ───────── medir tinta y trazos (común a los dos casos) ───────── */
  function opacidad(el, tope) {
    var o = 1;
    for (var a = el; a && a.nodeType === 1; a = a.parentNode) {
      var cs = getComputedStyle(a);
      if (cs.display === "none" || cs.visibility === "hidden") return 0;
      o *= parseFloat(cs.opacity);
      if (a === tope) break;
    }
    return o;
  }
  function alfa(color) {
    if (!color || color === "none" || color === "transparent") return 0;
    var m = color.match(/rgba?\(([^)]+)\)/);
    if (!m) return 1;
    var p = m[1].split(/[,/]/);
    return p.length > 3 ? parseFloat(p[3]) : 1;
  }
  // la tinta de cada renglón de un nodo de texto, en píxeles de pantalla (la caja de línea reserva más que el dibujo)
  function tintas(nodo) {
    var r = document.createRange();
    r.selectNodeContents(nodo);
    var cajas = r.getClientRects(), cs = getComputedStyle(nodo.parentNode), texto = nodo.nodeValue.trim(), salida = [];
    if (cs.textTransform === "uppercase") texto = texto.toUpperCase();
    lienzo.font = cs.fontStyle + " " + cs.fontWeight + " " + cs.fontSize + " " + cs.fontFamily;
    var m = lienzo.measureText(texto), reserva = m.fontBoundingBoxAscent + m.fontBoundingBoxDescent;
    for (var i = 0; i < cajas.length; i++) {
      var c = cajas[i];
      if (c.width < 2 || c.height < 2) continue;
      var k = reserva > 0 ? c.height / reserva : 1, base = c.top + m.fontBoundingBoxAscent * k;
      salida.push({ x0: c.left, x1: c.right, y0: base - m.actualBoundingBoxAscent * k, y1: base + m.actualBoundingBoxDescent * k });
    }
    return salida;
  }
  function textosDe(raiz) {
    var w = document.createTreeWalker(raiz, NodeFilter.SHOW_TEXT, null), n, salida = [];
    while ((n = w.nextNode())) {
      var padre = n.parentNode, texto = n.nodeValue.replace(/\s+/g, " ").trim();
      if (texto.length < 2 || /^(script|style|title|desc)$/i.test(padre.nodeName)) continue;
      if (opacidad(padre) < 0.5) continue;
      var ts = tintas(n);
      if (ts.length) salida.push({ nodo: n, padre: padre, texto: texto, tintas: ts, adrede: !!padre.closest(A_PROPOSITO) });
    }
    return salida;
  }
  // los puntos de pantalla por los que pasa un trazo, y su caja
  function trazosDe(raiz) {
    var salida = [], i, k;
    var formas = raiz.querySelectorAll("path,line,polyline,polygon,circle,ellipse,rect");
    for (i = 0; i < formas.length; i++) {
      var el = formas[i], cs = getComputedStyle(el);
      if (!el.getTotalLength || !el.getScreenCTM || el.closest(A_PROPOSITO) || el.closest("defs,mask,clipPath,pattern,marker,symbol")) continue;
      if (el.closest(".pz-mapa, .mapa")) continue;             // en un mapa los nombres van siempre sobre costas, fronteras y rutas
      if (alfa(cs.stroke) < 0.35 || parseFloat(cs.strokeWidth) <= 0 || opacidad(el) < 0.35) continue;
      var largo = 0, m = el.getScreenCTM();
      try { largo = el.getTotalLength(); } catch (e) { largo = 0; }
      if (!m || !(largo > 0)) continue;
      // un trazo que aún no se ha dibujado (se dibuja con el guion de la raya) no cruza nada
      var raya = parseFloat(cs.strokeDasharray), corrido = parseFloat(cs.strokeDashoffset);
      if (raya > 0 && corrido >= raya * 0.98) continue;
      var escala = Math.sqrt(Math.abs(m.a * m.d - m.b * m.c)) || 1, n = Math.max(8, Math.min(500, Math.round(largo * escala / 5)));
      var pts = [];
      for (k = 0; k <= n; k++) {
        var p = el.getPointAtLength(largo * k / n);
        pts.push([m.a * p.x + m.c * p.y + m.e, m.b * p.x + m.d * p.y + m.f]);
      }
      salida.push({ el: el, pts: pts, grosor: parseFloat(cs.strokeWidth) * escala });
    }
    // rayas hechas con una caja: un elemento sin texto, fino y largo, con color
    var cajas = raiz.querySelectorAll("i,b,u,s,hr,span,div");
    for (i = 0; i < cajas.length; i++) {
      var c = cajas[i];
      if (c.firstElementChild || (c.textContent || "").trim() || c.closest(A_PROPOSITO)) continue;
      var r = c.getBoundingClientRect(), fino = Math.min(r.width, r.height), lado = Math.max(r.width, r.height);
      if (fino < 1 || fino > 14 || lado < 24) continue;
      var e2 = getComputedStyle(c);
      if (alfa(e2.backgroundColor) < 0.35 && e2.backgroundImage === "none" && parseFloat(e2.borderTopWidth) + parseFloat(e2.borderLeftWidth) <= 0) continue;
      if (opacidad(c) < 0.35) continue;
      var pts2 = [], pasos = Math.max(4, Math.round(lado / 5));
      for (k = 0; k <= pasos; k++) {
        pts2.push(r.width >= r.height ? [r.left + r.width * k / pasos, r.top + r.height / 2] : [r.left + r.width / 2, r.top + r.height * k / pasos]);
      }
      salida.push({ el: c, pts: pts2, grosor: fino });
    }
    salida.forEach(function (s) {
      var x0 = Infinity, x1 = -Infinity, y0 = Infinity, y1 = -Infinity;
      s.pts.forEach(function (p) { if (p[0] < x0) x0 = p[0]; if (p[0] > x1) x1 = p[0]; if (p[1] < y0) y0 = p[1]; if (p[1] > y1) y1 = p[1]; });
      s.caja = { x0: x0, x1: x1, y0: y0, y1: y1 };
    });
    return salida;
  }
  // los trazos que atraviesan un texto por la zona de la letra sin ser el suyo: [{texto, parte, px}]
  function cruces(raiz, textos) {
    var trazos = trazosDe(raiz), hallados = {}, lista = [];
    if (!trazos.length) return lista;
    textos = textos || textosDe(raiz);
    // un trazo es de un texto si vive alrededor de él (el círculo, el subrayado o la tachadura de una palabra)
    function esDe(s, t) {
      var mx = (t.x1 - t.x0) * 0.15 + 40, my = (t.y1 - t.y0) * 0.9 + 20;
      return s.caja.x0 >= t.x0 - mx && s.caja.x1 <= t.x1 + mx && s.caja.y0 >= t.y0 - my && s.caja.y1 <= t.y1 + my;
    }
    trazos.forEach(function (s) {
      s.marcador = textos.some(function (tx) { return tx.tintas.some(function (t) { return esDe(s, t); }); });
    });
    textos.forEach(function (tx) {
      if (tx.adrede) return;
      tx.tintas.forEach(function (t) {
        var alto = t.y1 - t.y0, ancho = t.x1 - t.x0;
        if (alto < 6 || ancho < 10 || t.y1 < 0 || t.y0 > ALTO || t.x1 < 0 || t.x0 > ANCHO) return;
        var ya = t.y0 + alto * 0.22, yb = t.y1 - alto * 0.12;              // la franja de la letra: ni el subrayado ni lo que pasa por encima
        trazos.forEach(function (s) {
          if (s.caja.x1 < t.x0 || s.caja.x0 > t.x1 || s.caja.y1 < ya || s.caja.y0 > yb) return;
          if (esDe(s, t)) return;
          var a = Infinity, b = -Infinity;
          s.pts.forEach(function (p) { if (p[0] >= t.x0 && p[0] <= t.x1 && p[1] >= ya && p[1] <= yb) { if (p[0] < a) a = p[0]; if (p[0] > b) b = p[0]; } });
          if (b < a) return;
          var tramo = Math.min(ancho, b - a + s.grosor);
          // el marcador de la palabra de al lado puede rozar a su vecina (un círculo a mano lo hace); taparle media palabra, no
          if (tramo < (s.marcador ? Math.max(60, ancho * 0.4) : Math.max(24, ancho * 0.1))) return;
          var previo = hallados[tx.texto];
          if (previo) { if (tramo > previo.px) { previo.px = Math.round(tramo); previo.parte = Math.round(100 * tramo / ancho) / 100; } return; }
          hallados[tx.texto] = { texto: tx.texto.slice(0, 60), px: Math.round(tramo), parte: Math.round(100 * tramo / ancho) / 100 };
          lista.push(hallados[tx.texto]);
        });
      });
    });
    return lista;
  }

  // la parte de una tinta que se ve de verdad: lo que dejan las cajas que la recortan (overflow, clip-path) y la pantalla
  function aLaVista(t, nodo, tope) {
    var r = { x0: Math.max(0, t.x0), x1: Math.min(ANCHO, t.x1), y0: Math.max(0, t.y0), y1: Math.min(ALTO, t.y1) };
    for (var a = nodo.parentNode; a && a.nodeType === 1; a = a.parentNode) {
      var cs = getComputedStyle(a), corta = cs.overflowX !== "visible" || cs.overflowY !== "visible";
      var m = /inset\(([^)]*)\)/.exec(cs.clipPath || "");
      if (corta || m) {
        var c = a.getBoundingClientRect(), x0 = c.left, x1 = c.right, y0 = c.top, y1 = c.bottom;
        if (m) {
          var v = m[1].split("round")[0].trim().split(/\s+/);
          var lado = function (i, dim) { var s = v[i] || "0"; return s.indexOf("%") > 0 ? dim * parseFloat(s) / 100 : (parseFloat(s) || 0); };
          y0 += lado(0, c.height); x1 -= lado(v.length > 1 ? 1 : 0, c.width);
          y1 -= lado(v.length > 2 ? 2 : 0, c.height); x0 += lado(v.length > 3 ? 3 : (v.length > 1 ? 1 : 0), c.width);
        }
        r.x0 = Math.max(r.x0, x0); r.x1 = Math.min(r.x1, x1); r.y0 = Math.max(r.y0, y0); r.y1 = Math.min(r.y1, y1);
      }
      if (a === tope) break;
    }
    return r.x1 - r.x0 >= 2 && r.y1 - r.y0 >= 2 ? r : null;
  }
  // la capa de un texto dentro de su plano: cada cosa puesta sobre el metraje (rótulo, nombre, cifra, dice, crédito,
  // un montaje del catálogo) es una; todo lo demás (el gráfico, la foto con su pie) es la del fondo
  function capaDe(el, raiz) {
    var sobre = raiz.querySelector(":scope > .sobre");
    if (sobre && sobre !== el && sobre.contains(el)) {
      var a = el;
      while (a.parentNode !== sobre) a = a.parentNode;
      return a;
    }
    return raiz;
  }
  // dos textos de capas distintas de un mismo plano que se ven a la vez y se pisan: [{a, b, alto, ancho, capas: [A, B]}].
  // Se mide con la tinta que se ve (ni cajas vacías, ni lo recortado, ni lo que ya se ha ido): un roce de un par de
  // píxeles no cuenta; sí lo que alguien vería como dos textos encimados
  function encimados(raiz, textos) {
    var vistos = [], pares = {}, lista = [];
    (textos || textosDe(raiz)).forEach(function (tx) {
      if (tx.adrede) return;
      var partes = [];
      tx.tintas.forEach(function (t) {
        var v = aLaVista(t, tx.nodo, raiz);
        if (v && (v.x1 - v.x0) * (v.y1 - v.y0) >= 0.5 * (t.x1 - t.x0) * (t.y1 - t.y0)) partes.push(v);
      });
      if (!partes.length) return;
      var capa = capaDe(tx.padre, raiz), x0 = Infinity, x1 = -Infinity, y0 = Infinity, y1 = -Infinity;
      partes.forEach(function (k) { x0 = Math.min(x0, k.x0); x1 = Math.max(x1, k.x1); y0 = Math.min(y0, k.y0); y1 = Math.max(y1, k.y1); });
      // su cartela: la caja pintada que lleva pegada el texto (la placa de un pie, la etiqueta de un nombre). No cuenta
      // un fondo grande con el texto dentro: tiene que ser poco más que el propio texto
      var placa = null;
      for (var a = tx.padre; a && a.nodeType === 1 && a !== raiz; a = a.parentNode) {
        var cs = getComputedStyle(a), c = a.getBoundingClientRect();
        var pintada = alfa(cs.backgroundColor) >= 0.35 || cs.backgroundImage !== "none" ||
          (parseFloat(cs.borderTopWidth) + parseFloat(cs.borderBottomWidth) > 0 && alfa(cs.borderTopColor) >= 0.35);
        if (pintada && c.height <= (y1 - y0) * 3 + 40 && c.width <= (x1 - x0) * 2 + 160 && c.width >= 4 && c.height >= 4) {
          placa = { x0: Math.max(0, c.left), x1: Math.min(ANCHO, c.right), y0: Math.max(0, c.top), y1: Math.min(ALTO, c.bottom) };
          break;
        }
        if (a === capa) break;
      }
      vistos.push({ tx: tx, partes: partes, capa: capa, placa: placa });
    });
    function nombre(v) {
      var el = v.capa === raiz ? v.tx.padre : v.capa, txt = (el.textContent || "").replace(/\s+/g, " ").trim();
      return (txt.length <= 70 ? txt : v.tx.texto).slice(0, 60);
    }
    // la tinta de `uno` se mete en `zona` (la tinta o la cartela del otro): cuenta si le come altura de letra, no un roce
    function apunta(uno, otro, zonas, que) {
      uno.partes.forEach(function (p) {
        zonas.forEach(function (z) {
          var sx = Math.min(p.x1, z.x1) - Math.max(p.x0, z.x0), sy = Math.min(p.y1, z.y1) - Math.max(p.y0, z.y0);
          if (sx <= 0 || sy <= 0) return;
          var alto = que === "texto" ? Math.min(p.y1 - p.y0, z.y1 - z.y0) : p.y1 - p.y0;
          var ancho = que === "texto" ? Math.min(p.x1 - p.x0, z.x1 - z.x0) : p.x1 - p.x0;
          if (sy < Math.max(3, alto * 0.12) || sx < Math.max(12, ancho * 0.05)) return;
          var a = nombre(uno), b = nombre(otro), clave = [a, b].sort().join("|"), previo = pares[clave];
          if (previo) {
            if (que === "texto" && previo.que !== "texto") { previo.que = "texto"; previo.a = a; previo.b = b; previo.ancho = Math.round(sx); previo.alto = Math.round(sy); }
            else if (que === previo.que && sx * sy > previo.ancho * previo.alto) { previo.ancho = Math.round(sx); previo.alto = Math.round(sy); }
            return;
          }
          pares[clave] = { a: a, b: b, que: que, alto: Math.round(sy), ancho: Math.round(sx), capas: [uno.capa, otro.capa] };
          lista.push(pares[clave]);
        });
      });
    }
    for (var i = 0; i < vistos.length; i++) {
      for (var j = i + 1; j < vistos.length; j++) {
        var A = vistos[i], B = vistos[j];
        if (A.capa === B.capa) continue;
        apunta(A, B, B.partes, "texto");
        if (B.placa) apunta(A, B, [B.placa], "cartela");
        if (A.placa) apunta(B, A, [A.placa], "cartela");
      }
    }
    return lista;
  }

  /* ───────── B) dentro de los montajes del catálogo, con el runtime de HyperFrames ───────── */
  if (AUDITAR && !REVISAR) {
    var dichos = {}, ultimo = null, quieto = 0;
    var di = function (o) {
      var s = "[doc-auditoria] " + JSON.stringify(o);
      if (!dichos[s]) { dichos[s] = 1; console.error(s); }
    };
    var mira = function (anfitrion, t) {
      var caja = anfitrion.getBoundingClientRect();
      if (caja.width < 4 || caja.height < 4 || opacidad(anfitrion) < 0.5) return;
      var textos = textosDe(anfitrion), base = { h: anfitrion.id, t: Math.round(t * 1000) / 1000 };
      var marco = { x0: Math.max(0, caja.left), y0: Math.max(0, caja.top), x1: Math.min(ANCHO, caja.right), y1: Math.min(ALTO, caja.bottom) };
      var pantalla = marco.x0 <= 1 && marco.y0 <= 1 && marco.x1 >= ANCHO - 1 && marco.y1 >= ALTO - 1;
      cruces(anfitrion, textos).forEach(function (c) { di({ h: base.h, t: base.t, c: "cruza", x: c.texto, px: c.px, p: c.parte }); });
      var bloques = [];
      textos.forEach(function (tx) {
        var x0 = Infinity, x1 = -Infinity, y0 = Infinity, y1 = -Infinity;
        tx.tintas.forEach(function (k) { x0 = Math.min(x0, k.x0); x1 = Math.max(x1, k.x1); y0 = Math.min(y0, k.y0); y1 = Math.max(y1, k.y1); });
        bloques.push({ tx: tx, x0: x0, x1: x1, y0: y0, y1: y1 });
        if (tx.adrede) return;
        // (también cuenta el que queda fuera del todo: el montaje ya está dibujado y ese texto no se va a ver)
        var sale = Math.max(marco.x0 - x0, x1 - marco.x1, marco.y0 - y0, y1 - marco.y1);
        if (sale > 8) di({ h: base.h, t: base.t, c: pantalla ? "pantalla" : "caja", x: tx.texto.slice(0, 60), px: Math.round(sale) });
        // recortado por una caja de dentro del propio montaje (el rótulo que no cabe en su nodo, en su píldora o en su
        // barra): de la tinta que hay se ve solo una parte. Lo que no se ve nada (aún no ha entrado, ya se fue) no cuenta
        if (sale <= 8) {
          var perdido = 0;
          tx.tintas.forEach(function (k) {
            var ancho = k.x1 - k.x0, alto = k.y1 - k.y0, v = aLaVista(k, tx.nodo, anfitrion);
            if (ancho < 2 || alto < 2 || !v) return;
            var va = v.x1 - v.x0, vh = v.y1 - v.y0;
            if (va < ancho * 0.25 || vh < alto * 0.4) return;
            var px = Math.max(ancho - va > Math.max(6, ancho * 0.04) ? ancho - va : 0, alto - vh > Math.max(4, alto * 0.15) ? alto - vh : 0);
            if (px > perdido) perdido = px;
          });
          if (perdido > 0) di({ h: base.h, t: base.t, c: "recorta", x: tx.texto.slice(0, 60), px: Math.round(perdido) });
        }
      });
      for (var i = 0; i < bloques.length; i++) {
        for (var j = i + 1; j < bloques.length; j++) {
          var a = bloques[i], b = bloques[j];
          if (a.tx.adrede || b.tx.adrede || a.tx.padre === b.tx.padre || a.tx.padre.contains(b.tx.padre) || b.tx.padre.contains(a.tx.padre)) continue;
          var sx = Math.min(a.x1, b.x1) - Math.max(a.x0, b.x0), sy = Math.min(a.y1, b.y1) - Math.max(a.y0, b.y0);
          if (sx <= 0 || sy <= 0) continue;
          var menor = Math.min((a.x1 - a.x0) * (a.y1 - a.y0), (b.x1 - b.x0) * (b.y1 - b.y0));
          if (sx * sy > menor * 0.2) di({ h: base.h, t: base.t, c: "pisa", x: a.tx.texto.slice(0, 60), y: b.tx.texto.slice(0, 60), p: Math.round(100 * sx * sy / menor) / 100 });
        }
      }
      // y el montaje contra las demás capas de su plano (un rótulo, un crédito, el pie de una foto)
      var plano = anfitrion.closest(".marco");
      if (plano) {
        encimados(plano).forEach(function (e) {
          if (!anfitrion.contains(e.capas[0]) && !anfitrion.contains(e.capas[1]) && e.capas[0] !== anfitrion && e.capas[1] !== anfitrion) return;
          di({ h: base.h, t: base.t, c: "pisa", x: e.a, y: e.b, que: e.que, alto: e.alto, ancho: e.ancho });
        });
      }
    };
    setInterval(function () {
      try {
        var raiz = document.querySelector("[data-composition-id]"), lineas = window.__timelines || {};
        var linea = raiz && lineas[raiz.getAttribute("data-composition-id")];
        if (!linea || typeof linea.time !== "function") return;
        var t = linea.time();
        if (t !== ultimo) { ultimo = t; quieto = 0; }
        if (++quieto > 4) return;                                // se mira en cuanto cambia el instante y unos latidos más,
        var montajes = document.querySelectorAll(".hf[id]");    // por si el montaje acaba de colocarse (lo ya dicho no se repite)
        for (var i = 0; i < montajes.length; i++) mira(montajes[i], t);
      } catch (e) { /* la auditoría nunca estorba a la comprobación */ }
    }, 60);
    return;
  }

  /* ───────── A) con ?revisar ───────── */
  if (!window.Doc || typeof window.Doc.revisar !== "function") return;
  var Doc = window.Doc;
  var res = { version: 4, guiones: [], determinismo: [], reloj: [], letra: [], trazos: [], pisados: [], asoma: [] };
  var PROPS = ["opacity", "transform", "filter", "clipPath", "strokeDashoffset", "visibility", "display", "fill", "backgroundSize", "letterSpacing"];
  var NOMBRES = { opacity: "la opacidad", transform: "la posición o el tamaño", filter: "el filtro", clipPath: "el recorte",
    strokeDashoffset: "el trazo", visibility: "si se ve", display: "si se ve", fill: "el color de relleno",
    backgroundSize: "el fondo", letterSpacing: "el espaciado", texto: "el texto" };

  function escribe() {
    var s = document.getElementById("verificacion");
    if (!s) { s = document.createElement("script"); s.type = "application/json"; s.id = "verificacion"; (document.body || document.documentElement).appendChild(s); }
    s.textContent = JSON.stringify(res).replace(/</g, "\\u003c");
  }
  function mensaje(e) { return String((e && (e.stack ? e.name + ": " + e.message : e.message)) || e).replace(/\s+/g, " ").slice(0, 300); }

  /* ───────── 1. guiones y efectos que fallan ───────── */
  // si algo revienta al montar la línea de tiempo (fuera de una pieza), que al menos quede dicho qué ha sido
  window.addEventListener("error", function (ev) { if (!res.roto) { res.roto = mensaje(ev.error || ev.message); escribe(); } });
  window.addEventListener("unhandledrejection", function (ev) { if (!res.roto) { res.roto = mensaje(ev.reason); escribe(); } });
  ["libre", "dice", "animar"].forEach(function (nombre) {
    var original = Doc[nombre];
    if (typeof original !== "function") return;
    Doc[nombre] = function (a) {
      try { return original.apply(this, arguments); } catch (e) {
        var sel = typeof a === "string" ? a : (a && a.closest && a.closest("[id]") ? "#" + a.closest("[id]").id : "");
        res.guiones.push({ sel: sel, donde: nombre, error: mensaje(e) });
      }
    };
  });

  /* ───────── huellas ───────── */
  function animados(linea) {
    var vistos = [], lista = [];
    (linea.getChildren ? linea.getChildren(true, true, false) : []).forEach(function (tw) {
      var obj = tw.targets ? tw.targets() : [];
      for (var i = 0; i < obj.length; i++) {
        var o = obj[i];
        if (o && o.nodeType === 1 && !o.__verif) { o.__verif = 1; vistos.push(o); lista.push(o); }
      }
    });
    vistos.forEach(function (o) { try { delete o.__verif; } catch (e) { o.__verif = 0; } });
    return lista;
  }
  function huella(el) {
    var cs = getComputedStyle(el), h = [];
    for (var i = 0; i < PROPS.length; i++) h.push(cs[PROPS[i]] || "");
    h.push(el.children.length ? "" : (el.textContent || "").slice(0, 80));
    return h;
  }
  function huellas(els) { var hs = []; for (var i = 0; i < els.length; i++) hs.push(huella(els[i])); return hs; }
  // dos valores son el mismo si solo se distinguen en los últimos decimales (la aritmética no da siempre el mismo redondeo)
  var NUM = /-?\d+\.?\d*(?:e[-+]?\d+)?/gi;
  // «sin transformar» y la matriz identidad se ven igual; lo mismo un filtro que no hace nada
  function llano(v) {
    if (v === "none" || v === "matrix(1, 0, 0, 1, 0, 0)" || v === "matrix3d(1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1)") return "";
    if (v.indexOf("(") < 0) return v;
    return v.replace(/(?:blur\(0(?:px)?\)|(?:brightness|contrast|saturate|opacity)\(1\)|(?:grayscale|sepia|invert)\(0\)|hue-rotate\(0(?:deg)?\))\s*/g, "").trim();
  }
  function igual(a, b) {
    if (a === b) return true;
    a = llano(a); b = llano(b);
    if (a === b) return true;
    if (a.replace(NUM, "#") !== b.replace(NUM, "#")) return false;
    var x = a.match(NUM) || [], y = b.match(NUM) || [];
    for (var i = 0; i < x.length; i++) {
      var p = parseFloat(x[i]), q = parseFloat(y[i]);
      if (Math.abs(p - q) > Math.max(0.02, 0.0005 * Math.max(Math.abs(p), Math.abs(q)))) return false;
    }
    return true;
  }
  function nombra(el) {
    var n = el.id ? "#" + el.id : el.tagName.toLowerCase() + (el.classList && el.classList.length ? "." + Array.prototype.slice.call(el.classList, 0, 2).join(".") : "");
    var txt = (el.textContent || "").replace(/\s+/g, " ").trim();
    return txt && txt.length <= 60 ? n + " «" + txt.slice(0, 40) + "»" : n;
  }
  function duenoDe(el, sels) {
    for (var a = el; a && a.nodeType === 1; a = a.parentNode) if (a.id && sels["#" + a.id]) return "#" + a.id;
    for (a = el; a && a.nodeType === 1; a = a.parentNode) if (a.id && /^c\d+[a-z]\d+/.test(a.id)) return "#" + a.id;
    return "";
  }
  function compara(els, A, B, t, sels, destino, dichos, tope) {
    for (var i = 0; i < els.length; i++) {
      // lo que no se ve en ninguna de las dos visitas no cuenta (un contador aún sin aparecer puede traer otro texto)
      if ((parseFloat(A[i][0]) < 0.01 && parseFloat(B[i][0]) < 0.01) || (A[i][7] === "none" && B[i][7] === "none")) continue;
      for (var k = 0; k < A[i].length; k++) {
        if (igual(A[i][k], B[i][k])) continue;
        var prop = k < PROPS.length ? PROPS[k] : "texto", clave = nombra(els[i]) + "|" + prop;
        if (dichos[clave]) { dichos[clave].veces++; break; }
        if (destino.length >= tope) { res.recortado = true; break; }
        var h = { t: Math.round(t * 1000) / 1000, sel: duenoDe(els[i], sels), el: nombra(els[i]), prop: prop, que: NOMBRES[prop] || prop,
          a: String(A[i][k]).slice(0, 90), b: String(B[i][k]).slice(0, 90), veces: 1 };
        dichos[clave] = h; destino.push(h);
        break;
      }
    }
  }
  function instantes(puntos, fin, cuantos) {
    var ts = [];
    puntos.forEach(function (p) {
      [p.tc, p.t].forEach(function (t) { if (typeof t === "number" && t > 0.05 && t < fin - 0.05 && ts.indexOf(t) < 0) ts.push(t); });
    });
    ts.sort(function (a, b) { return a - b; });
    if (ts.length <= cuantos) return ts;
    var salida = [];
    for (var i = 0; i < cuantos; i++) salida.push(ts[Math.round(i * (ts.length - 1) / (cuantos - 1))]);
    return salida.filter(function (t, i, a) { return a.indexOf(t) === i; });
  }

  /* ───────── 2. doble visita ───────── */
  function dobleVisita(linea, puntos, els, sels) {
    // el reloj de la página está parado mientras corre un guion (tiempo virtual): el coste se acota por tamaño.
    // Dieciséis instantes de serie; con miles de elementos animados, menos (nunca menos de seis)
    var fin = linea.duration(), dichos = {}, hechos = 0;
    var ts = instantes(puntos, fin, Math.max(6, Math.min(16, Math.floor(60000 / Math.max(1, els.length)))));
    for (var i = 0; i < ts.length; i++) {
      linea.seek(0, false); linea.seek(ts[i], false);
      var A = huellas(els);                                  // llegando desde el principio, como una pasada seguida
      linea.seek(fin, false); linea.seek(ts[i], false);
      var B = huellas(els);                                  // volviendo desde el final
      compara(els, A, B, ts[i], sels, res.determinismo, dichos, 24);
      hechos++;
    }
    res.instantes = hechos; res.animados = els.length;
    linea.seek(0, false);
  }

  /* ───────── 4 y 5. letra pequeña y trazos que cruzan un texto, plano a plano ───────── */
  function planoAPlano(linea, puntos) {
    var suelo = 28 * ALTO / 1080, dichos = {};
    function seVe(el) {
      for (var a = el; a && a.nodeType === 1; a = a.parentNode) {
        var cs = getComputedStyle(a);
        if (cs.display === "none" || cs.visibility === "hidden" || parseFloat(cs.opacity) < 0.3) return false;
      }
      return true;
    }
    function mira(raiz, p, documento) {
      var w = document.createTreeWalker(raiz, NodeFilter.SHOW_TEXT, null), n;
      while ((n = w.nextNode())) {
        var padre = n.parentNode, texto = n.nodeValue.replace(/\s+/g, " ").trim();
        if (texto.length < 3 || /^(script|style)$/i.test(padre.nodeName) || padre.closest(".falso, [data-layout-ignore]")) continue;
        if (documento && !padre.closest(".mk")) continue;        // de un documento solo se lee lo marcado
        if (!seVe(padre)) continue;
        var r = document.createRange(); r.selectNodeContents(n);
        var cajas = r.getClientRects(), c = null;
        for (var i = 0; i < cajas.length; i++) if (cajas[i].width >= 2 && cajas[i].height >= 2) { c = cajas[i]; break; }
        if (!c || c.bottom < 0 || c.top > ALTO || c.right < 0 || c.left > ANCHO) continue;
        var cs = getComputedStyle(padre);
        lienzo.font = cs.fontStyle + " " + cs.fontWeight + " " + cs.fontSize + " " + cs.fontFamily;
        var m = lienzo.measureText(texto), reserva = m.fontBoundingBoxAscent + m.fontBoundingBoxDescent;
        var px = parseFloat(cs.fontSize) * (reserva > 0 ? c.height / reserva : 1);
        if (!(px > 0) || px >= suelo) continue;
        var clave = texto.slice(0, 40);
        if (dichos[clave]) { if (px < dichos[clave].px) dichos[clave].px = Math.round(px * 10) / 10; continue; }
        dichos[clave] = { ln: p.ln, id: p.id, t: p.t, texto: clave, px: Math.round(px * 10) / 10 };
        res.letra.push(dichos[clave]);
      }
    }
    var cromos = {}, cruzados = {};
    puntos.forEach(function (p) {
      var raiz = document.querySelector(p.sel);
      if (!raiz) return;
      linea.seek(p.t, false);
      var escena = raiz.closest(".escena"), mundo = escena && escena.querySelector(".mundo"), giro = escena && escena.querySelector(".tilt");
      if (p.tc !== undefined && mundo && giro) {               // la cámara, donde se para sobre la pieza
        linea.seek(p.tc, false);
        var camara = [mundo.style.transform, giro.style.transform];
        linea.seek(p.t, false);
        mundo.style.transform = camara[0]; giro.style.transform = camara[1];
      }
      mira(raiz, p, p.pieza === "papel" || p.pieza === "recorte");
      var rotulo = escena && escena.querySelector(".hud");     // el rótulo fijo del tablero se mira una vez
      if (rotulo && !cromos[escena.id]) { cromos[escena.id] = 1; mira(rotulo, p, false); }
      try {
        cruces(raiz).forEach(function (c) {
          var clave = p.ln + "|" + c.texto;
          if (cruzados[clave] || res.trazos.length >= 12) return;
          cruzados[clave] = 1;
          res.trazos.push({ ln: p.ln, id: p.id, t: p.t, texto: c.texto, px: c.px, parte: c.parte });
        });
      } catch (e) { res.error = mensaje(e); }
      // textos de capas distintas del mismo plano que se pisan (el crédito con el pie de la foto, un rótulo con un dice)
      if (!p.pieza) {
        try {
          encimados(raiz).forEach(function (e) {
            if (res.pisados.length < 12) res.pisados.push({ ln: p.ln, id: p.id, t: p.t, a: e.a, b: e.b, que: e.que, alto: e.alto, ancho: e.ancho });
          });
        } catch (e2) { res.error = mensaje(e2); }
      }
    });
    res.letra.sort(function (a, b) { return a.px - b.px; });
    if (res.letra.length > 6) { res.letras_pequenas = res.letra.length; res.letra.length = 6; }
    linea.seek(0, false);
  }

  /* ───────── 7. asoma: un texto del que se ve un trozo antes de que le toque entrar ─────────
     Un efecto de entrada tiene que dejar su texto sin verse hasta su segundo. Si su estado de salida no lo esconde
     entero (un recorte que deja libre una franja por fuera de la caja, donde cae el rabo de una «j»), ese trozo está
     en pantalla desde que empieza el plano. De cada texto animado se mira un fotograma antes de su primera animación
     y un rato antes: si de su tinta se ve un trozo, el mismo las dos veces (no está a medio entrar ni a medio salir)
     y después de entrar se ve mucho más, es que asoma. Lo que deba asomar adrede se marca con data-asoma. */
  function asoma(linea, puntos) {
    var cuadro = 1 / 24, marcados = [], dichos = {};
    (linea.getChildren ? linea.getChildren(true, true, false) : []).forEach(function (tw) {
      var t = tw.startTime(), p = tw.parent;
      while (p && p !== linea) { t = p.startTime() + t / (p.timeScale() || 1); p = p.parent; }
      var obj = tw.targets ? tw.targets() : [];
      for (var i = 0; i < obj.length; i++) {
        var o = obj[i];
        if (!o || o.nodeType !== 1) continue;
        if (o.__entra === undefined) { o.__entra = t; marcados.push(o); } else if (t < o.__entra) o.__entra = t;
      }
    });
    // la tinta de un texto con lo que sobresale de su caja de línea (el rabo de una letra, el vuelo de una cursiva)
    function tintaEntera(nodo) {
      var r = document.createRange();
      r.selectNodeContents(nodo);
      var cajas = r.getClientRects(), cs = getComputedStyle(nodo.parentNode), texto = nodo.nodeValue.trim(), salida = [];
      if (cs.textTransform === "uppercase") texto = texto.toUpperCase();
      lienzo.font = cs.fontStyle + " " + cs.fontWeight + " " + cs.fontSize + " " + cs.fontFamily;
      var m = lienzo.measureText(texto), reserva = m.fontBoundingBoxAscent + m.fontBoundingBoxDescent;
      for (var i = 0; i < cajas.length; i++) {
        var c = cajas[i];
        if (c.width < 2 || c.height < 2) continue;
        var k = reserva > 0 ? c.height / reserva : 1, base = c.top + m.fontBoundingBoxAscent * k;
        var vuelo = cajas.length === 1 ? [Math.max(0, m.actualBoundingBoxLeft) * k, Math.max(0, m.actualBoundingBoxRight - m.width) * k] : [0, 0];
        salida.push({ x0: c.left - vuelo[0], x1: c.right + vuelo[1], y0: base - m.actualBoundingBoxAscent * k, y1: base + m.actualBoundingBoxDescent * k });
      }
      return salida;
    }
    // lo que se ve de un texto en este instante ({ area, parte, caja }), o null si no se ve nada que cuente
    function trozo(nodo, raiz) {
      if (opacidad(nodo.parentNode, raiz) < 0.15) return null;
      var total = 0, area = 0, caja = null;
      tintaEntera(nodo).forEach(function (t) {
        total += Math.max(0, t.x1 - t.x0) * Math.max(0, t.y1 - t.y0);
        var v = aLaVista(t, nodo, raiz);
        if (!v || v.x1 - v.x0 < 4 || v.y1 - v.y0 < 4) return;
        var a = (v.x1 - v.x0) * (v.y1 - v.y0);
        area += a;
        if (!caja || a > caja.a) caja = { a: a, x0: v.x0, y0: v.y0, x1: v.x1, y1: v.y1 };
      });
      return caja && total > 0 ? { area: area, parte: area / total, caja: caja } : null;
    }
    function mide(nodos, raiz, t) { linea.seek(t, false); return nodos.map(function (x) { return trozo(x, raiz); }); }
    puntos.forEach(function (p) {
      var raiz = document.querySelector(p.sel);
      if (!raiz) return;
      var t0 = typeof p.t0 === "number" ? p.t0 : 0, t1 = typeof p.t1 === "number" ? p.t1 : linea.duration();
      var w = document.createTreeWalker(raiz, NodeFilter.SHOW_TEXT, null), n, horas = {};
      while ((n = w.nextNode())) {
        var padre = n.parentNode;
        if (!/\S/.test(n.nodeValue) || /^(script|style|title|desc)$/i.test(padre.nodeName) || padre.closest(A_PROPOSITO + ",[data-asoma]")) continue;
        var dueno = null;
        for (var a = padre; a && a.nodeType === 1; a = a.parentNode) { if (a.__entra !== undefined) { dueno = a; break; } if (a === raiz) break; }
        if (!dueno) continue;
        var te = dueno.__entra;
        if (te - cuadro < t0 + 0.12 || te >= t1) continue;        // entra con el plano: antes no había nada suyo en pantalla
        var clave = String(Math.round(te * 1000));
        (horas[clave] = horas[clave] || { te: te, nodos: [] }).nodos.push(n);
      }
      Object.keys(horas).forEach(function (clave) {
        var g = horas[clave], i, hay = false;
        var lejos = mide(g.nodos, raiz, Math.max(t0 + cuadro, g.te - 0.3)), cerca = mide(g.nodos, raiz, g.te - cuadro);
        for (i = 0; i < cerca.length; i++) if (cerca[i] && lejos[i] && cerca[i].parte < 0.6) hay = true;
        if (!hay) return;
        var luego = mide(g.nodos, raiz, Math.min(t1 - cuadro, g.te + 0.7));
        var entero = mide(g.nodos, raiz, Math.min(t1 - cuadro, Math.max(p.t, g.te + 0.1)));
        for (i = 0; i < cerca.length; i++) {
          var v = cerca[i], u = lejos[i];
          if (!v || !u || v.parte >= 0.6) continue;
          // quieto entre las dos miradas: es su estado de espera, no un texto a medio entrar o a medio salir
          if (Math.abs(v.caja.x0 - u.caja.x0) > 2 || Math.abs(v.caja.x1 - u.caja.x1) > 2 || Math.abs(v.caja.y0 - u.caja.y0) > 2 || Math.abs(v.caja.y1 - u.caja.y1) > 2) continue;
          // y después entra: si luego no se ve mucho más, es un texto que va recortado así (un documento encuadrado)
          if (Math.max(luego[i] ? luego[i].area : 0, entero[i] ? entero[i].area : 0) < v.area * 2) continue;
          var texto = g.nodos[i].nodeValue.replace(/\s+/g, " ").trim().slice(0, 60), dicho = p.ln + "|" + texto;
          if (dichos[dicho] || res.asoma.length >= 12) continue;
          dichos[dicho] = 1;
          var el = g.nodos[i].parentNode.closest("[data-efecto]");
          res.asoma.push({ ln: p.ln, id: p.id, t: Math.round((g.te - cuadro) * 1000) / 1000, entra: Math.round(g.te * 1000) / 1000, texto: texto,
            ancho: Math.round(v.caja.x1 - v.caja.x0), alto: Math.round(v.caja.y1 - v.caja.y0), efecto: el ? el.getAttribute("data-efecto") : "" });
        }
      });
    });
    marcados.forEach(function (o) { try { delete o.__entra; } catch (e) { o.__entra = undefined; } });
    linea.seek(0, false);
  }

  /* ───────── 3. reloj ───────── */
  function reloj(linea, puntos, sels, fin) {
    var ts = instantes(puntos, linea.duration(), 3), dichos = {}, i = 0, todos = [];
    puntos.forEach(function (p) {
      var raiz = document.querySelector(p.sel);
      if (!raiz) return;
      var hijos = raiz.querySelectorAll("*");
      if (todos.length + hijos.length > 6000) return;
      todos.push(raiz);
      for (var k = 0; k < hijos.length; k++) if (!/^(script|style)$/i.test(hijos[k].nodeName)) todos.push(hijos[k]);
    });
    function paso() {
      if (i >= ts.length) { linea.seek(0, false); return fin(); }
      var t = ts[i++];
      linea.seek(t, false);
      var A = huellas(todos);
      setTimeout(function () {
        try { compara(todos, A, huellas(todos), t, sels, res.reloj, dichos, 16); } catch (e) { res.error = mensaje(e); }
        paso();
      }, 400);
    }
    paso();
  }

  var revisar = Doc.revisar;
  Doc.revisar = function (linea, puntos) {
    var sels = {};
    (puntos || []).forEach(function (p) { sels[p.sel] = 1; });
    // las animaciones de CSS (@keyframes) las lleva HyperFrames fotograma a fotograma; aquí se paran para que no cuenten
    try {
      (document.getAnimations ? document.getAnimations() : []).forEach(function (a) { if (a.animationName) a.pause(); });
    } catch (e) { /* un navegador sin esa función: se sigue */ }
    try { dobleVisita(linea, puntos || [], animados(linea), sels); } catch (e) { res.error = mensaje(e); }
    try { planoAPlano(linea, puntos || []); } catch (e) { res.error = mensaje(e); }
    try { asoma(linea, puntos || []); } catch (e) { res.error = mensaje(e); }
    escribe();
    var salida = revisar.apply(this, arguments);              // los textos cortados, como siempre
    res.pendiente = "reloj"; escribe();
    try { reloj(linea, puntos || [], sels, function () { delete res.pendiente; escribe(); }); } catch (e) { res.error = mensaje(e); delete res.pendiente; escribe(); }
    return salida;
  };
})();
