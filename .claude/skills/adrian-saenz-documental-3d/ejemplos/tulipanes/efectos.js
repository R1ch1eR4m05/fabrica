/* La fiebre de los tulipanes: los efectos de este vídeo.
   La letra no «aparece»: cala en la vitela como tinta fresca. Y lo importante lo subraya una pluma en bermellón. */

// el texto que acompaña a la voz: cada palabra cala (de mancha borrosa a letra nítida) y, si es la clave,
// una raya de pluma la subraya un instante después
Doc.efecto("dice", function (c) {
  c.us.forEach(function (u, i) {
    var t = c.ts[i];
    c.tl.fromTo(u, { opacity: 0, filter: "blur(10px)", scale: 1.07 }, { opacity: 1, filter: "blur(0px)", scale: 1, duration: 0.36, ease: "power2.out" }, t);
    if (u.classList.contains("clave")) {
      var raya = document.createElement("i");
      raya.className = "pluma";
      u.appendChild(raya);
      c.tl.fromTo(raya, { scaleX: 0 }, { scaleX: 1, duration: 0.32, ease: "power2.inOut" }, t + 0.2);
    }
  });
});

// tinta: lo mismo para cualquier texto de una pieza (data-efecto="tinta"), sin subrayado
Doc.efecto("tinta", function (c) {
  c.us.forEach(function (u, i) {
    c.tl.fromTo(u, { opacity: 0, filter: "blur(" + (parseFloat(c.fuerza) || 9) + "px)", scale: 1.06 }, { opacity: 1, filter: "blur(0px)", scale: 1, duration: c.dura || 0.4, ease: "power2.out" }, c.ts[i]);
  });
});

// pluma: una raya que se traza de izquierda a derecha con un pulso irregular, como hecha a mano
Doc.efecto("pluma", function (c) {
  c.us.forEach(function (u, i) {
    c.tl.fromTo(u, { scaleX: 0 }, { scaleX: 1, duration: c.dura || 0.5, ease: "rough({strength: 0.6, points: 9, taper: 'out', randomize: false})", transformOrigin: "0% 50%" }, c.ts[i]);
  });
});

// la apostilla (dice: … #apunte): cada palabra se escribe de izquierda a derecha cuando se dice, y una raya de pluma
// baja por el margen al empezar
Doc.efecto("dice-apunte", function (c) {
  var margen = document.createElement("i");
  margen.className = "margen";
  c.el.appendChild(margen);
  c.tl.fromTo(margen, { scaleY: 0 }, { scaleY: 1, duration: 0.3, ease: "power2.out" }, Math.max(0, c.ts[0] - 0.08));
  // el recorte de salida tiene que cerrar del todo (derecha + izquierda ≥ 100 %): con 105 % y −8 % quedaba libre una
  // franja a la izquierda de la caja, y por ahí asomaba el vuelo de una cursiva antes de que la palabra se dijera
  c.us.forEach(function (u, i) {
    c.tl.fromTo(u, { clipPath: "inset(-20% 112% -20% -8%)" }, { clipPath: "inset(-20% -12% -20% -8%)", duration: 0.3, ease: "power1.inOut" }, c.ts[i]);
  });
});

// el lema (dice: … #lema): una sola palabra que llena el cuadro. Sube desde su renglon, como tinta que asoma por
// debajo de una regla, y una raya de pluma la subraya. El cuerpo sale del numero de letras, sin medir nada.
Doc.efecto("dice-lema", function (c) {
  var letras = (c.el.textContent || "").replace(/\s+/g, "").length || 1;
  c.el.style.fontSize = Math.round(Math.min(420, 1650 / (0.62 * letras))) + "px";
  // el recorte de salida cierra del todo (arriba + abajo ≥ 100 %): con 100 % y −14 % quedaba a la vista la franja de
  // debajo de la caja, y en «Lujo» se veía el rabo de la «j» desde que empezaba el plano
  c.us.forEach(function (u, i) {
    var t = c.ts[i];
    c.tl.fromTo(u, { clipPath: "inset(120% -6% -14% -6%)", scale: 1.1 }, { clipPath: "inset(-14% -6% -14% -6%)", scale: 1, duration: 0.5, ease: "power3.out" }, t);
    var raya = document.createElement("i");
    raya.className = "pluma";
    u.appendChild(raya);
    c.tl.fromTo(raya, { scaleX: 0 }, { scaleX: 1, duration: 0.4, ease: "power2.inOut" }, t + 0.3);
  });
});
