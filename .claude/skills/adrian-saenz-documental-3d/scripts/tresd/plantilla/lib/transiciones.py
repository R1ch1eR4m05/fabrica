"""Pantallas con vídeo vivo y transiciones exactas entre el 3D y los clips reales («entrar en la pantalla», «salir de la foto»).

    from transiciones import (plano_de_clip, fotograma_de_clip, pantalla_con_clip, foto_de_clip, imagen_exacta,
                              ENTRAR_EN_PANTALLA, SALIR_DE_PANTALLA, junta, funde_extremo)

DENTRO DE BLENDER (un módulo p_*.py o un guion de plano)
    por_f = pantalla_con_clip(cristal, "k01.3")              # el cristal de una pantalla del escenario o de comun.pantalla
    foto = foto_de_clip("k13.3", ancho_cm=15, loc=(1, 0, 0))  # una foto impresa (comun.hoja) con ese fotograma
    cam = SALIR_DE_PANTALLA(cristal, 1, 30, hasta=((0, -6, 2), (0, 0, 0.5)))    # el fotograma 1 ES la imagen del clip
    cam = ENTRAR_EN_PANTALLA(cristal2, 40, 72, cam=cam)                         # el fotograma 72 ES la imagen del clip
    termina("plano", junta(por_f, por_f2))

DENTRO DE UNA PIEZA (`pieza(e, f0)`: la cámara es una función de fotograma local y la hornea el compositor)
    por_f = pantalla_con_clip(cristal, "k27.3", ini=f0 + 1, fin=f0 + n, ancho_px=1920)
    camara = CAMARA_ENTRA(mi_camara, cristal, fin=n, n=24, f0=f0, raiz=raiz)   # los últimos 24 fotogramas entran en el cristal
    camara = CAMARA_SALE(mi_camara, cristal, ini=1, n=24, f0=f0, raiz=raiz)    # los primeros 24 salen de él
    pose_final(cristal, lente=50, raiz=raiz)                                    # la pose que llena el cuadro, a secas
    return {"raiz": raiz, "caja": …, "camara": camara, "por_fotograma": junta(por_f, f0=f0)}
  Ninguna de estas funciones monta escenario, luces ni atrezo: valen en cualquier ambiente.
  Ojo con el compositor: añade un pulso de 0,2 mm a la cámara (en una foto de 15 cm son 3-4 px) y abre el obturador
  hacia delante. Las poses de los tramos exactos llevan `"exacto"` (0-1) para que el compositor pueda apagar el pulso
  ahí; mientras no lo haga, el fotograma del corte lo deja idéntico `funde_extremo`.

FUERA DE BLENDER (Python del sistema, con Pillow y numpy)
    "$PY" <PROYECTO>/tresd/lib/transiciones.py funde <PROYECTO>/tresd/renders/c01p010 [imagen.jpg] --donde final --n 4
    "$PY" <PROYECTO>/tresd/lib/transiciones.py compara render.jpg k01.1@2.958 -o lado.jpg

Cómo se consigue que el corte no se note
- GEOMETRÍA: la cámara acaba (o empieza) de frente al cristal, con la imagen 16:9 llenando el cuadro justo. La imagen
  vive en una «región» del cristal (todo él si es 16:9; una franja 16:9 girada si es un móvil vertical; la parte sin
  borde si es una foto): la guarda `pantalla_con_clip` / `foto_de_clip` en el objeto y la leen las transiciones.
- COLOR: el render pasa por AgX, por su «look» de contraste y por el hombro del compositor. Aquí se deshacen los tres
  (la textura se carga en el espacio «AgX Base sRGB», que es la vista inversa, y unos nodos deshacen el look y el
  hombro), así que la pantalla sale en el render con los mismos valores que el clip. Lo que quede (el halo, la
  dispersión de la lente, lo que pasa de 0,9 de blanco) lo iguala `funde_extremo`.
- Los clips no llevan etiqueta de color: el montaje (HyperFrames) los lee como BT.709 y aquí se extraen igual.
- MOVIMIENTO: el vídeo de la pantalla sigue corriendo durante la transición; `por_f.tiempo(f)` dice qué segundo del clip
  enseña en el fotograma f, para cortar al clip real en el fotograma siguiente.
"""
import json
import math
import os
import re
import subprocess
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
TRESD = os.path.dirname(AQUI)
PROY = os.path.dirname(TRESD)
TEX = os.path.join(TRESD, "tex")
CLIPS = os.path.join(PROY, "higgsfield", "clips")
FFMPEG = os.environ.get("FFMPEG", "ffmpeg")
ASPECTO = 16.0 / 9.0

try:                                    # dentro de Blender
    import bpy
    from mathutils import Matrix, Vector
    if AQUI not in sys.path:
        sys.path.insert(0, AQUI)
    import comun
    from comun import NB, fcurvas, pon_mat
except ImportError:                     # con el Python del sistema: solo clips, funde_extremo y compara
    bpy = None

# ───────────────────────────── los clips ─────────────────────────────

_INDICE = None


def _indice():
    global _INDICE
    if _INDICE is None:
        with open(os.path.join(CLIPS, "clips.json"), encoding="utf-8") as fh:
            _INDICE = json.load(fh)
    return _INDICE


def _parte_ref(ref):
    """'k01.3' → ('k01', 3) · 'k01' → ('k01', None) · 'x-c01p013.1' → ('x-c01p013', 1)."""
    ref = str(ref)
    nombre, punto, num = ref.rpartition(".")
    if punto and num.isdigit() and nombre in _indice():
        return nombre, int(num)
    return ref, None


def plano_de_clip(ref):
    """«k01.3» → (ruta_del_mp4, entrada, salida) en segundos, leyendo higgsfield/clips/clips.json. «k01» a secas es el
    clip entero. `salida` es el final del plano: su último fotograma es el de `salida - 1/fps`."""
    nombre, num = _parte_ref(ref)
    c = _indice().get(nombre)
    if c is None:
        raise KeyError(f"no hay ningún clip «{nombre}» en clips.json")
    ruta = os.path.join(CLIPS, nombre + ".mp4")
    if not os.path.exists(ruta):
        ruta = c["archivo"]
    if num is None:
        return ruta, 0.0, float(c["duracion"])
    p = next((x for x in c["planos"] if x["n"] == num), None)
    if p is None:
        raise KeyError(f"el clip {nombre} no tiene plano {num}")
    return ruta, float(p["entrada"]), float(p["salida"])


def fps_de_clip(ref):
    nombre, _ = _parte_ref(ref)
    c = _indice().get(nombre)
    return float(c["fps"]) if c else 24.0


def _ffmpeg(args, crudo=False):
    r = subprocess.run([FFMPEG, "-hide_banner", "-loglevel", "error", "-y"] + args, capture_output=True)
    if r.returncode != 0:
        raise RuntimeError("ffmpeg falló: " + r.stderr.decode("utf-8", "replace")[-800:])
    return r.stdout if crudo else None


def _a_rgb(ancho, alto, filtro="lanczos"):
    """El paso a RGB con la misma matriz que usa el montaje para estos clips sin etiqueta (BT.709, rango de vídeo)."""
    return (f"scale={ancho}:{alto}:flags={filtro}+accurate_rnd+full_chroma_int:in_color_matrix=bt709:in_range=tv,format=gbrp")


def _resuelve(ref_o_ruta, t):
    """→ (ruta, nombre_corto, fps, índice de fotograma empezando en 0)."""
    s = str(ref_o_ruta)
    if os.path.exists(s) and os.path.splitext(s)[1].lower() in (".mp4", ".mov", ".mkv", ".webm"):
        ruta, nombre, fps, ent, sal = s, os.path.splitext(os.path.basename(s))[0], 24.0, 0.0, None
        try:
            out = subprocess.run([FFMPEG.replace("ffmpeg", "ffprobe"), "-v", "error", "-select_streams", "v:0", "-show_entries",
                                  "stream=r_frame_rate", "-of", "csv=p=0", s], capture_output=True, text=True).stdout.strip()
            a, _, b = out.partition("/")
            fps = float(a) / float(b or 1)
        except Exception:
            pass
    else:
        ruta, ent, sal = plano_de_clip(s)
        nombre, fps = _parte_ref(s)[0], fps_de_clip(s)
    if t is None or t == "entrada":
        t = ent
    elif t == "salida":
        t = (sal if sal is not None else 0.0) - 1.0 / fps
    return ruta, nombre, fps, max(0, int(round(float(t) * fps)))


def fotograma_de_clip(ref_o_ruta, t=None, ancho=1920, borde=0.0, color_borde="0xe6e4de"):
    """El fotograma de un clip en el segundo `t` (segundos del archivo, como `entrada` y `salida`; None o "entrada" = el
    primero del plano; "salida" = el último), como JPG en tresd/tex/. Devuelve la ruta.
    `ancho`: píxeles (1920 por defecto, 16:9). `borde`: fracción del ancho que se añade alrededor como margen de papel
    (para una foto impresa)."""
    ruta, nombre, fps, n = _resuelve(ref_o_ruta, t)
    ancho = int(ancho) // 2 * 2
    alto = int(round(ancho / ASPECTO)) // 2 * 2
    os.makedirs(TEX, exist_ok=True)
    m = int(round(ancho * borde)) // 2 * 2
    destino = os.path.join(TEX, f"clip_{nombre}_{n:04d}_w{ancho}" + (f"_b{m}" if m else "") + ".jpg")
    if not os.path.exists(destino):
        vf = f"select=eq(n\\,{n})," + _a_rgb(ancho, alto)
        if m:
            vf += f",pad={ancho + 2 * m}:{alto + 2 * m}:{m}:{m}:color={color_borde}"
        _ffmpeg(["-i", ruta, "-vf", vf, "-frames:v", "1", "-q:v", "1", "-qmin", "1", destino])
        if not os.path.exists(destino):
            raise RuntimeError(f"{nombre} no tiene fotograma {n} (segundo {n / fps:.3f})")
    return destino


def secuencia_de_clip(ref, desde=None, hasta=None, ancho=1280):
    """Extrae a JPG los fotogramas [desde, hasta] (índices desde 0; por defecto, el plano entero) de un clip. Los archivos
    se numeran con el número de fotograma del clip empezando en 1 (0001.jpg es el primero del ARCHIVO), así una secuencia
    de Blender y el vídeo original se direccionan igual. Devuelve (carpeta, primero, último) con esos números (desde 1)."""
    ruta, ent, sal = plano_de_clip(ref)
    nombre, fps = _parte_ref(ref)[0], fps_de_clip(ref)
    a = int(round(ent * fps)) if desde is None else int(desde)
    b = int(round(sal * fps)) - 1 if hasta is None else int(hasta)
    ancho = int(ancho) // 2 * 2
    alto = int(round(ancho / ASPECTO)) // 2 * 2
    carpeta = os.path.join(TEX, f"seq_{nombre}_w{ancho}")
    os.makedirs(carpeta, exist_ok=True)
    faltan = [i for i in range(a, b + 1) if not os.path.exists(os.path.join(carpeta, f"{i + 1:04d}.jpg"))]
    if faltan:
        x, y = faltan[0], faltan[-1]
        _ffmpeg(["-i", ruta, "-vf", f"select=between(n\\,{x}\\,{y})," + _a_rgb(ancho, alto), "-fps_mode", "passthrough",
                 "-start_number", str(x + 1), "-q:v", "2", os.path.join(carpeta, "%04d.jpg")])
        while b > a and not os.path.exists(os.path.join(carpeta, f"{b + 1:04d}.jpg")):
            b -= 1                      # el clip acababa antes de lo que decía clips.json
    return carpeta, a + 1, b + 1


def _lin(v):
    v /= 255.0
    return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4


def medias_de_clip(ref, desde=None, hasta=None):
    """El color medio (lineal) de cada fotograma [desde, hasta] de un clip: con eso la luz que una pantalla echa sobre la
    mesa sigue al vídeo. Devuelve {número_de_fotograma_desde_1: (r, g, b)}. Se guarda en tresd/tex/."""
    ruta, ent, sal = plano_de_clip(ref)
    nombre, fps = _parte_ref(ref)[0], fps_de_clip(ref)
    a = int(round(ent * fps)) if desde is None else int(desde)
    b = int(round(sal * fps)) - 1 if hasta is None else int(hasta)
    os.makedirs(TEX, exist_ok=True)
    cache = os.path.join(TEX, f"medias_{nombre}.json")
    datos = {}
    if os.path.exists(cache):
        try:
            with open(cache, encoding="utf-8") as fh:
                datos = json.load(fh)
        except Exception:
            datos = {}
    faltan = [i for i in range(a, b + 1) if str(i + 1) not in datos]
    if faltan:
        x, y = faltan[0], faltan[-1]
        crudo = _ffmpeg(["-i", ruta, "-vf", f"select=between(n\\,{x}\\,{y})," + _a_rgb(16, 9, "area").replace("gbrp", "rgb24"),
                         "-fps_mode", "passthrough", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], crudo=True)
        paso = 16 * 9 * 3
        for k in range(len(crudo) // paso):
            px = crudo[k * paso:(k + 1) * paso]
            datos[str(x + k + 1)] = [round(sum(_lin(px[i]) for i in range(c, paso, 3)) / (16 * 9), 5) for c in range(3)]
        with open(cache, "w", encoding="utf-8") as fh:
            json.dump(datos, fh)
    return {i + 1: tuple(datos[str(i + 1)]) for i in range(a, b + 1) if str(i + 1) in datos}


# ───────────────────────────── la región de la imagen en un cristal ─────────────────────────────


def _caja_local(o):
    bpy.context.view_layer.update()
    xs = [v[0] for v in o.bound_box]
    ys = [v[1] for v in o.bound_box]
    return min(xs), max(xs), min(ys), max(ys)


def _ejes_mundo(o):
    mw = o.matrix_world
    m3 = mw.to_3x3()
    ex, ey = m3 @ Vector((1, 0, 0)), m3 @ Vector((0, 1, 0))
    return mw, ex, ey


def prepara_region(cristal, ajuste="contiene", giro=None, margen=0.0, alza=0.0):
    """Decide dónde vive la imagen 16:9 dentro de un cristal o una hoja (un plano en su XY local con UV 0-1) y lo apunta
    en el objeto. `giro` (0, 90, 180, 270): cuánto está girada la imagen respecto al X local; None = el que la deja
    derecha (arriba = +Z si el cristal está de pie, +Y si está tumbado). `ajuste`: «contiene» (la imagen entera, con
    franjas negras si el cristal no es 16:9) o «cubre» (llena el cristal, recortando). `margen`: borde de papel a cada
    lado, como fracción del ancho de la imagen (una foto). Devuelve la región en el mundo (ver `region_mundo`)."""
    x0, x1, y0, y1 = _caja_local(cristal)
    mw, ex, ey = _ejes_mundo(cristal)
    dx, dy = (x1 - x0) * ex.length, (y1 - y0) * ey.length
    n = ex.cross(ey).normalized()
    if giro is None:
        pref = Vector((0, 0, 1)) if abs(n.z) < 0.75 else Vector((0, 1, 0))
        cands = (0, 180) if dx >= dy else (90, 270)
        arriba = {0: ey.normalized(), 180: -ey.normalized(), 90: -ex.normalized(), 270: ex.normalized()}
        giro = max(cands, key=lambda g: arriba[g].dot(pref))
    giro = int(giro) % 360
    a_lo, a_al = (dx, dy) if giro in (0, 180) else (dy, dx)        # sitio a lo ancho y a lo alto de la imagen
    k = 1.0 + 2.0 * margen                                          # la hoja entera mide k veces la imagen (a lo ancho)
    al_k = 1.0 + 2.0 * margen * ASPECTO
    if ajuste == "cubre":
        w = max(a_lo / k, a_al / al_k * ASPECTO)
    else:
        w = min(a_lo / k, a_al / al_k * ASPECTO)
    cristal["tr_giro"] = giro
    cristal["tr_w"] = w
    cristal["tr_alza"] = alza
    cristal["tr_dx"], cristal["tr_dy"] = dx, dy
    return region_mundo(cristal)


def region_mundo(cristal):
    """La región de la imagen de un cristal, en el mundo y en este instante: dict con `centro`, `der`, `arriba`,
    `normal` (unitarios), `w`, `h`. Si el objeto no está preparado, se toma entero (como `comun.encuadre_exacto`)."""
    if "tr_w" not in cristal.keys():
        prepara_region(cristal)
    x0, x1, y0, y1 = _caja_local(cristal)
    mw, ex, ey = _ejes_mundo(cristal)
    ux, uy = ex.normalized(), ey.normalized()
    giro = int(cristal["tr_giro"])
    der = {0: ux, 90: uy, 180: -ux, 270: -uy}[giro]
    arriba = {0: uy, 90: -ux, 180: -uy, 270: ux}[giro]
    n = ux.cross(uy).normalized()
    centro = mw @ Vector(((x0 + x1) / 2.0, (y0 + y1) / 2.0, 0.0)) + n * float(cristal.get("tr_alza", 0.0))
    w = float(cristal["tr_w"])
    return {"centro": centro, "der": der, "arriba": arriba, "normal": n, "w": w, "h": w / ASPECTO}


def pose_exacta(cristal, lente=50.0, sensor=36.0, holgura=1.0):
    """Dónde y cómo hay que poner una cámara de esa `lente` para que la imagen del cristal llene el cuadro justo.
    Devuelve (posición, cuaternión, distancia). Es `comun.encuadre_exacto` con región, giro y cuaternión."""
    r = region_mundo(cristal)
    dist = (r["w"] / 2.0) / (sensor / (2.0 * lente)) * holgura
    m = Matrix((r["der"], r["arriba"], r["normal"])).transposed()
    return r["centro"] + r["normal"] * dist, m.to_quaternion(), dist


# ───────────────────────────── el material: la imagen sale en el render tal cual es ─────────────────────────────

# Rec.709 lineal → el espacio lineal en el que AgX aplica sus «looks» (Rec.2020 y la matriz de inserción de AgX Log)
_M_709_2020 = ((0.6274039, 0.3292830, 0.0433131), (0.0690973, 0.9195404, 0.0113623), (0.0163914, 0.0880133, 0.8955953))
_M_AGX = ((0.856627153315983, 0.0951212405381588, 0.0482516061458583), (0.137318972929847, 0.761241990602591, 0.101439036467562),
          (0.11189821299995, 0.0767994186031903, 0.811302368396859))
_CONTRASTE = {"None": 1.0, "AgX - Base Contrast": 1.0, "AgX - Medium High Contrast": 1.2, "AgX - High Contrast": 1.4,
              "AgX - Very High Contrast": 1.57, "AgX - Medium Low Contrast": 0.9, "AgX - Low Contrast": 0.8,
              "AgX - Very Low Contrast": 0.7, "AgX - Punchy": 1.0, "AgX - Greyscale": 1.0}
VISTA_INVERSA = "AgX Base sRGB"


def _hombro_del_compositor():
    """(rodilla, tope) con que `comun.compositor` enrolla las altas luces por defecto."""
    import inspect
    try:
        p = inspect.signature(comun.compositor).parameters
        if not p["hombro"].default:
            return None
        return float(p["rodilla"].default), float(p["tope"].default)
    except Exception:
        return 0.6, 1.8


def _imagen(ruta, espacio=None, nueva=False):
    img = bpy.data.images.load(ruta, check_existing=not nueva)
    if espacio:
        try:
            img.colorspace_settings.name = espacio
        except Exception as e:
            print("[aviso] transiciones: no existe el espacio de color", espacio, e)
    return img


def _mat3(b, color, m):
    """Tres productos escalares: las filas de `m` por el color. Devuelve tres salidas escalares."""
    outs = []
    for fila in m:
        d = b.n('ShaderNodeVectorMath')
        d.operation = 'DOT_PRODUCT'
        b.une(color, d.inputs[0])
        d.inputs[1].default_value = tuple(fila)
        outs.append(d.outputs['Value'])
    return outs


def _mate(b, op, a, c=None, limita=False):
    n = b.n('ShaderNodeMath')
    n.operation = op
    n.use_clamp = limita
    for i, v in ((0, a), (1, c)):
        if v is None:
            continue
        if isinstance(v, (int, float)):
            n.inputs[i].default_value = v
        else:
            b.une(v, n.inputs[i])
    return n.outputs[0]


def _deshace_vista(b, color, contraste=None, hombro="auto", limite=0.93, exposicion=None):
    """De «lo que da la vista inversa de AgX» a «lo que tiene que emitir la pantalla»: deshace el look de contraste (una
    potencia alrededor del gris medio en el espacio de AgX), el hombro del compositor y la exposición de la vista."""
    sc = bpy.context.scene
    if contraste is None:
        contraste = _CONTRASTE.get(sc.view_settings.look, 1.0)
    if exposicion is None:
        exposicion = sc.view_settings.exposure
    if abs(contraste - 1.0) > 1e-4:
        a = Matrix(_M_AGX) @ Matrix(_M_709_2020)
        ai = a.inverted()
        g = 1.0 / contraste
        canales = []
        for s in _mat3(b, color, a):
            canales.append(_mate(b, 'MULTIPLY', _mate(b, 'POWER', _mate(b, 'MAXIMUM', s, 0.0), g), 0.18 ** (1.0 - g)))
        xyz = b.n('ShaderNodeCombineXYZ')
        for i, s in enumerate(canales):
            b.une(s, xyz.inputs[i])
        fuera = _mat3(b, xyz.outputs[0], ai)
        xyz2 = b.n('ShaderNodeCombineXYZ')
        for i, s in enumerate(fuera):
            b.une(s, xyz2.inputs[i])
        color = xyz2.outputs[0]
    if hombro == "auto":
        hombro = _hombro_del_compositor()
    factor = None
    if hombro:
        rodilla, tope = hombro
        tramo = tope - rodilla
        sep = b.n('ShaderNodeSeparateXYZ')
        b.une(color, sep.inputs[0])
        mx = _mate(b, 'MAXIMUM', _mate(b, 'MAXIMUM', sep.outputs[0], sep.outputs[1]), sep.outputs[2])
        y = _mate(b, 'MINIMUM', mx, rodilla + tramo * limite)           # por encima de aquí el hombro ya no llega
        exceso = _mate(b, 'MAXIMUM', _mate(b, 'SUBTRACT', y, rodilla), 0.0)
        lg = b.n('ShaderNodeMath')
        lg.operation = 'LOGARITHM'
        b.une(_mate(b, 'SUBTRACT', 1.0, _mate(b, 'DIVIDE', exceso, tramo)), lg.inputs[0])
        lg.inputs[1].default_value = math.e
        inv = _mate(b, 'ADD', _mate(b, 'MINIMUM', y, rodilla), _mate(b, 'MULTIPLY', lg.outputs[0], -tramo))
        factor = _mate(b, 'DIVIDE', inv, _mate(b, 'MAXIMUM', mx, 1e-5))
    if abs(exposicion) > 1e-4:
        factor = _mate(b, 'MULTIPLY', factor, 2.0 ** (-exposicion)) if factor is not None else 2.0 ** (-exposicion)
    if factor is not None:
        esc = b.n('ShaderNodeVectorMath')
        esc.operation = 'SCALE'
        b.une(color, esc.inputs[0])
        if isinstance(factor, float):
            esc.inputs['Scale'].default_value = factor
        else:
            b.une(factor, esc.inputs['Scale'])
        color = esc.outputs[0]
    tope0 = b.n('ShaderNodeVectorMath')
    tope0.operation = 'MAXIMUM'
    b.une(color, tope0.inputs[0])
    tope0.inputs[1].default_value = (0.0, 0.0, 0.0)
    return tope0.outputs[0]


def _mapeo(b, cristal):
    """UV del cristal → coordenadas de la imagen dentro de su región (fuera de 0-1 no hay imagen: negro)."""
    giro = math.radians(int(cristal["tr_giro"]))
    dx, dy, w = float(cristal["tr_dx"]), float(cristal["tr_dy"]), float(cristal["tr_w"])
    h = w / ASPECTO
    m1 = b.n('ShaderNodeMapping')
    m1.vector_type = 'POINT'
    m1.inputs['Scale'].default_value = (dx, dy, 1.0)
    m1.inputs['Rotation'].default_value = (0.0, 0.0, -giro)
    c, s = math.cos(-giro), math.sin(-giro)
    hx, hy = dx / 2.0, dy / 2.0
    m1.inputs['Location'].default_value = (-(c * hx - s * hy), -(s * hx + c * hy), 0.0)
    m2 = b.n('ShaderNodeMapping')
    m2.vector_type = 'POINT'
    m2.inputs['Scale'].default_value = (1.0 / w, 1.0 / h, 1.0)
    m2.inputs['Location'].default_value = (0.5, 0.5, 0.0)
    b.une(b.coord('UV'), m1.inputs['Vector'])
    b.une(m1.outputs['Vector'], m2.inputs['Vector'])
    return m2.outputs['Vector']


def mat_exacto(nombre, ruta, cristal, tipo="pantalla", rugos=None, papel_ruta=None, contraste=None, hombro="auto"):
    """El material de una pantalla (o de una foto impresa) cuya imagen sale en el render con los valores exactos del
    archivo. Lleva dos mandos (nodos de valor): `tr_exacto` (0 = el objeto físico: cristal con reflejos, o papel
    iluminado por la escena; 1 = solo la imagen, que es lo que hay en el fotograma del corte) y `tr_brillo` (0 = apagada).
    Devuelve (material, nodo_de_imagen)."""
    b = NB(nombre)
    vec = _mapeo(b, cristal)
    tex = b.n('ShaderNodeTexImage')
    tex.name = "tr_imagen"
    tex.image = _imagen(ruta, VISTA_INVERSA, nueva=True)
    tex.extension = 'EXTEND'
    b.une(vec, tex.inputs['Vector'])
    sep = b.n('ShaderNodeSeparateXYZ')                  # dentro = 1 donde hay imagen (0-1 en las dos direcciones)
    b.une(vec, sep.inputs[0])
    dentro = None
    for sal in (sep.outputs[0], sep.outputs[1]):
        for op, lim in (('GREATER_THAN', 0.0), ('LESS_THAN', 1.0)):
            paso = _mate(b, op, sal, lim)
            dentro = paso if dentro is None else _mate(b, 'MULTIPLY', dentro, paso)
    color = _deshace_vista(b, tex.outputs['Color'], contraste, hombro)
    rec = b.n('ShaderNodeVectorMath')
    rec.operation = 'SCALE'
    b.une(color, rec.inputs[0])
    b.une(dentro, rec.inputs['Scale'])
    color = rec.outputs[0]
    brillo = b.n('ShaderNodeValue')
    brillo.name = "tr_brillo"
    brillo.outputs[0].default_value = 1.0
    exacto = b.n('ShaderNodeValue')
    exacto.name = "tr_exacto"
    exacto.outputs[0].default_value = 0.0
    esc = b.n('ShaderNodeVectorMath')
    esc.operation = 'SCALE'
    b.une(color, esc.inputs[0])
    b.une(brillo.outputs[0], esc.inputs['Scale'])
    color = esc.outputs[0]
    emi = b.n('ShaderNodeEmission')
    b.une(color, emi.inputs['Color'])
    emi.inputs['Strength'].default_value = 1.0
    if tipo == "foto":
        # papel fotográfico: lo ilumina la escena; al acercarse al corte pasa a ser la imagen exacta
        tex2 = b.n('ShaderNodeTexImage')
        tex2.name = "tr_papel"
        tex2.image = _imagen(papel_ruta or ruta, None, nueva=False)
        tex2.extension = 'EXTEND'
        b.une(vec if papel_ruta is None else b.coord('UV'), tex2.inputs['Vector'])
        b.pon('Base Color', tex2.outputs['Color']).pon('Roughness', 0.42 if rugos is None else rugos)
        b.pon('Coat Weight', 0.25)
        fib = b.ruido(260.0, 3.0, 0.6)
        b.relieve(fib.outputs['Fac'], 0.015, 0.002)
    else:
        b.pon('Base Color', (0.0, 0.0, 0.0)).pon('Roughness', 0.12 if rugos is None else rugos).pon('Coat Weight', 0.6)
        try:
            b.pon('Coat Roughness', 0.05)
        except Exception:
            pass
        b.pon('Emission Color', color).pon('Emission Strength', 1.0)
    mix = b.n('ShaderNodeMixShader')
    b.une(_mate(b, 'MULTIPLY', exacto.outputs[0], dentro), mix.inputs[0])
    b.une(b.bsdf.outputs[0], mix.inputs[1])
    b.une(emi.outputs[0], mix.inputs[2])
    b.une(mix.outputs[0], b.out.inputs['Surface'])
    return b.mat, tex


def _nodo(cristal, nombre):
    for m in getattr(cristal.data, "materials", []):
        if m and m.node_tree and nombre in m.node_tree.nodes:
            return m, m.node_tree.nodes[nombre]
    return None, None


def _clava_valor(mat, nodo, pares, interp='LINEAR'):
    """Fotogramas clave en la salida de un nodo de valor de un material."""
    sock = nodo.outputs[0]
    for f, v in pares:
        sock.default_value = v
        sock.keyframe_insert("default_value", frame=f)
    ruta = sock.path_from_id("default_value")
    for fc in fcurvas(mat.node_tree):
        if fc.data_path == ruta:
            for kp in fc.keyframe_points:
                kp.interpolation = interp


# ───────────────────────────── pantallas con vídeo vivo ─────────────────────────────

_VIVAS = {}                 # nombre del cristal → su por_fotograma (para que las transiciones sepan qué segundo enseña)
MODO = "secuencia"          # «secuencia» (JPG sacados con ffmpeg: color seguro, igual que el montaje) o «video» (el mp4 tal cual)


def junta(*funciones, f0=0):
    """Varias `por_fotograma` en una sola (None se ignora): termina("plano", junta(por_a, por_b)).
    En una `pieza(e, f0)`, `junta(por_a, por_b, f0=f0)` da la función de fotograma LOCAL que pide el compositor (las
    pantallas se crean con fotogramas de escena: `pantalla_con_clip(c, ref, ini=f0 + 1, fin=f0 + n)`)."""
    fs = [f for f in funciones if f]

    def por_fotograma(f):
        for g in fs:
            g(f + f0)
    return por_fotograma if fs else None


def _luz_de_pantalla(cristal, nombre, factor=1.0):
    """Una luz de área pegada al cristal, del tamaño de la imagen, que mira hacia fuera: la pantalla ilumina la mesa."""
    r = region_mundo(cristal)
    ld = bpy.data.lights.new(nombre, 'AREA')
    ld.shape = 'RECTANGLE'
    ld.size, ld.size_y = r["w"] * 0.92, r["h"] * 0.92
    ld.energy = 0.0
    try:
        ld.specular_factor = 0.25          # el reflejo nítido lo da el trazado en pantalla; esto es solo un velo
        ld.volume_factor = 0.3
    except Exception:
        pass
    o = bpy.data.objects.new(nombre, ld)
    bpy.context.scene.collection.objects.link(o)
    m = Matrix((r["der"], -r["arriba"], -r["normal"])).transposed().to_4x4()      # el área emite hacia su -Z
    m.translation = r["centro"] + r["normal"] * (0.004 + 0.01 * r["w"])
    padre = cristal.parent
    if padre is not None:                   # sigue al objeto (posición y giro), sin heredar la escala del cristal
        bpy.context.view_layer.update()
        o.parent = padre
        o.matrix_parent_inverse = padre.matrix_world.inverted()
    o.matrix_world = m
    o["tr_area"] = r["w"] * r["h"] * factor
    return o


def pantalla_con_clip(cristal, ref, ini=None, fin=None, enciende=None, ancla=None, modo=None, ancho_px=1280, ajuste="contiene",
                      giro=None, luz=14.0, nombre=None, rugos=None, velocidad=None):
    """Pone en un cristal (el de una pantalla del escenario o de `comun.pantalla`) el plano «k01.3» EN MARCHA y devuelve
    la función `por_fotograma(f)` que hay que pasar a `termina()` (o a `junta()` si hay varias).

    El vídeo arranca en `ini` (por defecto, el primer fotograma de la escena; o `enciende`) por la `entrada` del plano y
    avanza a velocidad real; si de ahí a `fin` (por defecto, el último fotograma de la escena) hay más tiempo que clip,
    se ralentiza para durar justo. `velocidad` la fuerza (1 = real).
    `enciende=f`: la pantalla está apagada hasta el fotograma f y se enciende ahí (el vídeo arranca al encenderse).
    `ancla=(f, t)`: en el fotograma f enseña exactamente el segundo t del clip, a velocidad real hacia atrás y hacia
    delante (para salir de un clip que venía corriendo: ancla=(1, t_del_corte + 1/24)).
    `ancho_px`: ancho de la textura (1280 basta para una pantalla en escena; 1920 si se entra o se sale de ella).
    `luz`: cuánta luz echa sobre la mesa (0 = ninguna). `ajuste`/`giro`: ver `prepara_region`.

    Lo que devuelve lleva además: `.tiempo(f)` (el segundo del clip que enseña en f), `.cuadro(f)` (su número de
    fotograma, desde 1), `.tex`, `.mat`, `.luz`, `.ref`."""
    sc = bpy.context.scene
    modo = modo or MODO
    ruta, ent, sal = plano_de_clip(ref)
    fps = fps_de_clip(ref)
    a, b = int(round(ent * fps)), int(round(sal * fps)) - 1          # índices desde 0, los dos dentro
    f_on = int(enciende if enciende is not None else (ini if ini is not None else sc.frame_start))
    f_fin = int(fin if fin is not None else sc.frame_end)
    if velocidad is None:
        velocidad = min(1.0, (b - a) / max(1.0, float(f_fin - f_on)))

    if ancla is not None:
        fa, ta = ancla
        na = int(round(ta * fps))

        def indice(f):
            return max(a, min(b, na + int(f - fa)))
    else:
        def indice(f):
            return max(a, min(b, a + int(math.floor(max(0.0, f - f_on) * velocidad + 1e-6))))

    usados = [indice(f) for f in range(sc.frame_start, sc.frame_end + 1)]
    nombre = nombre or ("pc_" + cristal.name)
    prepara_region(cristal, ajuste, giro)
    if modo == "video":
        mat, tex = mat_exacto(nombre, ruta, cristal, "pantalla", rugos)
        tex.image.source = 'MOVIE'
    else:
        carpeta, _, ultimo = secuencia_de_clip(ref, min(usados), max(usados), ancho_px)
        b = min(b, ultimo - 1)
        mat, tex = mat_exacto(nombre, os.path.join(carpeta, f"{min(usados) + 1:04d}.jpg"), cristal, "pantalla", rugos)
        tex.image.source = 'SEQUENCE'
    iu = tex.image_user
    iu.frame_duration = 100000
    iu.use_auto_refresh = True
    iu.use_cyclic = False
    pon_mat(cristal, mat)
    medias = medias_de_clip(ref, min(usados), max(usados)) if luz else {}
    lampara = _luz_de_pantalla(cristal, nombre + "_luz") if luz else None
    brillo = mat.node_tree.nodes["tr_brillo"]
    cristal["tr_ref"] = str(ref)

    def encendido(f):
        if enciende is None:
            return 1.0
        k = f - int(enciende)
        if k < 0:
            return 0.0
        return (0.0, 0.85, 0.3, 0.7, 1.0)[k] if k < 5 else 1.0        # un parpadeo corto de panel que despierta

    def por_fotograma(f):
        n = min(indice(f), b) + 1
        cur = bpy.context.scene.frame_current
        iu.frame_start = cur
        iu.frame_offset = n - 1
        iu.frame_current = cur
        e = encendido(f)
        brillo.outputs[0].default_value = e
        if lampara is not None:
            r, g, bl = medias.get(n, (0.02, 0.02, 0.02))
            lum = 0.2126 * r + 0.7152 * g + 0.0722 * bl
            mx = max(r, g, bl, 1e-4)
            lampara.data.color = (0.25 + 0.75 * r / mx, 0.25 + 0.75 * g / mx, 0.25 + 0.75 * bl / mx)
            lampara.data.energy = luz * lampara["tr_area"] * (0.03 + lum) ** 0.6 * e

    por_fotograma.tiempo = lambda f: min(indice(f), b) / fps
    por_fotograma.cuadro = lambda f: min(indice(f), b) + 1
    por_fotograma.tex, por_fotograma.mat, por_fotograma.luz, por_fotograma.ref = tex, mat, lampara, str(ref)
    por_fotograma.encendido = encendido
    _VIVAS[cristal.name] = por_fotograma
    por_fotograma(sc.frame_current)
    return por_fotograma


def imagen_exacta(obj, ruta, tipo="pantalla", ajuste="contiene", giro=None, margen=0.0, alza=0.0, luz=0.0, ref=None, t=None,
                  papel_ruta=None, nombre=None, resto=0.0):
    """Pone una imagen FIJA en un cristal (tipo «pantalla») o en una hoja (tipo «foto») de modo que se pueda entrar en
    ella o salir de ella con un corte exacto. Devuelve el material."""
    prepara_region(obj, ajuste, giro, margen, alza)
    mat, tex = mat_exacto(nombre or ("ie_" + obj.name), ruta, obj, tipo, papel_ruta=papel_ruta)
    pon_mat(obj, mat)
    obj["tr_imagen"] = ruta
    obj["tr_resto"] = float(resto)              # cuánto de la imagen «exacta» (con luz propia) conserva lejos del corte
    mat.node_tree.nodes["tr_exacto"].outputs[0].default_value = float(resto)
    if ref is not None:
        obj["tr_ref"] = str(ref)
        _, _, fps, n = _resuelve(ref, t)
        obj["tr_t"] = n / fps
    if luz and tipo == "pantalla":
        lam = _luz_de_pantalla(obj, mat.name + "_luz")
        r, g, bl = 0.1, 0.12, 0.16
        if ref is not None:                             # la luz que echa tiene el color medio de ese fotograma
            try:
                _, _, fps, n = _resuelve(ref, t)
                r, g, bl = medias_de_clip(ref, n, n).get(n + 1, (r, g, bl))
            except Exception:
                pass
        mx = max(r, g, bl, 1e-4)
        lam.data.color = (0.25 + 0.75 * r / mx, 0.25 + 0.75 * g / mx, 0.25 + 0.75 * bl / mx)
        lam.data.energy = luz * lam["tr_area"] * (0.03 + 0.2126 * r + 0.7152 * g + 0.0722 * bl) ** 0.6
    return mat


def foto_de_clip(ref, t=None, ancho_cm=15.0, loc=(0, 0, 0.002), rot_z=0.0, borde=0.045, rizo=0.0, nombre=None, ancho_px=1920,
                 resto=0.3):
    """Una FOTO impresa sobre la mesa (una `comun.hoja`) con el fotograma del clip `ref` en el segundo `t` y su margen
    blanco de papel fotográfico. `ancho_cm` es el ancho de la imagen (sin margen). Con `rizo` > 0 la esquina se levanta
    (y el encuadre exacto deja de serlo en esa esquina: para una transición, déjalo en 0). `resto`: cuánta luz propia
    conserva la foto lejos del corte (0 = solo la que le dé la escena; en una mesa de noche se apagaría). Devuelve la hoja."""
    ancho_px = int(ancho_px) // 2 * 2
    borde = (int(round(ancho_px * borde)) // 2 * 2) / float(ancho_px)          # el margen que de verdad cabe en píxeles pares
    exacta = fotograma_de_clip(ref, t, ancho_px)
    con_borde = fotograma_de_clip(ref, t, ancho_px, borde=borde)
    w = comun.cm(ancho_cm)
    h = w / ASPECTO
    m = w * borde
    nombre = nombre or f"foto_{_parte_ref(ref)[0]}"
    mat_tmp = bpy.data.materials.new(nombre + "_tmp")
    hoja = comun.hoja(nombre, w + 2 * m, h + 2 * m, loc=loc, rot_z=rot_z, rizo=rizo, mat=mat_tmp, grosor=0.0025)
    imagen_exacta(hoja, exacta, "foto", margen=borde, alza=0.0025 + 0.0006, ref=ref, t=t, papel_ruta=con_borde, nombre=nombre + "_m",
                  resto=resto)
    bpy.data.materials.remove(mat_tmp)
    return hoja


# ───────────────────────────── el movimiento de cámara de una transición ─────────────────────────────

_TRANSICIONES = []          # lo que se apunta junto a los fotogramas para `funde_extremo`


def _h(p0, p1, m0, m1, s):
    """Hermite cúbico (vale también fuera de 0-1: se usa para dar medio fotograma de carrerilla al desenfoque)."""
    s2, s3 = s * s, s * s * s
    return p0 * (2 * s3 - 3 * s2 + 1) + m0 * (s3 - 2 * s2 + s) + p1 * (-2 * s3 + 3 * s2) + m1 * (s3 - s2)


def _suave(x):
    x = max(0.0, min(1.0, x))
    return x * x * (3 - 2 * x)


def _estado(cam, f):
    """Posición, ejes, lente, foco y diafragma de una cámara cualquiera (con sus restricciones) en el fotograma f."""
    sc = bpy.context.scene
    sc.frame_set(int(f))
    bpy.context.view_layer.update()
    mw = cam.matrix_world.copy()
    m3 = mw.to_3x3().normalized()
    cd = cam.data
    pos = mw.translation.copy()
    ade = -(m3 @ Vector((0, 0, 1)))
    if cd.dof.focus_object is not None:
        foco = max(0.05, (cd.dof.focus_object.matrix_world.translation - pos).dot(ade))
    else:
        foco = cd.dof.focus_distance
    return {"pos": pos, "ade": ade.normalized(), "arriba": (m3 @ Vector((0, 1, 0))).normalized(), "lente": cd.lens, "foco": foco,
            "fstop": cd.dof.aperture_fstop if cd.dof.use_dof else None, "sensor": cd.sensor_width,
            "recorte": (cd.clip_start, cd.clip_end)}


def _mira_a(pos, objetivo, arriba):
    ade = (objetivo - pos)
    if ade.length < 1e-6:
        ade = Vector((0, 1, 0))
    ade.normalize()
    der = ade.cross(arriba)
    if der.length < 1e-5:
        der = ade.cross(Vector((0, 1, 0))) if abs(ade.z) > 0.9 else ade.cross(Vector((0, 0, 1)))
    der.normalize()
    arr = der.cross(ade).normalized()
    return Matrix((der, arr, -ade)).transposed().to_quaternion(), ade


def _transicion(cristal, f_ex, f_lib, sentido, cam, libre, lente, fstop, empuje, vel, asienta, gira, enfoca, nombre, sensor,
                recorte, tiembla):
    sc = bpy.context.scene
    f_ex, f_lib = int(f_ex), int(f_lib)
    dur = float(abs(f_ex - f_lib))
    if dur < 2:
        raise ValueError("una transición necesita al menos 3 fotogramas")
    cam_previa, f_previo = sc.camera, sc.frame_current
    # ── el extremo libre: de dónde se viene (entrar) o adónde se va (salir)
    if cam is not None:
        e0, e_a, e_b = _estado(cam, f_lib), _estado(cam, f_lib - 1), _estado(cam, f_lib + 1)
        sc.frame_set(f_previo)
        p_l, lente_l, fstop_l, sensor = e0["pos"], e0["lente"], e0["fstop"], e0["sensor"]
        recorte = e0["recorte"]
        alcance = e0["foco"]
        t_l = p_l + e0["ade"] * alcance
        arr_l = e0["arriba"]
        v_l = (e_b["pos"] - e_a["pos"]) / 2.0
        vt_l = ((e_b["pos"] + e_b["ade"] * alcance) - (e_a["pos"] + e_a["ade"] * alcance)) / 2.0
        foco_l = t_l.copy()
    else:
        if libre is None:
            raise ValueError("hace falta `cam` (la cámara que ya hay) o la posición libre (`desde` / `hasta`)")
        p_l, t_l = Vector(libre[0]), Vector(libre[1])
        lente_l = float(libre[2]) if len(libre) > 2 and libre[2] else None
        foco_l = Vector(libre[3]) if len(libre) > 3 and libre[3] is not None else t_l.copy()
        arr_l = Vector((0, 0, 1))
        fstop_l = None
        v_l = Vector(vel) if vel is not None else None
        vt_l = Vector((0, 0, 0))
    lente_ex = float(lente or lente_l or 50.0)
    lente_l = float(lente_l or lente_ex)
    fstop_ex = float(fstop or fstop_l or 1.4)
    fstop_l = float(fstop_l or fstop_ex)
    # ── el extremo exacto
    reg = region_mundo(cristal)
    p_ex, q_ex, d_ex = pose_exacta(cristal, lente_ex, sensor)
    c, n, arr_ex = reg["centro"], reg["normal"], reg["arriba"]
    # todo se calcula en «tiempo hacia el corte» s: 0 en el extremo libre, 1 en el exacto. Al salir, el tiempo real va al revés.
    rel = p_l - c
    z_l = rel.dot(n)
    lat_l = rel - n * z_l
    if v_l is None:                                    # deriva suave por defecto: sigue alejándose (o ya venía acercándose)
        v_l = (p_ex - p_l) * (0.3 / dur) * sentido
    v_s = v_l * sentido * dur                          # velocidad por unidad de s
    vt_s = vt_l * sentido * dur
    z_l = max(z_l, d_ex * 0.12)
    g_l = math.log(z_l / d_ex)
    dg_l = v_s.dot(n) / z_l
    dg_ex = -empuje * dur                              # en el corte la imagen crece (o mengua) un `empuje` por fotograma
    dlat_l = v_s - n * v_s.dot(n)
    cero = Vector((0, 0, 0))

    def pose(s):
        lat = _h(lat_l, cero, dlat_l, cero, s) if s <= 1.0 else cero
        z = d_ex * math.exp(_h(g_l, 0.0, dg_l, dg_ex, s))
        pos = c + lat + n * z
        sg = min(1.0, max(0.0, s) / gira)
        obj = _h(t_l, c, vt_s * gira, cero, sg)
        arr = arr_l.lerp(arr_ex, _suave(sg))
        if s >= 1.0:
            quat, ade = q_ex.copy(), -n
        else:
            quat, ade = _mira_a(pos, obj, arr)
        lente_s = lente_l + (lente_ex - lente_l) * _suave(s)
        punto = foco_l.lerp(c, _suave(max(0.0, min(1.0, s)) / max(1e-3, enfoca)))
        foco = max(0.03, (punto - pos).dot(ade))
        return pos, quat, lente_s, foco, fstop_l + (fstop_ex - fstop_l) * _suave(s)

    def s_de(f):
        return (f - f_lib) / dur * sentido

    # ── la cámara nueva, con una clave por fotograma (y uno de carrerilla a cada lado para el desenfoque de movimiento)
    nombre = nombre or ("cam_entra" if sentido > 0 else "cam_sale")
    cd = bpy.data.cameras.new(nombre)
    cd.sensor_width = sensor
    cd.clip_start, cd.clip_end = recorte
    cd.dof.use_dof = True
    cd.dof.aperture_blades = 7
    nueva = bpy.data.objects.new(nombre, cd)
    sc.collection.objects.link(nueva)
    nueva.rotation_mode = 'QUATERNION'
    fa, fb = min(f_ex, f_lib), max(f_ex, f_lib)
    f_ini, f_fin = fa - 1, fb + 1
    if cam is None and sentido < 0:
        f_fin = max(f_fin, sc.frame_end + 1)           # sin cámara a la que devolver el plano, esta sigue derivando
    if cam is None and sentido > 0:
        f_ini = min(f_ini, sc.frame_start - 1)
    q_ant = None
    esquinas = {}
    for f in range(f_ini, f_fin + 1):
        s = s_de(f)
        if s < 0.0:                                    # más allá del extremo libre: sigue con su velocidad
            pos, quat, lente_s, foco, fs = pose(0.0)
            pos = pos + v_s * s
            quat, ade = _mira_a(pos, t_l + vt_s * s, arr_l)
            foco = max(0.03, (foco_l - pos).dot(ade))
        else:
            pos, quat, lente_s, foco, fs = pose(s)
        if tiembla and 0.0 <= s < 1.0:
            k = tiembla * (1.0 - _suave(s * 1.6 - 0.6))
            pos = pos + Vector((math.sin(f * 0.9 + 1.0) + math.sin(f * 0.37), math.sin(f * 0.71 + 2.0), math.sin(f * 0.53 + 4.0) + math.sin(f * 0.23))) * k
        if q_ant is not None and quat.dot(q_ant) < 0.0:
            quat.negate()
        q_ant = quat.copy()
        nueva.location = pos
        nueva.rotation_quaternion = quat
        nueva.keyframe_insert("location", frame=f)
        nueva.keyframe_insert("rotation_quaternion", frame=f)
        cd.lens = lente_s
        cd.keyframe_insert("lens", frame=f)
        cd.dof.focus_distance = foco
        cd.dof.keyframe_insert("focus_distance", frame=f)
        cd.dof.aperture_fstop = fs
        cd.dof.keyframe_insert("aperture_fstop", frame=f)
        if abs(f - f_ex) <= 10 and fa <= f <= fb:
            esquinas[str(f)] = _proyecta(reg, pos, quat, lente_s, sensor)
    for idb in (nueva, cd):
        for fc in fcurvas(idb):
            for kp in fc.keyframe_points:
                kp.interpolation = 'LINEAR'
    # ── quién manda en cada fotograma
    sc.camera = cam_previa
    marcas = sc.timeline_markers
    if cam_previa is not None and not any(mk.camera for mk in marcas) and fa > sc.frame_start:
        marcas.new(f"cam_{sc.frame_start}", frame=sc.frame_start).camera = cam_previa
    if sentido > 0:
        marcas.new(f"entra_{f_lib}", frame=f_lib if cam is not None else min(f_lib, sc.frame_start)).camera = nueva
    else:
        marcas.new(f"sale_{f_ex}", frame=f_ex).camera = nueva
        if cam is not None:
            marcas.new(f"vuelve_{f_lib}", frame=f_lib).camera = cam
    if sc.camera is None or fa <= sc.frame_start:
        sc.camera = nueva
    # ── en el corte, el cristal es solo la imagen (sin reflejos; la foto deja de depender de la luz de la escena)
    mat, nodo = _nodo(cristal, "tr_exacto")
    if nodo is not None:
        asienta = int(asienta if asienta is not None else max(4, round(dur * 0.3)))
        lejos = f_ex - sentido * asienta
        ya = [(kp.co[0], kp.co[1]) for fc in fcurvas(mat.node_tree) if "tr_exacto" in fc.data_path for kp in fc.keyframe_points]
        pares = sorted(set(ya + [(float(lejos), float(cristal.get("tr_resto", 0.0))), (float(f_ex), 1.0), (float(f_ex + sentido), 1.0)]))
        _clava_valor(mat, nodo, pares)
    # ── para funde_extremo: dónde cae la imagen en cada fotograma cercano al corte, y qué imagen es
    viva = _VIVAS.get(cristal.name)
    dato = {"donde": "final" if sentido > 0 else "inicio", "fotograma": f_ex, "esquinas": esquinas,
            "ref": cristal.get("tr_ref"), "t": (viva.tiempo(f_ex) if viva else cristal.get("tr_t")), "cristal": cristal.name,
            "tiempos": {k: viva.tiempo(int(k)) for k in esquinas} if viva else {}}
    _TRANSICIONES.append(dato)
    _vigila()
    nueva["tr_fotograma"] = f_ex
    print(f"[info] transición {dato['donde']} en f{f_ex}: {cristal.name} · {dato['ref']} @ {dato['t']} s · lente {lente_ex:.0f} · distancia {d_ex:.2f}")
    return nueva


def _proyecta(reg, pos, quat, lente, sensor):
    """Las cuatro esquinas de la imagen (arriba-izq, arriba-der, abajo-der, abajo-izq) en el cuadro: x 0-1 de izquierda
    a derecha, y 0-1 de ARRIBA abajo."""
    sc = bpy.context.scene
    asp = sc.render.resolution_x / float(sc.render.resolution_y)
    inv = quat.to_matrix().inverted()
    c, d, a, w, h = reg["centro"], reg["der"], reg["arriba"], reg["w"], reg["h"]
    out = []
    for sx, sy in ((-1, 1), (1, 1), (1, -1), (-1, -1)):
        p = inv @ (c + d * (sx * w / 2.0) + a * (sy * h / 2.0) - pos)
        z = max(1e-6, -p.z)
        x = 0.5 + (p.x / z) * (lente / sensor)
        y = 0.5 + (p.y / z) * (lente / sensor) * asp
        out.append([round(x, 6), round(1.0 - y, 6)])
    return out


def _lateral(ruta_render):
    """Dónde se apuntan los datos de las transiciones de un render: junto a sus fotogramas."""
    ruta = bpy.path.abspath(ruta_render)
    carpeta, base = os.path.dirname(ruta), os.path.basename(ruta)
    m = re.match(r"(.+)_f\d{4}", base)
    return os.path.join(carpeta, (m.group(1) + "_" if m else "") + "transiciones.json")


def _al_renderizar(scene, *_):
    if not _TRANSICIONES:
        return
    try:
        destino = _lateral(scene.render.filepath)
        os.makedirs(os.path.dirname(destino), exist_ok=True)
        with open(destino, "w", encoding="utf-8") as fh:
            json.dump({"ancho": scene.render.resolution_x, "alto": scene.render.resolution_y, "transiciones": _TRANSICIONES}, fh,
                      ensure_ascii=False)
    except Exception as e:
        print("[aviso] transiciones: no pude apuntar los datos para funde_extremo:", e)


def _vigila():
    hs = bpy.app.handlers.render_pre
    for h in list(hs):
        if getattr(h, "__name__", "") == "_al_renderizar":
            hs.remove(h)
    hs.append(_al_renderizar)


def entrar_en_pantalla(cristal, f0, f1, cam=None, desde=None, lente=None, fstop=None, empuje=0.055, vel=None, asienta=None,
                       gira=0.8, enfoca=0.5, nombre=None, sensor=36.0, recorte=(0.005, 400.0), tiembla=0.0):
    """ENTRAR: la cámara llega en el fotograma `f1` a estar de frente al cristal con la imagen llenando el cuadro justo,
    de modo que el corte al clip real a pantalla completa no se nota. Sirve para un monitor de pie, un móvil tumbado
    (la imagen va girada dentro del cristal vertical) o una foto impresa (`foto_de_clip`).

    De dónde viene: `cam` = la cámara que ya tiene el plano (se le coge la posición, la mirada, la lente, el foco y la
    VELOCIDAD que lleva en `f0`, y desde ese fotograma manda la nueva), o `desde` = (posición, punto_que_mira[, lente[,
    punto_de_foco]]) si no hay ninguna. `lente`: la del último fotograma (por defecto, la que traía).
    `empuje`: cuánto crece la imagen por fotograma en el momento del corte (0,055 = un 5,5 %): la cámara ACELERA hacia el
    corte. `gira`: fracción del viaje en la que ya mira al centro del cristal; `enfoca`: fracción en la que el foco ya está en él.
    No monta mesa ni luces: vale en cualquier ambiente. Devuelve la cámara nueva."""
    return _transicion(cristal, f1, f0, +1, cam, desde, lente, fstop, empuje, vel, asienta, gira, enfoca, nombre, sensor, recorte, tiembla)


def salir_de_pantalla(cristal, f0, f1, cam=None, hasta=None, lente=None, fstop=None, empuje=0.055, vel=None, asienta=None,
                      gira=0.8, enfoca=0.5, nombre=None, sensor=36.0, recorte=(0.005, 400.0), tiembla=0.0):
    """SALIR: en el fotograma `f0` la imagen del cristal llena el cuadro justo (es el clip real que venía a pantalla
    completa) y la cámara se retira, rápida al principio y frenando, hasta descubrir que estaba en una pantalla o en
    una foto sobre la mesa.

    Adónde va: `cam` = la cámara del plano (en `f1` la nueva le entrega la posición, la mirada y la velocidad, y desde
    ahí manda `cam`), o `hasta` = (posición, punto_que_mira[, lente[, punto_de_foco]]) y `vel` (unidades por fotograma con
    que sigue derivando hasta el final del plano). `lente`: la del primer fotograma.
    No monta mesa ni luces: vale en cualquier ambiente. Devuelve la cámara nueva."""
    return _transicion(cristal, f0, f1, -1, cam, hasta, lente, fstop, empuje, vel, asienta, gira, enfoca, nombre, sensor, recorte, tiembla)


ENTRAR_EN_PANTALLA = entrar_en_pantalla
SALIR_DE_PANTALLA = salir_de_pantalla


# ───────────────────────────── lo mismo, DENTRO de una pieza (`pieza(e, f0)`: la cámara es una función) ─────────────────────────────


def _region_en(cristal, raiz=None):
    """La región de la imagen en coordenadas de la pieza (las de su vacío `raiz`; sin raíz, las del mundo)."""
    r = region_mundo(cristal)
    if raiz is None:
        return r
    bpy.context.view_layer.update()
    inv = raiz.matrix_world.inverted()
    i3 = inv.to_3x3()
    return {"centro": inv @ r["centro"], "der": (i3 @ r["der"]).normalized(), "arriba": (i3 @ r["arriba"]).normalized(),
            "normal": (i3 @ r["normal"]).normalized(), "w": r["w"], "h": r["h"]}


def pose_final(cristal, lente=50.0, raiz=None, fstop=1.4, sensor=36.0):
    """La pose de cámara (en el formato de `pieza()`: loc, mira, lente, foco, fstop, arriba) que LLENA EL CUADRO JUSTO con
    la imagen del cristal. `raiz`: el vacío raíz de la pieza (las coordenadas en que el compositor quiere la cámara)."""
    r = _region_en(cristal, raiz)
    d = (r["w"] / 2.0) / (sensor / (2.0 * lente))
    return {"loc": tuple(r["centro"] + r["normal"] * d), "mira": tuple(r["centro"]), "lente": float(lente), "foco": tuple(r["centro"]),
            "fstop": float(fstop), "arriba": tuple(r["arriba"]), "exacto": 1.0}


def _como_funcion(camara):
    """La cámara de una pieza como función f_local → pose (admite también la lista de claves del contrato)."""
    if callable(camara):
        return camara
    try:
        import escena
        return escena._fn_camara(camara, 0)
    except Exception:
        claves = sorted(camara, key=lambda c: c[0])

        def fn(f):
            f = max(claves[0][0], min(claves[-1][0], f))
            for a, b in zip(claves, claves[1:]):
                if a[0] <= f <= b[0]:
                    s = _suave((f - a[0]) / float(max(1e-6, b[0] - a[0])))
                    return {"loc": Vector(a[1]).lerp(Vector(b[1]), s), "mira": Vector(a[2]).lerp(Vector(b[2]), s),
                            "lente": (a[3] if len(a) > 3 and a[3] else 50.0) * (1 - s) + (b[3] if len(b) > 3 and b[3] else 50.0) * s}
            c = claves[-1]
            return {"loc": c[1], "mira": c[2], "lente": c[3] if len(c) > 3 and c[3] else 50.0}
        return fn


def _pose_v(d):
    loc, mira_ = Vector(d["loc"]), Vector(d["mira"])
    arr = d.get("arriba")
    if arr is None:                                     # lo mismo que hace el compositor cuando no se le dice
        ade = mira_ - loc
        arr = (0, 1, 0) if ade.length > 1e-6 and abs(ade.normalized().z) > 0.985 else (0, 0, 1)
    return {"loc": loc, "mira": mira_, "foco": Vector(d["foco"]) if d.get("foco") is not None else mira_.copy(), "arriba": Vector(arr),
            "lente": float(d.get("lente", 50.0)), "fstop": float(d.get("fstop", 1.4))}


def _tramo_exacto(camara, cristal, f_ex, f_lib, sentido, f0, lente, fstop, empuje, gira, enfoca, raiz, asienta, sensor=36.0, f_corte=None):
    """El trozo de cámara que une la cámara de la pieza (en `f_lib`, con su velocidad) con la pose exacta (en `f_ex`).
    Devuelve una función f_local → pose, válida entre los dos fotogramas."""
    base = _como_funcion(camara)
    dur = float(abs(f_ex - f_lib))
    if dur < 2:
        raise ValueError("una transición necesita al menos 3 fotogramas")
    L0, La, Lb = _pose_v(base(f_lib)), _pose_v(base(f_lib - 1)), _pose_v(base(f_lib + 1))
    lente_ex = float(lente or L0["lente"])
    fstop_ex = float(fstop or L0["fstop"])
    reg = _region_en(cristal, raiz)
    c, n, arr_ex = reg["centro"], reg["normal"], reg["arriba"]
    d_ex = (reg["w"] / 2.0) / (sensor / (2.0 * lente_ex))
    p_l, t_l, arr_l, foco_l = L0["loc"], L0["mira"], L0["arriba"], L0["foco"]
    paso = 2.0 if (La["loc"] - L0["loc"]).length > 1e-9 and (Lb["loc"] - L0["loc"]).length > 1e-9 else 1.0
    v_s = (Lb["loc"] - La["loc"]) / paso * sentido * dur
    vt_s = (Lb["mira"] - La["mira"]) / paso * sentido * dur
    rel = p_l - c
    z_l = max(rel.dot(n), d_ex * 0.12)
    lat_l = rel - n * rel.dot(n)
    g_l, dg_l, dg_ex = math.log(z_l / d_ex), v_s.dot(n) / z_l, -empuje * dur
    dlat_l = v_s - n * v_s.dot(n)
    cero = Vector((0, 0, 0))

    def pose(s):
        s = max(0.0, min(1.0, s))
        pos = c + _h(lat_l, cero, dlat_l, cero, s) + n * (d_ex * math.exp(_h(g_l, 0.0, dg_l, dg_ex, s)))
        sg = min(1.0, s / gira)
        k = _suave(s)
        return {"loc": pos, "mira": _h(t_l, c, vt_s * gira, cero, sg), "arriba": arr_l.lerp(arr_ex, _suave(sg)).normalized(),
                "lente": L0["lente"] + (lente_ex - L0["lente"]) * k, "foco": foco_l.lerp(c, _suave(s / max(1e-3, enfoca))),
                "fstop": L0["fstop"] + (fstop_ex - L0["fstop"]) * k, "exacto": _suave((s - 0.6) / 0.4)}

    def tramo(f):
        return pose((f - f_lib) / dur * sentido)

    # el cristal pasa a ser solo la imagen en el corte, y se apunta dónde cae en cada fotograma (para funde_extremo)
    f_esc = int(f0) + int(f_ex)
    mat, nodo = _nodo(cristal, "tr_exacto")
    if nodo is not None:
        asienta = int(asienta if asienta is not None else max(4, round(dur * 0.3)))
        ya = [(kp.co[0], kp.co[1]) for fc in fcurvas(mat.node_tree) if "tr_exacto" in fc.data_path for kp in fc.keyframe_points]
        _clava_valor(mat, nodo, sorted(set(ya + [(float(f_esc - sentido * asienta), float(cristal.get("tr_resto", 0.0))), (float(f_esc), 1.0),
                                                 (float(f_esc + sentido), 1.0)])))
    esquinas = {}
    for f in range(int(min(f_ex, f_lib)), int(max(f_ex, f_lib)) + 1):
        if abs(f - f_ex) <= 10:
            P = tramo(f)
            quat, _ = _mira_a(P["loc"], P["mira"], P["arriba"])
            esquinas[str(int(f0) + f)] = _proyecta(reg, P["loc"], quat, P["lente"], sensor)
    viva = _VIVAS.get(cristal.name)
    f_cut = int(f0) + int(f_corte if f_corte is not None else f_ex)        # el fotograma del corte (si la cámara se queda quieta, antes que f_ex)
    for f in range(min(f_cut, f_esc), max(f_cut, f_esc) + 1):
        esquinas[str(f)] = [[0.0, 0.0], [1.0, 0.0], [1.0, 1.0], [0.0, 1.0]]
    dato = {"donde": "final" if sentido > 0 else "inicio", "fotograma": f_cut, "esquinas": esquinas, "ref": cristal.get("tr_ref"),
            "t": (viva.tiempo(f_cut) if viva else cristal.get("tr_t")), "cristal": cristal.name,
            "tiempos": {k: viva.tiempo(int(k)) for k in esquinas} if viva else {}}
    _TRANSICIONES.append(dato)
    _vigila()
    print(f"[info] transición {dato['donde']} en f{f_esc}: {cristal.name} · {dato['ref']} @ {dato['t']} s · lente {lente_ex:.0f} · distancia {d_ex:.2f}")
    tramo.dato = dato
    return tramo


def camara_entra(camara, cristal, fin, n=24, f0=0, lente=None, fstop=None, empuje=0.055, gira=0.8, enfoca=0.5, raiz=None, asienta=None):
    """Para `pieza(e, f0)`: pega al FINAL de la cámara de una pieza la entrada en una pantalla. `camara` es la cámara de la
    pieza (función f_local → pose, o lista de claves); se devuelve otra función igual hasta `fin - n` y que en los
    últimos `n` fotogramas acelera hasta la pose exacta en el fotograma local `fin` (normalmente, e["fotogramas"]): ahí
    la imagen del cristal llena el cuadro justo y se puede cortar al clip real. `.tramo` es solo ese último trozo.
    `raiz`: el vacío raíz de la pieza; `f0`: el de `pieza(e, f0)` (las claves del material van en f0 + fotograma)."""
    base = _como_funcion(camara)
    f_lib = int(fin) - int(n)
    tramo = _tramo_exacto(base, cristal, int(fin), f_lib, +1, f0, lente, fstop, empuje, gira, enfoca, raiz, asienta)

    def fn(f):
        return base(f) if f <= f_lib else tramo(min(f, fin))
    fn.tramo, fn.dato = tramo, tramo.dato
    return fn


def camara_sale(camara, cristal, ini=1, n=24, f0=0, lente=None, fstop=None, empuje=0.055, gira=0.8, enfoca=0.5, raiz=None, asienta=None,
                quieto=1):
    """Para `pieza(e, f0)`: pega al PRINCIPIO de la cámara de una pieza la salida de una pantalla o de una foto. En el
    fotograma local `ini` (normalmente 1) la imagen del cristal llena el cuadro justo (es el clip real que venía a
    pantalla completa); en `n` fotogramas la cámara se retira, frenando, y se funde con la de la pieza (posición, mirada
    y velocidad). `.tramo` es solo ese primer trozo.
    `quieto`: fotogramas que aguanta clavada antes de arrancar. El compositor abre el obturador HACIA DELANTE
    (motion_blur_position 'START'), así que con 1 el primer fotograma sale nítido y exacto; con 0 saldría ya movido."""
    base = _como_funcion(camara)
    q = max(0, int(quieto))
    f_lib = int(ini) + int(n)
    tramo = _tramo_exacto(base, cristal, int(ini) + q, f_lib, -1, f0, lente, fstop, empuje, gira, enfoca, raiz, asienta, f_corte=int(ini))

    def fn(f):
        return base(f) if f >= f_lib else tramo(max(f, ini + q))
    fn.tramo, fn.dato = tramo, tramo.dato
    return fn


CAMARA_ENTRA = camara_entra
CAMARA_SALE = camara_sale


# ───────────────────────────── fuera de Blender: fundir el extremo y comparar ─────────────────────────────


def _fotogramas(carpeta):
    fs = []
    for n in os.listdir(carpeta):
        m = re.match(r"^(\d{3,6})\.(png|jpg|jpeg)$", n, re.I)
        if m:
            fs.append((int(m.group(1)), os.path.join(carpeta, n)))
    return sorted(fs)


def _coefs(destino, origen):
    """Coeficientes de Image.transform(PERSPECTIVE) que llevan el cuadrilátero `destino` (en la salida) al `origen`."""
    import numpy as np
    a, bb = [], []
    for (x, y), (u, v) in zip(destino, origen):
        a.append([x, y, 1, 0, 0, 0, -u * x, -u * y])
        a.append([0, 0, 0, x, y, 1, -v * x, -v * y])
        bb += [u, v]
    return np.linalg.solve(np.array(a, dtype=float), np.array(bb, dtype=float)).tolist()


def _imagen_de(imagen, tam, dato=None):
    """Abre la imagen exacta: una ruta, «k01.3@6.5» (plano y segundo) o, si es None, la que apuntó el render."""
    from PIL import Image
    if imagen is None:
        if not dato or not dato.get("ref") or dato.get("t") is None:
            raise SystemExit("no sé qué imagen fundir: pásala (una ruta o «k01.3@6.5»)")
        imagen = f"{dato['ref']}@{dato['t']}"
    if not os.path.exists(str(imagen)):
        ref, _, t = str(imagen).partition("@")
        imagen = fotograma_de_clip(ref, float(t) if t else None, max(1920, tam[0]))
    im = Image.open(imagen).convert("RGB")
    return im if im.size == tuple(tam) else im.resize(tam, Image.LANCZOS)


def funde_extremo(carpeta_de_fotogramas, imagen=None, donde="final", n=4, esquinas="auto", copia=True):
    """Funde los `n` últimos (donde="final") o primeros ("inicio") fotogramas renderizados hacia la imagen EXACTA del
    clip, para que el corte sea perfecto aunque el render no coincida al 100 %: el fotograma del corte queda idéntico a
    la imagen, y los anteriores se le acercan (1/n, 2/n…). Se ejecuta con el Python del sistema (Pillow y numpy).

    `imagen`: ruta, «k01.1@2.958» (plano y segundo) o None (la que apuntó el render en transiciones.json; en ese caso,
    si el vídeo seguía corriendo en la pantalla, cada fotograma se funde con el fotograma del clip que enseñaba).
    Si junto a los fotogramas está el `transiciones.json` que dejan ENTRAR/SALIR, la imagen no se funde a cuadro
    completo sino DEFORMADA al sitio que ocupa la pantalla en cada fotograma: no hay imagen doble. Sin ese archivo
    (o con esquinas=None) es un fundido a cuadro completo. Los originales se guardan en <carpeta>/_sin_fundir (volver a
    lanzarlo parte siempre de ellos). Devuelve la lista de archivos tocados."""
    import shutil
    import numpy as np
    from PIL import Image
    fs = _fotogramas(carpeta_de_fotogramas)
    if not fs:
        raise SystemExit(f"no hay fotogramas en {carpeta_de_fotogramas}")
    dato = None
    lateral = os.path.join(carpeta_de_fotogramas, "transiciones.json")
    if os.path.exists(lateral):
        with open(lateral, encoding="utf-8") as fh:
            dato = next((d for d in json.load(fh)["transiciones"] if d["donde"] == donde), None)
    if esquinas == "auto":
        esquinas = dato["esquinas"] if dato else None
    extremo = fs[-n:][::-1] if donde == "final" else fs[:n]            # el primero de la lista es el del corte
    w0, h0 = Image.open(extremo[0][1]).size
    exacta = _imagen_de(imagen, (w0, h0), dato)
    ex = np.asarray(exacta, dtype=np.float32)
    guarda = os.path.join(carpeta_de_fotogramas, "_sin_fundir")
    tocados = []
    for k, (f, ruta) in enumerate(extremo):
        peso = 1.0 - k / float(n)
        if copia:
            os.makedirs(guarda, exist_ok=True)
            original = os.path.join(guarda, os.path.basename(ruta))
            if not os.path.exists(original):
                shutil.copyfile(ruta, original)
        else:
            original = ruta
        im = Image.open(original).convert("RGB")
        a = np.asarray(im, dtype=np.float32)
        quad = esquinas.get(str(f)) if esquinas else None
        suya = exacta
        if imagen is None and k > 0 and dato and dato.get("ref") and (dato.get("tiempos") or {}).get(str(f)) is not None:
            suya = _imagen_de(f"{dato['ref']}@{dato['tiempos'][str(f)]}", (w0, h0))      # el vídeo seguía corriendo en la pantalla
        if quad and k > 0:
            dst = [(x * w0, y * h0) for x, y in quad]
            src = [(0, 0), (w0, 0), (w0, h0), (0, h0)]
            co = _coefs(dst, src)
            def_ = np.asarray(suya.transform((w0, h0), Image.PERSPECTIVE, co, Image.BICUBIC), dtype=np.float32)
            masc = np.asarray(Image.new("L", (w0, h0), 255).transform((w0, h0), Image.PERSPECTIVE, co, Image.BILINEAR), dtype=np.float32) / 255.0
            m = (masc * peso)[..., None]
            out = a * (1.0 - m) + def_ * m
        else:
            out = a * (1.0 - peso) + (ex if suya is exacta else np.asarray(suya, dtype=np.float32)) * peso
        res = Image.fromarray(np.clip(out + 0.5, 0, 255).astype(np.uint8))
        if ruta.lower().endswith(".png"):
            res.save(ruta, compress_level=4)
        else:
            res.save(ruta, quality=95, subsampling=0)
        tocados.append(ruta)
    print(f"[funde] {donde}: {len(tocados)} fotogramas hacia la imagen exacta ({'deformada a la pantalla' if esquinas else 'a cuadro completo'})")
    return tocados


def compara(render, imagen, salida=None, etiqueta=True):
    """Pone lado a lado un fotograma 3D y la imagen exacta del clip (una ruta o «k01.1@2.958») con su diferencia x4
    debajo, y dice cuánto se parecen (0-255). Devuelve (diferencia_media, percentil_95, ruta_de_la_comparación)."""
    import numpy as np
    from PIL import Image, ImageDraw
    a = Image.open(render).convert("RGB")
    b = _imagen_de(imagen, a.size)
    na, nb = np.asarray(a, dtype=np.float32), np.asarray(b, dtype=np.float32)
    d = np.abs(na - nb)
    media, p95 = float(d.mean()), float(np.percentile(d.max(axis=2), 95))
    sesgo = (na - nb).mean(axis=(0, 1))
    w, h = a.size
    lienzo = Image.new("RGB", (w * 2, h + h // 2), (0, 0, 0))
    lienzo.paste(a, (0, 0))
    lienzo.paste(b, (w, 0))
    dif = Image.fromarray(np.clip(d * 4.0, 0, 255).astype(np.uint8)).resize((w // 2, h // 2), Image.LANCZOS)
    lienzo.paste(dif, (0, h))
    mitad = Image.new("RGB", (w, h))                                   # mitad izquierda del 3D, mitad derecha del clip
    mitad.paste(a.crop((0, 0, w // 2, h)), (0, 0))
    mitad.paste(b.crop((w // 2, 0, w, h)), (w // 2, 0))
    lienzo.paste(mitad.resize((w // 2, h // 2), Image.LANCZOS), (w // 2, h))
    if etiqueta:
        dr = ImageDraw.Draw(lienzo)
        for (x, y), t in (((12, 10), "3D (render)"), ((w + 12, 10), "clip real"), ((12, h + 10), "diferencia x4"),
                          ((w // 2 + 12, h + 10), "mitad 3D | mitad clip")):
            dr.text((x, y), t, fill=(255, 214, 10))
        dr.text((w + w // 2 + 12, h + 10), f"dif. media {media:.2f}/255 · p95 {p95:.1f} · sesgo RGB {sesgo[0]:+.1f} {sesgo[1]:+.1f} {sesgo[2]:+.1f}",
                fill=(255, 214, 10))
    salida = salida or os.path.splitext(render)[0] + "_lado.jpg"
    lienzo.save(salida, quality=93)
    print(f"[compara] {os.path.basename(render)}: diferencia media {media:.2f}/255 · p95 {p95:.1f} · sesgo RGB {sesgo.round(2).tolist()} -> {salida}")
    return media, p95, salida


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description="Transiciones: fundir el extremo de un render hacia el clip, comparar, sacar un fotograma.")
    sub = ap.add_subparsers(dest="orden", required=True)
    p = sub.add_parser("funde")
    p.add_argument("carpeta")
    p.add_argument("imagen", nargs="?")
    p.add_argument("--donde", default="final", choices=("final", "inicio"))
    p.add_argument("--n", type=int, default=4)
    p.add_argument("--cuadro-completo", action="store_true")
    p = sub.add_parser("compara")
    p.add_argument("render")
    p.add_argument("imagen")
    p.add_argument("-o", "--salida")
    p = sub.add_parser("fotograma")
    p.add_argument("ref")
    p.add_argument("t", nargs="?", type=float)
    p.add_argument("--ancho", type=int, default=1920)
    a = ap.parse_args()
    if a.orden == "funde":
        funde_extremo(a.carpeta, a.imagen, a.donde, a.n, None if a.cuadro_completo else "auto")
    elif a.orden == "compara":
        compara(a.render, a.imagen, a.salida)
    else:
        print(fotograma_de_clip(a.ref, a.t, a.ancho))
