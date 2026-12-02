# El contrato de una pieza 3D: `pieza(e, f0)`

Léelo antes de escribir el primer módulo `tresd/lib/p_<familia>.py`. Una **familia** es un tipo de gráfico del
vídeo (las cifras, las citas, los mapas, las frases); su módulo construye todos los planos de ese tipo, cada uno
con sus textos y sus tiempos. La familia solo construye **su pieza** y dice cómo quiere que se la mire: el
escenario, la luz, el atrezo, la cámara física y los viajes entre piezas los pone el compositor (`escena.py`).

**Contenido**: El contrato · El ejemplo mínimo · Lo que trae un encargo (`e`) · La caja de herramientas · Texturas
pintadas · Pantallas con el vídeo real · Rachas y revisitas · Cómo se prueba · Antes de dar una familia por hecha

## El contrato

```python
def pieza(e, f0=0):
    ...
    return {"raiz": raiz, "caja": ((x0, y0), (x1, y1)), "camara": camara, "llegada": 10, "despedida": 6}
```

- **Todo cuelga de UN vacío `raiz` en el origen** (los objetos y las luces propias de la pieza). La pieza mira a −Y.
  No se pone escenario, no se llama a `escenario.vestir`, no se crean cámaras ni se toca el render: eso no es de la
  pieza. Si necesita un objeto de atrezo como parte de sí misma (el teléfono, el sello), lo crea y lo cuelga de
  `raiz`. Por qué: el compositor mueve la estación entera por la superficie y la aparca cuando no le toca; lo que no
  cuelgue de la raíz se queda atrás.
- **El fotograma local f (de 1 a n = `e["fotogramas"]`) es el fotograma `f0 + f` de la escena.** Toda clave de
  animación va en `f0 + …`: `F = lambda t: seg(t, ini=1 + f0)` pasa los segundos del encargo a fotograma. Por qué:
  en una racha, la pieza no empieza en el fotograma 1 sino donde acaba la anterior.
- `caja`: la huella de la pieza sobre la superficie, en sus coordenadas (unidades de escena), con un par de
  centímetros de holgura. El compositor viste alrededor y deja libre el pasillo de la cámara.
- `camara`: una función `f_local → {"loc": (x, y, z), "mira": (x, y, z), "lente": mm, "foco": (x, y, z), "fstop":
  1.4}` en coordenadas de la pieza (opcional `"arriba": (x, y, z)` para los cenitales), o una lista de claves
  `[(f, loc, mira, lente, foco, fstop), …]`. Es la dirección de cámara de la pieza: travelling, giro, grúa, cambio de
  foco. El compositor la hornea fotograma a fotograma y le añade el pulso.
- `llegada`: cuántos fotogramas del principio puede pasarse la cámara LLEGANDO desde la pieza anterior (10 por
  defecto; menos si el primer dato entra muy pronto, más si hay tiempo). `despedida`: cuántos del final puede usar
  para IRSE hacia la siguiente (6 por defecto; solo cuando el último texto ya lleva 1,2 s en pantalla).
- Opcionales: `por_fotograma` (función de f local, para lo que no se puede animar con claves: vídeo en una pantalla,
  texto que se teclea), `base_kw` (parámetros para `escenario.base`, p. ej. `{"con_motas": False}`), `vestir` (False
  si la pieza ya llena el cuadro), `vestir_kw`, `con_base` (función que recibe lo que devuelve `escenario.base`, para
  retocar una luz en ese plano).
- Opcionales en el módulo: `MUESTRAS = 48` (calidad del render) y `COMPOSITOR = {…}` (parámetros de
  `comun.compositor`: halo, dispersión).

## El ejemplo mínimo

Es `tresd/lib/p_demo.py` (la copia `iniciar.py`): un aro y un texto que entra.

```python
import math
from comun import cm, entra, mat_letra, mat_letra_clave, pon_mat, prim, mat_metal, texto, vacio


def pieza(e, f0=0):
    n = int(e["fotogramas"])
    raiz = vacio("demo_" + e["id"])
    aro = prim('toro', "aro", loc=(0, cm(6), cm(9)), rot=(math.radians(90), 0, 0), R=cm(9), r=cm(0.5))
    aro.parent = raiz
    pon_mat(aro, mat_metal("aro_m", (0.6, 0.5, 0.1), (0.2, 0.4)))
    t = texto(e.get("texto", "demo"), tam=cm(5), fondo=cm(1.0), bisel_r=cm(0.05),
              mat=mat_letra_clave() if e.get("clave") else mat_letra(), loc=(0, cm(2), 0), rot=(math.radians(90), 0, 0))
    t.parent = raiz
    entra(t, f0 + 1 + int(e.get("entra_en", 8)), 'sube', 7)       # claves SIEMPRE en f0 + fotograma local

    def camara(f):                                                  # f local, de 1 a n
        u = (f - 1) / float(max(1, n - 1))
        return {"loc": (cm(14) - cm(26) * u, -cm(62) + cm(8) * u, cm(7) + cm(3) * u), "mira": (0, cm(2), cm(4)),
                "lente": 50, "foco": (0, cm(2), cm(3)), "fstop": 1.4}

    return {"raiz": raiz, "caja": ((-cm(24), -cm(6)), (cm(24), cm(12))), "camara": camara, "llegada": 10, "despedida": 6}
```

Una familia de verdad hace lo mismo con más oficio: lee los textos y los tiempos del encargo, elige entre varias
puestas en escena con `e["id"]` como semilla o con `e["idea"]`, y coloca su cámara para que el texto principal
quede de frente, en foco y grande. Ejemplos reales (de otro vídeo, para leer): `ejemplos/crackas-3d/lib/`:
`p_frase.py` (una familia que reparte por motivo a varios constructores), `tm_pantalla.py` y `tm_sello.py` (dos
motivos, uno por registro), `p_cita.py` (papel pintado con Pillow y rotulador que entra con la voz), `p_capitulo.py`
(un título), `p_hoja.py` (planos de vídeo real pasados a 3D).

## Lo que trae un encargo (`e`)

Lo escribe `encargos.py` a partir del montaje. Lo que más se usa:

| Campo | Qué es |
|---|---|
| `id`, `cap`, `familia`, `tipo` | `c03p013`, su capítulo, su familia y el tipo de plano del guion (G, C, O, M, A, T, D…; V si viene de `extras.json`) |
| `d`, `fotogramas`, `t` | Duración en segundos y en fotogramas; el segundo del vídeo en que entra |
| `linea`, `pos`, `params` | Su línea del plan, sus campos sin clave (en orden) y los que llevan clave (`{"t1": "…", "motivo": "…"}`) |
| `texto`, `luego`, `tachar`, `pie`, `numero`, `cabecera`, `fuente`, `etiqueta`, `sub`, `pre`… | Los textos que el montaje ya había separado, según el tipo |
| `cuando` | `{frase: segundo}`: cuándo se dice, dentro del plano, cada frase de entrada |
| `voz` | `[[palabra, segundo], …]`: TODO lo que el narrador dice mientras dura el plano. Si `cuando` no tiene la frase que hace falta (el «dieciséis», el «casi mil»), se busca aquí en vez de repartir a ojo |
| `tachar_t`, `teclas`, `pie_t`, `resalte_t`, `texto_t`, `palabras` | Tiempos sueltos que ya midió el montaje |
| `capas` | Lo que el montaje pone ENCIMA en 2D (`dice`, `rotulo`, `credito`, con su `pos`): no se repite y se le deja sitio |
| `archivo` | La foto real o la imagen del plano (pruebas reales, mapas) |
| `idea` | `{"motivo", "puesta"}` de `tresd/ideas.json`, si quien dirige la escribió para este plano |
| `extra`, `clip_original` | En un plano de vídeo real rehecho: lo que tiene que contar (`que`), lo que estaba mal y el clip que sustituye |
| `ambiente` | La luz de este plano (uno de `escenario.AMBIENTES`) |
| `sec` | Si va en una racha: `pos`, `de`, `ids`, y la familia `anterior` y `siguiente` |
| `anterior`, `siguiente` | El plano de antes y el de después en el montaje (tipo, clip, duración) |

Los textos se escriben tal cual vienen. Lo que no venga en el encargo no se inventa (`references/3d-mundo.md`, §2).

## La caja de herramientas (`tresd/lib/comun.py`)

Léela entera la primera vez: cada función tiene su cabecera. Por grupos:

- **Medidas y color**: `cm(x)`, `seg(t, ini)`, `hexa("#rrggbb")`, `PAL["acento"]` (la paleta del vídeo, por papeles),
  `letra("titular", 700)` (el archivo de una tipografía del vídeo), `FPS`.
- **Geometría**: `prim(tipo, …)` (cubo, plano, cilindro, esfera, ico, toro, cono, rejilla, círculo), `caja(nombre,
  tam, …, bisel_r)` (un bloque con los cantos biselados), `malla`, `de_bmesh`, `tubo(nombre, puntos, radio)` (un
  cable), `bisel`, `subdiv`, `suaviza`, `vacio`, `emparenta`, `pon_mat`.
- **Animación**: `clave(o, ruta, [(fotograma, valor), …])`, `interp`, `visible_desde(o, f)` (no existe hasta f),
  `entra(o, f, modo)` (entra con peso: `sube`, `aflora`, `cae`, `gira`, `luz`), `fcurvas(o)`.
- **Texto**: `texto(cadena, tam, fondo, bisel_r, mat, loc, rot)` (letras con cuerpo), `palabras(frase, tiempos, …)`
  (una frase que entra palabra a palabra con la voz; `/` parte el renglón y `*así*` marca la palabra clave), `ancho(o)`,
  `a_malla(o)`.
- **Materiales**: el constructor `NB` (nodos por nombre: `pon`, `ruido`, `rampa`, `rango`, `mezcla`, `relieve`…) y
  los hechos: `mat_simple`, `mat_emision`, `mat_letra`, `mat_letra_clave`, `mat_plastico`, `mat_metal`, `mat_goma`,
  `mat_vidrio`, `mat_mesa` (una superficie con uso), `mat_papel`, `mat_imagen`, `mat_pantalla` (imagen o vídeo que
  emite luz), `mat_volumen` + `bruma`.
- **Objetos de documental**: `hoja(nombre, ancho, alto, imagen)` (un papel sobre la superficie, con su rizo),
  `pantalla(nombre, ancho, alto, …)` (un panel con marco: devuelve la raíz y el cristal), `motas(…)` (polvo en el aire).
- **Luz y cámara**: `luz(tipo, nombre, loc, energia, color, tam, cono, objetivo)`; dentro de una pieza la cámara es
  la función del contrato, no un objeto (`camara`, `camara_viaje` y `temblor` son para guiones sueltos).
- **Texturas y encuadre**: `pinta("modulo.funcion", **datos)`, `pinta_datos(ruta)`, `encuadre_exacto(plano, lente)`.

Lo que falte se escribe en el módulo de la familia. Si varias familias lo necesitan, va a un módulo común del vídeo
(`tipo_util.py`, `papel.py`…), no a `comun.py`.

## Texturas pintadas (`tresd/pinta.py`)

Lo que es plano por naturaleza (un impreso, una etiqueta, la interfaz de una pantalla, un sello) se pinta en 2D con
Pillow y se pega en un objeto: sale más nítido y más barato que modelarlo. Blender no trae Pillow, así que
`comun.pinta("demo.hoja", texto=…)` lanza `tresd/pinta.py` con el Python de la skill, que llama a `hoja(**datos)` de
`tresd/pinta_demo.py` y devuelve la ruta del PNG (en `tresd/tex/`, con la huella de los datos: no se repinta).

- Cada familia escribe su `pinta_<modulo>.py`. `pinta.py` da la paleta (`PALETA`), las tipografías del vídeo
  (`fuente("titular", tam)`), `parte_lineas`, `lienzo` y `barras` (renglones de «texto que no conocemos»).
- Si la función devuelve `(imagen, datos)`, los datos (dónde ha caído cada renglón) se leen con `pinta_datos(ruta)`
  para colocar encima lo que entra con la voz.
- **Lo que entra con la voz no se pinta «ya puesto»**: va en una capa aparte (otro PNG, o un canal que diga cuándo
  aparece cada trozo) y la pieza lo descubre en su fotograma.

## Pantallas con el vídeo real (`tresd/lib/transiciones.py`)

Una pantalla del escenario puede enseñar un clip del propio vídeo EN MARCHA, y una foto impresa, un fotograma suyo:

```python
import transiciones as tr
por_f = tr.pantalla_con_clip(cristal, "k27.3", ini=f0 + 1, fin=f0 + n, ancho_px=1920)   # el plano 3 del clip k27
foto = tr.foto_de_clip("k13.3", ancho_cm=15, loc=(1, 0, 0))
return {..., "por_fotograma": tr.junta(por_f, f0=f0)}
```

Los enlaces exactos con el metraje (el plano 3D sale del último fotograma del clip anterior o entra en el primero
del siguiente) **no los programa la familia**: los pone el compositor a partir de `tresd/enlaces.json`
(`references/3d-render.md`, paso 7). La familia solo tiene que dejarles sitio con `llegada` y `despedida`.

## Rachas y revisitas

Cuando dos o más planos 3D van seguidos en el montaje, se ruedan como UNA toma: cada plano es una estación sobre la
superficie y la cámara llega a la siguiente en un barrido de medio segundo con desenfoque de movimiento, cambiando
de luz por el camino. Para que salga bien:

- La cámara de la pieza **empieza y acaba con intención**: los primeros fotogramas son una llegada (viene de lejos,
  frena y asienta) y los últimos una salida (ya está acelerando hacia donde se va). Nada de arrancar clavado.
- La pieza se ve bien **desde lejos y de lado**: durante el barrido se la ve llegar. Que tenga silueta y un punto de
  luz propio que la anuncie.
- Nada de fondos propios enormes (paredes, suelos) colgados de la pieza: el suelo y el fondo son del escenario.
- Dos visitas a lo mismo (plano y contraplano de dos fotos que ya están en la superficie): la familia puede
  implementar `revisita(e, f0, info_anterior)`, que no construye nada nuevo y devuelve `{"revisita": True, "camara":
  …}` con otra cámara sobre la pieza que ya existe (y, si hace falta, un rótulo nuevo colgado de la misma raíz). Para
  que el compositor la reconozca, la pieza devuelve además `"fotos": {nombre: …}` con lo que tiene puesto y el módulo
  define `_nombre(archivo)`. Está hecho en el `p_foto.py` del vídeo de ejemplo; mira `escena.monta` antes de usarlo.

## Cómo se prueba

`T3` es `<SKILL_DIR>/scripts/tresd`. Varias pruebas en una orden, no una orden por fotograma (Blender tarda en
arrancar):

```bash
"$PY" "$T3/rb.py" --proyecto "<PROYECTO>" -- --id c01p013 --stills 1,90,186 --pct 50      # → tresd/pruebas/c01p013_f0090.jpg
"$PY" "$T3/expo.py" "<PROYECTO>/tresd/pruebas/c01p013_f0090.jpg"                          # exposición y color
"$PY" "$T3/rb.py" --proyecto "<PROYECTO>" -- --id c01p013 --anim --jpg --pct 35 --paso 4 --carpeta pruebas/c01p013_mov
"$PY" "$T3/hoja.py" "<PROYECTO>/tresd/pruebas/c01p013_mov" --cols 5 -o "<PROYECTO>/tresd/pruebas/c01p013_hoja.jpg"   # el movimiento
"$PY" "$T3/rb.py" --proyecto "<PROYECTO>" -- --id c01p013 --stills 1,90,186 --pct 100 --marca _full
"$PY" "$T3/recortes.py" "<PROYECTO>/tresd/pruebas/c01p013_full_f0090.jpg"                 # a tamaño real, por recortes
"$PY" "$T3/rb.py" --proyecto "<PROYECTO>" -- --id c01p013 --sec --anim --jpg --pct 35 --paso 3 --carpeta pruebas/sec_c01p013_mov   # su racha
"$PY" "$T3/ensayo.py" --proyecto "<PROYECTO>" --ids c01p013                               # monta sin renderizar: errores y avisos
```

`--amb <ambiente>` prueba otra luz; `--marca _v2` añade un sufijo a las pruebas para comparar versiones. La racha
(`--sec`) solo se monta cuando TODAS sus familias tienen ya su `pieza()`. **No se lanza aquí el render final** (un
`--anim` a tamaño completo): lo lanza la cola cuando la familia está aprobada.

## Antes de dar una familia por hecha

1. Se ha probado **cada** encargo de la familia (al menos un fotograma de cada uno), no solo el primero.
2. Cada texto es del encargo, entra en su segundo, se lee (tamaño, foco, de frente) y aguanta 1,2 s.
3. `expo.py` no marca nada en los fotogramas buenos, o se sabe por qué.
4. El movimiento se ha visto en una hoja de contactos: la cámara llega, hace algo con motivo y se va.
5. Tres fotogramas de cada plano (primero, central, último) vistos **a tamaño real y por recortes**: ningún objeto
   cortado, cruzado, duplicado o flotando; nada raro en las esquinas ni en el fondo.
6. Ningún plano repite la puesta en escena del anterior de su familia; ningún recurso pasa de tres o cuatro usos.
7. Se respeta el sitio de las capas 2D (`e["capas"]`).
8. El tiempo por fotograma cabe en el presupuesto (lo dice el registro: `[anim] … s/fotograma`).
