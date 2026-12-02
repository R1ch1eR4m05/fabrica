"""El compositor: monta UN plano o VARIOS PLANOS SEGUIDOS en el mismo espacio, con UNA cámara que viaja de pieza en pieza.

Cuando dos o más planos 3D van seguidos en el montaje (una «racha»), no se cortan: cada plano es una ESTACIÓN sobre
la superficie del escenario y la cámara llega a la siguiente en un barrido, sin corte.

Cada familia aporta su pieza con `pieza(e, f0)` (references/3d-pieza.md de la skill): la construye en el origen,
colgada de un vacío raíz, y devuelve su huella, su cámara (qué encuadre quiere en cada fotograma, en coordenadas de la
pieza) y sus tolerancias. Este módulo pone todo lo demás: la superficie y la luz de cada estación (`escenario.base`), el
atrezo (`escenario.vestir`), el reparto de las estaciones por el tablero, la cámara única ya horneada fotograma a fotograma
(posición, giro, lente, foco y diafragma) y los barridos de una estación a otra. Y, si `tresd/enlaces.json` lo pide,
el ENLACE exacto con el vídeo real: la primera pieza empieza saliendo de un fotograma del clip anterior y la última
acaba entrando en el primero del clip siguiente (`enlaces.py`; las familias no tienen que saber nada).

    por_fotograma = escena.monta([e])            # un plano suelto (lo que hace hacer.py --id)
    por_fotograma = escena.monta([e1, e2, e3])   # una racha: fotogramas 1 … n1+n2+n3 (hacer.py --sec)
"""
import importlib
import math
import os
import random

import bpy
from mathutils import Matrix, Quaternion, Vector

import enlaces
import escenario
from comun import camara, vacio

LEJOS = -600.0            # donde se aparca una estación cuando no le toca (muy por debajo del tablero)


def _objs():
    return set(o.name for o in bpy.data.objects)


def _cuelga(nombres_antes, padre):
    """Cuelga de `padre` todo lo creado desde `nombres_antes` que no tenga ya padre."""
    nuevos = [o for o in bpy.data.objects if o.name not in nombres_antes and o is not padre]
    for o in nuevos:
        if o.parent is None:
            o.parent = padre
    return nuevos


def _continuaciones():
    """tresd/continuaciones.json = {"c01p003": "c01p002"}: el plano de la izquierda no tiene pieza propia. Es el de la
    derecha, que SIGUE: la misma pieza, construida para durar la suma de los dos, con su cámara sin cortar. Sirve para
    quitar un plano del montaje (dos que se sucedían demasiado deprisa) sin tocar los tiempos ni los ids de los demás."""
    ruta = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "continuaciones.json")
    if not os.path.exists(ruta):
        return {}
    import json
    with open(ruta, encoding="utf-8") as fh:
        return {k: v for k, v in json.load(fh).items() if not k.startswith("_")}


def _suave(x):
    x = max(0.0, min(1.0, x))
    return x * x * x * (x * (x * 6 - 15) + 10)


def _fn_camara(spec, n):
    """La cámara de una pieza como función f_local → pose. Admite una función o una lista de claves
    [(f, loc, mira[, lente[, foco[, fstop]]]), …], que se interpola con suavidad."""
    if callable(spec):
        return spec
    claves = sorted(spec, key=lambda c: c[0])

    def campo(c, i, defecto):
        return c[i] if len(c) > i and c[i] is not None else defecto

    def fn(f):
        f = max(claves[0][0], min(claves[-1][0], f))
        for a, b in zip(claves, claves[1:]):
            if a[0] <= f <= b[0]:
                s = _suave((f - a[0]) / float(max(1e-6, b[0] - a[0])))
                la, lb = campo(a, 3, 50.0), campo(b, 3, 50.0)
                fa, fb = Vector(campo(a, 4, a[2])), Vector(campo(b, 4, b[2]))
                return {"loc": Vector(a[1]).lerp(Vector(b[1]), s), "mira": Vector(a[2]).lerp(Vector(b[2]), s),
                        "lente": la + (lb - la) * s, "foco": fa.lerp(fb, s),
                        "fstop": campo(a, 5, 1.4) + (campo(b, 5, 1.4) - campo(a, 5, 1.4)) * s}
        c = claves[-1]
        return {"loc": c[1], "mira": c[2], "lente": campo(c, 3, 50.0), "foco": campo(c, 4, c[2]), "fstop": campo(c, 5, 1.4)}
    return fn


def _pose(d, M):
    """Normaliza una pose de pieza y la pasa a coordenadas de mundo con la matriz de su estación."""
    loc = M @ Vector(d["loc"])
    mira_ = M @ Vector(d["mira"])
    foco = M @ Vector(d["foco"]) if d.get("foco") is not None else mira_
    arriba = (M.to_3x3() @ Vector(d["arriba"])) if d.get("arriba") is not None else None
    return {"loc": loc, "mira": mira_, "lente": float(d.get("lente", 50.0)), "foco": foco, "fstop": float(d.get("fstop", 1.4)),
            "arriba": arriba, "exacto": float(d.get("exacto", 0.0))}


def _giro(loc, mira_, arriba=None):
    """Cuaternión de una cámara en `loc` que mira a `mira_`. Si mira casi a plomo, `arriba` decide dónde queda el alto
    del cuadro (por defecto, +Y)."""
    d = (mira_ - loc)
    if d.length < 1e-6:
        d = Vector((0, 1, 0))
    d.normalize()
    up = Vector(arriba) if arriba is not None else Vector((0, 0, 1))
    if abs(d.dot(up)) > 0.985:
        up = Vector((0, 1, 0)) if arriba is None else Vector((0, 0, 1))
    x = d.cross(up).normalized()
    y = x.cross(d).normalized()
    m = Matrix((x, y, -d)).transposed()
    return m.to_quaternion()


def reparto(cajas, rnd):
    """Dónde va cada estación: en fila hacia +X, alternando fondo y giro para que el viaje de la cámara cambie de
    dirección. Devuelve [(x, y, giro_z), …]. La primera está en el origen, de frente."""
    puestos, x, previo = [], 0.0, 0.0
    for k, ((x0, y0), (x1, y1)) in enumerate(cajas):
        ancho = max(4.0, x1 - x0)
        if k == 0:
            puestos.append((0.0, 0.0, 0.0))
        else:
            x += previo / 2.0 + ancho / 2.0 + rnd.uniform(7.0, 10.0)
            lado = 1 if k % 2 else -1
            puestos.append((x, lado * rnd.uniform(2.0, 7.0), -lado * math.radians(rnd.uniform(8.0, 24.0))))
        previo = ancho
    return puestos


def monta(encargos, semilla=None, vestir=True):
    """Monta los encargos (uno, o una racha de planos seguidos) y deja la escena lista para renderizar los fotogramas
    1 … suma de sus `fotogramas`. Devuelve `por_fotograma(f)`."""
    sc = bpy.context.scene
    rnd = random.Random(semilla or encargos[0]["id"])
    sc.render.motion_blur_position = 'START'      # el obturador no cruza un fotograma: las estaciones cambian limpias
    enlaces.VENTANAS.clear()
    piezas, f0 = [], 0
    sigue = _continuaciones()
    orden = []                                          # todas las estaciones, en el orden en que se construyen
    for k, e in enumerate(encargos):
        # ¿es la CONTINUACIÓN del plano anterior? (tresd/continuaciones.json): en pantalla sigue la pieza anterior, con
        # su cámara donde la dejó. Su pieza de siempre se construye igual, como estación FANTASMA que nadie visita: así
        # el azar de la toma (el atrezo y el sitio de las estaciones que vienen detrás) sale idéntico a cuando existía
        # y los planos siguientes no cambian ni un objeto.
        continua = bool(piezas) and sigue.get(e["id"]) == piezas[-1]["e"]["id"]
        mod = importlib.import_module("p_" + e["familia"])
        amb = escenario.ambiente_de(e) if not e.get("ambiente") else e["ambiente"]
        if len(encargos) > 1:
            amb = escenario.ambiente_de(e)
        e["ambiente"] = amb
        n = int(e["fotogramas"])
        # ¿es otra visita a algo que ya está en la mesa? (el plano y contraplano de dos fotos: `revisita` de la familia)
        vieja = None
        if not continua and hasattr(mod, "revisita") and hasattr(mod, "_nombre") and e.get("archivo"):
            for est_ in reversed(orden):                 # entre las estaciones, también las fantasma (ver más abajo)
                if est_["e"]["familia"] == e["familia"] and mod._nombre(e["archivo"]) in (est_["info"].get("fotos") or {}):
                    vieja = est_
                    break
        if vieja is not None:
            info = mod.revisita(e, f0, vieja["info"])
            if info.get("revisita"):
                piezas.append({"e": e, "n": n, "f0": f0, "info": info, "caja": vieja["caja"], "cont": vieja["cont"], "mundo": vieja["mundo"],
                               "suelo": vieja["suelo"], "amb": vieja["amb"], "cam": _fn_camara(info["camara"], n),
                               "llegada": int(info.get("llegada", 10)), "despedida": int(info.get("despedida", 6)), "base": vieja})
                e["ambiente"] = vieja["amb"]
                f0 += n
                continue
        # el contenido: la pieza y su atrezo
        cont = vacio(f"est{k}_cont")
        antes = _objs()
        n_larga, j = n, k + 1
        while j < len(encargos) and sigue.get(encargos[j]["id"]) == encargos[j - 1]["id"]:
            n_larga += int(encargos[j]["fotogramas"])
            j += 1
        e_pieza = e if n_larga == n else dict(e, fotogramas=n_larga)      # la pieza cree que dura la suma
        info = mod.pieza(e_pieza, f0)
        info["raiz"].parent = cont
        _cuelga(antes, info["raiz"])
        caja = info.get("caja") or ((-3.0, -1.5), (3.0, 2.0))
        # el enlace exacto con el vídeo real (tresd/enlaces.json), si a este plano le toca: un soporte con el fotograma
        # del clip junto a la pieza, y la cámara de la pieza envuelta para salir de él o acabar entrando en él
        cam_fn, caja = enlaces.pon(e_pieza, k, len(encargos), info, _fn_camara(info["camara"], n_larga), caja, cont, f0, n_larga)
        if vestir and info.get("vestir", True):
            antes = _objs()
            try:
                escenario.vestir(amb, zona_libre=caja, semilla=rnd.randint(1, 9999), **(info.get("vestir_kw") or {}))
            except TypeError:
                escenario.vestir(amb, zona_libre=caja, semilla=rnd.randint(1, 9999))
            _cuelga(antes, cont)
        # el mundo: la superficie, el fondo y la luz de su ambiente
        mundo_ = vacio(f"est{k}_mundo")
        antes = _objs()
        m = escenario.base(amb, semilla=rnd.randint(1, 99), **(info.get("base_kw") or info.get("mesa_kw") or {}))
        suelo = vacio(f"est{k}_suelo")
        (m.get("suelo") or m["mesa"]).parent = suelo    # la superficie cambia a mitad del barrido; la luz aguanta entera
        _cuelga(antes, mundo_)
        retoque = info.get("con_base") or info.get("con_mesa")
        if callable(retoque):
            retoque(m)
        nueva = {"e": e, "n": n, "f0": f0, "info": info, "caja": caja, "cont": cont, "mundo": mundo_, "suelo": suelo, "amb": amb,
                 "cam": cam_fn, "llegada": int(info.get("llegada", 10)), "despedida": int(info.get("despedida", 6))}
        nueva["base"] = nueva
        orden.append(nueva)
        if continua:
            ant = piezas[-1]
            base, des = ant["base"], ant.get("desfase", 0) + ant["n"]
            nueva["fantasma"] = True
            nueva["desde_fantasma"] = f0 + n + 1        # si un plano posterior la revisita, existe desde que acaba este
            e["ambiente"] = base["amb"]
            piezas.append({"e": e, "n": n, "f0": f0, "info": {k2: v2 for k2, v2 in base["info"].items() if k2 != "por_fotograma"},
                           "caja": base["caja"], "cont": base["cont"], "mundo": base["mundo"], "suelo": base["suelo"], "amb": base["amb"],
                           "cam": (lambda f, c=base["cam"], d=des: c(f + d)), "llegada": 0, "despedida": base["despedida"],
                           "base": base, "desfase": des, "sigue": True})
        else:
            piezas.append(nueva)
        f0 += n
    total = f0
    sc.frame_start, sc.frame_end = 1, total

    # dónde va cada estación
    estaciones = orden                                  # con las fantasma: ocupan su sitio aunque no se visiten
    puestos = reparto([p["caja"] for p in estaciones], rnd)
    for p, (x, y, g) in zip(estaciones, puestos):
        p["M"] = Matrix.Translation((x, y, 0.0)) @ Matrix.Rotation(g, 4, 'Z')
        p["xy"] = (x, y)
        for raiz in (p["cont"], p["mundo"], p["suelo"]):
            raiz.location = (x, y, 0.0)
            raiz.rotation_euler = (0, 0, g)
    for p in piezas:
        p["M"], p["xy"] = p["base"]["M"], p["base"]["xy"]

    # los barridos: entre el final de una estación y el principio de la siguiente
    CORTO = 20                                          # hasta aquí (fotogramas) el barrido se hace con corte, sin cruzar la mesa
    transitos = []
    con_corte = {}                                      # índice del barrido → último fotograma de la pieza que se deja
    for a, b in zip(piezas, piezas[1:]):
        if b.get("sigue"):                              # el mismo plano, que sigue: no hay barrido (un «tránsito» de un fotograma)
            transitos.append((a["f0"] + a["n"], a["f0"] + a["n"], a, b))
            continue
        u = max(0, min(a["despedida"], a["n"] // 3))
        v = max(4, min(b["llegada"], max(4, b["n"] // 2)))
        fa, fb = a["f0"] + a["n"] - u + 1, b["f0"] + v
        if a["base"] is not b["base"] and (fb - fa) <= CORTO:
            # barrido con corte: tres fotogramas saliendo de una pieza y tres llegando a la otra, con el corte justo
            # en el cambio de plano (cruzar la mesa de verdad dejaba dos o tres fotogramas casi negros en medio)
            corte = a["f0"] + a["n"]
            fa, fb = max(a["f0"] + 1, corte - 2), min(b["f0"] + b["n"], corte + 3)
            con_corte[len(transitos)] = corte
        transitos.append((fa, fb, a, b))

    def pose_de(p, f):
        return _pose(p["cam"](max(1, min(p["n"], f - p["f0"]))), p["M"])

    def pose(f, lado=None):
        for fa, fb, a, b in transitos:
            if b.get("sigue"):                  # un plano y su continuación: la cámara es la de la pieza, sin mezcla
                continue
            if fa <= f <= fb:
                A, B = pose_de(a, min(int(math.floor(f)), a["f0"] + a["n"])), pose_de(b, max(int(math.ceil(f)), b["f0"] + 1))
                d = (B["loc"] - A["loc"]).length
                if (fb - fa) <= CORTO and a["base"] is not b["base"] and d > 1e-4:
                    # BARRIDO CON CORTE. En tres o cuatro fotogramas no da tiempo a cruzar la mesa: a mitad de camino
                    # solo saldria un fotograma vacio (gris con luz de viaje, negro sin ella). Aqui la camara arranca
                    # hacia la siguiente estacion sin dejar de ver la suya, CORTA, y frena llegando a la otra: lo que
                    # se ve barrido es siempre el contenido de una de las dos piezas, iluminado por su propia luz.
                    medio = (fa + fb) // 2                         # el mismo fotograma en que cambia la estacion activa
                    hacia = (B["loc"] - A["loc"]).normalized()
                    k = min(0.3 * d, 2.4)
                    if (f <= medio) if lado is None else (lado == 'A'):
                        P, w = A, (f - fa) / float(medio - fa + 1)
                    else:
                        P, w = B, (fb - f) / float(max(1, fb - medio))
                    # En un MACRO (la cámara a un palmo de la pieza) 24 cm de barrido la sacan entera del cuadro y sale
                    # un fotograma negro: nunca más de un tercio de la distancia de la cámara a lo que mira.
                    k = min(k, 0.34 * (P["mira"] - P["loc"]).length)
                    if P is A:
                        des = hacia * (k * w ** 1.5)
                    else:
                        des = hacia * (-0.6 * k * w ** 2)       # al llegar frena antes: la pieza ya está en cuadro
                    return {"loc": P["loc"] + des, "mira": P["mira"] + des, "lente": P["lente"], "foco": P["foco"] + des,
                            "fstop": P["fstop"], "arriba": P.get("arriba"), "exacto": 0.0}
                s = _suave((f - fa) / float(max(1, fb - fa)))
                loc = A["loc"].lerp(B["loc"], s)
                if a["base"] is not b["base"]:
                    loc.z += min(1.6, 0.07 * d) * math.sin(math.pi * s)      # el salto del dron entre dos estaciones
                return {"loc": loc, "mira": A["mira"].lerp(B["mira"], s), "lente": A["lente"] + (B["lente"] - A["lente"]) * s,
                        "foco": A["foco"].lerp(B["foco"], s), "fstop": A["fstop"] + (B["fstop"] - A["fstop"]) * s,
                        "arriba": None, "exacto": 0.0}
        p = next(x for x in piezas if x["f0"] < f <= x["f0"] + x["n"])
        return pose_de(p, f)

    # la cámara única, horneada
    cam = camara("camara", loc=(0, -8, 1), lente=50, fstop=1.4)
    cam.rotation_mode = 'QUATERNION'
    foco = vacio("camara_foco")
    cam.data.dof.focus_object = foco
    q_prev = None
    # El render toma cada fotograma un poco DESPUÉS de su número (el obturador abre en f y cierra en f + obturador). En
    # un barrido con corte, entre la clave del último fotograma de un lado y la del primero del otro la cámara estaría
    # cruzando la mesa a oscuras: se ponen dos claves intermedias para que siga de su lado hasta que cierra el obturador.
    obt = float(sc.render.motion_blur_shutter) if sc.render.use_motion_blur else 0.0
    cortes = {(fa + fb) // 2 for fa, fb, a, b in transitos if (fb - fa) <= CORTO and a["base"] is not b["base"]}
    tiempos = []
    for f in range(1, total + 1):
        tiempos.append((f, None))
        if f in cortes and 0.0 < obt < 0.9:
            tiempos += [(f + obt, 'A'), (f + obt + 0.03, 'B')]
    for f, lado in tiempos:
        P = pose(f, lado)
        t = f * 0.37
        tiembla = Vector((math.sin(t * 1.3) * math.cos(t * 0.7), math.sin(t * 0.9 + 1.0), math.sin(t * 1.7 + 2.0) * math.cos(t * 0.5))) * 0.0022
        cam.location = P["loc"] + tiembla * (1.0 - max(0.0, min(1.0, P.get("exacto", 0.0))))   # un encuadre exacto no tiembla
        q = _giro(P["loc"], P["mira"], P.get("arriba"))
        if q_prev is not None and q.dot(q_prev) < 0:
            q.negate()
        q_prev = q.copy()
        cam.rotation_quaternion = q
        cam.data.lens = P["lente"]
        cam.data.dof.aperture_fstop = P["fstop"]
        foco.location = P["foco"]
        cam.keyframe_insert("location", frame=f)
        cam.keyframe_insert("rotation_quaternion", frame=f)
        cam.data.keyframe_insert("lens", frame=f)
        cam.data.dof.keyframe_insert("aperture_fstop", frame=f)
        foco.keyframe_insert("location", frame=f)

    # la luz de viaje: entre dos estaciones la cámara cruza un trozo de mesa que no ilumina nadie (cada pieza recoge
    # su luz sobre sí misma) y saldrían fotogramas en negro. Una luz suave que va con la cámara se enciende solo
    # durante el barrido (sube hasta la mitad y se apaga al llegar): se ve pasar el tablero y lo que hay encima.
    if transitos or enlaces.VENTANAS:
        from comun import luz as _luz, clave as _clave
        viaje = _luz('SPOT', "L_viaje", loc=(0, 0, 0), energia=0.0, color=(0.8, 0.86, 1.0), cono=95.0, mezcla=1.0, blando=0.6, volumen=0.0)
        viaje.parent = cam
        viaje.location = (0.0, 1.2, 0.6)                       # un poco por encima del objetivo, mirando hacia donde mira la cámara
        viaje.rotation_euler = (math.radians(-6), 0, 0)
        try:
            viaje.data.use_shadow = False
            # sin brillo: como va pegada a la cámara, su reflejo caía de lleno en el cristal de las pantallas (un disco
            # blanco encima del vídeo del enlace, c06p023). Que ilumine la mesa, no que se vea reflejada.
            viaje.data.specular_factor = 0.0
        except Exception:
            pass
        pares = [(1, 0.0)]
        for fa, fb, a, b in transitos:
            d = (pose_de(b, b["f0"] + 1)["loc"] - pose_de(a, a["f0"] + a["n"])["loc"]).length
            pico = (0.35 + 0.65 * max(0.0, min(1.0, (d - 3.0) / 8.0))) * 420.0   # (un foco, no un área: da un charco con caída, no una pared gris) cuanto más largo el viaje, más hace falta
            # un barrido de tres o cuatro fotogramas no da tiempo a ver pasar la mesa: la luz solo dejaria un fotograma
            # gris sin nada. Ahi se queda (casi) apagada y el barrido es una rafaga oscura con lo que brille de la llegada.
            pico *= 0.0 if (fb - fa) <= CORTO else max(0.0, min(1.0, (fb - fa - 3) / 6.0))
            medio = (fa + fb) / 2.0
            pares += [(fa, 0.0), (medio, pico), (fb, 0.0)]
        # y en los barridos de los enlaces: del soporte con el vídeo real a la pieza (o al revés) se cruza mesa que no
        # ilumina nadie. Sube despacio para no tocar el fotograma exacto del empalme.
        PICO_ENLACE = float(os.environ.get("LUZ_ENLACE", "300"))
        for v in enlaces.VENTANAS:
            fa, fb = v[0], v[1]
            mas = float(v[2]) if len(v) > 2 else 1.0           # `luz` del enlace en enlaces.json: un tablero oscuro pide más
            if fb - fa >= 3:
                pares += [(fa, 0.0), ((fa + fb) / 2.0, PICO_ENLACE * mas), (fb, 0.0)]
        _clave(viaje.data, "energy", sorted(set(pares)), suav='AUTO')

    # qué estación existe en cada fotograma. El suelo y la luz son de la estación ACTIVA (cambian a mitad del barrido; la
    # luz de la que llega se enciende ya al empezar el barrido); el contenido de cada estación aguanta desde su primera
    # llegada hasta su última salida. Una estación puede visitarse varias veces (revisitas).
    from comun import fcurvas

    def claves_de(raiz, base, encendido):
        """encendido: lista de bool por fotograma (índice f-1) → claves de posición constantes."""
        previo = None
        for f in range(1, total + 1):
            esta = encendido[f - 1]
            if esta != previo:
                raiz.location = (base[0], base[1], 0.0 if esta else LEJOS)
                raiz.keyframe_insert("location", frame=f)
                previo = esta
        for fc in fcurvas(raiz):
            for kp in fc.keyframe_points:
                kp.interpolation = 'CONSTANT'

    for k, p in enumerate(piezas):
        entra_c = 1 if k == 0 else transitos[k - 1][0] - 1
        sale_c = total if k == len(piezas) - 1 else transitos[k][1] + 1
        p["ventana"] = (entra_c, sale_c)
        # en un barrido CON CORTE la cámara ya está en la otra estación desde el corte: lo de esta se apaga ahí. Si
        # aguantaba hasta el final del barrido, su atrezo asomaba tres o cuatro fotogramas por un borde del plano
        # siguiente y desaparecía de golpe (el vidrio verde del flexo al entrar en c06p025).
        p["fuera"] = con_corte.get(k, sale_c)
        p["medio"] = (1 if k == 0 else (transitos[k - 1][0] + transitos[k - 1][1]) // 2 + 1,
                      total if k == len(piezas) - 1 else (transitos[k][0] + transitos[k][1]) // 2)
    if len(estaciones) > 1:
        for est in estaciones:
            visitas = [p for p in piezas if p["base"] is est]
            if not visitas:                             # una fantasma que nadie visita: aparcada bajo el tablero toda la toma
                for raiz in (est["suelo"], est["mundo"], est["cont"]):
                    raiz.location = (est["xy"][0], est["xy"][1], LEJOS)
                continue
            suelo_on = [any(p["medio"][0] <= f <= p["medio"][1] for p in visitas) for f in range(1, total + 1)]
            luz_on = [any(p["ventana"][0] <= f <= p["medio"][1] for p in visitas) for f in range(1, total + 1)]
            desde, hasta = min(p["ventana"][0] for p in visitas), max(p["fuera"] for p in visitas)
            if est.get("fantasma"):                     # la revisita un plano posterior: su contenido está en la mesa desde
                desde = min(desde, est["desde_fantasma"])   # que acaba el plano que la sustituyó (como cuando se visitaba)
            cont_on = [desde <= f <= hasta for f in range(1, total + 1)]
            claves_de(est["suelo"], est["xy"], suelo_on)
            claves_de(est["mundo"], est["xy"], luz_on)
            claves_de(est["cont"], est["xy"], cont_on)
    print("[info] escena:", " · ".join(f"{p['e']['id']}({p['e']['familia']},{p['amb']},{p['n']}f{'' if p['base'] is p else (',sigue' if p.get('sigue') else ',revisita')})" for p in piezas),
          "| barridos:", " ".join(f"{fa}-{fb}" for fa, fb, _a, _b in transitos) or "ninguno")

    def por_fotograma(f):
        for p in piezas:
            fn = p["info"].get("por_fotograma")
            if fn and p["ventana"][0] <= f <= p["ventana"][1]:
                fn(max(1, min(p["n"], f - p["f0"])))
    return por_fotograma

