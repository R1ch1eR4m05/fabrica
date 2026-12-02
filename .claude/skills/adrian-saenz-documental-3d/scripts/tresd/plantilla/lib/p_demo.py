"""Pieza de demostración del contrato `pieza(e, f0)`: lo mínimo que tiene que hacer una familia para que el compositor
(`escena.monta`) pueda montarla sola o dentro de una racha con la cámara viajando de pieza en pieza.

Reglas (están en references/3d-pieza.md de la skill):
- todo cuelga de UN vacío raíz en el origen; la pieza mira a -Y; nada de mesa, atrezo, cámara ni ajustes de render;
- el fotograma local f (1…n) es el fotograma f0 + f de la escena: toda clave se pone en `f0 + …`;
- se devuelve la huella sobre la mesa, la cámara como función f_local → pose (coordenadas de la pieza) y cuánto margen
  hay al principio (`llegada`) y al final (`despedida`) para que la cámara esté viniendo o yéndose.
"""
import math

from comun import cm, entra, mat_letra, mat_letra_clave, pon_mat, prim, mat_metal, texto, vacio


def pieza(e, f0=0):
    n = int(e["fotogramas"])
    raiz = vacio("demo_" + e["id"])
    aro = prim('toro', "aro", loc=(0, cm(6), cm(9)), rot=(math.radians(90), 0, 0), R=cm(9), r=cm(0.5))
    aro.parent = raiz
    pon_mat(aro, mat_metal("aro_m", (0.6, 0.5, 0.1), (0.2, 0.4)))
    t = texto(e.get("texto", "demo"), tam=cm(5), fondo=cm(1.0), bisel_r=cm(0.05), mat=mat_letra_clave() if e.get("clave") else mat_letra(),
              loc=(0, cm(2), 0), rot=(math.radians(90), 0, 0))
    t.parent = raiz
    entra(t, f0 + 1 + int(e.get("entra_en", 8)), 'sube', 7)       # claves SIEMPRE en f0 + fotograma local

    lado = 1 if e.get("lado", 1) > 0 else -1

    def camara(f):                                                  # f local, de 1 a n
        u = (f - 1) / float(max(1, n - 1))
        return {"loc": (lado * (cm(14) - cm(26) * u), -cm(62) + cm(8) * u, cm(7) + cm(3) * u), "mira": (0, cm(2), cm(4)),
                "lente": 50, "foco": (0, cm(2), cm(3)), "fstop": 1.4}

    return {"raiz": raiz, "caja": ((-cm(24), -cm(6)), (cm(24), cm(12))), "camara": camara, "llegada": 10, "despedida": 6}
