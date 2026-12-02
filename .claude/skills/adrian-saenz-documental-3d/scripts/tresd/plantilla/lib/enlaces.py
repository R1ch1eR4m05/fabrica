"""Los ENLACES exactos entre el vídeo real y el 3D, puestos por el compositor sin que las familias sepan nada.

`tresd/enlaces.json` dice en qué planos hay enlace:

    {"c01p003": {"sale":  {"clip": "k45.2", "t": 5.217, "soporte": "foto"}},
     "c01p005": {"entra": {"clip": "k45.3", "t": 5.917, "soporte": "pantalla"}}}

(lo escribe `enlaces_plan.py` de la skill a partir de tresd/enlaces_elegidos.json)

- `sale`: el plano 3D EMPIEZA con el cuadro lleno por ese fotograma del clip (el último que se vio del vídeo real
  anterior); la cámara se retira, descubre que estaba en una pantalla o en una foto sobre la mesa y enlaza con la cámara
  de la pieza. Solo se aplica a la PRIMERA pieza de la escena (un plano suelto, o el primero de una racha).
- `entra`: el plano 3D ACABA entrando en una pantalla que enseña, fijo, el primer fotograma del clip real que viene
  después. Solo se aplica a la ÚLTIMA pieza de la escena.
- `clip`: el plano («k45.2») o el clip («k45»); `t`: el segundo dentro del ARCHIVO del clip (como `entrada`/`salida`).
- `soporte`: `pantalla` (una pantalla de pie genérica), `foto` (copia en papel) o uno de los que defina el escenario de
  este vídeo en `escenario.SOPORTES` (un monitor, un móvil, un marco, una tablilla…); si falta, se elige con la semilla.
- Opcionales: `n` (fotogramas que dura el enlace: con `n` se hace SIEMPRE, aunque la pieza diga que no le cabe),
  `lado` («izq» / «der»: a qué lado de la pieza va el soporte), `empuje` (cuánto crece la imagen por fotograma en el
  corte; 0.055 por defecto).

Cuánto dura: n/5 del plano, entre 16 y 28 fotogramas, nunca más de un tercio del plano ni más de lo que la pieza tolera
(`llegada` + 12 para `sale`, `despedida` + 12 para `entra`). Si la pieza no deja sitio (`llegada` < 6, `despedida` < 3, o
salen menos de 10 fotogramas) el enlace se omite con un `[aviso]`.

El soporte se cuelga del contenido de la estación, al lado de la `caja` de la pieza (por donde viene o por donde se va
la cámara), mirando a donde está la cámara de la pieza en el fotograma del empalme; la `caja` que ve el atrezo se
agranda para que nada se ponga encima ni en el camino. Lo que `funde_extremo` necesita queda junto a los fotogramas
(`transiciones.json`): `cola.py` lo lanza solo.
"""
import json
import math
import os
import random

from mathutils import Vector

import comun
import escenario
from comun import caja as _caja, cm, mat_plastico, pon_mat, vacio
import transiciones as tr

TRESD = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SOPORTES = ("pantalla", "foto")                         # los de serie; el escenario del vídeo puede añadir los suyos
_RADIO = {"pantalla": 3.3, "foto": 1.05}                # huella, en unidades
_DATOS = None


def _propios():
    """Los soportes que define el escenario de este vídeo:
    escenario.SOPORTES = {"monitor": {"crea": función(loc, rot_z, nombre) → (raíz, cristal), "radio": 2.3,
                                      "tumbado": False, "giro_imagen": None, "luz": 15.0}, …}"""
    return getattr(escenario, "SOPORTES", None) or {}


def _radio(tipo):
    return float((_propios().get(tipo) or {}).get("radio", _RADIO.get(tipo, 2.3)))


def _tumbado(tipo):
    return tipo == "foto" or bool((_propios().get(tipo) or {}).get("tumbado"))


def lee():
    """El contenido de tresd/enlaces.json ({} si no existe)."""
    global _DATOS
    if _DATOS is None:
        ruta = os.path.join(TRESD, "enlaces.json")
        _DATOS = {}
        if os.path.exists(ruta):
            with open(ruta, encoding="utf-8") as fh:
                _DATOS = json.load(fh)
    return _DATOS


def duracion(n, margen, cual, pedido=None):
    """Fotogramas que dura un enlace en un plano de `n` fotogramas cuya pieza tolera `margen` (su `llegada` o su
    `despedida`). 0 = no cabe."""
    if pedido:                                              # lo manda el director: se hace aunque la pieza no lo tolere
        return max(6, min(int(pedido), n // 2))
    if margen < (6 if cual == "sale" else 3):
        return 0
    d = min(max(16, min(28, int(round(n / 5.0)))), n // 3, margen + 12)
    return d if d >= 10 else 0


def _pantalla_de_pie(nombre, pos, giro, padre):
    """Una pantalla de pie genérica (56 cm): marco ancho y dos patas. Devuelve el cristal."""
    ancho, alto = cm(56), cm(31.5)
    raiz = vacio(nombre, (pos[0], pos[1], 0.0))
    raiz.rotation_euler = (0, 0, giro)
    raiz.parent = padre
    m = mat_plastico(nombre + "_pl", (0.01, 0.011, 0.013), (0.24, 0.42))
    pr, cristal = comun.pantalla(nombre + "_p", ancho, alto, loc=(0, 0, alto / 2.0 + cm(6)), rot=(math.radians(88), 0, 0), marco=cm(2.2),
                                 fondo=cm(5.5), mat_marco=m)
    pr.parent = raiz
    for sx in (-1, 1):
        pata = _caja(f"{nombre}_pata{sx}", (cm(3), cm(20), cm(4.2)), loc=(sx * ancho * 0.36, cm(2), cm(2.1)), bisel_r=cm(0.5))
        pata.parent = raiz
        pon_mat(pata, m)
    return cristal


def _sin_piloto(raiz):
    """El piloto del monitor de un enlace, apagado: desenfocado y en pleno barrido era un disco claro pegado al vídeo
    (c06p023 f8). Los monitores que comparten esa malla en la escena lo pierden también: no se echa de menos."""
    apagado = None
    for o in [raiz] + list(raiz.children_recursive):
        for ranura in getattr(o, "material_slots", ()):
            m = ranura.material
            if m is None or not m.name.startswith("atz_mon_led") or m.name.startswith("atz_mon_led_off"):
                continue
            if apagado is None:
                apagado = m.copy()
                apagado.name = "atz_mon_led_off"
                for nd in apagado.node_tree.nodes:
                    if nd.type == 'EMISSION':
                        nd.inputs['Strength'].default_value = 0.0
                    elif nd.type == 'BSDF_PRINCIPLED' and nd.inputs.get('Emission Strength') is not None:
                        nd.inputs['Emission Strength'].default_value = 0.0
            ranura.material = apagado


def _crea(tipo, nombre, pos, hacia, padre, clip, t, rnd):
    """Crea el soporte en `pos` (x, y) y le pone el fotograma exacto. `hacia`: dirección horizontal (unitaria) desde el
    soporte hacia la cámara de la pieza. Devuelve el objeto que lleva la imagen (un cristal o la hoja)."""
    giro = math.atan2(hacia.x, -hacia.y)                    # una pantalla de pie mira a -Y girada `giro`
    lejos = -hacia                                          # hacia donde mira la cámara: ahí queda el «arriba» de lo tumbado
    if tipo == "foto":
        hoja = tr.foto_de_clip(clip, t, ancho_cm=15.0, loc=(pos[0], pos[1], 0.002),
                               rot_z=math.atan2(lejos.y, lejos.x) - math.pi / 2.0 + math.radians(rnd.uniform(-7, 7)), nombre=nombre)
        hoja.parent = padre
        return hoja
    imagen = tr.fotograma_de_clip(clip, t, 1920)
    propio = _propios().get(tipo)
    if propio:                                              # un soporte del escenario de este vídeo
        tumbado = bool(propio.get("tumbado"))
        giro_obj = (math.atan2(lejos.y, lejos.x) + math.radians(rnd.uniform(-6, 6))) if tumbado else giro
        r, cristal = propio["crea"](loc=(pos[0], pos[1], 0.0), rot_z=giro_obj, nombre=nombre)
        r.parent = padre
        tr.imagen_exacta(cristal, imagen, "pantalla", giro=propio.get("giro_imagen"),
                         luz=float(propio.get("luz", 30.0 if tumbado else 15.0)), ref=clip, t=t, nombre=nombre + "_m")
        return cristal
    cristal = _pantalla_de_pie(nombre, pos, giro, padre)
    tr.imagen_exacta(cristal, imagen, "pantalla", luz=15.0, ref=clip, t=t, nombre=nombre + "_m")
    return cristal


def _estorba(centro, radio, cam, frames):
    """¿Se mete el soporte entre la cámara de la pieza y lo que mira, en alguno de esos fotogramas?"""
    for f in frames:
        d = cam(f)
        a, b = Vector(d["loc"]), Vector(d["mira"])
        ab = b - a
        u = max(0.0, min(1.0, (centro - a).dot(ab) / max(1e-9, ab.length_squared)))
        if 0.05 < u and (a + ab * u - centro).length < radio:
            return True
    return False


VENTANAS = []      # [(primer fotograma, último), …] de los barridos de enlace de la escena que se está montando (los lee escena.py)


def pon(e, k, total, info, cam, caja, cont, f0, n):
    """Lo llama `escena.monta` para cada pieza, recién construida y todavía en el origen. Si a este plano le toca un
    enlace (es el primero de la escena y tiene `sale`, o el último y tiene `entra`), crea el soporte colgado de `cont`,
    envuelve la cámara y agranda la caja. Devuelve (cámara, caja), las mismas si no hay nada que hacer."""
    datos = lee().get(e["id"]) or {}
    if not datos:
        return cam, caja
    rnd = random.Random("enlace-" + e["id"])
    (x0, y0), (x1, y1) = caja
    centro_x = (x0 + x1) / 2.0
    for cual in ("sale", "entra"):
        d = datos.get(cual)
        if not d:
            continue
        if (cual == "sale" and k != 0) or (cual == "entra" and k != total - 1):
            print(f"[aviso] enlace `{cual}` de {e['id']}: no es el {'primer' if cual == 'sale' else 'último'} plano de la toma; se omite")
            continue
        margen = int(info.get("llegada", 10)) if cual == "sale" else int(info.get("despedida", 6))
        dur = duracion(n, margen, cual, d.get("n"))
        if d.get("n") and not duracion(n, margen, cual):
            print(f"[aviso] enlace `{cual}` de {e['id']}: la pieza no lo tolera ({'llegada' if cual == 'sale' else 'despedida'} {margen}); "
                  f"se hace porque enlaces.json fija n = {dur}")
        if not dur:
            print(f"[aviso] enlace `{cual}` de {e['id']}: no cabe (plano de {n} fotogramas, "
                  f"{'llegada' if cual == 'sale' else 'despedida'} {margen}); se omite")
            continue
        tipo = d.get("soporte") or rnd.choice(sorted(set(SOPORTES) | set(_propios())))
        if tipo not in SOPORTES and tipo not in _propios():
            print(f"[aviso] enlace `{cual}` de {e['id']}: soporte desconocido «{tipo}»; pongo una pantalla")
            tipo = "pantalla"
        # dónde está y adónde va la cámara de la pieza en el fotograma del empalme
        f_emp = (1 + dur + 1) if cual == "sale" else (n - dur)
        P, Q = cam(f_emp), cam(min(n, f_emp + 1) if cual == "sale" else max(1, f_emp - 1))
        C = Vector(P["loc"])
        vx = (Vector(Q["loc"]).x - C.x) * (1 if cual == "sale" else -1)          # hacia dónde se mueve en x
        if d.get("lado") in ("izq", "der"):
            lado = -1 if d["lado"] == "izq" else 1
        elif abs(C.x - centro_x) > 0.15 * (x1 - x0):
            lado = 1 if C.x > centro_x else -1
        elif abs(vx) > 1e-4:
            lado = (-1 if vx > 0 else 1) if cual == "sale" else (1 if vx > 0 else -1)   # viene de un lado / se va hacia el otro
        else:
            lado = rnd.choice((-1, 1))
        radio = _radio(tipo)
        tumbado = _tumbado(tipo)
        libres = [f for f in range(1, n + 1, 4) if (f > dur + 2 if cual == "sale" else f < n - dur - 1)]
        pos = None
        for intento, ld in enumerate((lado, -lado, lado)):
            hueco = 0.6 + (radio if intento == 2 else 0.0)
            x = (x1 + hueco + radio) if ld > 0 else (x0 - hueco - radio)
            y = (y0 - 0.4) if tumbado else (y0 + 0.35 * (y1 - y0))
            cand = Vector((x, y, 0.0))
            if tumbado or intento == 2 or not _estorba(cand + Vector((0, 0, 1.6)), radio * 0.9, cam, libres):
                pos = cand
                break
        hacia = Vector((C.x - pos.x, C.y - pos.y, 0.0))
        hacia = hacia.normalized() if hacia.length > 1e-6 else Vector((0, -1, 0))
        if not tumbado and hacia.y > -0.5:                    # una pantalla de pie no se pone de canto al espectador
            hacia = (hacia + Vector((0, -1.2, 0))).normalized()
        obj = _crea(tipo, f"enlace_{cual}_{e['id']}", pos, hacia, cont, d["clip"], d.get("t"), rnd)
        kw = {"f0": f0, "raiz": cont, "empuje": float(d.get("empuje", 0.055))}
        if cual == "sale":
            cam = tr.camara_sale(cam, obj, ini=1, n=dur + 1, quieto=1, **kw)
            VENTANAS.append((f0 + 2, f0 + dur + 2, float(d.get("luz", 1.0))))
        else:
            cam = tr.camara_entra(cam, obj, fin=n, n=dur, **kw)
            VENTANAS.append((f0 + n - dur - 1, f0 + n - 1, float(d.get("luz", 1.0))))
        ex = tr.pose_final(obj, cam.tramo(1 if cual == "sale" else n)["lente"], cont)["loc"]
        xs, ys = (x0, x1, pos.x - radio, pos.x + radio, ex[0] - 0.5, ex[0] + 0.5), (y0, y1, pos.y - radio, pos.y + radio, ex[1] - 0.5, ex[1] + 0.5)
        (x0, y0), (x1, y1) = (min(xs), min(ys)), (max(xs), max(ys))
        print(f"[info] enlace {cual} en {e['id']}: {tipo} con {d['clip']} @ {d.get('t')} s · {dur} fotogramas · al lado {'derecho' if pos.x > centro_x else 'izquierdo'}")
    return cam, ((x0, y0), (x1, y1))
