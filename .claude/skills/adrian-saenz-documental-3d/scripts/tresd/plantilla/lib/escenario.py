"""EL ESCENARIO: el mundo 3D de ESTE vídeo. Este archivo es un punto de partida NEUTRO: se reescribe para cada vídeo.

Qué es: la superficie sobre la que ocurre todo (de qué está hecha), su luz en cada «ambiente» (quién está en escena,
qué momento de la historia es), el fondo y el atrezo que viste cada plano. Sale del tema, como el estilo del vídeo: una
historia de Roma no ocurre sobre el escritorio de un hacker. Antes de tocar nada, escribe el mundo en tresd/BIBLIA.md
(references/3d-mundo.md de la skill dice cómo decidirlo) y mira ejemplos/crackas-3d/lib/mesa.py: es el escenario de otro
vídeo, con cinco ambientes; enseña el oficio, no se copia.

EL CONTRATO (lo que usan el compositor `escena.py`, los enlaces y `hacer.py`; los nombres no se cambian):

    AMBIENTES                      los nombres de las luces de este mundo
    ambiente_de(e) → str           el ambiente de UN plano (tresd/ambientes.json; si no, el de su capítulo; si no, el de serie)
    base(ambiente, semilla=1, **kw) → dict
                                   pone la superficie, el fondo y la luz. El dict lleva "suelo" (el objeto de la superficie)
                                   y, por nombre, cada luz y cada cosa que una pieza pueda querer retocar (`con_base`).
    vestir(ambiente, zona_libre, semilla=1, **kw) → [raíces]
                                   viste alrededor de la pieza sin pisar su huella ni el pasillo por el que mira la cámara
    SOPORTES (opcional)            objetos de este mundo que pueden llevar un fotograma del vídeo real para los enlaces
                                   (una pantalla, un marco, una tablilla): ver enlaces.py
    CIELO (opcional)               el color del vacío más allá del fondo (casi negro)

Convenios de la caja (comun.py): 1 unidad = 10 cm (`cm(1.8)` es una tecla); Z arriba; la superficie es Z=0; la cámara
mira hacia +Y. La pieza de cada plano se construye alrededor del origen. Todo lo que se cree aquí lo recoge el
compositor y lo coloca en la estación que toque: no pongas cámaras ni toques el render.

Normas de imagen que este archivo tiene que cumplir (references/3d-mundo.md): poca luz y bien puesta (la mayor parte del
cuadro en sombra, las altas luces solo en cantos y prácticos), negros profundos (bruma fina, nunca una sopa), una luz
cálida contra una fría en cada cuadro y un fondo con puntos de luz que, desenfocados, den profundidad.
"""
import json
import math
import os
import random

from comun import (MUNDO, PAL, TRESD, bruma, caja, cm, luz, mat_emision, mat_mesa, mat_simple, mat_volumen, motas, pon_mat,
                   prim, vacio)

AMBIENTES = ("penumbra", "calido")
AMBIENTE_POR_DEFECTO = "penumbra"
CIELO = (0.002, 0.003, 0.004)


def ambiente_de(e):
    """El ambiente de UN plano: el apuntado para él en tresd/ambientes.json ({id: ambiente}); si no, el de su capítulo
    (tresd/mundo.json → "ambiente_de_capitulo": {"c01": …}); si no, el de serie."""
    ruta = os.path.join(TRESD, "ambientes.json")
    if os.path.exists(ruta):
        with open(ruta, encoding="utf-8") as fh:
            amb = json.load(fh).get(e["id"])
        if amb in AMBIENTES:
            return amb
        if amb:
            print(f"[aviso] {e['id']}: ambientes.json pide «{amb}», que este escenario no tiene; va con el de su capítulo")
    amb = (MUNDO.get("ambiente_de_capitulo") or {}).get(e.get("cap"))
    return amb if amb in AMBIENTES else AMBIENTE_POR_DEFECTO


def luces_fondo(n=22, zona=((-30, 22, 1.0), (30, 34, 12.0)), colores=None, radio=(0.03, 0.09), fuerza=(4.0, 16.0), semilla=3):
    """Puntos de luz lejanos (pilotos, velas, la calle, lo que tenga este mundo): desenfocados son los discos del fondo."""
    rnd = random.Random(semilla)
    colores = colores or [PAL["calida"], PAL["fria"], PAL["acento"]]
    (x0, y0, z0), (x1, y1, z1) = zona
    objs = []
    for i in range(n):
        c = rnd.choice(colores)
        o = prim('ico', f"punto_{i:02d}", loc=(rnd.uniform(x0, x1), rnd.uniform(y0, y1), rnd.uniform(z0, z1)), sub=1)
        r = rnd.uniform(*radio)
        o.scale = (r, r, r)
        pon_mat(o, mat_emision(f"punto_m_{i:02d}", c, rnd.uniform(*fuerza)))
        objs.append(o)
    return objs


def base(ambiente=AMBIENTE_POR_DEFECTO, tam=(90.0, 70.0), con_bruma=True, con_motas=True, con_fondo=True, semilla=1):
    """Pone la superficie, el fondo y la luz del ambiente. Devuelve un dict con los objetos por nombre."""
    r = {"ambiente": ambiente}
    suelo = prim('plano', "suelo", escala=(tam[0], tam[1], 1))
    r["suelo"] = suelo
    y_fondo = tam[1] / 2.0

    if ambiente == 'penumbra':
        # una superficie oscura; contraluz frío desde el fondo, una luz cálida y rasante por la derecha, relleno muy suave
        pon_mat(suelo, mat_mesa("suelo_m", (0.010, 0.012, 0.016), (0.026, 0.03, 0.038), (0.2, 0.5)))
        r["contra"] = luz('AREA', "L_contra", loc=(0, cm(70), cm(38)), energia=260, color=PAL["fria"], tam=cm(60), tam_y=cm(34),
                          objetivo=(0, 0, cm(2)))
        r["rasante"] = luz('SPOT', "L_rasante", loc=(cm(170), cm(60), cm(70)), energia=5200, color=PAL["calida"], cono=26, mezcla=0.6,
                           blando=0.03, objetivo=(0, cm(4), 0))
        # relleno frontal muy suave: lo que mira a cámara (las letras) se tiene que leer
        r["relleno"] = luz('AREA', "L_relleno", loc=(-cm(40), -cm(110), cm(70)), energia=240, color=(0.62, 0.74, 1.0), tam=cm(120),
                           objetivo=(0, 0, cm(3)))
        color_pared, color_bruma, densidad = (0.006, 0.007, 0.009), (0.75, 0.82, 1.0), 0.010
        colores_fondo = [PAL["fria"], PAL["fria"], PAL["calida"], PAL["acento"]]

    elif ambiente == 'calido':
        # la misma superficie con otra luz: un charco cálido que cae desde la izquierda y una ventana fría al fondo
        pon_mat(suelo, mat_mesa("suelo_m", (0.020, 0.012, 0.007), (0.048, 0.027, 0.014), (0.16, 0.42)))
        r["charco"] = luz('SPOT', "L_charco", loc=(-cm(42), cm(26), cm(46)), energia=5200, color=PAL["calida"], cono=74, mezcla=0.7,
                          blando=0.06, objetivo=(cm(4), -cm(2), 0))
        r["ventana"] = luz('AREA', "L_ventana", loc=(cm(120), cm(90), cm(80)), energia=1100, color=(0.5, 0.66, 1.0), tam=cm(90), tam_y=cm(140),
                           objetivo=(0, 0, cm(2)))
        r["relleno"] = luz('AREA', "L_relleno", loc=(cm(20), -cm(110), cm(60)), energia=170, color=(1.0, 0.89, 0.77), tam=cm(120),
                           objetivo=(0, 0, cm(3)))
        color_pared, color_bruma, densidad = (0.012, 0.008, 0.005), (1.0, 0.9, 0.78), 0.008
        colores_fondo = [PAL["calida"], PAL["calida"], PAL["fria"], PAL["acento"]]

    else:
        raise ValueError(f"ambiente desconocido: {ambiente} (este escenario tiene: {', '.join(AMBIENTES)})")

    if con_fondo:
        pared = prim('plano', "pared", loc=(0, y_fondo + cm(60), cm(120)), rot=(math.radians(90), 0, 0), escala=(tam[0] * 1.6, cm(300), 1))
        pon_mat(pared, mat_simple("pared_m", color_pared, 0.9))
        r["pared"] = pared
        r["puntos"] = luces_fondo(18, ((-tam[0] * 0.45, y_fondo * 0.7, 0.4), (tam[0] * 0.45, y_fondo + cm(40), cm(70))), colores_fondo,
                                  semilla=semilla)
    if con_bruma:
        r["bruma"] = bruma("bruma", (0, cm(20), cm(40)), (tam[0], tam[1] * 1.2, cm(80)), mat_volumen("bruma_m", densidad, color_bruma, 0.4, ruido_escala=0.22))
    if con_motas:
        r["motas"] = motas(n=220, caja_=((-cm(90), -cm(60), cm(1)), (cm(90), cm(70), cm(55))), semilla=semilla)
    return r


def vestir(ambiente=AMBIENTE_POR_DEFECTO, zona_libre=((-2.5, -1.5), (2.5, 2.0)), semilla=1, densidad=1.0):
    """Viste la superficie ALREDEDOR de `zona_libre` ((x0, y0), (x1, y1), en unidades): la huella de la pieza del plano.

    DE ARRANQUE solo pone unos bultos oscuros con el canto biselado detrás y a los lados de la pieza, para que haya
    capas de profundidad en las pruebas. Sustitúyelos por el atrezo de TU mundo (lo que habría sobre esa superficie en
    esa historia), modelado con el mismo cuidado que las piezas: se ve en macro. Reglas que tiene que cumplir:
      · nada dentro de `zona_libre` ni en el pasillo entre la pieza y la cámara (que mira desde -Y);
      · nada a más de 1,1 m del centro de la zona (no se invade la estación vecina de una racha);
      · objetos enteros: ninguno atravesado por otro ni cortado por el borde de la superficie (el fallo que más se ve);
      · cada semilla, un desorden distinto; `densidad` 0 = nada. Devuelve la lista de raíces.
    Un fondo limpio es mejor que un fondo con un fallo: ante la duda, menos cosas."""
    if densidad <= 0:
        return []
    rnd = random.Random(f"vestir-{ambiente}-{semilla}")
    (xa, ya), (xb, yb) = zona_libre
    x0, x1, y0, y1 = min(xa, xb), max(xa, xb), min(ya, yb), max(ya, yb)
    xc = (x0 + x1) / 2.0
    mat = mat_simple("bulto_m", (0.02, 0.021, 0.024), 0.42)
    raices = []
    # detrás de la pieza, hacia los lados (el centro se deja limpio para lo que haya de leerse delante), y dos en los flancos
    sitios = [(xc + s * rnd.uniform(cm(18), cm(46)), y1 + rnd.uniform(cm(14), cm(40))) for s in (-1, 1)]
    sitios += [(x0 - rnd.uniform(cm(26), cm(48)), rnd.uniform(y0, y1 + cm(20))), (x1 + rnd.uniform(cm(26), cm(48)), rnd.uniform(y0, y1 + cm(20)))]
    for i, (x, y) in enumerate(sitios[:max(1, int(round(4 * densidad)))]):
        ancho, fondo, alto = cm(rnd.uniform(7, 16)), cm(rnd.uniform(5, 11)), cm(rnd.uniform(2.5, 9))
        raiz = vacio(f"bulto_{semilla}_{i}", (x, y, 0.0))
        raiz.rotation_euler = (0, 0, math.radians(rnd.uniform(-35, 35)))
        o = caja(f"bulto_{semilla}_{i}_c", (ancho, fondo, alto), loc=(0, 0, alto / 2.0), bisel_r=cm(0.35))
        o.parent = raiz
        pon_mat(o, mat)
        raices.append(raiz)
    return raices


# Soportes propios de este mundo para los enlaces con el vídeo real (opcional). Cada uno:
#   "nombre": {"crea": función(loc, rot_z, nombre) → (raíz, cristal),   el cristal es un plano con UV 0-1 (como el de comun.pantalla)
#              "radio": 2.3,            su huella sobre la superficie, en unidades
#              "tumbado": False,        True si descansa sobre la superficie (un móvil, una tablilla)
#              "giro_imagen": None,     grados que hay que girar la imagen en el cristal (270 en un móvil en vertical)
#              "luz": 15.0}             cuánta luz echa la imagen sobre lo que tiene alrededor
SOPORTES = {}
