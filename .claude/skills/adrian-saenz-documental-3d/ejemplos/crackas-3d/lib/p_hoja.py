"""Familia «hoja»: documentos sobre una mesa, sin manos ni personas (planos que eran vídeo real y pasan a 3D, BIBLIA §12).

Contrato `pieza(e, f0)` (§7); reparte por `e["params"]["motivo"]`:

  folios_micro          la mesa de quien comparece en el Senado: sus folios (el texto, EN BARRAS: ni una palabra
                        inventada), un bolígrafo y el micrófono de sala (`atrezo.micro_sala`), cuyo aro se enciende
                        cuando el narrador dice «pregunta». La cámara pasa a ras de los folios, de izquierda a derecha, y
                        cambia el foco de las barras a la cápsula del micro. Todo va en los dos tercios de la derecha: abajo
                        a la izquierda queda la mesa limpia para la frase del montaje.
  documento_mostrador   un documento judicial grueso y grapado que llega DESLIZÁNDOSE por un mostrador de madera y se
                        frena ante la cámara (rozamiento: pierde velocidad, gira lo poco que le queda y se asienta). La
                        cámara lo ve venir a ras del tablero y sube en grúa hasta mirarlo casi de frente, con el foco
                        siempre en él. Lo único que se lee es su rótulo, «RESOLUCIÓN» (genérico y cierto: lo dice el
                        narrador); lo demás, barras y franjas negras de censura.

El papel se expone con `papel.expone` (gris claro en cualquier ambiente) y la huella real de la pieza va en "caja".
"""
import math
import random

import bpy
from mathutils import Vector

from comun import NB, caja, cm, hoja, mat_metal, mat_simple, pinta, pinta_datos, pon_mat, vacio
import atrezo
import papel
from papel import Camino, V, dist_ancho, mat_impreso, pos_cam

MUESTRAS = 48
ANCHO, ALTO = cm(21.6), cm(27.9)


def _folio(nombre, loc, rot_z, semilla, titular=True, oscurece=1.0):
    ruta = pinta("papel.folio_barras", semilla=semilla, titular=titular, _v=V)
    return hoja(nombre, ANCHO, ALTO, loc=loc, rot_z=rot_z, rizo=0.0, seg=14, mat=mat_impreso(nombre + "_m", ruta, oscurece=oscurece)[0])


def _folios_micro(e, f0, raiz, rnd, n):
    def F(t):
        return 1 + t * 24
    # los folios: uno delante, dos debajo que no casan, a la derecha del cuadro
    c = Vector((cm(11.0), cm(1.0), 0.0))
    g = math.radians(rnd.uniform(5, 9))
    _folio("folio_2", (c.x + cm(2.6), c.y + cm(3.2), 0.002), g - math.radians(9), rnd.randint(0, 99), oscurece=0.86)
    _folio("folio_1", (c.x - cm(1.4), c.y + cm(1.6), 0.0042), g + math.radians(5), rnd.randint(0, 99), oscurece=0.92)
    principal = _folio("folio_0", (c.x, c.y, 0.0064), g, rnd.randint(0, 99))
    papel.rizo(principal, (-1, -1), cm(0.5), 0.26)
    atrezo.boligrafo((c.x + cm(7.5), c.y - cm(8.5), 0.0075), g + math.radians(rnd.uniform(48, 66)), nombre="boli_h")
    # el micro de sala, detrás y a la derecha, inclinado hacia quien habla
    pm = Vector((cm(25.5), cm(10.0), 0.0))
    gm = math.radians(-13)
    alto_m = 22.0
    atrezo.micro_sala((pm.x, pm.y, 0), gm, nombre="micro_h", alto=alto_m)
    piloto = bpy.data.objects.get("micro_h_piloto")
    t_preg = next((t for w, t in (e.get("voz") or []) if "pregunta" in w.lower()), 0.4)
    if piloto is not None:
        atrezo.enciende(piloto, f0 + int(round(F(t_preg))), fuerza=4.0)
    k = alto_m / 40.0
    cap = pm + Vector((1.6 * math.sin(gm) * 0.1, -cm(1.6) * math.cos(gm), cm(38.5 * k)))          # la cápsula
    # cámara: travelling a ras de los folios, de izquierda a derecha; el foco pasa de las barras al micro
    s = 1.0
    f_cambio = max(14, F(t_preg) + 8)
    cerca = c + Vector((-cm(2), -cm(9), 0.004))
    camino = Camino([
        (1 - 8, (-cm(14), -cm(52), cm(14.0)), (cm(4.0), cm(3.0), cm(6.8)), 35.0, tuple(cerca), 2.0),      # la cápsula entra entera desde el principio
        (f_cambio, (-cm(6), -cm(51), cm(16.0)), (cm(7.0), cm(4.0), cm(9.5)), 35.0, tuple(cerca * 0.5 + cap * 0.5), 2.0),
        (n + 10, (cm(4), -cm(48), cm(19.0)), (cm(10.0), cm(5.0), cm(12.5)), 35.0, tuple(cap), 2.0),
    ], n)
    # un contraluz frío para el micro (negro sobre negro no se lee): le dibuja el cuello y la cápsula
    from comun import luz
    luz('AREA', "L_micro", loc=(cap.x + cm(16), cap.y + cm(24), cap.z + cm(12)), energia=130, color=(0.72, 0.84, 1.0), tam=cm(12), objetivo=tuple(cap), volumen=0.1)
    luz('AREA', "L_micro2", loc=(cap.x - cm(22), cap.y - cm(8), cap.z + cm(4)), energia=26, color=(0.8, 0.88, 1.0), tam=cm(14), objetivo=(pm.x, pm.y, cm(12)), volumen=0.0)
    info = {"camara": camino, "llegada": 8, "despedida": 6}

    def con_mesa(m):
        papel.sin_cruces(raiz)
        foco = papel.expone(m, (c.x, c.y - cm(2), 0.007), objetivo=1.15, ambiente=0.32, radio=cm(13), raiz=raiz)
        esq = [(c.x - ANCHO / 2, c.y - ALTO / 2, 0.01), (c.x + ANCHO / 2, c.y - ALTO / 2, 0.01), (c.x, c.y, 0.01), tuple(cap), (pm.x, pm.y, cm(4))]
        papel.despeja(papel.atrezo_de(raiz), camino, esq, [1, n // 2, n], origenes=[tuple(foco.location)], base=raiz)
        # abajo a la izquierda va la frase del montaje: fuera lo que caiga ahí
        papel.limpia_mitad(papel.atrezo_de(raiz), camino, [1, n // 2, n], "izq", corte=0.36, base=raiz)
        papel.sin_asomos(raiz, camino, [1, n // 2, n])
    info["con_mesa"] = con_mesa
    return info


def _madera(nombre):
    """Tablero de nogal satinado, con la veta a lo largo."""
    b = NB(nombre)
    mp = b.n('ShaderNodeMapping')
    mp.inputs['Scale'].default_value = (0.35, 9.0, 1.0)
    b.une(b.coord('Object'), mp.inputs['Vector'])
    nz = b.n('ShaderNodeTexNoise')
    nz.inputs['Scale'].default_value = 2.2
    nz.inputs['Detail'].default_value = 6.0
    nz.inputs['Distortion'].default_value = 1.4
    b.une(mp.outputs['Vector'], nz.inputs['Vector'])
    b.pon('Base Color', b.rampa(nz.outputs['Fac'], [(0.3, (0.030, 0.014, 0.007)), (0.7, (0.085, 0.042, 0.020))]))
    b.pon('Roughness', b.rango(nz.outputs['Fac'], (0.3, 0.7), (0.46, 0.62)))      # satinado: sin espejo (el reflejo de la ventana parecía un rectángulo fantasma)
    fino = b.ruido(260.0, 2.0, 0.5)
    b.relieve(fino.outputs['Fac'], 0.04, 0.002)
    return b.mat


def _documento_mostrador(e, f0, raiz, rnd, n):
    def F(t):
        return 1 + t * 24
    # el mostrador: un tablero de madera sobre la mesa (se le ve el canto de delante)
    alto_m = cm(3.2)
    tabla = caja("mostrador", (cm(140), cm(84), alto_m), loc=(cm(10), cm(23), alto_m / 2), bisel_r=cm(0.45))
    pon_mat(tabla, _madera("mostrador_m"))
    # el documento: su taco, tres hojas que no casan, la portada y la grapa; todo cuelga de un vacío que se desliza
    doc = vacio("documento")
    grueso = cm(1.25)
    taco = caja("doc_taco", (ANCHO * 1.003, ALTO * 1.003, grueso), loc=(0, 0, grueso / 2), bisel_r=0.002)
    taco.parent = doc
    pon_mat(taco, mat_simple("doc_taco_m", (0.5, 0.51, 0.5), 0.85))
    for i in range(3):
        h_ = _folio(f"doc_hoja{i}", (rnd.uniform(-1, 1) * cm(0.25), rnd.uniform(-1, 1) * cm(0.2), grueso + 0.0004 + i * 0.0005),
                    math.radians(rnd.uniform(-1.3, 1.3)), rnd.randint(0, 99), titular=False, oscurece=0.85)
        h_.parent = doc
    ruta = pinta("papel.resolucion", titulo="RESOLUCIÓN", semilla=rnd.randint(0, 99), _v=V)
    dt = pinta_datos(ruta)
    portada = hoja("doc_portada", ANCHO, ALTO, loc=(0, 0, grueso + 0.0022), rot_z=0.0, rizo=0.0, seg=16, mat=mat_impreso("doc_portada_m", ruta)[0])
    portada.parent = doc
    papel.rizo(portada, (1, -1), cm(0.45), 0.22)
    grapa = caja("doc_grapa", (cm(1.3), cm(0.1), cm(0.06)), loc=(-ANCHO / 2 + cm(1.5), ALTO / 2 - cm(1.3), grueso + cm(0.06)), rot=(0, 0, math.radians(38)), bisel_r=cm(0.014))
    grapa.parent = doc
    pon_mat(grapa, mat_metal("doc_grapa_m", (0.75, 0.76, 0.78), (0.12, 0.3)))
    # el deslizamiento: llega del fondo a la derecha, pierde velocidad por el rozamiento y se asienta
    p0, p1 = Vector((cm(23), cm(37), alto_m)), Vector((cm(3), -cm(1.5), alto_m))
    g0, g1 = math.radians(25), math.radians(-5)
    fa, fb = -4.0, float(F(1.45))

    def estado(f):
        u = max(0.0, min(1.0, (f - fa) / (fb - fa)))
        s_ = 1.0 - (1.0 - u) ** 2.3
        return p0.lerp(p1, s_), g0 + (g1 - g0) * (1.0 - (1.0 - u) ** 1.8)
    for f in range(0, int(fb) + 3):
        p, g = estado(f)
        doc.location = p
        doc.rotation_euler = (0, 0, g)
        doc.keyframe_insert("location", frame=f0 + f)
        doc.keyframe_insert("rotation_euler", frame=f0 + f)
    u = ANCHO / dt["ancho"]
    tit = dt["titulo"]
    tit_l = Vector((((tit[0] + tit[2]) / 2 / dt["ancho"] - 0.5) * ANCHO, (0.5 - tit[3] / dt["alto"]) * ALTO, grueso + 0.004))

    def punto(f, local):
        p, g = estado(f)
        return p + Vector((local.x * math.cos(g) - local.y * math.sin(g), local.x * math.sin(g) + local.y * math.cos(g), local.z))
    # cámara: lo ve venir a ras del tablero y sube en grúa hasta mirarlo casi de frente; el foco, siempre en el documento
    fin = punto(n, Vector((0, cm(1.0), grueso)))
    lente1 = 50.0
    cam = Camino([
        (1 - 6, (-cm(11), -cm(50), alto_m + cm(10.5)), (cm(13), cm(14), alto_m - cm(2.5)), 35.0, None, 2.0),
        (fb - 6, (-cm(5), -cm(42), alto_m + cm(21)), (cm(5), cm(4), alto_m + cm(1)), 40.0, None, 2.0),
        (fb + 20, pos_cam(fin, dist_ancho(cm(42), lente1), 27, math.degrees(g1) + 2.5), tuple(fin), lente1, None, 2.2),
        (n + 10, pos_cam(fin, dist_ancho(cm(32), lente1), 20, math.degrees(g1) + 0.5), tuple(fin), lente1, None, 2.2),
    ], n)

    def camara(f):
        q = cam(f)
        q["foco"] = tuple(punto(f, tit_l))
        return q
    arriba = (-math.sin(g1), math.cos(g1), 0.0)
    cam.mide(f"{e['id']} «RESOLUCIÓN»", n, tuple(punto(n, tit_l)), dt["mayus"] * u, arriba)
    cam.mide(f"{e['id']} «RESOLUCIÓN» (al frenar)", fb + 6, tuple(punto(fb + 6, tit_l)), dt["mayus"] * u, arriba)
    info = {"camara": camara, "llegada": 6, "despedida": 6}

    def con_mesa(m):
        papel.sin_cruces(raiz)
        foco = papel.expone(m, tuple(punto(n, Vector((0, cm(3), grueso + 0.004)))), objetivo=1.0, ambiente=0.3, radio=cm(15), raiz=raiz)
        foco.data.specular_factor = 0.15                          # su reflejo en el barniz del tablero parecía un rectángulo fantasma
        from comun import luz                                     # y una luz ancha y baja sobre el fondo del mostrador: el documento se ve venir
        l2 = luz('SPOT', "L_mostrador", loc=(p0.x + cm(2), p0.y + cm(6), alto_m + cm(40)), energia=410, color=tuple(foco.data.color), cono=106, mezcla=0.85,
                 blando=0.08, objetivo=tuple(p0.lerp(p1, 0.32)), volumen=0.1)      # solo el fondo del mostrador: no llega a donde se para
        l2.data.specular_factor = 0.3
        l2.parent = raiz
        esq = [tuple(punto(n, Vector((sx * ANCHO / 2, sy * ALTO / 2, grueso + 0.01)))) for sx in (-1, 1) for sy in (-1, 1)]
        papel.despeja(papel.atrezo_de(raiz), cam, esq + [tuple(p0 + Vector((0, 0, grueso)))], [1, int(fb), n], origenes=[tuple(foco.location)], base=raiz)
        papel.sin_asomos(raiz, cam, [1, int(fb), n])
    info["con_mesa"] = con_mesa
    return info


MOTIVOS = {"folios_micro": _folios_micro, "documento_mostrador": _documento_mostrador}


def pieza(e, f0=0):
    antes = set(o.name for o in bpy.data.objects)
    rnd = random.Random(e["id"])
    n = int(e["fotogramas"])
    raiz = vacio("hoja_" + e["id"])
    motivo = (e.get("params") or {}).get("motivo") or (e.get("extra") or {}).get("motivo")
    if motivo not in MOTIVOS:
        raise ValueError(f"p_hoja: no sé hacer el motivo «{motivo}» (tengo {', '.join(MOTIVOS)})")
    info = MOTIVOS[motivo](e, f0, raiz, rnd, n)
    info["raiz"] = raiz
    info["caja"] = papel.huella(antes, cm(2.5))
    info["mesa_kw"] = {"con_motas": False}
    cam = info["camara"]
    info["vestir_kw"] = {"camara": [tuple(cam(f)["loc"]) for f in (1, n // 2, n)]}
    if e.get("ambiente") in ("cuarto", "guarida"):
        # la mesa de un compareciente o el mostrador de un juzgado, si al plano le cae el ambiente de un hacker (el de su
        # capítulo): sin vestir. Un rúter, un monitor naranja y una taza no están en la sala del Senado.
        info["vestir"] = False
    return info
