# Producción con Higgsfield

> **Ya no es el proveedor de serie.** Desde diciembre de 2026 la skill genera con ComfyUI y ElevenLabs
> (`references/comfy.md`). Esta hoja vale solo para proyectos con `@modelos proveedor=higgsfield` en `plan.txt`.

Todo lo que se genera (voz, imágenes, clips) sale del conector de Higgsfield en Claude. Los
prompts y las peticiones **ya vienen escritos** por `plan.py produccion`: quien opera (tú o un
subagente) solo manda, espera y recoge. Este trabajo es mecánico; no añadas prompts tuyos.

## Lo que cuesta (créditos, comprobado el 16-11-2026)

| Qué | Modelo | Coste |
|---|---|---|
| Ficha de personaje, lugar o foto (16:9, 1.5k) | `seedream_5_5` | 2,5 |
| Textura de superficie (`@textura`; 1:1, se repite sin costuras) | `seedream_5_5` | 2,5 |
| Ilustración para una pieza (`@ilustracion`; una figura aislada sobre blanco o negro) | `seedream_5_5` | 2,5 |
| Clip de vídeo, 2K, con sonido ambiente | `minimax_h3` | 2 por segundo (un clip de 10 s, con los planos que quepan: 20) |
| Voz | `text2speech_v2` / `elevenlabs` | 0,15 por cada 50 letras empezadas de cada petición; una petición es un bloque de varias tomas, hasta 1.100 letras: 3,3 créditos (15 minutos de guion: unos 40) |

`plan.py revisar` y `plan.py produccion` dan el coste exacto de lo que falta. Antes de empezar,
`balance`: apunta créditos y plan. Al terminar, la diferencia es lo que costó.

Orientación para un vídeo de 15 minutos (unos 230 planos, la mitad del tiempo en vídeo): 40 de voz
+ 20 texturas, fichas y lugares (50) + 30 fotos (75) + 40-45 clips de 10 s (800-900) ≈ **1.000-1.100
créditos**. El vídeo es casi todo el gasto, y es donde no se ahorra: es lo que da vida al documental.

Medido en un vídeo real (`ejemplos/tulipanes/`, 17-11-2026): 12 minutos y medio, 41 clips, 25
pruebas reales de Commons (gratis) y voz Eleven v4 por bloques: **664 créditos**, y `plan.py
revisar` había estimado 665. Las pruebas reales abaratan: cada cuadro o documento de verdad es un
plano que no se genera.

## El ciclo

```bash
"$PY" "<SKILL_DIR>/scripts/plan.py" produccion --proyecto "<PROYECTO>" [--lote 1]
```

Devuelve las **tandas** que se pueden mandar ya (`higgsfield/tandas/voz-01.json`,
`imagenes-01.json`, `video-01.json`…), lo que cuestan, y cuántas piezas esperan a que existan
sus referencias. Cada archivo:

```json
{"herramienta": "generate_image_batch", "requests": [{"index": 14, "params": {…}}, …]}
```

Para cada tanda:

0. **Cada tanda se manda una sola vez.** Si una llamada falla a medias o no sabes si llegó, no
   la repitas a ciegas: mira antes qué trabajos existen (`show_generations` o el `job_id` que
   tengas). Mandar dos veces la misma tanda es pagarla dos veces.
1. Llama a la `herramienta` indicada pasando **`requests` tal cual** (y un `context` de una
   frase, sin datos personales). Devuelve un `job_id` por `index`. **Apúntalos en un archivo en
   cuanto lleguen** (`higgsfield/tandas/enviado-<tanda>.json`: `[{index, job_id}]`), antes de
   esperar: si la sesión se corta mientras Higgsfield trabaja, con ese archivo se recoge lo hecho
   sin volver a pagarlo.
2. Espera con `jobs_wait` (grupos de hasta 12 `{index, job_id}`; cada llamada espera 15 s; si
   `all_terminal` es falso, vuelve a llamar). Una imagen tarda 30-60 s; una voz, segundos; un
   clip, de 3 a 30 minutos.
3. Apunta los terminados en un JSON (por ejemplo `higgsfield/tandas/resultados.json`):
   `[{"index": 14, "job_id": "…", "url": "https://…"}, …]`. Solo los `completed`.
4. Recoge:
   ```bash
   "$PY" "<SKILL_DIR>/scripts/produccion.py" recoger --proyecto "<PROYECTO>" --resultados "<ese json>"
   ```
   Baja cada archivo a su sitio con su nombre, guarda los `job_id` de fichas y lugares (son las
   referencias de lo siguiente) y, con los clips, encuentra los cortes y apunta qué plano del
   guion es cada trozo.

Y otra vez `plan.py produccion`, hasta que devuelva `"terminado": true`. Las imágenes, el vídeo
y la voz van por colas distintas: puedes tener una tanda de cada tipo en marcha a la vez.

**Orden**: primera vuelta, voz + texturas + fichas + lugares. Segunda, fotos + clips. Lo que
falle o falte vuelve a salir solo en la vuelta siguiente.

Todos los prompts llevan delante el `@look` del vídeo (la frase que escribió el director para
este tema): por eso un mismo plano sale como pintura clásica en un vídeo y como foto nocturna
de 2020 en otro. No lo cambies al mandar.

## El ritmo de la cuenta

- Plan `free`: **un trabajo de imagen, uno de vídeo y uno o dos de voz a la vez**. Usa
  `--lote 1` (una petición por tanda, cada una en su llamada) o, si mandas más, lo que vuelva
  con `429 rate_limit_reached` o `submission_failed` se reenvía cuando acabe lo anterior. En la
  práctica: la voz, una petición por llamada (cada petición es un **bloque** de varias tomas;
  un vídeo de dos minutos son dos o tres), de dos en dos como mucho; las imágenes, la
  siguiente cuando `jobs_wait` da la anterior por terminada (30-60 s). Al recoger, cada bloque
  se trocea solo en sus tomas, cortando en los silencios, y se ponen las pausas entre frases.
- Planes de pago: lotes de 12. Con el plan `ultra` entran 12 clips a la vez y 34 clips de 10 s
  tardaron unos 20 minutos en total; las imágenes, uno o dos minutos por tanda.
- Para un vídeo largo, el ciclo entero lo hace bien un **subagente barato** (`sonnet`): dale la
  ruta del proyecto, esta hoja y estas reglas (cada tanda una vez; los `job_id`, apuntados antes de
  esperar; una línea de resumen por vuelta), y tú sigues con el montaje mientras tanto.
- Si una llamada responde `Requires basic/plus plan or higher`, ese modelo no entra en su plan:
  usa los de serie. Si la cuenta tiene mejores modelos y el usuario quiere usarlos, se cambian
  en `plan.txt` con `@modelos video=<id> resolucion_video=<valor>` (mira antes sus parámetros
  con `models_explore`): los prompts de varios planos con `HARD CUT` están probados con
  `minimax_h3`; con otro modelo, prueba primero un solo clip.
- Si aparece `unlim_choice` (la cuenta tiene generaciones ilimitadas de prueba), pregunta al
  usuario antes de gastar nada de un tipo o de otro.

## Elegir la voz: nativa del idioma del vídeo

**Las voces de serie de Higgsfield (`preset`) son todas nativas en inglés** (comprobado el
16-11-2026: sus muestras están en inglés). Leen español, pero con acento americano y seseo: en
un vídeo en castellano se nota desde la primera frase. La prueba que lo midió: en «cinco
cervezas en Zaragoza», una voz castellana dice la z/c unos 12 dB más suave que la s; las de
serie las dicen igual.

En castellano de España (el idioma por defecto), la voz tiene que ser una **clonada**
(`voice_type: element`) a partir de alguien que hable castellano:

1. `list_voices`: si el usuario ya tiene una voz suya (las `element` salen las primeras), es la
   mejor opción. Pregúntale si quiere narrar con ella.
2. Si no, que grabe o aporte 30-60 segundos de una voz castellana limpia (la suya, o la de un
   locutor que le dé permiso) y créala con `create_voice`. Nunca clones la voz de nadie sin su
   permiso ni la de una persona conocida.
3. Motor: `text2speech_v2` con `variant: elevenlabs` (es el que conserva el acento de la
   muestra; con `elevenlabs_v4` la misma voz sale más neutra). Es el de serie de la skill;
   `@voz variante=elevenlabs_v4` lo cambia por Eleven v4, que es otro modelo y tiene ajuste de
   estabilidad (`estabilidad=0.75`: la voz cambia menos de una frase a otra; ver
   `references/voz.md`). Cuál suena mejor con una voz concreta lo decide el usuario de oído,
   en una cata (abajo).

En otros idiomas, igual: una voz nativa de ese idioma. En inglés sí valen las de serie
(`list_voices` da su `preview_url`: pásale tres al usuario para que elija).

La voz va en `plan.txt` (`@voz tipo=element id=…`) **antes** de generar nada: cambiarla
después obliga a regenerar todas las tomas.

## La voz, por bloques y comprobada (`references/voz.md`)

Una voz clonada vuelve a decidir el acento en cada petición: locutada frase a frase, cambia de
acento de una frase a otra (medido en el primer piloto). Por eso **cada petición de voz es un
bloque de varias tomas seguidas** (hasta 1.100 letras, sin cruzar capítulos) y, al recoger, se
trocea solo en sus tomas. Tú no haces nada distinto: mandas las tandas de voz y recoges. Tres
cosas que sí son tuyas:

1. **La cata, antes de un vídeo largo** (o si el usuario se queja de la voz): `voz.py cata`
   deja las peticiones para locutar el gancho con los dos motores, por bloque y por frase;
   `voz.py cata-recoger` monta cuatro audios sin nombre delator (`voz/cata/cata-1.mp3`…) y el
   usuario elige de oído. Unos 10 créditos; 6 si solo se comparan los dos motores por bloque.
2. **Después de recoger la voz, `acento.py proyecto`**: mide si alguna z/c ha sonado como s,
   si se ha caído alguna s de final de sílaba y si hay vocales estiradas, y en qué tomas. Si
   los fallos se juntan en un bloque, se repite ese bloque (se borran sus archivos de
   `voz/bloques/` y sale solo en la vuelta siguiente). No sustituye al oído del usuario.
3. **Lo que diga `recoger` en el campo `voz`**: un bloque sin silencio entre dos tomas se pide
   de nuevo partido (solo, en la vuelta siguiente); una pausa `[0.8]` que no se pudo fijar se
   arregla separando esas dos frases en dos tomas.

`@voz … tomas=2` pide dos versiones de cada bloque y se queda con la mejor medida (el doble de
créditos de voz: para vídeos que se van a publicar). `@voz … por=frase` vuelve a una petición
por frase: solo para conservar un proyecto ya locutado así.

## Revisar lo que llega

- **Fichas y lugares** (`higgsfield/imagenes/ficha-*.png`, `lugar-*.png`): míralas antes de la
  segunda vuelta. Son la referencia de todo: si un personaje no convence, cambia su descripción
  en `plan.txt`, borra su imagen y su línea de `higgsfield/registro.json`, y vuelve a producir.
- **Clips** (`higgsfield/clips/hoja-N.jpg`: una fila por clip, una casilla por plano con su
  nombre `k03.2`): personajes como en sus fichas, nadie hablando, nada de texto. `recoger`
  avisa de los clips que traen menos cortes de los pedidos (los planos que faltan se piden
  solos en la vuelta siguiente) o más.
- **Fotos**: en la hoja del montaje (`montaje/hojas/`).
- Un plano que no vale: bórralo de `higgsfield/produccion.json` (clips) o borra la imagen
  (fotos) y vuelve a producir. **Una repetición por pieza**; si sigue mal, cambia su descripción
  en `plan.txt` (cambia su clave y se pide de nuevo) o sustitúyelo por otro plano ya hecho.

## Imágenes del usuario como referencia

Si el usuario aporta la foto real de un lugar o un producto y quiere que salga: guárdala en
`archivo/` y úsala como `A @archivo/foto.jpg` (sale tal cual, enmarcada). Para usarla de
referencia de un lugar generado: súbela con `media_upload` → `higgsfield.py subir` →
`media_confirm`, y apunta su `media_id` como `job_id` de `lugar-<id>` en
`higgsfield/registro.json`, con la imagen copiada a `higgsfield/imagenes/lugar-<id>.png`.
No generes personas reales reconocibles a partir de su foto.

## Errores frecuentes

| Qué dice | Qué es | Qué hacer |
|---|---|---|
| `429 rate_limit_reached` / `submission_failed` | Ya hay un trabajo de ese tipo en marcha | Espera a que termine y reenvía solo esos `index` |
| `Requires basic/plus plan or higher` | Ese modelo no entra en su plan | Los de serie (`minimax_h3`, `seedream_5_5`) |
| `nsfw` | Falso positivo del filtro (frecuente) | Reenvía igual una vez; si repite, cambia en `plan.txt` la palabra que lo dispara (armas, sangre, "child"…) |
| `failed` | Fallo del modelo | Reenvía una vez; si repite, simplifica la descripción |
| `failed` («Something went wrong») en un clip de 4 s | `minimax_h3` falla con las peticiones de 4 s justos (comprobado el 17-11-2026: los dos únicos clips de 4 s de un vídeo fallaron tres veces cada uno y salieron a la primera a 5 s) | `plan.py` ya no pide clips de menos de 5 s; en un proyecto anterior, ` \| dura: 5` en ese plano |
| Sin créditos | `balance` a 0 | Para y avisa (`usuario.md`); lo hecho se conserva y al recargar se sigue |
| Un clip con menos cortes | El modelo unió planos | Nada: `recoger` pide los que faltan en un clip más corto |
| Un personaje distinto a su ficha | La referencia no pesó | Repite ese clip una vez; si sigue, describe en el plano su rasgo más visible |
| Tiempo de espera agotado al mandar | No se sabe si entró | No reenvíes a ciegas: mira con `jobs_wait` los `job_id` devueltos |
