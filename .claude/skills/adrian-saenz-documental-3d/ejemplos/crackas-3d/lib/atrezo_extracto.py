# EXTRACTO de tresd/lib/atrezo.py de «Crackas With Attitude» (el original son unas 3.800 líneas de objetos de ESE mundo).
# Está aquí para LEERLO, no para ejecutarlo: faltan las herramientas de modelado (`_P`, `_malla`, `_sup`…) y casi
# todos los objetos. Enseña tres cosas: cómo se documenta un atrezo (la cabecera), cómo es un objeto (`movil`, que
# devuelve la raíz y el cristal donde va una imagen) y cómo se viste un plano sin pisar la pieza ni el pasillo de
# la cámara (`vestir`, por capas de profundidad).
"""El atrezo de la mesa: los objetos que visten cada plano (primer término desenfocado, fondo, detalle) y los que
hacen de protagonistas en las piezas.

Modelos DE VERDAD para verlos en macro (bisel en cada canto, juntas, tornillos, ranuras, desgaste). Medidas reales en
centímetros; el origen de cada objeto es el centro de su base, sobre Z=0, y «de frente» es mirando a -Y.

Todas devuelven la raíz (un vacío al que cuelga todo), salvo las que llevan una superficie para una imagen y tienen
parámetro `mat` delante: `monitor`, `movil`, `portatil`, `tableta`, `marco_foto` y `mesa_luz` devuelven (raíz, cristal). Sin material,
el cristal es una pantalla apagada (vidrio negro con huellas).

  · DIGITAL: teclado (y `teclas()`), tecla_suelta, raton, monitor, portatil, tableta, movil, router, servidor,
    disco_duro, usb, regleta, torre_pc, cascos, micro_brazo, mando_consola, mando_tv
  · OFICIAL: carpeta, folios_censurados, taco_folios, bandeja_documentos, archivador_az, sello_caucho y tampon_tinta,
    grapadora, taladro_papel, clip, boligrafo, postit, libreta, flexo, telefono, micro_sala, tarjeta_acreditacion,
    marco_foto, mesa_luz, bolsa_pruebas, caja_precintada, esposas, portafolios
  · y además: taza, lata, cable, cable_rizado, guirnalda_luces, `enciende()` (pilotos) y `vestir()`.
  · Hechos pero FUERA de `vestir` por la orden de los dos registros (nada retro-mecánico): etiquetadora,
    calendario_taco, agenda_giratoria, grabador_video, cinta_vhs. Úsalos solo si el director los pide.

Piezas con nombre propio, pensadas para animarlas o ponerles una imagen (ver cada docstring):
  `<teclado>_k<fila>_<i>` (cada tecla) · `<disco>_plato` · `<torre>_ventilador[2|3]` · `<telefono>_auricular` y
  `<telefono>_rizado` · `<micro>_piloto` y `<video>_piloto` (con `enciende()`) · `<video>_trampilla` ·
  `<postit>_hoja` · `<calendario>_hoja` · `<agenda>_rueda` y `<agenda>_ficha` · `<cinta>_etiqueta` y `<cinta>_lomo` ·
  `<bolsa>_etiqueta` · `<acreditacion>_tarjeta` · `<marco>_foto` · `<etiquetadora>_ranura` · `<sello>_almohadilla` ·
  `<censurados>_hoja` · `<bandeja>_hoja` · `<archivador>_etiqueta`.

Cómo está hecho (por si hay que tocar algo):
- Cada objeto se modela EN CENTÍMETROS dentro de un `_P` (un bmesh con varios materiales) y sale como UNA malla ya
  biselada y con las normales pesadas, sin modificadores. Las mallas y los materiales se guardan por nombre
  (`atz_…`): pedir dos veces el mismo objeto reutiliza los datos (instancias).
- Solo son objetos aparte las piezas que alguien puede querer animar o texturar (la lista de arriba).
- `vestir()` coloca lo propio de cada ambiente sin pisar la zona de la pieza ni el pasillo por el que mira la cámara.
"""
import math
import random

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

from comun import (F_COND, F_MONO, NB, PAL, caja, cm, emparenta, enlaza, fcurvas, fuente, hexa, luz as _luz_escena, mat_emision, mat_goma,
                   mat_metal, mat_plastico, mat_simple, pantalla, pon_mat, prim, tubo, vacio)

_R = math.radians


# […]


def movil(loc=(0, 0, 0), rot_z=0.0, mat=None, nombre="movil"):
    """Móvil tumbado boca arriba (7 x 14,5 x 0,75 cm, de los de botón redondo). El cristal es 9:16 exacto (6,3 x 11,2 cm),
    vertical, y mira al techo. Devuelve (raíz, cristal)."""
    r = _raiz(nombre, loc, rot_z)
    W, L, H = 7.0, 14.5, 0.75
    m_alu = _sup("atz_movil_alu", (0.16, 0.165, 0.175), (0.26, 0.4), metal=1.0, grano=0.0, cepillado=0.02, rayas=0.1, polvo=0.2)
    m_vid = _sup("atz_movil_vidrio", (0.006, 0.007, 0.009), (0.05, 0.22), esc=7.0, grano=0.0, huellas=0.06, polvo=0.3, barniz=0.6)
    m_acero = _m_acero()
    m_lente = _sup("atz_lente", (0.01, 0.012, 0.03), (0.02, 0.06), grano=0.0, barniz=1.0)

    def haz(p):
        p.caja((W, L, H - 0.03), m_alu, (0, 0, (H - 0.03) / 2.0), bisel=0.2, seg=3, radio=1.05, rseg=8)
        p.prisma(_rect_r(W - 0.22, L - 0.22, 0.95, 8), 0.035, m_vid, (0, 0, H - 0.035), bisel=0.012, seg=1)
        # botón redondo (el círculo), auricular, cámara y sensor
        p.toro(0.52, 0.035, m_acero, (0, -6.3, H + 0.002), seg=32, seg2=6, esc_z=0.5)
        p.cil(0.5, 0.01, _sup("atz_movil_boton", (0.01, 0.011, 0.013), (0.2, 0.34), grano=0.0, huellas=0.1), (0, -6.3, H), seg=32)
        p.caja((1.05, 0.14, 0.008), _m_negro(), (0, 6.35, H + 0.002), radio=0.06, rseg=3)
        p.cil(0.13, 0.008, m_lente, (-1.15, 6.35, H + 0.002), seg=16)
        p.toro(0.14, 0.014, m_acero, (-1.15, 6.35, H + 0.003), seg=16, seg2=4)
        p.cil(0.06, 0.008, m_lente, (0, 6.75, H + 0.002), seg=10)
        # botones: volumen y silencio a la izquierda, encendido a la derecha
        for y, l in ((2.9, 0.95), (1.7, 0.95)):
            p.caja((0.1, l, 0.22), m_alu, (-W / 2.0 - 0.02, y, H / 2.0), bisel=0.04, seg=2)
        p.caja((0.1, 0.5, 0.2), m_alu, (-W / 2.0 - 0.02, 4.3, H / 2.0), bisel=0.04, seg=2)
        p.caja((0.1, 1.0, 0.22), m_alu, (W / 2.0 + 0.02, 3.2, H / 2.0), bisel=0.04, seg=2)
        p.caja((0.02, 1.6, 0.16), _m_negro(), (W / 2.0 + 0.004, -0.5, H / 2.0))          # la bandeja de la tarjeta
        # canto de abajo: puerto, altavoz, micrófono y dos tornillos
        p.caja((0.86, 0.03, 0.26), _m_negro(), (0, -L / 2.0 - 0.004, H / 2.0 - 0.02))
        for i in range(6):
            p.cil(0.055, 0.03, _m_negro(), (1.25 + i * 0.26, -L / 2.0 - 0.004, H / 2.0 - 0.02), rot=(_R(90), 0, 0), seg=8)
        for i in range(2):
            p.cil(0.055, 0.03, _m_negro(), (-1.3 - i * 0.26, -L / 2.0 - 0.004, H / 2.0 - 0.02), rot=(_R(90), 0, 0), seg=8)
        for sx in (-0.72, 0.72):
            p.tornillo(m_acero, _m_negro(), (sx, -L / 2.0 - 0.002, H / 2.0 - 0.02), rot=(_R(90), 0, 0), r=0.07, alto=0.01, tipo='torx')
        for y in (-5.2, 5.2):       # las rayas de antena del canto
            for sx in (-1, 1):
                p.caja((0.02, 0.14, H - 0.25), _sup("atz_movil_antena", (0.05, 0.05, 0.055), (0.4, 0.5), grano=0.0), (sx * (W / 2.0 + 0.002), y, H / 2.0))
    _cuelga(nombre + "_c", _malla("atz_movil", haz), r)
    cristal = prim('plano', nombre + "_cristal", loc=(0, 0, cm(H + 0.02)), escala=(cm(6.3), cm(11.2), 1))
    cristal.parent = r
    pon_mat(cristal, mat or _m_cristal_apagado())
    return r, cristal


# […]


# ───────────────────────────── vestir ─────────────────────────────


def _m_pantalla_tenue(tipo="codigo", fuerza=0.55):
    """Una pantalla encendida para el fondo, que no se puede leer: 'codigo' (renglones de colores sobre negro, como una
    terminal) o 'movil' (un degradado con dos avisos). Poca luz: es un práctico, no un foco."""
    clave = f"atz_pantalla_{tipo}_{fuerza:.2f}"
    m = bpy.data.materials.get(clave)
    if m is not None:
        return m
    b = NB(clave)
    b.pon('Base Color', (0.0, 0.0, 0.0)).pon('Roughness', 0.14).pon('Coat Weight', 0.5)
    sep = b.n('ShaderNodeSeparateXYZ')
    b.une(b.coord('UV'), sep.inputs[0])
    u, v = sep.outputs['X'], sep.outputs['Y']
    if tipo == 'codigo':
        fv = _op(b, 'MULTIPLY', v, 30.0)
        fila, dentro = _op(b, 'FLOOR', fv), _op(b, 'FRACT', fv)
        wn = b.n('ShaderNodeTexWhiteNoise')
        wn.noise_dimensions = '1D'
        b.une(fila, wn.inputs['W'])
        val = wn.outputs['Value']
        sangria = _op(b, 'MULTIPLY', _op(b, 'FLOOR', _op(b, 'MULTIPLY', _op(b, 'FRACT', _op(b, 'MULTIPLY', val, 7.31)), 4.0)), 0.045)
        fin = _op(b, 'ADD', b.rango(val, (0.0, 1.0), (0.12, 0.8)), sangria)
        renglon = _op(b, 'MULTIPLY', b.rango(dentro, (0.28, 0.34), (0.0, 1.0)), b.rango(dentro, (0.66, 0.72), (1.0, 0.0)))
        tramo = _op(b, 'MULTIPLY', _op(b, 'LESS_THAN', u, fin), _op(b, 'GREATER_THAN', u, _op(b, 'ADD', sangria, 0.03)))
        comb = b.n('ShaderNodeCombineXYZ')
        b.une(_op(b, 'FLOOR', _op(b, 'MULTIPLY', u, 28.0)), comb.inputs['X'])
        b.une(fila, comb.inputs['Y'])
        wn2 = b.n('ShaderNodeTexWhiteNoise')
        wn2.noise_dimensions = '2D'
        b.une(comb.outputs[0], wn2.inputs['Vector'])
        palabra = _op(b, 'MULTIPLY', _op(b, 'GREATER_THAN', wn2.outputs['Value'], 0.22), _op(b, 'GREATER_THAN', val, 0.2))
        tinta = _op(b, 'MULTIPLY', _op(b, 'MULTIPLY', renglon, tramo), palabra)
        color = b.rampa(_op(b, 'FRACT', _op(b, 'MULTIPLY', val, 3.77)), [(0.0, (0.4, 0.55, 0.9)), (0.55, (0.4, 0.55, 0.9)), (0.66, (0.3, 0.75, 0.5)), (0.88, (0.85, 0.6, 0.3))])
        b.pon('Emission Color', b.mezcla((0.003, 0.006, 0.012), color, tinta))
    else:
        grad = b.mezcla((0.015, 0.04, 0.16), (0.14, 0.06, 0.2), v)
        t1 = _op(b, 'MULTIPLY', b.rango(v, (0.44, 0.447), (0.0, 1.0)), b.rango(v, (0.513, 0.52), (1.0, 0.0)))
        t2 = _op(b, 'MULTIPLY', b.rango(v, (0.55, 0.557), (0.0, 1.0)), b.rango(v, (0.623, 0.63), (1.0, 0.0)))
        lados = _op(b, 'MULTIPLY', b.rango(u, (0.07, 0.085), (0.0, 1.0)), b.rango(u, (0.915, 0.93), (1.0, 0.0)))
        b.pon('Emission Color', b.mezcla(grad, (0.4, 0.45, 0.6), _op(b, 'MULTIPLY', _op(b, 'MAXIMUM', t1, t2), lados)))
    b.pon('Emission Strength', fuerza)
    return b.mat


def _casco_convexo(pts):
    pts = sorted(set((round(x, 6), round(y, 6)) for x, y in pts))
    if len(pts) <= 2:
        return pts
    cruz = lambda o, a, b: (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    inf, sup = [], []
    for p in pts:
        while len(inf) >= 2 and cruz(inf[-2], inf[-1], p) <= 0:
            inf.pop()
        inf.append(p)
    for p in reversed(pts):
        while len(sup) >= 2 and cruz(sup[-2], sup[-1], p) <= 0:
            sup.pop()
        sup.append(p)
    return inf[:-1] + sup[:-1]


def _se_tocan(A, B, margen=0.0):
    """¿Dos polígonos convexos están a menos de `margen` uno de otro? (ejes separadores)"""
    for P in (A, B):
        n = len(P)
        for i in range(n):
            ax, ay = P[i]
            bx, by = P[(i + 1) % n]
            nx, ny = by - ay, ax - bx
            l = math.hypot(nx, ny)
            if l < 1e-9:
                continue
            nx, ny = nx / l, ny / l
            pa = [x * nx + y * ny for x, y in A]
            pb = [x * nx + y * ny for x, y in B]
            if max(pa) + margen <= min(pb) or max(pb) + margen <= min(pa):
                return False
    return True


def _huella(x, y, rot, rect):
    """Las cuatro esquinas, ya en la mesa, de un rectángulo local (x0, y0, x1, y1) en cm."""
    c, s = math.cos(rot), math.sin(rot)
    return [(x + cm(a) * c - cm(b) * s, y + cm(a) * s + cm(b) * c) for a, b in ((rect[0], rect[1]), (rect[2], rect[1]), (rect[2], rect[3]), (rect[0], rect[3]))]


def _catalogo_vestir():
    """Lo que `vestir` sabe colocar. Cada tipo: su huella local en cm (x0, y0, x1, y1), cuánto puede girar respecto a
    «de frente a la cámara» (pi = da igual), cómo se hace → lista de raíces, el carril de su cable (o None) y si
    lleva algún punto de luz."""
    G = globals()
    C = {}

    def alta(tipo, huella, giro, hace, carril=None, luz=False, alto=3.0, pide=None):
        if pide is None or pide in G:
            C[tipo] = {"huella": huella, "giro": giro, "hace": hace, "carril": carril, "luz": luz, "alto": alto}

    def con_hermana(raiz, nombre_hermana):
        o = bpy.data.objects.get(nombre_hermana)
        return [raiz] + ([o] if o is not None else [])

    def pila(fn, n, alto_cm, l, r, nm, rnd, giro=0.3, **kw):
        out = []
        for k in range(n):
            out.append(fn((l[0] + rnd.uniform(-cm(0.6), cm(0.6)), l[1] + rnd.uniform(-cm(0.6), cm(0.6)), l[2] + k * cm(alto_cm)), r + rnd.uniform(-giro, giro),
                          nombre=f"{nm}_{k}", **kw))
        return out

    def carpetas(l, r, nm, c, rnd):
        n = rnd.choice([1, 2, 2, 3])
        out = pila(carpeta, n, 0.62, l, r, nm, rnd, 0.22)
        if rnd.random() < 0.6:
            out.append(boligrafo((l[0] + rnd.uniform(-cm(4), cm(4)), l[1] + rnd.uniform(-cm(6), cm(6)), l[2] + n * cm(0.62) + cm(0.3)), rnd.uniform(-math.pi, math.pi), nm + "_boli"))
        return out

    def archivadores(l, r, nm, c, rnd):
        n = rnd.choice([2, 3, 3, 4])
        co, si = math.cos(r), math.sin(r)
        out = []
        for k in range(n):
            dx = cm((k - (n - 1) / 2.0) * 7.9)
            out.append(archivador_az((l[0] + dx * co, l[1] + dx * si, l[2]), r + rnd.uniform(-0.03, 0.03), f"{nm}_{k}"))
        return out

    def servidores(l, r, nm, c, rnd):
        out, z = [], 0.0
        for k, u in enumerate(rnd.choice([(2, 1), (2, 2), (1, 2, 1), (2, 1, 1)])):
            out.append(servidor((l[0], l[1], l[2] + cm(z)), r + rnd.uniform(-0.02, 0.02), f"{nm}_{k}", unidades=u, con_cable=c and k == 0))
            z += 4.4 * u
        return out

    pi = math.pi
    alta("teclado", (-19, -7.5, 19, 8.5), 0.35, lambda l, r, n, c, rnd: [teclado(l, r, n, con_cable=c)], (-16, 8.5, -5, 36), True, 4)
    alta("teclado_fuerte", (-19, -7.5, 19, 8.5), 0.35, lambda l, r, n, c, rnd: [teclado(l, r, n, retro=1.5, con_cable=c)], (-16, 8.5, -5, 36), True, 4)
    alta("raton", (-4, -6.5, 4, 7.2), 0.6, lambda l, r, n, c, rnd: [raton(l, r, n, con_cable=c)], (-4, 7.2, 4, 33), True, 4)
    alta("lata", (-3.2, -3.2, 3.2, 3.2), pi, lambda l, r, n, c, rnd: [lata(l, n, r)], None, True, 13)
    alta("taza", (-4.6, -4.6, 7.6, 4.6), pi, lambda l, r, n, c, rnd: [taza(l, n, r)], None, False, 9)
    alta("cascos", (-11.5, -16.5, 11.5, 6.5), 1.3, lambda l, r, n, c, rnd: [cascos(l, r, n, con_cable=c)], (-12.5, 6.5, -4, 27), True, 21)
    alta("cascos_fuerte", (-11.5, -16.5, 11.5, 6.5), 1.3, lambda l, r, n, c, rnd: [cascos(l, r, n, luz=1.0, con_cable=c)], (-12.5, 6.5, -4, 27), True, 21)
    alta("router", (-12, -8, 12, 10), 0.5, lambda l, r, n, c, rnd: [router(l, r, n, cables=c)], (-10.5, 10, 9, 42), True, 20)
    alta("movil", (-4, -7.8, 4, 7.8), pi, lambda l, r, n, c, rnd: [movil(l, r, None, n)[0]], None, False, 1)
    alta("movil_on", (-4, -7.8, 4, 7.8), pi, lambda l, r, n, c, rnd: [movil(l, r, _m_pantalla_tenue("movil", 0.7), n)[0]], None, True, 1)
    alta("monitor_codigo", (-21, -4, 21, 17), 0.3, lambda l, r, n, c, rnd: [monitor(l, r, _m_pantalla_tenue("codigo", 0.3), 38.0, n, con_cable=c)[0]], (-9, 17, 9, 40), True, 36)
    alta("flexo", (-15.5, -8, 15.5, 8.5), 0.5, lambda l, r, n, c, rnd: [flexo(l, r, True, n, con_cable=c)], (-5, 8.5, 5, 34), True, 35)
    alta("telefono", (-18, -12.5, 10, 12.5), 0.5, lambda l, r, n, c, rnd: [telefono(l, r, n, con_cable=c)], (1, 12.5, 10, 34), True, 9)
    alta("carpetas", (-13.5, -17.5, 15, 17.5), pi, carpetas, None, False, 2)
    alta("boligrafo", (-7.4, -0.9, 7.4, 0.9), pi, lambda l, r, n, c, rnd: [boligrafo(l, r, n)])
    alta("clip", (-1.8, -0.7, 1.8, 0.7), pi, lambda l, r, n, c, rnd: [clip(l, r, n)])
    alta("postit", (-4.2, -4.2, 4.2, 4.2), 0.6, lambda l, r, n, c, rnd: [postit(l, r, None, n)])
    alta("usb", (-1.2, -3.2, 1.2, 3.2), pi, lambda l, r, n, c, rnd: [usb(l, r, n)], None, True, 1)
    alta("disco", (-5.4, -7.9, 5.4, 7.7), pi, lambda l, r, n, c, rnd: [disco_duro(l, r, True, n)], None, True, 3)
    alta("pila_discos", (-6.8, -9.0, 6.8, 9.0), pi, lambda l, r, n, c, rnd: pila(disco_duro, rnd.choice([2, 3, 3, 4]), 2.63, l, r, n, rnd, 0.3, abierto=False), None, False, 9)
    alta("sello", (-4, -3.5, 18.5, 9.0), 0.7, lambda l, r, n, c, rnd: con_hermana(sello_caucho(l, r, n, forma=rnd.choice(['rect', 'rect', 'redondo'])), n + "_almohadilla"), None, False, 8)
    alta("micro_sala", (-6.2, -8, 6.2, 9), 0.4, lambda l, r, n, c, rnd: [micro_sala(l, r, n, encendido=rnd.random() < 0.6, con_cable=c)], (-4, 9, 4, 32), True, 41)
    alta("portatil", (-17, -12, 17, 16), 0.4, lambda l, r, n, c, rnd: [portatil(l, r, _m_pantalla_tenue("codigo", 0.45), rnd.uniform(100, 120), n)[0]], None, True, 23)
    # los que van llegando
    alta("regleta", (-16, -4, 16, 4), pi, lambda l, r, n, c, rnd: [G["regleta"](l, r, n, con_cable=c)], (-25, -18.5, 8.5, 26.5), True, 5, "regleta")
    alta("libreta", (-8.5, -11.5, 8.5, 11.5), pi, lambda l, r, n, c, rnd: [G["libreta"](l, r, n)], None, False, 2, "libreta")
    alta("grapadora", (-2.8, -8.5, 2.8, 8.5), pi, lambda l, r, n, c, rnd: [G["grapadora"](l, r, n)], None, False, 6, "grapadora")
    alta("bolsa", (-9, -13, 9, 13), pi, lambda l, r, n, c, rnd: [G["bolsa_pruebas"](l, r, n)], None, True, 1, "bolsa_pruebas")
    alta("torre", (-11.5, -24, 11.5, 24), 0.5, lambda l, r, n, c, rnd: [G["torre_pc"](l, r, n)], None, True, 46, "torre_pc")
    alta("micro_brazo", (-9, -30, 9, 9), 0.5, lambda l, r, n, c, rnd: [G["micro_brazo"](l, r, n)], None, True, 40, "micro_brazo")
    alta("mando", (-8.5, -6, 8.5, 6), pi, lambda l, r, n, c, rnd: [G["mando_consola"](l, r, n)], None, True, 5, "mando_consola")
    alta("caja", (-17, -22, 17, 22), 0.6, lambda l, r, n, c, rnd: [G["caja_precintada"](l, r, n)], None, False, 28, "caja_precintada")
    alta("esposas", (-9.5, -5.5, 9.5, 5.5), pi, lambda l, r, n, c, rnd: [G["esposas"](l, r, n)], None, True, 2, "esposas")
    alta("folios", (-11.5, -16, 11.5, 16), pi, lambda l, r, n, c, rnd: [G["taco_folios"](l, r, n)], None, False, 5, "taco_folios")
    alta("portafolios", (-23, -6.5, 23, 6.5), 0.7, lambda l, r, n, c, rnd: [G["portafolios"](l, r, n)], None, False, 33, "portafolios")
    alta("acreditacion", (-19.5, -6, 4, 21), pi, lambda l, r, n, c, rnd: [tarjeta_acreditacion(l, r, n)], None, False, 1)
    alta("tableta_on", (-12.5, -9, 12.5, 9), pi, lambda l, r, n, c, rnd: [tableta(l, r, _m_pantalla_tenue("movil", 0.6), n)[0]], None, True, 1)
    alta("censurados", (-13.5, -17.5, 13.5, 17.5), pi, lambda l, r, n, c, rnd: [folios_censurados(l, r, n, rnd.choice([3, 5, 6, 8]))], None, False, 1)
    alta("bandeja", (-13.8, -18, 13.8, 18), 0.6, lambda l, r, n, c, rnd: [bandeja_documentos(l, r, n)], None, False, 7)
    alta("taladro", (-14, -5.8, 6.5, 5.8), pi, lambda l, r, n, c, rnd: [taladro_papel(l, r, n)], None, False, 6)
    alta("archivadores", (-16.5, -15, 16.5, 15), 0.4, archivadores, None, False, 32)
    alta("servidores", (-23, -22, 23, 21), 0.35, servidores, (-12, 21, 19, 46), True, 18)
    return C


_VESTIDOS = [0]


def _rect_cm(x0, y0, x1, y1):
    return [(cm(x0), cm(y0)), (cm(x1), cm(y0)), (cm(x1), cm(y1)), (cm(x0), cm(y1))]


def _huellas_pieza():
    """Los rectángulos (x0, y0, x1, y1, en unidades de escena) de lo que la pieza del plano tiene en la mesa: las mallas
    de la estación que el compositor está montando (la última `est<k>_cont`, todavía en el origen). Una pieza puede
    salirse de su `caja` (un folio grande, un cable): con esto los cables sueltos de `vestir` no le pasan por encima."""
    conts = [o for o in bpy.data.objects if o.name.startswith("est") and o.name.endswith("_cont") and o.name[3:-5].isdigit()]
    if not conts:
        return []
    cont = max(conts, key=lambda o: int(o.name[3:-5]))
    try:
        bpy.context.view_layer.update()
    except Exception:
        pass
    rects = []
    for o in cont.children_recursive:
        if o.type != 'MESH':
            continue
        pts = [o.matrix_world @ Vector(c) for c in o.bound_box]
        xs, ys, zs = [q.x for q in pts], [q.y for q in pts], [q.z for q in pts]
        if min(zs) > cm(6.0) or max(xs) - min(xs) > cm(150.0) or max(ys) - min(ys) > cm(150.0):
            continue
        rects.append((min(xs), min(ys), max(xs), max(ys)))
    return rects


def vestir(ambiente='cuarto', zona_libre=((-2.5, -1.5), (2.5, 2.0)), semilla=1, densidad=1.0, camara=None):
    """Viste la mesa ALREDEDOR de `zona_libre` ((x0, y0), (x1, y1), en unidades de escena), donde va la pieza del plano.
    Deja libres la zona y el PASILLO por el que mira la cámara (por defecto, una cámara en -Y, a 55-95 cm según el
    ancho de la zona; `camara` = una posición (x, y, z) o una lista de ellas, si se sabe por dónde anda), y no pone
    nada a más de 1,1 m del centro de la zona (no invade la estación vecina). Cuatro capas, con lo propio del ambiente
    ('cuarto', 'guarida', 'despacho', 'sumario', 'frio'):
      A · primer término: uno o dos bultos pegados al borde del pasillo, cerca de cámara (saldrán desenfocados);
      B · los flancos de la zona;  C · el fondo, más allá de y1, con sus luces;
      D · los laterales, a 40-100 cm a izquierda y derecha: lo que se ve pasar en los barridos, con algún punto de luz.
    Cada semilla da un desorden distinto y nada se atraviesa. `densidad` gradúa cuánto hay (0 = nada). Devuelve la
    lista de raíces."""
    if densidad <= 0:
        return []
    _VESTIDOS[0] += 1
    pref = f"v{_VESTIDOS[0]}_"
    rnd = random.Random(_semilla("vestir", ambiente, semilla))
    (xa, ya), (xb, yb) = zona_libre
    x0, x1, y0, y1 = min(xa, xb), max(xa, xb), min(ya, yb), max(ya, yb)
    xc, yc, hw = (x0 + x1) / 2.0, (y0 + y1) / 2.0, (x1 - x0) / 2.0
    m = cm(2.5)
    Z = [(x0 - m, y0 - m), (x1 + m, y0 - m), (x1 + m, y1 + m), (x0 - m, y1 + m)]
    if camara is None:
        D = min(cm(95.0), max(cm(55.0), 1.6 * (x1 - x0)))
        cams = [(xc - cm(8.0), yc - D), (xc + cm(8.0), yc - D)]
    else:
        lista = [camara] if isinstance(camara[0], (int, float)) else list(camara)
        cams = [(c[0] + dx, c[1]) for c in lista for dx in (-cm(4.0), cm(4.0))]
    ycam = min(c[1] for c in cams)
    K = _casco_convexo(cams + [(x0 - m, y0), (x1 + m, y0), (x1 + m, y1), (x0 - m, y1)])
    RL = 11.0
    cat = _catalogo_vestir()
    ocupado, raices, n_tipo = [], [], {}
    luz_lado = {-1: 0, 1: 0}
    n_fondo = [0]               # cuántas cosas hay detrás de la zona, donde mira la cámara
    depura, fallos = bool(__import__("os").environ.get("ATZ_DEPURA")) or "--atz-depura" in __import__("sys").argv, {}
    UNICOS = ("telefono", "flexo", "micro_sala", "torre", "teclado", "teclado_fuerte", "cascos", "cascos_fuerte", "regleta", "portatil", "grapadora",
              "mando", "micro_brazo", "portafolios", "sello", "libreta", "router", "taza", "esposas", "folios", "acreditacion", "tableta_on",
              "bandeja", "taladro", "monitor_cuarto")

    def ancho_pasillo(y):
        xs = []
        n = len(K)
        for i in range(n):
            (ax, ay), (bx, by) = K[i], K[(i + 1) % n]
            if (ay - y) * (by - y) <= 0 and abs(by - ay) > 1e-9:
                xs.append(ax + (bx - ax) * (y - ay) / (by - ay))
        return (min(xs), max(xs)) if xs else (x0 - m, x1 + m)

    def muestra(capa, s, w, d):
        if capa == 'A':
            if ycam > y0 - cm(30.0):
                return None
            y = rnd.uniform(max(ycam + cm(18.0), y0 - cm(52.0)), y0 - cm(9.0))
            ka, kb = ancho_pasillo(y)
            return ((kb + cm(1.5) + w * 0.5 + rnd.uniform(0.0, cm(3.0))) if s > 0 else (ka - cm(1.5) - w * 0.5 - rnd.uniform(0.0, cm(3.0))), y)
        if capa == 'B':
            dx = cm(3.5) + w / 2.0 + rnd.uniform(0.0, cm(16.0))
            return ((x1 + dx) if s > 0 else (x0 - dx), rnd.uniform(y0 - cm(6.0), y1 + cm(10.0)))
        if capa == 'C':         # casi siempre detrás de la zona, que es el fondo de la cámara, pero hacia sus lados:
            if rnd.random() < 0.75:     # el centro se deja para lo que haya de leerse delante
                return (xc + s * rnd.uniform(min(hw * 0.5, cm(16.0)), hw + cm(16.0)), y1 + cm(7.0) + d / 2.0 + rnd.uniform(0.0, cm(40.0)))
            return (xc + rnd.uniform(-cm(68.0), cm(68.0)), y1 + cm(12.0) + d / 2.0 + rnd.uniform(0.0, cm(36.0)))
        if capa == 'D':
            a, b = max(hw + cm(26.0) + w / 2.0, cm(42.0)), cm(102.0) - w / 2.0
            if a > b:
                return None
            return (xc + s * rnd.uniform(a, b), rnd.uniform(y0 - cm(12.0), y1 + cm(36.0)))
        return None

    def pega(poly, m_pasillo=cm(1.0), m_obj=cm(1.2), radio=RL):
        """Por qué no cabe ahí (o None si cabe)."""
        if any((px - xc) ** 2 + (py - yc) ** 2 > radio * radio for px, py in poly):
            return "lejos"
        if _se_tocan(poly, Z):
            return "zona"
        if _se_tocan(poly, K, m_pasillo):
            return "pasillo"
        return "otro" if any(_se_tocan(poly, o, m_obj) for o in ocupado) else None

    def libre(*a, **k):
        return pega(*a, **k) is None

    pieza = _huellas_pieza()
    mp = cm(2.0)

    def sobre_pieza(q):
        return any(r[0] - mp <= q.x <= r[2] + mp and r[1] - mp <= q.y <= r[3] + mp for r in pieza)

    def toca_pieza(poly):
        xs, ys = [q[0] for q in poly], [q[1] for q in poly]
        return any(min(xs) <= r[2] + mp and max(xs) >= r[0] - mp and min(ys) <= r[3] + mp and max(ys) >= r[1] - mp for r in pieza)

    # Las luces de área que mesa_base pone a ras de mesa (en el sistema de la estación, como la zona): un objeto alto
    # que las atraviesa se lleva un paralelogramo de luz recortado (la de la pantalla del cuarto, al fondo: 60 x 34 cm
    # en (0, 70, 38) cm, inclinada hacia la mesa, ocupa de y = 62 a 78 cm y de z = 23 a 53 cm).
    luces_bajas = {'cuarto': [_rect_cm(-33.0, 59.0, 33.0, 81.0)]}.get(ambiente, [])

    def coloca(tipo, capas, lado=None, pos=None, rot=None, intentos=22, cable=True, escala=None):
        """Pone un `tipo` en la primera de las `capas` donde quepa. Devuelve {'x', 'y', 'rot', 'capa', 'raices'} o None."""
        t = cat.get(tipo)
        if t is None or n_tipo.get(tipo, 0) >= (1 if tipo in UNICOS else 99):
            return None
        h = t["huella"]
        w, d = cm(h[2] - h[0]), cm(h[3] - h[1])
        for capa in capas:
            for _ in range(1 if pos is not None and capa == 'P' else intentos):
                s = lado or rnd.choice((-1, 1))
                p = pos if capa == 'P' else muestra(capa, s, w, d)
                if p is None:
                    break
                g = rot if rot is not None else (rnd.uniform(-t["giro"], t["giro"]) + (rnd.choice((0.0, math.pi)) if t["giro"] > 3.0 else 0.0))
                poly = _huella(p[0], p[1], g, h)
                motivo = pega(poly, cm(1.5) if capa == 'A' else cm(1.0))
                if not motivo and t["alto"] > 20.0 and any(_se_tocan(poly, q) for q in luces_bajas):
                    motivo = "luz"          # lo alto no puede atravesar una luz de área de la mesa: le pinta un trozo nítido
                if motivo:
                    if depura:
                        fallos[(tipo, capa, motivo)] = fallos.get((tipo, capa, motivo), 0) + 1
                    continue
                con_cable = False
                if cable and t["carril"]:
                    carril = _huella(p[0], p[1], g, t["carril"])
                    if libre(carril, cm(1.0), cm(0.5), RL + 2.5) and not toca_pieza(carril):
                        con_cable = True
                n_tipo[tipo] = n_tipo.get(tipo, 0) + 1
                nuevas = t["hace"]((p[0], p[1], 0.0), g, f"{pref}{tipo}{n_tipo[tipo]}", con_cable, rnd)
                if escala:
                    for o in nuevas:
                        o.scale = (escala, escala, escala)
                ocupado.append(poly)
                if con_cable:
                    ocupado.append(carril)
                raices.extend(nuevas)
                if depura:
                    print(f"[info] vestir pone {tipo} en {capa} ({p[0] / cm(1.0):.0f}, {p[1] / cm(1.0):.0f}) cm, cable: {con_cable}")
                if t["luz"] and abs(p[0] - xc) >= cm(36.0):
                    luz_lado[1 if p[0] > xc else -1] += 1
                if p[1] > y1 + cm(5.0) and abs(p[0] - xc) < hw + cm(20.0):
                    n_fondo[0] += 1
                return {"x": p[0], "y": p[1], "rot": g, "capa": capa, "raices": nuevas}
        return None

    def junto(ref, tipo, dx, dy, giro=0.4):
        """Pone un `tipo` al lado de lo que ya está en `ref` (dx, dy en cm, en el sistema de `ref`)."""
        c, s = math.cos(ref["rot"]), math.sin(ref["rot"])
        for sx in (1, -1):
            for _ in range(4):
                ax, ay = cm(sx * dx + rnd.uniform(-2.0, 2.0)), cm(dy + rnd.uniform(-2.5, 2.5))
                r_ = coloca(tipo, ['P'], pos=(ref["x"] + ax * c - ay * s, ref["y"] + ax * s + ay * c), rot=ref["rot"] + rnd.uniform(-giro, giro))
                if r_:
                    return r_
        return None

    def cable_libre(color=None, radio_cm=0.24):
        """Un cable suelto que cruza por detrás de la zona, de un lateral al fondo, sin pisar nada (ni lo de la pieza)."""
        for _ in range(16):
            s = rnd.choice((-1, 1))
            ax, ay = xc - s * rnd.uniform(cm(48.0), cm(98.0)), rnd.uniform(y0 - cm(8.0), y1 + cm(40.0))
            bx, by = xc + s * rnd.uniform(cm(10.0), cm(92.0)), rnd.uniform(y1 + cm(12.0), y1 + cm(52.0))
            ctrl = []
            for i in range(6):
                t = i / 5.0
                x = ax + (bx - ax) * t + (rnd.uniform(-cm(6.0), cm(6.0)) if 0 < i < 5 else 0.0)
                y = ay + (by - ay) * (t ** 0.7) + (rnd.uniform(-cm(7.0), cm(7.0)) if 0 < i < 5 else 0.0)
                ctrl.append((x, y, cm(radio_cm)))
            pts = _suave(ctrl, 6)
            vale = True
            for q in pts:
                cuad = [(q.x - cm(1.2), q.y - cm(1.2)), (q.x + cm(1.2), q.y - cm(1.2)), (q.x + cm(1.2), q.y + cm(1.2)), (q.x - cm(1.2), q.y + cm(1.2))]
                if sobre_pieza(q) or not libre(cuad, cm(1.5), cm(0.6), RL + 1.0):
                    vale = False
                    break
            if vale:
                n_tipo["cable"] = n_tipo.get("cable", 0) + 1
                o = cable([tuple(q) for q in ctrl], color=color, radio_cm=radio_cm, nombre=f"{pref}cable{n_tipo['cable']}")
                if depura:
                    print(f"[info] vestir cable suelto de ({ax / cm(1.0):.0f}, {ay / cm(1.0):.0f}) a ({bx / cm(1.0):.0f}, {by / cm(1.0):.0f}) cm; pieza: {len(pieza)} mallas")
                raices.append(o)
                return o
        return None

    prob = lambda p: rnd.random() < p * min(1.6, densidad)
    veces = lambda a, b: max(0, int(round(rnd.randint(a, b) * densidad)))
    hacia = lambda x, y, tx, ty: math.atan2(tx - x, -(ty - y))        # el giro que pone «de frente» mirando a (tx, ty)
    lado1 = rnd.choice((-1, 1))                                      # el lado del primer término

    if ambiente == 'cuarto':            # DIGITAL: los aparatos de los hackers
        if prob(0.7):
            s = rnd.choice((-1, 1))
            px, py = xc + s * rnd.uniform(cm(58.0), cm(76.0)), y1 + rnd.uniform(cm(30.0), cm(42.0))
            coloca("torre", ['P', 'C'], pos=(px, py), rot=hacia(px, py, xc, yc - cm(30.0)) * 0.6)
        coloca("router", ['C', 'D'])
        tec = coloca("teclado", ['A', 'B'], lado=lado1) or coloca("teclado", ['B', 'A', 'D'], lado=-lado1)
        if tec and prob(0.9):
            junto(tec, "raton", 26.5, -1.0)
        if prob(0.8):
            coloca("portatil", ['C', 'B', 'D'], lado=-lado1)
        if prob(0.75):
            coloca("tableta_on", ['B', 'D', 'A'])
        if prob(0.9):
            coloca(rnd.choice(["movil_on", "movil_on", "movil"]), ['D', 'B'])
        if prob(0.7):
            coloca("cascos", ['C', 'B', 'D'], lado=-lado1)
        coloca("lata", ['A', 'B', 'D'], lado=-lado1)
        if prob(0.4):
            coloca("lata", ['C', 'B', 'D'])
        if prob(0.5):
            coloca("taza", ['B', 'C', 'A', 'D'])
        for _ in range(veces(0, 2)):
            coloca("usb", ['B', 'D', 'A'])
        faroles, fondo = ["movil_on", "tableta_on", "router", "lata"], ["portatil", "router", "cascos", "lata", "taza"]
        n_cables = veces(1, 2)
    elif ambiente == 'guarida':         # DIGITAL: el cuarto de «Default», con sus tres pantallas y su torre
        px, py = xc - rnd.uniform(cm(70.0), cm(80.0)), max(y1 + cm(16.0), rnd.uniform(cm(20.0), cm(34.0)))
        coloca("torre", ['P', 'C', 'D'], pos=(px, py), rot=hacia(px, py, xc, yc - cm(40.0)) * 0.7)
        ym = y1 + rnd.uniform(cm(34.0), cm(44.0))
        for i in (0, -1, 1):
            coloca("monitor_codigo", ['P'], pos=(xc + i * cm(43.5) + rnd.uniform(-cm(1.5), cm(1.5)), ym - abs(i) * cm(5.0)), rot=-i * 0.33 + rnd.uniform(-0.06, 0.06))
        tec = coloca("teclado_fuerte", ['A', 'B'], lado=lado1) or coloca("teclado_fuerte", ['B', 'A', 'D'], lado=-lado1)
        if tec:
            junto(tec, "raton", 26.5, -1.0)
        coloca("cascos_fuerte", ['B', 'A', 'D'], lado=-lado1)
        coloca("lata", ['A', 'B'], lado=-lado1)
        if prob(0.85):
            coloca("micro_brazo", ['B', 'C'], lado=-lado1)
        if prob(0.85):
            coloca("mando", ['B', 'A', 'D'])
        for _ in range(veces(1, 3)):
            coloca("lata", ['A', 'B', 'D', 'D', 'C'])
        if prob(0.7):
            coloca("movil_on", ['D', 'B'])
        if prob(0.5):
            coloca("tableta_on", ['D', 'B'])
        faroles, fondo = ["lata", "movil_on", "tableta_on", "mando", "router"], ["lata", "cascos_fuerte"]
        n_cables = veces(1, 2)
    elif ambiente == 'despacho':        # OFICIAL: el papel de expediente
        # el flexo: debajo del foco que pone mesa_base('despacho') o más al fondo, por donde viene esa luz
        px, py = (-cm(42.0), cm(27.0)) if rnd.random() < 0.45 else (-cm(rnd.uniform(30.0, 44.0)), max(y1 + cm(18.0), cm(rnd.uniform(42.0, 58.0))))
        if not coloca("flexo", ['P'], pos=(px, py), rot=hacia(px, py, xc, yc) * 0.5):
            if not coloca("flexo", ['P'], pos=(-cm(42.0), cm(27.0)), rot=hacia(-cm(42.0), cm(27.0), xc, yc) * 0.5):
                coloca("flexo", ['C', 'D'], lado=-1)
        coloca("archivadores", ['C'], lado=1)
        coloca("telefono", ['C', 'B', 'D'] if rnd.random() < 0.5 else ['B', 'C', 'D'], lado=1)
        coloca("bandeja", ['C', 'B', 'D'], lado=-lado1)
        coloca("carpetas", ['A', 'B', 'D'], lado=lado1)
        coloca("censurados", ['B', 'A', 'D'], lado=-lado1)
        if prob(0.5):
            coloca("carpetas", ['D', 'C', 'B'], lado=-lado1)
        if prob(0.85):
            coloca("sello", ['B', 'D', 'C'])
        if prob(0.7):
            coloca("grapadora", ['D', 'B', 'C'])
        if prob(0.65):
            coloca("taladro", ['D', 'B', 'C'])
        lib = coloca("libreta", ['B', 'A', 'D']) if prob(0.6) else None
        if lib:
            junto(lib, "boligrafo", 11.0, 0.0, 1.2)
        else:
            coloca("boligrafo", ['B', 'A', 'D'])
        if prob(0.4):
            coloca("taza", ['B', 'C', 'D'])
        if prob(0.5):
            coloca("postit", ['B', 'D', 'A'])
        for _ in range(veces(3, 6)):
            coloca("clip", ['B', 'D', 'A', 'C'])
        faroles, fondo = ["telefono", "boligrafo", "postit", "clip"], ["archivadores", "bandeja", "carpetas", "sello", "taladro", "grapadora"]
        n_cables = 0
    elif ambiente == 'sumario':         # OFICIAL: el expediente y las pruebas
        px, py = cm(64.0), cm(41.0)                                  # el flexo pequeño del fondo, debajo de su foco
        coloca("flexo", ['P'], pos=(px, py), rot=hacia(px, py, cm(40.0), cm(10.0)) * 0.7, escala=0.8)
        for _ in range(veces(1, 2)):
            coloca("caja", ['C', 'D'])
        if prob(0.75):
            coloca("archivadores", ['C', 'D'])
        for _ in range(veces(2, 3)):
            coloca("bolsa", ['A', 'B', 'D', 'B'])
        if prob(0.8):
            coloca(rnd.choice(["disco", "pila_discos"]), ['B', 'D', 'A'])
        coloca("carpetas", ['B', 'A', 'D'], lado=lado1)
        if prob(0.8):
            coloca("folios", ['B', 'C', 'D'])
        if prob(0.85):
            coloca("censurados", ['B', 'A', 'D'], lado=-lado1)
        if prob(0.5):
            coloca("bandeja", ['C', 'D', 'B'])
        if prob(0.6):
            coloca("portafolios", ['C', 'D'])
        if prob(0.9):
            coloca("sello", ['B', 'D'])
        if prob(0.6):
            coloca("esposas", ['B', 'A', 'D'])
        if prob(0.5):
            coloca("acreditacion", ['B', 'D', 'A'])
        if prob(0.5):
            coloca("micro_sala", ['C', 'D'])
        coloca("boligrafo", ['B', 'A', 'D'])
        for _ in range(veces(1, 3)):
            coloca("clip", ['B', 'D', 'A'])
        faroles, fondo = ["bolsa", "micro_sala", "disco", "usb", "carpetas"], ["caja", "archivadores", "portafolios", "folios", "bandeja", "carpetas"]
        n_cables = 0
    elif ambiente == 'frio':            # servidores, discos y cables
        coloca("servidores", ['C'], lado=lado1)
        coloca("router", ['C', 'D'])
        coloca("pila_discos", ['A', 'B', 'D', 'C'], lado=lado1)
        for _ in range(veces(1, 2)):
            coloca("disco", ['B', 'A', 'D'])
        coloca("regleta", ['C', 'D', 'B'])
        if prob(0.5):
            coloca("servidores", ['C', 'D'], lado=-lado1)
        if prob(0.5):
            coloca("bolsa", ['B', 'A', 'D'])
        for _ in range(veces(2, 3)):
            coloca("usb", ['B', 'A', 'D'])
        if prob(0.35):
            coloca("movil", ['B', 'D'])
        if prob(0.4):
            coloca("pila_discos", ['D', 'C'], lado=-lado1)
        faroles, fondo = ["router", "regleta", "usb", "disco"], ["servidores", "pila_discos", "regleta", "router", "disco"]
        n_cables = veces(2, 3)
    else:
        raise ValueError(f"ambiente desconocido: {ambiente}")

    # que detrás de la zona, que es el fondo de la cámara, haya al menos dos cosas
    for tipo in fondo * 2:
        if n_fondo[0] >= 2:
            break
        coloca(tipo, ['C'], intentos=14)
    # que en los dos laterales haya algo con un punto de luz: es lo que se ve pasar en los barridos
    for s in (-1, 1):
        if luz_lado[s] == 0:
            for tipo in faroles:
                if coloca(tipo, ['D'], lado=s, intentos=14):
                    break
    for _ in range(n_cables):
        cable_libre()
    if depura:
        print("[info] vestir", ambiente, semilla, "no cupo:", fallos)
        print("[info] vestir zona", [round(v / cm(1.0)) for v in (x0, y0, x1, y1)], "pieza", [[round(v / cm(1.0)) for v in r] for r in pieza])
    return raices


