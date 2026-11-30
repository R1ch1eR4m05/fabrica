# Trauma · Mitos 3D (video ya hecho)

El video ya existe (narración, animación y sonido van dentro). La fábrica NO lo vuelve a hacer: baja el MP4, transcribe la narración
para los subtítulos y le quema el gancho y los subtítulos. Lo único que se escribe es `guion.json` → `gancho`, `subir` y, si hace falta, `acento`.

## Zonas (esquema Ultra-Segura Cross-Platform, 1080×1920)
- Márgenes: arriba 250, abajo 510, derecha 180, izquierda 90 → área útil 810×1160 (x 90-900, y 250-1410).
- **Gancho** (0-3 s): franja de arriba del área útil, centrado en el área, mayúsculas, máx. 3 renglones de ~15 letras.
- **Subtítulos**: tercio de abajo del área útil (base en y = 1370), 1-3 palabras a la vez; la palabra que suena en amarillo.
- Nada fuera del área: ni texto ni logos.

## guion.json
```json
{
  "gancho": "¿Los murciélagos son *ciegos*?",
  "acento": "#FFD400",
  "subir": {
    "titulos": ["Por qué los murciélagos NO son ciegos", "La verdad sobre los murciélagos ciegos", "3 cosas que ven los murciélagos y tú no"],
    "descripcion": "2-3 líneas: el mito, la explicación real y una pregunta para comentar.",
    "hashtags": ["#mitos", "#sabiasque", "#animales"]
  },
  "fuentes": [{ "dato": "…", "url": "…" }]
}
```
- `escenas` las llena la fábrica con la transcripción (una por oración). No las toques salvo para corregir una palabra mal transcrita.
- **Gancho**: 3-7 palabras, se entiende solo, plantea el mito como pregunta o afirmación que choca («Tragar chicle NO dura 7 años»). `*palabra*` = en color.
  No repite literal la primera frase de la voz: la complementa (el ojo lee el gancho mientras el oído oye el mito).
- **Títulos** (3, para el QA): 20-70 letras, con promesa concreta: «Por qué…», «La verdad sobre…», número, «nunca», «secreto»… Nada poético.
- Datos del copy: solo lo que dice el video o lo verificado con 2 fuentes. Nada de promesas médicas.
- Sin cierres de «comenta X» (la marca no autorizó ninguno): la descripción cierra con una pregunta del tema.
