"""Familia «frase»: las frases del narrador (los planos `T dice` y `T golpe`), cada una con SU puesta en escena.

Orden del dueño (BIBLIA.md, sección 6): cada plano es un OBJETO que cuenta la idea y el texto forma parte de él. La
dirección de cada plano viene en `e["idea"]`: `motivo` (el objeto) y `puesta` (cómo se compone). Aquí solo se reparte:
cada motivo tiene su constructor en `tresd/lib/tm_<motivo>.py`, con el mismo contrato que una familia:

    pieza(e, f0) → {"raiz", "caja", "camara", "llegada", "despedida"[, "por_fotograma", …]}

Motivos: sello · pantalla · recortes · teclas · micro · acta · cinta · auricular · postits · caratula · telefono ·
etiqueta_prueba · placa · calendario · letras. Los que se repiten comparten objeto, no encuadre (cada constructor mira
`e["id"]` y `e["idea"]["puesta"]`). Lo común a todos está en `tipo_util.py` (letras con cuerpo, cámara calculada que
ENCAJA el texto y mide su legibilidad, polvo, respingos), `tipo_rotulo.py` (texto pintado que entra con la voz) y
`tresd/pinta_tipo.py` (las texturas). Si el motivo de un plano aún no tiene módulo, el plano sale con `letras` y el
registro lo dice ([aviso]): nunca se queda un plano sin render.
"""
import importlib

MUESTRAS = 48


def motivo_de(e):
    return ((e.get("idea") or {}).get("motivo") or "letras").strip().lower()


def frio_suave(m):
    """En el ambiente `frio` los tubos del techo se reflejan en el tablero y levantan los negros (el control de
    exposición lo marca LECHOSO en los planos de texto, que miran la mesa de cerca): para estas piezas, a media luz."""
    for k in ("tubo1", "tubo2"):
        if k in m and hasattr(m[k], "data"):
            m[k].data.energy *= 0.24
    if m.get("bruma") is not None:          # y la bruma, más baja: es la que levanta los negros
        m["bruma"].scale.z *= 0.45
        m["bruma"].location.z *= 0.45


AJUSTES = {"c04p022": {"relleno": 0.45, "pantalla": 0.7}, "c02p025": {"flexo": 1.35}}       # los que rozaban el umbral de `expo.py`


def _ajusta(factores):
    def con_mesa(m):
        for k, v in factores.items():
            if k in m and hasattr(m[k], "data"):
                m[k].data.energy *= v
    return con_mesa


def pieza(e, f0=0):
    motivo = motivo_de(e)
    try:
        mod = importlib.import_module("tm_" + motivo)
    except ModuleNotFoundError as ex:
        if ex.name != "tm_" + motivo:
            raise
        print(f"[aviso] {e['id']}: el motivo «{motivo}» aún no tiene módulo (tm_{motivo}.py): sale con «letras»")
        mod, motivo = importlib.import_module("tm_letras"), "letras"
    info = mod.pieza(e, f0)
    if e.get("ambiente") == "frio" and motivo != "sello":
        suya = info.get("con_mesa")
        info["con_mesa"] = (lambda m, suya=suya: (suya(m), frio_suave(m))) if callable(suya) else frio_suave
    if e["id"] in AJUSTES:
        suya2 = info.get("con_mesa")
        aj = _ajusta(AJUSTES[e["id"]])
        info["con_mesa"] = (lambda m, a=suya2, b=aj: (a(m), b(m))) if callable(suya2) else aj
    print(f"[info] {e['id']} · frase · motivo {motivo}")
    return info
