"""Familia «capitulo»: la cartela que abre cada capítulo (2,58 s): `numero`, `texto`, `etiqueta` y `de`.

Un numeral enorme de pie como un monolito de metal oscuro; a su pie, la etiqueta «Capítulo» en mono pequeña; a su lado,
el título en letras con cuerpo; delante, el avance: `de` pilotos en una regleta, encendido en amarillo el que toca.
Golpe de cine: la cámara LLEGA BARRIDA (nueve fotogramas de desenfoque de movimiento y frena), una luz barre el numeral
a rayas (los faros de un coche que pasa tras la persiana) y la cámara SALE acelerando. El título se lee entero y quieto
más de 1,3 s (del fotograma 10 al 55).

Cada capítulo lleva su objeto (de los dos registros del vídeo: aparatos reales y papel de expediente):
  1 «Dos cuartos»            dos pantallas encendidas al fondo, una fría a la izquierda y otra cálida a la derecha
  2 «Una llamada»            un teléfono de sobremesa con el auricular descolgado y su cable rizado
  3 «La cadena»              el cable amarillo, que enlaza varios discos tendidos en la mesa
  4 «La caída»               un disco duro abierto y un piloto rojo
  5 «Lo que sigue abierto»   un cable sin enchufar en primer término y pilotos de servidor al fondo
"""
import math
import random

import bmesh
import bpy
from mathutils import Matrix, Vector

import atrezo
import tipo_util as T
from comun import (F_MONO, NB, PAL, bisel, caja, clave, de_bmesh, hexa, luz, mat_emision, mat_goma, mat_metal, mat_plastico, mat_simple,
                   pon_mat, prim, sigue, tubo, vacio)

MUESTRAS = 48


def _mats_monolito():
    """El numeral: acero pavonado, casi negro, con una pizca de luz propia en la cara (se lee SIEMPRE) y cantos que brillan."""
    b = NB("cap_num_cara")
    nz = b.ruido(5.0, 4.0, 0.6)
    b.pon('Base Color', (0.17, 0.185, 0.21)).pon('Metallic', 0.85)
    b.pon('Roughness', b.rango(nz.outputs['Fac'], (0.3, 0.7), (0.3, 0.48)))
    b.pon('Emission Color', PAL["blanco"]).pon('Emission Strength', 0.06)
    return {"cara": b.mat, "canto": T.mat_canto("cap_num_canto", (0.3, 0.31, 0.34), (0.16, 0.3)),
            "cara_clave": b.mat, "canto_clave": b.mat, "regleta": None, "poste": None}


def _pilotos(raiz, n, cual, x0, y, paso=0.34):
    """El avance: n pilotos en una regleta de aluminio tendida en la mesa; el que toca, encendido en amarillo."""
    reg = caja("cap_reg", (paso * (n - 1) + 0.42, 0.3, 0.07), loc=(x0 + paso * (n - 1) / 2.0, y, 0.035), bisel_r=0.02)
    pon_mat(reg, mat_metal("cap_reg_m", (0.07, 0.075, 0.085), (0.24, 0.4), 40.0, cepillado=0.1)).parent = raiz
    m_off = mat_simple("cap_pil_off", (0.03, 0.032, 0.036), 0.18, barniz=0.6)
    m_on = T.mat_cara("cap_pil_on", PAL["amarillo"], 3.2, (0.2, 0.3))
    for i in range(n):
        p = prim('esfera', f"cap_pil{i}", loc=(x0 + i * paso, y, 0.07), escala=(0.1, 0.1, 0.05), seg=24, aros=12)
        pon_mat(p, m_on if i == cual else m_off).parent = raiz
        aro = prim('toro', f"cap_aro{i}", loc=(x0 + i * paso, y, 0.072), R=0.108, r=0.012, seg=32, seg2=8)
        pon_mat(aro, mat_metal("cap_aro_m", (0.5, 0.51, 0.53), (0.18, 0.3))).parent = raiz
    l = luz('POINT', "L_piloto", loc=(x0 + cual * paso, y - 0.05, 0.3), energia=1.6, color=PAL["amarillo"], blando=0.08, sombra=False)
    l.parent = raiz
    return reg


def _esferas(nombre, puntos, radio, mat):
    bm = bmesh.new()
    for p in puntos:
        bmesh.ops.create_icosphere(bm, subdivisions=1, radius=1.0, matrix=Matrix.Translation(p) @ Matrix.Scale(radio, 4))
    o = de_bmesh(nombre, bm)
    pon_mat(o, mat)
    return o


def _objeto(num, raiz, rnd, lado, x_izq, x_der):
    """El objeto propio del capítulo. Devuelve la huella extra que ocupa (x0, y0, x1, y1)."""
    if num == 1:            # dos pantallas lejos: fría a la izquierda, cálida a la derecha
        for sx, color, nombre in ((-1, PAL["pantalla"], "fria"), (1, PAL["sodio"], "calida")):
            r, cristal = atrezo.monitor((sx * 6.2, 12.5, 0), rot_z=-sx * 0.3, mat=mat_emision("cap_pant_" + nombre, color, 0.75),
                                        nombre="cap_mon_" + nombre, ancho=40.0, con_cable=False)
            r.parent = raiz
            l = luz('AREA', "L_cap_" + nombre, loc=(sx * 5.4, 10.5, 2.4), energia=150.0, color=color, tam=3.4, tam_y=2.0,
                    objetivo=(sx * 1.5, 0.0, 0.2))
            l.parent = raiz
        return (-8.5, -1.0, 8.5, 13.5)
    if num == 2:            # el teléfono con el auricular descolgado
        x, y = x_izq - 1.3, -0.45
        tel = atrezo.telefono((x, y, 0), rot_z=-0.3, nombre="cap_tel", con_cable=False)
        tel.parent = raiz
        aur = bpy.data.objects.get("cap_tel_auricular")
        a, b = (x + 0.75, y - 0.75, 0.2), (x + 1.7, y - 1.65, 0.12)
        if aur is not None:
            aur.parent = raiz
            aur.location = (x + 2.5, y - 1.75, 0.22)
            aur.rotation_euler = (aur.rotation_euler.x, aur.rotation_euler.y, 1.75)
        try:
            c = atrezo.cable_rizado(a, b, vueltas=26, nombre="cap_rizado")
            c.parent = raiz
        except Exception as ex:
            print("[aviso] capitulo: cable rizado:", ex)
        return (x - 1.15, y - 2.4, x + 3.6, y + 1.3)
    if num == 3:            # el cable amarillo que enlaza varios discos
        m_d = mat_metal("cap_disco_m", (0.11, 0.115, 0.125), (0.2, 0.38), 30.0, cepillado=0.12)
        m_c = mat_metal("cap_disco_c", (0.55, 0.42, 0.16), (0.2, 0.34))
        centros = [(-3.7, -2.6), (-1.5, -1.75), (0.7, -2.5), (2.9, -1.7), (5.0, -2.5)]
        pts = [(-8.0, -3.4, 0.045)]
        for i, (cx, cy) in enumerate(centros):
            d = prim('cilindro', f"cap_disco{i}", loc=(cx, cy, 0.04), escala=(0.5, 0.5, 0.08), seg=64)
            bisel(d, 0.012, 2)
            pon_mat(d, m_d).parent = raiz
            b_ = prim('cilindro', f"cap_buje{i}", loc=(cx, cy, 0.095), escala=(0.13, 0.13, 0.05), seg=32)
            pon_mat(b_, m_c).parent = raiz
            pts += [(cx - 0.75, cy - 0.12 * (-1) ** i, 0.045), (cx, cy, 0.165), (cx + 0.75, cy + 0.12 * (-1) ** i, 0.045)]
        pts.append((8.5, -1.6, 0.045))
        cab = tubo("cap_cable", pts, radio=0.04)
        pon_mat(cab, mat_goma("cap_cable_m", PAL["amarillo"], 0.5)).parent = raiz
        return (-5.0, -3.4, 6.0, -1.0)
    if num == 4:            # un disco duro y una luz roja
        x = x_der - 0.6
        d = atrezo.disco_duro((x, -2.0, 0), rot_z=-0.5, abierto=True, nombre="cap_hdd")
        d.parent = raiz
        p = prim('esfera', "cap_rojo", loc=(x - 1.5, -1.5, 0.07), escala=(0.09, 0.09, 0.07), seg=24, aros=12)
        pon_mat(p, T.mat_cara("cap_rojo_m", PAL["rojo"], 5.0, (0.2, 0.3))).parent = raiz
        l = luz('POINT', "L_cap_roja", loc=(x - 1.4, -1.6, 0.5), energia=14.0, color=PAL["rojo"], blando=0.1)
        l.parent = raiz
        return (x - 2.0, -3.2, x + 1.2, -0.9)
    # 5: un cable sin enchufar delante y pilotos de servidor al fondo
    pts = [(-9.0, -3.3, 0.04), (-5.5, -2.6, 0.04), (-3.0, -3.0, 0.04), (-1.2, -2.3, 0.04), (0.0, -2.05, 0.05)]
    cab = tubo("cap_cable", pts, radio=0.038)
    pon_mat(cab, mat_goma("cap_cable_m", PAL["amarillo"], 0.5)).parent = raiz
    en = vacio("cap_enchufe", (0.0, -2.05, 0.06))
    en.parent = raiz
    en.rotation_euler = (0, 0, 0.3)
    funda = caja("cap_funda", (0.42, 0.2, 0.13), loc=(0.2, 0, 0.005), bisel_r=0.03)
    pon_mat(funda, mat_plastico("cap_funda_m", (0.015, 0.016, 0.018), (0.3, 0.45))).parent = en
    punta = caja("cap_punta", (0.2, 0.15, 0.085), loc=(0.5, 0, 0.005), bisel_r=0.012)
    pon_mat(punta, mat_metal("cap_punta_m", (0.6, 0.61, 0.63), (0.14, 0.28))).parent = en
    rnd2 = random.Random(5)
    for color, nombre, k in ((hexa("#7fffb0"), "v", 30), (PAL["pantalla"], "a", 22), (PAL["amarillo"], "am", 5)):
        pts = [(round(rnd2.uniform(-9, 9) / 0.6) * 0.6, rnd2.uniform(9.0, 12.0), 0.5 + round(rnd2.uniform(0, 4.2) / 0.42) * 0.42) for _ in range(k)]
        _esferas("cap_led_" + nombre, pts, 0.035, mat_emision("cap_led_m_" + nombre, color, 9.0)).parent = raiz
    return (-4.0, -3.4, 1.2, -1.2)


def pieza(e, f0=0):
    ident = e["id"]
    rnd = random.Random(ident)
    n = int(e["fotogramas"])
    num = int(str(e.get("numero") or "1").strip() or 1)
    de = int(e.get("de") or 5)
    lado = 1 if num % 2 else -1
    raiz = vacio("capitulo_" + ident)

    # ── el numeral, su etiqueta, el título, el avance ──
    Hn = 2.5
    N = T.bloque(str(e.get("numero") or num), tam=Hn / T.altura_mayuscula(), fondo=0.11, bisel_r=0.012, regletas=False, postes=False,
                 mats=T.mats_acrilico("cap_num", luz_=0.3), nombre="cap_num", loc=(0, 1.1, 0))
    N.raiz.parent = raiz
    x_num = -2.55
    N.raiz.location.x = x_num
    Tt = T.bloque(e["texto"], ancho_max=4.3, alto_max=0.9, mats=T.mats_acrilico("cap_t", luz_=0.62), nombre="cap_tit", postes=False,
                  max_renglones=1, loc=(0, -0.15, 0))
    Tt.raiz.parent = raiz
    x_t0 = x_num + N.ancho / 2.0 + 0.55
    Tt.raiz.location.x = x_t0 + Tt.ancho / 2.0
    Et = T.bloque(e.get("etiqueta") or "Capítulo", tam=0.235 / T.altura_mayuscula(F_MONO[500]), archivo=F_MONO[500], fondo=0.2, bisel_r=0.012,
                  mats=T.mats_tipo("cap_e", luz_=0.5), nombre="cap_eti", postes=False, reg_min=0.1, loc=(0, 0.15, 0))
    Et.raiz.parent = raiz
    Et.raiz.location.x = x_t0 + Et.ancho / 2.0
    Et.raiz.location.y = 0.55
    Et.raiz.location.z = Tt.alto + 0.34          # sobre su varilla, por encima del título
    for sx in (0.12, 0.88):
        v = prim('cilindro', "cap_var", loc=(x_t0 + Et.ancho * sx, 0.62, (Tt.alto + 0.34) / 2.0), escala=(0.014, 0.014, Tt.alto + 0.34), seg=10)
        pon_mat(v, mat_metal("cap_var_m", (0.2, 0.21, 0.23), (0.2, 0.36))).parent = raiz
    _pilotos(raiz, de, max(0, min(de - 1, num - 1)), x_t0 + 0.2, -0.95)
    x_der = x_t0 + Tt.ancho
    caja_obj = _objeto(num, raiz, rnd, lado, x_num - N.ancho / 2.0, x_der)
    pts_obj = []
    if num == 2:                # el teléfono, a la izquierda del numeral: es el objeto del capítulo y tiene que entrar en cuadro
        xt = caja_obj[0] + 0.25
        pts_obj = [Vector((xt, -0.6, 0.0)), Vector((xt, -0.6, 0.7))]
        luz('SPOT', "L_cap_tel", loc=(xt + 0.6, -3.4, 3.2), energia=420.0, color=(0.86, 0.91, 1.0), cono=30, mezcla=0.8, blando=0.1,
            objetivo=(xt + 1.2, -0.9, 0.2)).parent = raiz

    # ── la luz: una principal para las letras, un contra, y el paso de unos faros ──
    amb = e.get("ambiente") or "cuarto"
    cx = (x_num + x_der) / 2.0 if num != 2 else (caja_obj[0] + x_der) / 2.0 + 0.3
    luz('SPOT', "L_frente", loc=(cx + lado * 4.0, -5.0, 3.6), energia=560.0, color=(0.86, 0.91, 1.0), cono=44, mezcla=0.9, blando=0.25,
        objetivo=(cx, 0.0, 0.7)).parent = raiz
    luz('AREA', "L_recorte", loc=(x_num - lado * 1.5, 3.2, 1.5), energia=90.0, color=(0.8, 0.88, 1.0), tam=0.5, tam_y=2.8,
        objetivo=(x_num, 1.1, 1.3)).parent = raiz
    luz('AREA', "L_titulo", loc=(x_t0 + Tt.ancho / 2.0, -3.4, 1.7), energia=46.0, color=(0.9, 0.94, 1.0), tam=Tt.ancho, tam_y=0.8,
        objetivo=(x_t0 + Tt.ancho / 2.0, -0.15, 0.4), sombra=False).parent = raiz
    luz('AREA', "L_contra", loc=(x_num, 2.6, Hn + 1.6), energia=95.0, color={"despacho": hexa("#ffd9a8")}.get(amb, PAL["pantalla"]), tam=2.0,
        tam_y=0.4, objetivo=(x_num, 1.1, Hn * 0.7)).parent = raiz
    obj_l = vacio("cap_barrido_mira", (x_num - 0.1, 1.0, Hn * 0.55))
    obj_l.parent = raiz
    # (19-11-2026) Los faros pasaban por detrás de una persiana de 26 lamas: las franjas de luz corrían por el numeral a
    # casi media franja por fotograma y el número PARPADEABA (un fotograma claro, el siguiente gris). Ya no hay lamas:
    # el faro pasa entero, blando y sin franjas, y lo que cambia es el ángulo de la luz, poco a poco.
    faro = luz('SPOT', "L_faros", loc=(-lado * 11.5, -9.0, 1.9), energia=2900.0, color=(1.0, 0.92, 0.78), cono=13, mezcla=0.6, blando=0.18)
    faro.parent = raiz
    sigue(faro, obj_l)
    clave(faro, "location", [(f0 + 4, (-lado * 11.5, -10.5, 1.9)), (f0 + 46, (-lado * 11.5, 0.5, 2.1))], interp='LINEAR')

    # ── la cámara: llega barrida, frena, deriva y sale acelerando ──
    # cada cabecera, su encuadre (el capítulo 1 se queda como se entregó): 2 más alta, 3 a ras de mesa, 4 en grúa, 5 de lado y con tele
    var = {2: ((10.5, 8.5), (9.0, -6.0), 50.0), 3: ((3.2, 2.4), (12.0, -2.0), 62.0), 4: ((15.5, 11.5), (4.0, -10.0), 48.0),
           5: ((5.0, 4.0), (15.0, 3.0), 68.0)}.get(num, ((7.5, 6.0), (7.0, -5.0), 55.0))
    lente = var[2]
    C = Vector((cx, 0.1, 0.95))
    d = T.dist_para(x_der - min([x_num - N.ancho / 2.0] + [p.x for p in pts_obj]), lente, 0.66)
    la, ls = 9, 6
    pos, mira = T.camara_polar(n, C, d, az=(lado * var[1][0], lado * var[1][1]), el=var[0], zoom=(1.0, 0.94), la=la, ls=ls,
                               llega=(lado * 46.0, 5.0, 1.3), sale=(-lado * 34.0, 2.0, 0.86))
    rig = T.Rig(n, pos, mira, lambda f: Vector((cx + 0.6, -0.15, 0.5)), lente)
    quieta = [f for f in rig.fotogramas() if la + 1 <= f <= n - ls]
    pts = Tt.puntos(borde=0.03) + N.puntos(borde=0.03) + Et.puntos(borde=0.03) + pts_obj
    rig.encaja(pts, mx=0.4, my=0.37, fotogramas=quieta)
    Nf = rig.fstop(Tt.frente() + Et.frente(), quieta, limites=(1.0, 2.8))
    T.legibilidad(rig, Tt, "título de capítulo", desde=la + 1, minimo=60.0)
    T.legibilidad(rig, Et, "etiqueta", desde=la + 1, minimo=33.0)
    print(f"[info] {ident} · capítulo {num}/{de} · título quieto {len(range(la + 1, n - ls + 1)) / 24.0:.2f} s · lente {rig.lente(1):.0f} mm f/{Nf:.2f}")
    x0 = min(x_num - N.ancho / 2.0, caja_obj[0]) - 0.3
    x1 = max(x_der, caja_obj[2]) + 0.3
    info = {"raiz": raiz, "caja": ((x0, min(-5.5, caja_obj[1])), (x1, max(1.6, min(3.0, caja_obj[3])))), "camara": rig.funcion(Nf),
            "llegada": la, "despedida": ls}
    if amb == "frio":
        from p_frase import frio_suave
        info["con_mesa"] = frio_suave
    from tm_pantalla import sin_cortados            # el atrezo que el cuadro corta siempre, fuera (BIBLIA §13)
    return sin_cortados(info, n, nombre=ident)
