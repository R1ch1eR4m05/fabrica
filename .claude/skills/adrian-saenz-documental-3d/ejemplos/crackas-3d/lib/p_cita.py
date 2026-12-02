"""Familia «cita»: lo que dijo literalmente una persona o un documento, IMPRESO en su papel sobre la mesa.

Contrato `pieza(e, f0)` (BIBLIA §7): aquí solo se construye la pieza y se dice cómo mirarla; la mesa, la luz, el atrezo
y la cámara los pone `escena.monta`.

Registro OFICIAL (BIBLIA §9): papel que parece de expediente sin copiar ningún documento real.
Seis soportes (`pinta_papel.ESTILOS`), uno por tipo de fuente; ninguno sale más de dos veces ni dos seguidas:
  cuartilla   la ficha impresa de un expediente, con clip (lo que alguien contó a un periodista)
  carta       un comunicado con membrete EN BLANCO (dos renglones que no se leen), doblado en tres como salió del sobre
  censura     un folio de expediente CENSURADO: todo bajo franjas negras menos lo que se dice (portavoces, notas de prensa)
  folio       un folio mecanografiado con taladros de archivador y su sello de ENTRADA genérico
  sentencia   una página de texto corrido grapada a su taco, con doble raya de margen (los párrafos vecinos no se leen)
  movil       la captura impresa de una publicación de móvil, con el móvil al lado (lo que escribieron los hackers)
La hoja es un SOPORTE para la cita, no un facsímil del documento: sin firmas, sin sellos, sin membretes con nombre y
sin numeración legible; lo que no es cabecera, cita u origen son renglones que no se leen.
En todos, la cabecera va en mono pequeña, la cita grande y el origen debajo; lo que va entre [[ ]] se pasa a ROTULADOR
fluorescente cuando el narrador lo dice (`resalte_t`): la tinta avanza de izquierda a derecha, renglón a renglón, con el
canto irregular de la punta biselada, y es color del papel (recibe la luz y las sombras; `papel.mat_impreso`).

La cámara llega viendo la hoja entera en escorzo suave, con el foco en la cabecera, y baja hacia el renglón que se va a
resaltar cambiando el foco; llega justo antes del trazo y sigue empujando y deslizándose con él hasta irse.
"""
import math
import random

from comun import caja, cm, hoja, mat_metal, mat_simple, pinta, pinta_datos, pon_mat, seg, vacio
import atrezo
import papel
from papel import Camino, V, anima_valor, dist_ancho, mat_impreso, pos_cam

MUESTRAS = 48
ANCHO = cm(21.0)            # todas las hojas miden 21 cm de ancho

ESTILO = {"c02p009": "cuartilla", "c02p031": "carta", "c04p006": "censura", "c04p030": "carta", "c04p043": "folio",
          "c04p046": "sentencia", "c05p008": "movil", "c05p024": "censura", "c05p032": "sentencia"}


def estilo_de(e):
    """El soporte de una cita: el apuntado para ese plano o, si es un plano nuevo, el que pide su cabecera."""
    if e["id"] in ESTILO:
        return ESTILO[e["id"]]
    t = ((e.get("cabecera") or "") + " " + (e.get("fuente") or "")).lower()
    for clave, est in (("sentencia", "sentencia"), ("twitter", "movil"), ("publicaci", "movil"), ("carta", "carta"), ("prensa", "censura"),
                       ("portavoz", "censura"), ("oficina", "carta"), ("fbi", "folio")):
        if clave in t:
            return est
    return "cuartilla"


def pieza(e, f0=0):
    import bpy
    antes = set(o.name for o in bpy.data.objects)
    rnd = random.Random(e["id"])
    amb = e.get("ambiente") or "despacho"
    n = int(e["fotogramas"])
    est = estilo_de(e)
    raiz = vacio("cita_" + e["id"])

    # ── la hoja ──
    datos = dict(texto=e["texto"], cabecera=e.get("cabecera") or "", fuente=e.get("fuente") or "", semilla=rnd.randint(0, 999), estilo=est)
    ruta = pinta("papel.cita", _v=V, **datos)
    dt = pinta_datos(ruta)
    ruta_t = pinta("papel.cita_tinta", _v=V, **datos) if dt["tramos"] else None
    W = ANCHO
    H = W * dt["alto"] / dt["ancho"]
    giro = rnd.uniform(2.0, 5.5) * rnd.choice([-1, 1])
    rot = math.radians(giro)
    z0 = 0.0075
    mat, ctl = mat_impreso("cita_m", ruta, rotu=ruta_t)
    esquina = (rnd.choice([-1, 1]), -1)
    if est == "sentencia":                                        # grapada a su taco: debajo van las demás páginas
        z0 = cm(0.62)
        taco = caja("taco", (W * 1.004, H * 1.004, z0 - 0.002), loc=(0, 0, (z0 - 0.002) / 2), rot=(0, 0, rot), bisel_r=0.002)
        pon_mat(taco, mat_simple("taco_m", (0.52, 0.53, 0.52), 0.85))
        for i in range(3):                                        # tres páginas que no casan del todo
            papel.hoja_muda(f"pag_{i}", W, H, loc=(rnd.uniform(-1, 1) * cm(0.25), rnd.uniform(-1, 1) * cm(0.2), z0 - 0.0016 + i * 0.0004),
                            rot_z=rot + math.radians(rnd.uniform(-1.2, 1.2)), tipo="texto", semilla=rnd.randint(0, 99), oscurece=0.85)
        z0 += 0.0012
    if est == "carta":
        papel.pliego("cita", W, H, mat, loc=(0, 0, z0), rot_z=rot, pliegues=[(0.335, cm(0.16)), (0.675, cm(0.13))], seg=(30, 46))
    else:
        pliego = hoja("cita", W, H, loc=(0, 0, z0), rot_z=rot, rizo=0.0, seg=28, mat=mat)
        papel.rizo(pliego, esquina, cm(0.5), 0.3)

    def mundo(px, py, dz=0.0):
        """Píxel de la textura → punto de la pieza sobre la hoja."""
        x, y = (px / dt["ancho"] - 0.5) * W, (0.5 - py / dt["alto"]) * H
        return (x * math.cos(rot) - y * math.sin(rot), x * math.sin(rot) + y * math.cos(rot), z0 + 0.0015 + dz)

    arriba = (-math.sin(rot), math.cos(rot), 0.0)
    u = W / dt["ancho"]                                           # unidades por píxel
    # ── lo que acompaña a cada soporte ──
    if est in ("cuartilla", "folio", "censura"):
        for i in range(2):
            papel.hoja_muda(f"debajo_{i}", cm(21), cm(29.7), loc=(rnd.uniform(-1, 1) * cm(1.6), cm(5.5) + rnd.uniform(-1, 1) * cm(1.2), 0.002 + i * 0.0022),
                            rot_z=rot + math.radians(rnd.uniform(-7, 7)), tipo=rnd.choice(["texto", "tachada"]), semilla=rnd.randint(0, 99), oscurece=0.82)
        cx, cy, _ = mundo(dt["ancho"] * rnd.uniform(0.80, 0.88), dt["alto"] * 0.012)
        papel.clip_papel((cx, cy, z0 + 0.002), rot + math.radians(rnd.uniform(-8, 8)))
    elif est == "carta":                                          # encima de su sobre, que asoma por arriba
        sobre = hoja("sobre", cm(23.5), cm(11.6), loc=(cm(rnd.uniform(-2, 2)), H * 0.5 - cm(2.5), 0.002), rot_z=rot + math.radians(rnd.uniform(-9, 9)),
                     rizo=0.0, seg=6, mat=mat_simple("sobre_m", (0.42, 0.40, 0.35), 0.8))
        solapa = caja("solapa", (cm(23.5), cm(0.06), 0.0008), loc=(sobre.location.x, sobre.location.y + cm(2.2), 0.0036), rot=(0, 0, sobre.rotation_euler.z))
        pon_mat(solapa, mat_simple("solapa_m", (0.2, 0.19, 0.17), 0.8))
    elif est == "sentencia":                                      # la grapa
        gx, gy, _ = mundo(dt["ancho"] * 0.045, dt["alto"] * 0.05)
        grapa = caja("grapa", (cm(1.25), cm(0.09), cm(0.05)), loc=(gx, gy, z0 + cm(0.03)), rot=(0, 0, rot + math.radians(38)), bisel_r=cm(0.012))
        pon_mat(grapa, mat_metal("grapa_m", (0.75, 0.76, 0.78), (0.12, 0.3)))
    elif est == "movil":                                          # el móvil de donde salió, a un lado, apagado
        lm = rnd.choice([-1, 1])
        mx_, my_, _ = mundo(dt["ancho"] * (0.5 + 0.72 * lm), dt["alto"] * 0.62)
        _mr, cristal = atrezo.movil((mx_, my_, 0), rot + math.radians(rnd.uniform(-25, 25)), nombre="movil_cita")
        pon_mat(cristal, mat_simple("movil_cristal", (0.004, 0.005, 0.007), 0.08, barniz=0.5))
        papel.hoja_muda("debajo_0", cm(21), cm(29.7), loc=(cm(rnd.uniform(-1.5, 1.5)), cm(5.0), 0.002), rot_z=rot + math.radians(rnd.uniform(-6, 6)),
                        tipo="tabla", semilla=rnd.randint(0, 99), oscurece=0.82)

    # ── lo que se resalta ──
    tramos = dt["tramos"]
    t_res = e.get("resalte_t") or 1.0
    f_res = 1 + t_res * 24                                        # fotograma LOCAL en que empieza el trazo
    if tramos:
        x0, x1 = min(t[0] for t in tramos), max(t[2] for t in tramos)
        y0, y1 = min(t[1] for t in tramos), max(t[3] for t in tramos)
        ancho_res = max(t[2] - t[0] for t in tramos) * u
        largo_rel = sum(t[2] - t[0] for t in tramos) / dt["ancho"]
    else:
        x0, y0, x1, y1 = dt["cita"]
        ancho_res, largo_rel = (x1 - x0) * u, 0.0
    c_res = mundo((x0 + x1) / 2, (y0 + y1) / 2)
    cq = dt["cita"]
    c_cita = mundo((cq[0] + cq[2]) / 2, (cq[1] + cq[3]) / 2)
    cb = dt["cabecera"] or cq
    c_cab = mundo((cb[0] + cb[2]) / 2, (cb[1] + cb[3]) / 2)
    dur_trazo = max(0.55, min(1.7, 0.45 + 1.35 * largo_rel))
    dur_trazo = min(dur_trazo, max(0.4, e["d"] - t_res - 0.45))
    f_fin = f_res + dur_trazo * 24
    claves_rotu = [(1, -0.1), (f_res, -0.02), (f_fin, 1.05)]
    if ruta_t:
        anima_valor(mat, ctl["rotu"], [(f0 + f, v) for f, v in claves_rotu])

    # ── cámara: llega viendo la hoja entera, baja al renglón cambiando el foco, y sigue con el trazo ──
    corto = f_res < 44                                           # poco tiempo antes del resalte: se empieza más cerca
    a0 = W / (0.66 if corto else 0.56)
    a1 = max(W * 1.30, min(W * 1.42, ancho_res / 0.50))
    a2 = a1 * 0.87
    lente = 50.0
    s = rnd.choice([-1, 1])
    inc0 = rnd.uniform(38, 44)
    obj0 = tuple(c_cita[i] * 0.75 + c_cab[i] * 0.25 for i in range(3))
    obj1 = tuple(c_res[i] * 0.70 + c_cita[i] * 0.30 for i in range(3))
    dx = (math.cos(rot) * W * 0.05 * s, math.sin(rot) * W * 0.05 * s, 0.0)
    obj2 = tuple(obj1[i] + dx[i] for i in range(3))
    f_llega = max(10, f_res - 5)
    camino = Camino([
        (1 - 9, pos_cam(obj0, dist_ancho(a0, lente), inc0, giro + rnd.uniform(6, 11) * s), obj0, lente, c_cab, 2.0),
        (f_llega, pos_cam(obj1, dist_ancho(a1, lente), 27, giro + 2.5 * s), obj1, lente, c_res, 1.6),
        (n + 12, pos_cam(obj2, dist_ancho(a2, lente), 22, giro - 2.0 * s), obj2, lente, c_res, 1.6),
    ], n)

    # ── lo de la mesa: el rotulador que acaba de pasar y un bulto alto, desenfocado, en una esquina de abajo ──
    rx, ry, _ = mundo(dt["ancho"] * (0.5 + 0.30 * s), dt["alto"] + cm(3.6) / u)
    papel.rotulador((rx, ry, 0), rot + math.radians(rnd.uniform(-14, 14)))
    bulto = (atrezo.lata if amb in ("cuarto", "guarida") else atrezo.taza)((0, 0, 0), nombre="bulto")
    esquinas = [mundo(0, 0), mundo(dt["ancho"], 0), mundo(0, dt["alto"]), mundo(dt["ancho"], dt["alto"]), c_res, c_cita, c_cab]
    texto_pts = [c_res, c_cita, mundo(cq[0], cq[3]), mundo(cq[2], cq[3]), mundo(cq[0], cq[1]), mundo(cq[2], cq[1])]

    def con_mesa(m):
        """Con la mesa ya puesta: el papel en gris claro con su charco de luz en lo que se lee, el bulto al lado contrario
        de la luz (no le hace sombra a la hoja) y fuera lo que tape la hoja desde la cámara o desde la lámpara."""
        alta = H / W > 0.75                                       # las hojas altas llenan más cuadro: charco más recogido
        papel.sin_cruces(raiz)
        foco = papel.expone(m, c_res, objetivo=1.22 if alta else 1.32, ambiente=0.18 if alta else 0.25, radio=cm(5.4 if alta else 7.0), raiz=raiz)
        ll = foco["lado"]
        lado = 1 if (math.cos(rot) * ll[0] + math.sin(rot) * ll[1]) < 0 else -1
        bx, by, _ = mundo(dt["ancho"] * (0.5 + 0.66 * lado), dt["alto"] * 1.02)
        bulto.location = (bx, by, 0)
        fs = [1, int(f_llega), n]
        papel.despeja(papel.atrezo_de(raiz), camino, esquinas, fs, origenes=[tuple(foco.location)], base=raiz)
        papel.despeja([bulto], camino, texto_pts, fs, holgura=0.02, origenes=[tuple(foco.location)], base=raiz)
        papel.sin_asomos(raiz, camino, fs)

    # legibilidad: la mayúscula de la cita al principio, en el resalte y al final
    alto_mayus = dt["mayus"] * u
    camino.mide(f"{e['id']} cita/{est} (principio)", 1, c_cita, alto_mayus, arriba)
    camino.mide(f"{e['id']} cita/{est} (resalte)", f_res, c_res, alto_mayus, arriba)
    camino.mide(f"{e['id']} cita/{est} (final)", n, c_res, alto_mayus, arriba)
    info = {"raiz": raiz, "caja": papel.huella(antes, cm(2.5)), "camara": camino,
            "vestir_kw": {"camara": [tuple(camino.donde(f)) for f in (1, int(f_llega), n)]},
            "mesa_kw": {"con_motas": False},      # sin polvo en el aire: una mota desenfocada cruzando por delante tapa lo que hay que leer
            "llegada": int(max(4, min(10, f_res - 14))), "despedida": int(max(0, min(6, n - f_fin - 29))), "con_mesa": con_mesa,
            "soporte": est}
    if ruta_t:
        info["por_fotograma"] = papel.por_valores([(ctl["rotu"], claves_rotu, 'LINEAR')])
    return info
