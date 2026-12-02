"""Motivo «pantalla»: el texto del narrador en la pantalla de un aparato que está sobre la mesa. Tres aparatos, tres
encuadres (lo dice `e["idea"]["puesta"]`):

  portátil  (c01p005) un cliente de correo con un mensaje abierto: la frase es su ASUNTO, enorme, y entra palabra a
            palabra con la voz; la pantalla ilumina el teclado. Empuje hacia la pantalla.
  televisor (c04p010, golpe) en un salón a oscuras: nieve dos fotogramas y, de golpe, el mensaje en blanco sobre negro
            (el `sub` pequeño arriba); su luz barre un mando a distancia en primer término.
  móvil     (c04p041) de pie, apoyado en una lata, con una publicación genérica: el mensaje entre comillas, grande.
            Empuje rápido hacia el móvil.

Todo lo que no es texto del encargo son barras mudas (ver `pinta_tipo.pantalla`). ES TAMBIÉN EL EJEMPLO de cómo se
escribe un motivo con texto pintado: pinta (base · tinta · cuando) → `mat_rotulo` → `voz_reloj` → `Rig` que encaja la
caja del texto y mide la mayúscula → devolver el contrato de `pieza`.

Aquí vive también `sin_cortados` (lo usan todos los motivos de esta familia que se revisaron por «clipping», BIBLIA §13):
envuelve el contrato para que, con la mesa ya vestida, se retire el atrezo que la cámara corta con el borde del cuadro o
que asoma a medias por detrás de la pieza.
"""
import math
import random
import re

import bmesh
import bpy
from mathutils import Matrix, Vector

import atrezo
import tipo_rotulo as R
import tipo_util as T
from comun import (PAL, bisel, caja, clave, de_bmesh, luz, mat_metal, mat_plastico, mat_simple, pinta, pinta_datos, pon_mat, vacio,
                   visible_desde)

RX90 = (math.radians(90), 0, 0)
F_GOLPE = 5


def _cajas(nombre, lista, bisel_r=0.0, padre=None, mat=None):
    """Muchas cajas (centro, tamaño) en UNA malla, con un solo bisel: teclas, botones."""
    bm = bmesh.new()
    for (cx, cy, cz), (sx, sy, sz) in lista:
        bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Translation((cx, cy, cz)) @ Matrix.Diagonal((sx, sy, sz, 1.0)))
    o = de_bmesh(nombre, bm, suave=False)
    if bisel_r:
        bisel(o, bisel_r, 2)
    if mat:
        pon_mat(o, mat)
    if padre is not None:
        o.parent = padre
    return o


# ── el atrezo que el plano enseñaría mal (BIBLIA §13): cortado por el borde del cuadro o asomando a medias ──
#    Lo usan también los demás motivos de esta familia (`from tm_pantalla import sin_cortados`).

def _vista(pose):
    """Los ejes de una pose de cámara (la misma cuenta que `escena._giro`) y lo que multiplica para pasar a medio cuadro."""
    loc, mira = Vector(pose["loc"]), Vector(pose["mira"])
    d = mira - loc
    d = d.normalized() if d.length > 1e-6 else Vector((0.0, 1.0, 0.0))
    arriba = pose.get("arriba")
    up = Vector(arriba) if arriba is not None else Vector((0.0, 0.0, 1.0))
    if abs(d.dot(up)) > 0.985:
        up = Vector((0.0, 1.0, 0.0)) if arriba is None else Vector((0.0, 0.0, 1.0))
    x = d.cross(up).normalized()
    y = x.cross(d).normalized()
    lente = float(pose.get("lente", 50.0))
    return loc, x, y, d, lente / 18.0, lente / 10.125            # sensor de 36 mm, cuadro 16:9


def _recuadro(pts, vista):
    """El rectángulo que ocupan unos puntos en el cuadro (que va de -1 a 1 a lo ancho y a lo alto) y entre qué
    profundidades están: (u0, v0, u1, v1, z0, z1)."""
    loc, x, y, d, kx, ky = vista
    us, vs, zs = [], [], []
    for p in pts:
        v = p - loc
        z = v.dot(d)
        zs.append(z)
        z = max(z, 0.02)
        us.append(v.dot(x) / z * kx)
        vs.append(v.dot(y) / z * ky)
    return min(us), min(vs), max(us), max(vs), min(zs), max(zs)


def _quita_cortados(raiz, cam, f_a, f_b, tapas=()):
    """Mira el atrezo de la estación de `raiz` (lo que `atrezo.vestir` ha colgado de su contenedor: `v<N>_<tipo><k>…`)
    con la cámara de la pieza, fotograma a fotograma de f_a a f_b, y retira del render cada objeto (con todo lo que
    lleva su nombre: la pila de carpetas con su bolígrafo, el sello con su almohadilla) que
      1) se ve pero NUNCA entero: siempre lo corta el borde del cuadro, o
      2) asoma a medias por detrás de una de las `tapas` (objetos de la pieza que tapan: le esconden más del 12 % de
         su recuadro, pero no todo) en más de la mitad de los fotogramas en que se ve.
    No se tocan los cables sueltos ni el flexo (es el práctico de la luz que pone `mesa_base`: sin él quedaría un cono
    de luz que no sale de ninguna parte). Devuelve los nombres de lo retirado."""
    cont = raiz.parent
    if cont is None or not callable(cam):
        return []
    bpy.context.view_layer.update()
    grupos = {}
    for o in cont.children:
        if o is raiz or not re.match(r"v\d+_", o.name):
            continue
        g = re.match(r"(v\d+_[a-z_]+?\d+)(?:_|\.|$)", o.name)
        grupos.setdefault(g.group(1) if g else o.name, []).append(o)
    datos = {}
    for clave_, raices in grupos.items():
        objs = []
        for r in raices:
            objs += [r] + list(r.children_recursive)
        pts = [o.matrix_world @ Vector(c) for o in objs if o.type in ('MESH', 'CURVE', 'SURFACE', 'FONT', 'META') and "cable" not in o.name
               for c in o.bound_box]
        if pts and "cable" not in clave_ and "flexo" not in clave_:
            datos[clave_] = (raices, objs, pts)
    if not datos:
        return []
    tapas_pts = [[t.matrix_world @ Vector(c) for c in t.bound_box] for t in tapas]
    cuenta = {k: [0, 0, 0] for k in datos}                       # se ve · se ve entero · asoma detrás de una tapa
    for f in range(f_a, f_b + 1):
        vista = _vista(cam(f))
        rt = [_recuadro(p, vista) for p in tapas_pts]
        for k, (_r, _o, pts) in datos.items():
            u0, v0, u1, v1, z0, z1 = _recuadro(pts, vista)
            if z1 <= 0.05 or u1 <= -1.0 or u0 >= 1.0 or v1 <= -1.0 or v0 >= 1.0:
                continue
            c = cuenta[k]
            c[0] += 1
            if z0 > 0.05 and u0 >= -1.0 and u1 <= 1.0 and v0 >= -1.0 and v1 <= 1.0:
                c[1] += 1
            area = max(1e-9, (u1 - u0) * (v1 - v0))
            for (a0, b0, a1, b1, t0, t1) in rt:
                tapado = max(0.0, min(u1, a1) - max(u0, a0)) * max(0.0, min(v1, b1) - max(v0, b0)) / area
                if 0.12 < tapado < 0.999 and z0 > 0.5 * (t0 + t1):     # a medias: ni rozándola ni escondido del todo
                    c[2] += 1
                    break
    quitados = []
    for k, (ve, entero, asoma) in cuenta.items():
        if not ve or (entero >= 3 and asoma <= 0.5 * ve):
            continue
        raices, objs, _p = datos[k]
        for o in objs:
            o.hide_render = True
        for r in raices:                                         # y fuera de la mesa, por si algo anima su visibilidad
            r.location.z -= 600.0
        quitados.append(k + (" (cortado)" if entero < 3 else " (asoma)"))
    return quitados


def sin_cortados(info, n, tapas=(), nombre=""):
    """Para lo que devuelve `pieza()`: encadena en su `con_mesa` (que el compositor llama con la mesa ya vestida) la
    limpieza de `_quita_cortados` sobre los fotogramas ASENTADOS del plano (de la llegada a la despedida). Es la regla
    del dueño: lo que no se puede enseñar bien, se quita; un fondo limpio es mejor que un fondo con un fallo. No toca la
    pieza, ni la mesa, ni el atrezo que se ve entero."""
    cam, raiz, suya = info["camara"], info["raiz"], info.get("con_mesa")
    f_a = int(info.get("llegada", 10)) + 1
    f_b = max(f_a + 2, int(n) - int(info.get("despedida", 6)))

    def con_mesa(m):
        if callable(suya):
            suya(m)
        try:
            quitados = _quita_cortados(raiz, cam, f_a, f_b, tapas)
            print(f"[info] {nombre or raiz.name}: atrezo retirado por cortado o a medias: {', '.join(quitados) if quitados else 'nada'}")
        except Exception as ex:                                  # nunca se queda un plano sin render por esto
            print(f"[aviso] {nombre or raiz.name}: no pude revisar el atrezo cortado ({ex!r}); se queda como estaba")
    info["con_mesa"] = con_mesa
    return info


def _pantalla_mat(nombre, texto, tipo, n_pal, ancho, alto, emite, pre="", semilla=0):
    kw = dict(texto=texto, tipo=tipo, ancho=ancho, alto=alto, pre=pre, semilla=semilla)
    base = pinta("tipo.pantalla", capa="base", **kw)
    tinta = pinta("tipo.pantalla", capa="tinta", **kw)
    cuando = pinta("tipo.pantalla", capa="cuando", **kw)
    mat, ctl = R.mat_rotulo(nombre, base=base, tinta=tinta, cuando=cuando, n_pal=n_pal, emite=emite, rugos=0.3, espec=0.14)
    return mat, ctl, pinta_datos(base)


def _portatil(raiz, e, f0, rnd):
    """Portátil de 32 cm abierto. Devuelve (cristal, ctl, datos, luz de la pantalla)."""
    m_cuerpo = mat_metal("pt_cuerpo", (0.09, 0.095, 0.105), (0.26, 0.42), 30.0, cepillado=0.06)
    m_tecla = mat_plastico("pt_tecla", (0.012, 0.013, 0.016), (0.3, 0.46))
    base = caja("pt_base", (3.2, 2.2, 0.15), loc=(0, 0.2, 0.075), bisel_r=0.035)
    pon_mat(base, m_cuerpo).parent = raiz
    hueco = caja("pt_hueco", (2.9, 1.08, 0.012), loc=(0, 0.62, 0.152), bisel_r=0.004)
    pon_mat(hueco, mat_simple("pt_hueco_m", (0.004, 0.004, 0.005), 0.6)).parent = raiz
    teclas = []
    for j in range(5):
        x = -1.38
        for i in range(14):
            w = 0.186
            teclas.append(((x + w / 2, 1.06 - j * 0.205, 0.168), (w - 0.022, 0.18, 0.03)))
            x += w + 0.014
    _cajas("pt_teclas", teclas, 0.012, raiz, m_tecla)
    pad = caja("pt_pad", (1.15, 0.72, 0.006), loc=(0, -0.42, 0.151), bisel_r=0.003)
    pon_mat(pad, mat_metal("pt_pad_m", (0.07, 0.075, 0.085), (0.34, 0.5), 60.0)).parent = raiz
    tapa = vacio("pt_tapa", (0, 1.27, 0.15))
    tapa.parent = raiz
    tapa.rotation_euler = (-math.radians(15), 0, 0)
    cuerpo = caja("pt_tapa_c", (3.2, 0.06, 2.12), loc=(0, 0.03, 1.08), bisel_r=0.025)
    pon_mat(cuerpo, m_cuerpo).parent = tapa
    marco = caja("pt_marco", (3.12, 0.006, 2.04), loc=(0, -0.002, 1.08))
    pon_mat(marco, mat_simple("pt_marco_m", (0.003, 0.003, 0.004), 0.25)).parent = tapa
    for sx in (-1, 1):
        b = caja(f"pt_bisagra{sx}", (0.42, 0.11, 0.11), loc=(sx * 1.05, 1.27, 0.16), bisel_r=0.03)
        pon_mat(b, m_cuerpo).parent = raiz
    n_pal = len(e.get("palabras") or []) or len(e["texto"].replace("/", " ").split())
    mat, ctl, datos = _pantalla_mat("pt_pant", e["texto"], "correo", n_pal, 1920, 1200, 1.7, semilla=rnd.randint(1, 99))
    cristal = R.panel("pt_cristal", 3.0, 1.875, mat, loc=(0, -0.006, 1.1), rot=RX90, padre=tapa)
    l = luz('AREA', "L_pantalla_pt", loc=(0, -0.25, 1.05), energia=26.0, color=(0.72, 0.82, 1.0), tam=2.8, tam_y=1.7)
    l.parent = tapa
    l.rotation_euler = (-math.radians(58), 0, 0)             # hacia fuera y hacia el teclado
    return cristal, ctl, datos, l


def _tele(raiz, e, f0, rnd):
    """Televisor de 28 pulgadas sobre su peana, al fondo. Devuelve (cristal, ctl, datos, luz, nieve)."""
    m = mat_plastico("tv_cuerpo", (0.01, 0.011, 0.013), (0.2, 0.36))
    tv = vacio("tv", (0, 1.8, 0))
    tv.parent = raiz
    cuerpo = caja("tv_c", (6.5, 0.28, 3.74), loc=(0, 0.15, 2.37), bisel_r=0.05)
    pon_mat(cuerpo, m).parent = tv
    pie = caja("tv_pie", (2.6, 1.1, 0.07), loc=(0, 0.1, 0.035), bisel_r=0.03)
    cuello = caja("tv_cuello", (0.5, 0.16, 0.5), loc=(0, 0.2, 0.3), bisel_r=0.04)
    for o in (pie, cuello):
        pon_mat(o, mat_metal("tv_pie_m", (0.06, 0.065, 0.07), (0.25, 0.4))).parent = tv
    piloto = caja("tv_piloto", (0.05, 0.01, 0.022), loc=(2.9, 0.008, 0.545))
    pon_mat(piloto, T.mat_cara("tv_piloto_m", PAL["rojo"], 3.0)).parent = tv
    mat, ctl, datos = _pantalla_mat("tv_pant", e["texto"], "tele", 0, 1920, 1080, 2.0, pre=e.get("sub") or "", semilla=rnd.randint(1, 99))
    cristal = R.panel("tv_cristal", 6.4, 3.6, mat, loc=(0, 0.004, 2.4), rot=RX90, padre=tv)
    mn, _ = R.mat_rotulo("tv_nieve_m", base=pinta("tipo.nieve", semilla=rnd.randint(1, 99)), emite=0.45, rugos=0.3, espec=0.14)
    nieve = R.panel("tv_nieve", 6.4, 3.6, mn, loc=(0, 0.0, 2.4), rot=RX90, padre=tv)
    l = luz('AREA', "L_pantalla_tv", loc=(0, -0.3, 2.3), energia=150.0, color=(0.74, 0.84, 1.0), tam=6.0, tam_y=3.2)
    l.parent = tv
    l.rotation_euler = (-math.radians(76), 0, 0)
    # el mando a distancia, en primer término: es lo que barre la luz del televisor
    mando = vacio("mando", (rnd.choice([-1, 1]) * rnd.uniform(1.3, 1.9), -1.4, 0))
    mando.parent = raiz
    mando.rotation_euler = (0, 0, rnd.uniform(-0.5, 0.5))
    mc = caja("mando_c", (0.48, 1.75, 0.16), loc=(0, 0, 0.08), bisel_r=0.06)
    pon_mat(mc, mat_plastico("mando_m", (0.014, 0.015, 0.018), (0.26, 0.42))).parent = mando
    botones = [((sx * 0.13, 0.62 - j * 0.15, 0.168), (0.085, 0.07, 0.022)) for j in range(8) for sx in (-1, 0, 1)]
    _cajas("mando_b", botones, 0.012, mando, mat_plastico("mando_bm", (0.05, 0.052, 0.058), (0.4, 0.55)))
    rojo = caja("mando_r", (0.09, 0.09, 0.024), loc=(-0.13, 0.78, 0.168), bisel_r=0.012)
    pon_mat(rojo, mat_simple("mando_rm", PAL["rojo"], 0.45)).parent = mando
    return cristal, ctl, datos, l, nieve, mando


def _apoya_lata(lata, mv, y_dorso, x_apoyo=0.12, holgura=0.003):
    """Pone la lata DETRÁS del móvil, tocando su dorso con el canto de arriba: el móvil (echado hacia atrás y girado un
    poco) se apoya en ella. Antes estaba fija en (0.12, 0.62) y el móvil la atravesaba: el hombro de la lata salía por
    la pantalla. Se mide la lata de verdad (su malla), no una cifra: si el modelo cambia, sigue apoyando."""
    bpy.context.view_layer.update()
    inc, g = -mv.rotation_euler.x, mv.rotation_euler.z
    s, c = math.sin(inc), math.cos(inc)
    inv = lata.matrix_world.inverted()
    falta = 0.0
    for o in lata.children_recursive:
        if o.type != 'MESH':
            continue
        M = inv @ o.matrix_world
        for v in o.data.vertices:
            p = M @ v.co
            z_l = (p.z - mv.location.z + s * y_dorso) / c           # a esa altura, por dónde va el dorso del móvil…
            falta = max(falta, c * y_dorso + s * z_l + math.hypot(p.x, p.y))    # …y cuánto hay que retirar el eje de la lata
    d = falta + holgura
    lata.location = (x_apoyo * math.cos(g) - d * math.sin(g), x_apoyo * math.sin(g) + d * math.cos(g), 0.0)
    return d


def _movil(raiz, e, f0, rnd):
    """Un móvil de pie, echado hacia atrás contra una lata. Devuelve (cristal, ctl, datos, luz)."""
    lata = atrezo.lata((0.12, 0.62, 0), nombre="lata_apoyo")
    lata = lata[0] if isinstance(lata, (tuple, list)) else lata
    lata.parent = raiz
    mv = vacio("mv", (0, 0, 0.01))
    mv.parent = raiz
    mv.rotation_euler = (-math.radians(17), 0, math.radians(rnd.uniform(-5, 5)))
    _apoya_lata(lata, mv, 0.043 + 0.085 / 2.0)                 # la lata, donde de verdad lo sostiene (no dentro de él)
    cuerpo = caja("mv_c", (0.76, 0.085, 1.58), loc=(0, 0.043, 0.79), bisel_r=0.04)
    pon_mat(cuerpo, mat_metal("mv_m", (0.06, 0.063, 0.07), (0.2, 0.36), 50.0)).parent = mv
    n_pal = len(e.get("palabras") or [])
    mat, ctl, datos = _pantalla_mat("mv_pant", e["texto"], "movil", n_pal, 1080, 2160, 1.7, semilla=rnd.randint(1, 99))
    cristal = R.panel("mv_cristal", 0.7, 1.4, mat, loc=(0, -0.005, 0.8), rot=RX90, padre=mv)
    borde = caja("mv_borde", (0.735, 0.004, 1.5), loc=(0, 0.0, 0.8))
    pon_mat(borde, mat_simple("mv_borde_m", (0.002, 0.002, 0.003), 0.2)).parent = mv
    l = luz('AREA', "L_pantalla_mv", loc=(0, -0.12, 0.75), energia=3.2, color=(0.74, 0.84, 1.0), tam=0.66, tam_y=1.3)
    l.parent = mv
    l.rotation_euler = (-math.radians(66), 0, 0)
    return cristal, ctl, datos, l


def pieza(e, f0=0):
    ident = e["id"]
    rnd = random.Random(ident)
    n = int(e["fotogramas"])
    puesta = ((e.get("idea") or {}).get("puesta") or "").lower()
    tipo = "tele" if "televisor" in puesta else ("movil" if "móvil" in puesta or "movil" in puesta else "portatil")
    lado = rnd.choice([-1, 1])
    raiz = vacio("pantalla_" + ident)
    tiempos = e.get("palabras") or []
    golpe = e.get("variante") == "golpe"

    if tipo == "portatil":
        cristal, ctl, datos, l_pant = _portatil(raiz, e, f0, rnd)
        alto_p, caja_ = 1.875, ((-1.8, -1.1), (1.8, 1.9))
    elif tipo == "tele":
        cristal, ctl, datos, l_pant, nieve, mando = _tele(raiz, e, f0, rnd)
        alto_p, caja_ = 3.6, ((-3.5, -4.2), (3.5, 2.6))
    else:
        cristal, ctl, datos, l_pant = _movil(raiz, e, f0, rnd)
        alto_p, caja_ = 1.4, ((-0.7, -0.4), (0.8, 1.0))

    pts = R.puntos_uv(cristal, [datos["bloque"]])
    C = sum(pts, Vector((0, 0, 0))) / len(pts)
    ancho_txt = (pts[2] - pts[0]).length
    cap = datos["cap"] * alto_p
    la = 4 if (golpe or (tiempos and tiempos[0] < 0.3)) else 8

    if tipo == "portatil":                                    # empuje hacia la pantalla, de frente a ella (está echada 15°)
        lente = 60
        d = T.dist_para(ancho_txt, lente, 0.5)
        pos, mira = T.camara_polar(n, C, d, az=(lado * 13.0, lado * 3.0), el=(9.0, 13.0), zoom=(1.7, 1.0), la=la,
                                   llega=(lado * 8.0, 6.0, 1.25), sale=(-lado * 4.0, 1.0, 0.9))
        mx, my = 0.31, 0.3
    elif tipo == "tele":                                      # baja, desde el mando, hacia el televisor
        lente = 42
        d = T.dist_para(6.5, lente, 0.72)
        C = Vector((0, C.y, 2.2))
        ritmo = lambda f: 0.5 * T.frena((f - 1) / 14.0, 2.2) + 0.5 * T.en_marcha((f - 1) / float(max(1, n - 1)))
        pos, mira = T.camara_polar(n, C, d, az=(mando.location.x * -4.0, mando.location.x * -1.5), el=(-6.5, -5.0), zoom=(1.08, 0.96), la=la,
                                   llega=(0.0, 3.0, 1.2), sale=(lado * 3.0, 0.0, 0.92), ritmo=ritmo)
        mx, my = 0.4, 0.36
    else:                                                     # empuje rápido hacia el móvil
        lente = 70
        d = cap * (lente / 36.0) * (16.0 / 9.0) * 1080.0 / 78.0          # hasta que la mayúscula mida ~78 px
        ritmo = lambda f: T.frena((f - 1) / float(max(8, n * 0.55)), 2.6) * 0.86 + 0.14 * (f - 1) / float(max(1, n - 1))
        pos, mira = T.camara_polar(n, C, d, az=(lado * 16.0, lado * 5.0), el=(7.0, 15.0), zoom=(2.6, 1.0), la=0, ritmo=ritmo,
                                   sale=(-lado * 3.0, 0.0, 0.94))
        mx, my = 0.4, 0.4
    rig = T.Rig(n, pos, mira, lambda f: C, lente)
    asentada = [f for f in rig.fotogramas() if f >= la]
    if tipo == "tele":
        rig.golpes = [(F_GOLPE, 0.006 * d)]
        rig.encaja(R.puntos_uv(cristal, [(0, 0, 1, 1)]), mx=mx, my=my, fotogramas=asentada)
    elif tipo == "portatil":
        rig.encaja(pts, mx=mx, my=my, fotogramas=[rig.n])
    N = rig.fstop(pts, [f for f in asentada if f >= (rig.n * 0.4 if tipo == "movil" else 1)], limites=(1.0, 2.8))
    desde = int(rig.n * 0.5) if tipo == "movil" else la
    R.legibilidad_px(rig, pts, cap, "pantalla " + tipo, desde=desde)

    # ── con la voz ──
    if tipo == "tele":
        # apagado → dos fotogramas de nieve → el mensaje, de golpe
        visible_desde(nieve, f0 + F_GOLPE - 3, hijos=False)
        nieve.hide_render = True
        nieve.keyframe_insert("hide_render", frame=f0 + F_GOLPE)
        e_tv = l_pant.data.energy

        def por_fotograma(f):
            if f < F_GOLPE - 3:
                b, luz_ = 0.0, 0.0
            elif f < F_GOLPE:
                b, luz_ = 0.0, 0.5 + 0.2 * math.sin(f * 7.3)
                nieve.scale = (-1.0 if f % 2 else 1.0, 1.0, 1.0)                  # otra nieve en cada fotograma
            else:
                t = f - F_GOLPE
                b = 1.0 + 0.5 * math.exp(-t / 2.2) + 0.03 * math.sin(f * 2.1)
                luz_ = b
            ctl["brillo"].outputs[0].default_value = b
            l_pant.data.energy = e_tv * luz_
        rnd2 = random.Random(ident + "s")
        T.sacude(mando, f0 + F_GOLPE + 1, amp=0.012, giro=0.02, dur=10, rnd=rnd2)
    else:
        voz = R.voz_reloj(ctl, tiempos, dur=2.0, adelanto=1.0)
        e_l = l_pant.data.energy

        def por_fotograma(f):
            voz(f)
            l_pant.data.energy = e_l * (1.0 + 0.04 * math.sin(f * 1.9) + 0.03 * math.sin(f * 0.7))   # una pantalla nunca está quieta
    return sin_cortados({"raiz": raiz, "caja": caja_, "camara": rig.funcion(N), "llegada": la if la else 4, "despedida": 6,
                         "por_fotograma": por_fotograma, "mesa_kw": {}}, n, tapas=[cristal], nombre=ident)


def pieza_grabaciones(e, f0=0):
    """c04p021 («Se titula / Hackers»), registro DIGITAL: la pantalla de un televisor pequeño con la lista de grabaciones
    de un grabador de salón (filas ilegibles); la cabecera de la lista es el `sub` («Se titula») y, de golpe (fotograma
    local 5), la selección cae en una fila y aparece su título, enorme. El mando a distancia, delante, da un respingo.
    Otro televisor que el de c04p010 y otro encuadre: más cerca, de lado y casi a la altura de la pantalla."""
    ident = e["id"]
    rnd = random.Random(ident)
    n = int(e["fotogramas"])
    lado = rnd.choice([-1, 1])
    raiz = vacio("grabaciones_" + ident)
    AN, AL = 5.2, 2.925
    tv = vacio("gr_tv", (0, 1.4, 0))
    tv.parent = raiz
    m = mat_plastico("gr_cuerpo", (0.01, 0.011, 0.013), (0.2, 0.36))
    cuerpo = caja("gr_c", (AN + 0.12, 0.22, AL + 0.14), loc=(0, 0.12, 0.5 + AL / 2.0), bisel_r=0.04)
    pon_mat(cuerpo, m).parent = tv
    for sx in (-1, 1):
        pata = caja(f"gr_pata{sx}", (0.12, 1.0, 0.5), loc=(sx * AN * 0.36, 0.12, 0.25), bisel_r=0.03)
        pon_mat(pata, mat_metal("gr_pata_m", (0.07, 0.075, 0.08), (0.25, 0.4))).parent = tv
    piloto = caja("gr_piloto", (0.05, 0.01, 0.02), loc=(AN / 2.0 - 0.25, 0.006, 0.47))
    pon_mat(piloto, T.mat_cara("gr_piloto_m", PAL["rojo"], 3.0)).parent = tv
    kw = dict(texto=e["texto"], pre=e.get("sub") or "", semilla=rnd.randint(1, 99))
    base = pinta("tipo.lista", capa="base", **kw)
    tinta = pinta("tipo.lista", capa="tinta", **kw)
    datos = pinta_datos(base)
    mat, ctl = R.mat_rotulo("gr_pant", base=base, tinta=tinta, emite=2.0, rugos=0.3, espec=0.14)
    ctl["reloj"].outputs[0].default_value = 0.0
    cristal = R.panel("gr_cristal", AN, AL, mat, loc=(0, 0.004, 0.5 + AL / 2.0), rot=RX90, padre=tv)
    l = luz('AREA', "L_pantalla_gr", loc=(0, -0.3, 0.5 + AL / 2.0), energia=95.0, color=(0.74, 0.84, 1.0), tam=AN * 0.9, tam_y=AL * 0.9)
    l.parent = tv
    l.rotation_euler = (-math.radians(70), 0, 0)
    # el mando, delante del televisor
    mando = vacio("gr_mando", (-lado * 1.25, 0.35, 0))
    mando.parent = raiz
    mando.rotation_euler = (0, 0, -lado * 0.45 + 0.2)
    mc = caja("gr_mando_c", (0.48, 1.75, 0.16), loc=(0, 0, 0.08), bisel_r=0.06)
    pon_mat(mc, mat_plastico("gr_mando_m", (0.02, 0.021, 0.025), (0.24, 0.4))).parent = mando
    botones = [((sx * 0.13, 0.62 - j * 0.15, 0.168), (0.085, 0.07, 0.022)) for j in range(8) for sx in (-1, 0, 1)]
    _cajas("gr_mando_b", botones, 0.012, mando, mat_plastico("gr_mando_bm", (0.07, 0.072, 0.08), (0.4, 0.55)))
    rojo = caja("gr_mando_r", (0.09, 0.09, 0.024), loc=(-0.13, 0.78, 0.168), bisel_r=0.012)
    pon_mat(rojo, mat_simple("gr_mando_rm", PAL["rojo"], 0.45)).parent = mando
    luz('SPOT', "L_mando", loc=(-lado * 2.6, -3.0, 2.2), energia=140.0, color=(0.8, 0.88, 1.0), cono=26, mezcla=0.9, blando=0.1,
        objetivo=(-lado * 1.25, 0.35, 0.1)).parent = raiz
    T.sacude(mando, f0 + F_GOLPE + 1, amp=0.014, giro=0.02, dur=10, rnd=rnd)

    pts = R.puntos_uv(cristal, [datos["bloque"]])
    pts_pre = R.puntos_uv(cristal, [datos["pre"]]) if datos.get("pre") else []
    todo = R.puntos_uv(cristal, [(0, 0, 1, 1)])
    cap = datos["cap"] * AL
    C = Vector((0.0, 1.4, 0.5 + AL * 0.47))
    lente = 38.0
    d = T.dist_para(AN, lente, 0.7)
    ritmo = lambda f: 0.5 * T.frena((f - 1) / 14.0, 2.2) + 0.5 * T.en_marcha((f - 1) / float(max(1, n - 1)))
    pos, mira = T.camara_polar(n, C, d, az=(lado * 22.0, lado * 7.0), el=(4.0, 7.0), zoom=(1.1, 0.92), la=4, ls=5, ritmo=ritmo,
                               llega=(lado * 8.0, 3.0, 1.25), sale=(-lado * 5.0, 0.0, 0.92))
    rig = T.Rig(n, pos, mira, lambda f: C, lente)
    rig.golpes = [(F_GOLPE, 0.006 * d)]
    asentada = [f for f in rig.fotogramas() if f >= 4]
    rig.encaja(todo, mx=0.4, my=0.36, fotogramas=asentada)
    N = rig.fstop(pts + pts_pre, asentada, limites=(1.2, 2.8))
    R.legibilidad_px(rig, pts, cap, "grabaciones título", desde=F_GOLPE + 2)
    if pts_pre:
        R.legibilidad_px(rig, pts_pre, datos["cap_pre"] * AL, "grabaciones cabecera (sub)", desde=4, minimo=32.0)
    e_tv = l.data.energy

    def por_fotograma(f):
        t = f - F_GOLPE
        ctl["reloj"].outputs[0].default_value = 1.0 if t >= 0 else 0.0
        b = 0.82 + 0.03 * math.sin(f * 1.7) if t < 0 else 1.0 + 0.45 * math.exp(-t / 2.4) + 0.03 * math.sin(f * 2.1)
        ctl["brillo"].outputs[0].default_value = b
        l.data.energy = e_tv * b
    return sin_cortados({"raiz": raiz, "caja": ((-3.0, -1.6), (3.0, 2.2)), "camara": rig.funcion(N), "llegada": 4, "despedida": 5,
                         "por_fotograma": por_fotograma}, n, tapas=[cristal], nombre=ident)
