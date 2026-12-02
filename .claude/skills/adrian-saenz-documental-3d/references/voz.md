# La voz: que suene igual de principio a fin

Tú no oyes el audio. Esta hoja es para que, aun así, la locución no cambie de acento a mitad
de vídeo: cómo se pide la voz, cómo se comprueba y cómo se prueba antes de locutar un vídeo largo.

## Por qué la voz se pide por bloques

Una voz clonada vuelve a decidir el acento y la entonación **en cada petición**. Con una frase
por petición (así se hizo el primer piloto: 33 peticiones para dos minutos, algunas de tres
palabras) cada frase sale por su lado. Lo que oyó el dueño: «a veces suena castellano, a veces
andaluz, a veces un poco latino». Lo que midió después `acento.py` sobre esas 33 frases: de
fondo la voz distingue z y s (castellano), pero 2 de las 8 z/c se dijeron como s («comersiantes»,
«hasía»), 7 eses de final de sílaba no sonaron («loh pétaloh»), repartidas en 6 frases, y el
color de la s cambiaba 13 dB de unas frases a otras.

Con el párrafo entero delante, la voz mantiene el acento y entona como quien cuenta algo, no
como quien lee titulares. Por eso:

- **La unidad de petición es el bloque**: las tomas seguidas de un capítulo, hasta unas 1.100
  letras (`@voz bloque=900` lo cambia). Un bloque no cruza capítulos y no deja una frase suelta
  al final si puede repartirla.
- **Después se trocea solo**, al recoger: con el transcriptor se localiza el silencio entre toma
  y toma y se corta ahí, nunca en mitad de una palabra. Sigue habiendo un `voz/tNNN.mp3` por
  toma, con sus tiempos a la palabra: el resto del sistema no nota la diferencia.
- **Las pausas entre frases** se ponen al trocear. `[0.8]` deja esa pausa exacta. Sin marca se
  respeta la que hizo la voz (así no suenan todas iguales), con un mínimo: `@voz pausa_frase=0.45`.
  Cambiar una pausa sigue sin costar nada: se vuelve a cortar esa toma.
- **Cambiar una frase regenera su bloque** (unos 3 créditos), no solo la frase. Por eso el guion
  se repasa en `repaso.md` antes de locutar, no después.
- **Añadir una frase a un vídeo ya locutado sin tocar su voz**: `> texto | voz: aparte`. Esa toma
  va sola en su propio bloque y no cuenta al agrupar las demás, así que los bloques de alrededor
  conservan su huella y no se vuelven a pedir (un CTA, una despedida, un aviso). `plan.py
  produccion` pide solo esa toma. Las tomas de después cambian de número y la siguiente revisión
  las vuelve a medir (unos minutos con el transcriptor), pero su audio es el mismo. Para comprobar
  antes de mandar nada que solo sale lo nuevo, mira la tanda: una petición por toma `aparte`.

En `plan.txt`:

```
@voz tipo=element id=<voice_id>                       por bloques, una versión de cada uno (lo normal)
@voz tipo=element id=<voice_id> tomas=2               dos versiones de cada bloque: se miden y se queda la mejor
@voz tipo=element id=<voice_id> variante=elevenlabs_v4 estabilidad=0.75 parecido=0.8
                                                      otro motor (el que haya elegido el usuario en la cata)
@voz tipo=element id=<voice_id> por=frase             como antes: cada frase, una petición (solo para conservar un
                                                      proyecto ya locutado así o para retocar una frase suelta)
```

**Los motores** (catálogo de Higgsfield del 16-11-2026; `models_list` con `type: audio` da el de hoy):

- `variante=elevenlabs` (por defecto), `minimax`, `seed_speech`, `vibe_voice`, `cozy_voice`: son los
  motores del modelo `text2speech_v2`. No tienen más ajustes que la voz.
- `variante=elevenlabs_v4` (o `elevenlabs_v4_turbo`): es **otro modelo**, Eleven v4. Cada toma
  del bloque va como un turno con la misma voz, y tiene dos ajustes que importan para el acento:
  `estabilidad=` (0-1: cuanto más alta, menos cambia la voz de una frase a otra, a costa de
  expresividad; empieza en 0,7-0,8 si el problema es que el acento baila) y `parecido=` (0-1:
  cuánto se pega a la muestra clonada). El script los manda como `stability` y
  `similarity_boost`. Su precio por letra puede no ser el de `text2speech_v2`: mira el coste
  real de la primera petición antes de lanzar un vídeo largo.
- Las voces de Inworld que trae el catálogo, aunque hay cuatro en español, son «solo para
  juegos»: no valen para un vídeo de YouTube.

Lo que cuesta: 0,15 créditos por cada 50 letras empezadas de cada petición. Un bloque lleno
son 3,3 créditos; quince minutos de guion (unas 13.500 letras), unos 40. Con `tomas=2`, el doble.
Sale más barato que frase a frase, porque se redondea hacia arriba una vez por bloque y no una
vez por frase.

## Lo que puede pasar al recoger

`produccion.py recoger` lo dice en el campo `voz`:

- **`tomas_listas`**: las tomas que han salido de los bloques recogidos.
- **`bloques_a_repetir_partidos`**: entre dos tomas de ese bloque la voz no dejó un silencio
  donde cortar. No se corta a la fuerza: en la vuelta siguiente, `plan.py produccion` pide ese
  bloque partido en dos justo por ahí. No hay que hacer nada más.
- **`avisos`**: una pausa marcada (`[0.8]`) que no se pudo fijar porque la voz no paró entre
  esas dos frases. Se queda como la dijo. Si la pausa importa (un título, un giro), separa las
  dos frases en dos tomas.

Sin transcriptor los cortes se buscan casando la puntuación con los silencios: funciona, con
más riesgo de equivocarse de silencio en tomas con muchas comas. Para un vídeo largo, instala
el transcriptor (`preparar` con `--con-transcriptor`).

Para repetir un bloque que no convence: borra sus archivos de `voz/bloques/` (`b-<huella>-1.*`;
la huella de cada bloque y sus tomas están en `voz/bloques.json`) y vuelve a `plan.py produccion`.

## Comprobar el acento: `acento.py`

```bash
"$PY" "<SKILL_DIR>/scripts/acento.py" proyecto --proyecto "<PROYECTO>"
```

Mide tres cosas del castellano de España, palabra a palabra, usando las eses del propio locutor
como vara (no hay umbrales absolutos: vale para cualquier voz):

| Qué | Cómo se ve | Qué significa |
|---|---|---|
| **z/c frente a s** | `contraste_z_s_db`: cuántos dB más floja suena la z de «precio» que una s. En castellano, unos 10; por debajo de 5 no hay distinción | `seseo`: las palabras cuya z/c ha sonado con la fuerza de una s («hasía»). Acento andaluz o americano |
| **eses de final de sílaba** | `eses_caidas`: la s de «los», «pétalos», «mismo» que no ha sonado | La s aspirada («loh pétaloh»). Acento andaluz, canario o caribeño |
| **vocales estiradas** | `estiradas`: palabras con más de 0,38 s de voz por sílaba | Un tropiezo de la voz («de-e Mario») |

El campo `lectura` lo resume en una frase y `reparto` dice en qué tomas cae cada fallo: **si
los fallos se concentran en unas pocas tomas, esas son las que «suenan a otro sitio»**, y lo que
se repite es su bloque. El detalle queda en `voz/acento.json`. Necesita transcriptor.

Cómo usarlo:

- **Después de recoger la voz y antes de montar**, siempre. Es gratis y tarda un minuto.
- Una palabra suelta con seseo en un vídeo de quince minutos no es motivo para repetir nada; un
  bloque con tres o cuatro, sí. Con `tomas=2` la elección entre versiones ya usa esta medida.
- **No es un oído.** No mide la entonación, el timbre ni si el acento resulta «cerrado» o
  natural; y un fallo del transcriptor al colocar una palabra puede dar un falso aviso. Lo que
  avisa, se lo cuentas al usuario con la toma y el segundo («en el 0:41, "hacía" puede sonar
  "hasía"») para que lo escuche; no lo des por bueno ni por malo tú solo.

## La cata: que el usuario elija la voz de oído antes de locutar todo

Lo que la medida no ve (si el acento es demasiado marcado, si la voz suena a él) solo lo decide
quien escucha. Antes de locutar un vídeo largo, o cuando el usuario se queje de la voz:

```bash
"$PY" "<SKILL_DIR>/scripts/voz.py" cata --proyecto "<PROYECTO>" [--capitulo 1] [--variantes elevenlabs,elevenlabs_v4]
#   → voz/cata/tandas/cata-NN.json (una petición por archivo) y el coste. No manda nada.
#   mandar cada tanda con generate_audio_batch → jobs_wait → apuntar [{index, job_id, url}] en un json
"$PY" "<SKILL_DIR>/scripts/voz.py" cata-recoger --proyecto "<PROYECTO>" --resultados <ese json>
```

Locuta el capítulo del gancho de cuatro maneras: con cada motor (`elevenlabs` conserva más el
acento de la muestra; `elevenlabs_v4` lo suaviza), por bloque y frase a frase. Lo que ya esté
locutado en el proyecto no se vuelve a pedir. `cata-recoger` monta un audio por versión con
nombres que no dicen cuál es cuál (`voz/cata/cata-1.mp3` … `cata-4.mp3`; la clave, en
`voz/cata/cata.json`) y mide el acento de cada una.

Al usuario se le mandan los cuatro audios **sin decirle cuál es cuál** y se le pregunta cuál
suena mejor y si alguno cambia de acento. Lo que elija se apunta en `@voz` (`variante=`, y
`por=frase` solo si de verdad prefiere esa). Manda su oído, no la medida: si la medida dice
que una versión es más regular y él prefiere otra, se usa la suya.

Si solo quieres comparar los dos motores por bloque, manda las dos primeras tandas (son las
versiones por bloque) y recoge: las otras dos saldrán como pendientes.

## Un proyecto que ya estaba locutado frase a frase

Sigue funcionando tal cual: sus tomas se montan con las frases que ya tiene. Pero
`plan.py produccion` propondrá volver a locutarlo por bloques (`terminado` sale `false`
mientras haya bloques por pedir). Si se quiere conservar la voz que tiene, `@voz … por=frase`.
