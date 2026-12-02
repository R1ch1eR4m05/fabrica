"""La mesa: el mundo único del vídeo. Un escritorio de noche visto en macro, con tres luces según quién esté en escena.

    from mesa import mesa_base
    m = mesa_base('cuarto')        # 'cuarto' (Cracka) · 'guarida' (Default) · 'despacho' (los cargos y sus papeles) ·
                                   # 'sumario' (detenciones y tribunales) · 'frio' (la vigilancia de hoy)

La cámara mira casi siempre hacia +Y (del borde de la mesa hacia el fondo). Lo que se construye encima se coloca
alrededor del origen (0, 0, 0); el tablero es Z=0. Todas las piezas del vídeo usan esta base para que se vea UN mundo.
Devuelve un dict con los objetos (mesa, pared, luces por nombre) por si un plano quiere animar o retocar alguno.
"""
import math
import random

import bpy
from comun import (PAL, bruma, caja, clave, cm, fcurvas, hexa, luz, mat_emision, mat_mesa, mat_simple, mat_volumen, motas, pon_mat,
                   prim, vacio, NB, TRESD)


def _cortina(nombre, ancho, alto, loc, color, fuerza):
    """La cortina del cuarto, encendida por la farola de fuera: pliegues verticales, naranja sodio, muy apagada."""
    o = prim('rejilla', nombre, loc=loc, rot=(math.radians(90), 0, 0), escala=(ancho, alto, 1), sx=120, sy=2)
    for v in o.data.vertices:
        v.co.z += 0.012 * math.sin(v.co.x * 190.0) + 0.006 * math.sin(v.co.x * 71.0 + 1.0)
    b = NB(nombre + "_m")
    ola = b.n('ShaderNodeTexWave')
    ola.wave_type = 'BANDS'
    ola.inputs['Scale'].default_value = 30.0
    ola.inputs['Distortion'].default_value = 1.2
    b.une(b.coord('UV'), ola.inputs['Vector'])
    nz = b.ruido(3.0, 3.0, 0.6, coord='UV')
    f = b.mezcla(b.rango(ola.outputs['Fac'], (0, 1), (0.35, 1.0)), b.rango(nz.outputs['Fac'], (0.3, 0.75), (0.2, 1.0)), 1.0, 'MULTIPLY')
    # los bordes se funden en negro: a foco y cortada por el cuadro o por un monitor, la cortina era un rectángulo naranja de
    # cantos duros que nadie identificaba (c03p001, c04p010, c04p040…). Ahora es un resplandor sin canto.
    # (no en redondo: un círculo naranja detrás de un monitor parecía una luna. Sigue siendo una ventana, con el canto fundido:
    # u·(1-u)·v·(1-v) vale 1/16 en el centro y 0 en los cuatro bordes)
    sx = b.n('ShaderNodeSeparateXYZ')
    b.une(b.coord('UV'), sx.inputs[0])

    def parabola(s_):
        r1 = b.n('ShaderNodeMath', operation='SUBTRACT')
        r1.inputs[0].default_value = 1.0
        b.une(s_, r1.inputs[1])
        r2 = b.n('ShaderNodeMath', operation='MULTIPLY')
        b.une(s_, r2.inputs[0]).une(r1.outputs[0], r2.inputs[1])
        return r2.outputs[0]

    pr = b.n('ShaderNodeMath', operation='MULTIPLY')
    b.une(parabola(sx.outputs['X']), pr.inputs[0]).une(parabola(sx.outputs['Y']), pr.inputs[1])
    f = b.mezcla(f, b.rango(pr.outputs[0], (0.0, 0.03), (0.0, 1.0)), 1.0, 'MULTIPLY')
    b.pon('Base Color', (0.02, 0.012, 0.008)).pon('Roughness', 0.9)
    b.pon('Emission Color', b.mezcla((0, 0, 0), color, f))
    b.pon('Emission Strength', fuerza)
    pon_mat(o, b.mat)
    return o


def luces_fondo(n=26, zona=((-30, 22, 1.0), (30, 34, 12.0)), colores=None, radio=(0.03, 0.09), fuerza=(4.0, 16.0), semilla=3):
    """Puntos de luz lejanos (pilotos de un router, una regleta, la calle): desenfocados son los discos del fondo."""
    rnd = random.Random(semilla)
    colores = colores or [PAL["sodio"], PAL["pantalla"], PAL["amarillo"], hexa("#7fffb0"), PAL["rojo"]]
    (x0, y0, z0), (x1, y1, z1) = zona
    objs = []
    for i in range(n):
        c = rnd.choice(colores)
        o = prim('ico', f"piloto_{i:02d}", loc=(rnd.uniform(x0, x1), rnd.uniform(y0, y1), rnd.uniform(z0, z1)), sub=1)
        r = rnd.uniform(*radio)
        o.scale = (r, r, r)
        pon_mat(o, mat_emision(f"piloto_m_{i:02d}", c, rnd.uniform(*fuerza)))
        objs.append(o)
    return objs


def mesa_base(ambiente='cuarto', tam=(90.0, 70.0), con_bruma=True, con_motas=True, con_fondo=True, semilla=1):
    """Pone la mesa, el fondo y la luz del ambiente. Ver el encabezado del módulo."""
    r = {"ambiente": ambiente}
    mesa = prim('plano', "mesa", escala=(tam[0], tam[1], 1))
    r["mesa"] = mesa
    y_fondo = tam[1] / 2.0

    if ambiente == 'cuarto':
        pon_mat(mesa, mat_mesa("mesa_m", (0.010, 0.012, 0.016), (0.026, 0.03, 0.038), (0.2, 0.5)))
        # la pantalla (fuera de cuadro, al fondo) da el contraluz frío; la farola, rasante y cálida por la derecha
        r["pantalla"] = luz('AREA', "L_pantalla", loc=(0, cm(70), cm(38)), energia=260, color=PAL["pantalla"], tam=cm(60), tam_y=cm(34),
                            objetivo=(0, 0, cm(2)))
        r["farola"] = luz('SPOT', "L_farola", loc=(cm(170), cm(60), cm(70)), energia=5200, color=PAL["sodio"], cono=26, mezcla=0.6,
                          blando=0.03, objetivo=(0, cm(4), 0))
        # relleno frontal muy suave: lo que mira a cámara (las letras) se tiene que leer
        r["relleno"] = luz('AREA', "L_relleno", loc=(-cm(40), -cm(110), cm(70)), energia=240, color=(0.62, 0.74, 1.0), tam=cm(120),
                           objetivo=(0, 0, cm(3)))
        if con_fondo:
            pared = prim('plano', "pared", loc=(0, y_fondo + cm(60), cm(120)), rot=(math.radians(90), 0, 0), escala=(tam[0] * 1.6, cm(300), 1))
            pon_mat(pared, mat_simple("pared_m", (0.006, 0.007, 0.009), 0.9))
            r["pared"] = pared
            r["cortina"] = _cortina("cortina", cm(160), cm(150), (cm(210), y_fondo + cm(58), cm(100)), PAL["sodio"], 0.5)
            r["pilotos"] = luces_fondo(22, ((-tam[0] * 0.45, y_fondo * 0.7, 0.4), (tam[0] * 0.45, y_fondo + cm(40), cm(70))),
                                       [PAL["pantalla"], PAL["pantalla"], hexa("#7fffb0"), PAL["sodio"], PAL["rojo"]], semilla=semilla)
        if con_bruma:
            r["bruma"] = bruma("bruma", (0, cm(20), cm(40)), (tam[0], tam[1] * 1.2, cm(80)), mat_volumen("bruma_m", 0.010, (0.75, 0.82, 1.0), 0.4, ruido_escala=0.22))

    elif ambiente == 'despacho':
        pon_mat(mesa, mat_mesa("mesa_m", (0.020, 0.012, 0.007), (0.048, 0.027, 0.014), (0.16, 0.42)))
        # el flexo de latón: un charco cálido que cae desde la izquierda; de fondo, la ventana fría
        r["flexo"] = luz('SPOT', "L_flexo", loc=(-cm(42), cm(26), cm(46)), energia=5200, color=hexa("#ffc98a"), cono=74, mezcla=0.7,
                         blando=0.06, objetivo=(cm(4), -cm(2), 0))
        r["ventana"] = luz('AREA', "L_ventana", loc=(cm(120), cm(90), cm(80)), energia=1100, color=(0.5, 0.66, 1.0), tam=cm(90), tam_y=cm(140),
                           objetivo=(0, 0, cm(2)))
        r["relleno"] = luz('AREA', "L_relleno", loc=(cm(20), -cm(110), cm(60)), energia=170, color=hexa("#ffe2c4"), tam=cm(120), objetivo=(0, 0, cm(3)))
        if con_fondo:
            pared = prim('plano', "pared", loc=(0, y_fondo + cm(60), cm(120)), rot=(math.radians(90), 0, 0), escala=(tam[0] * 1.6, cm(300), 1))
            pon_mat(pared, mat_simple("pared_m", (0.012, 0.008, 0.005), 0.9))
            r["pared"] = pared
            r["pilotos"] = luces_fondo(14, ((-tam[0] * 0.45, y_fondo * 0.7, 0.6), (tam[0] * 0.45, y_fondo + cm(40), cm(80))),
                                       [hexa("#ffc98a"), hexa("#ffc98a"), PAL["pantalla"], PAL["amarillo"]], fuerza=(3.0, 10.0), semilla=semilla)
        if con_bruma:
            r["bruma"] = bruma("bruma", (0, cm(20), cm(40)), (tam[0], tam[1] * 1.2, cm(80)), mat_volumen("bruma_m", 0.008, (1.0, 0.9, 0.78), 0.4, ruido_escala=0.22))

    elif ambiente == 'frio':
        pon_mat(mesa, mat_mesa("mesa_m", (0.007, 0.009, 0.012), (0.018, 0.022, 0.028), (0.1, 0.34)))
        # tubos fríos de techo: dos barras largas que se reflejan en el tablero como en el suelo de un centro de datos
        r["tubo1"] = luz('AREA', "L_tubo1", loc=(-cm(30), cm(40), cm(110)), rot=(0, 0, math.radians(8)), energia=2600, color=(0.72, 0.84, 1.0),
                         tam=cm(8), tam_y=cm(240))
        r["tubo2"] = luz('AREA', "L_tubo2", loc=(cm(70), cm(60), cm(120)), rot=(0, 0, math.radians(8)), energia=1900, color=(0.6, 0.78, 1.0),
                         tam=cm(8), tam_y=cm(240))
        r["relleno"] = luz('AREA', "L_relleno", loc=(0, -cm(110), cm(60)), energia=220, color=(0.7, 0.8, 1.0), tam=cm(120), objetivo=(0, 0, cm(3)))
        if con_fondo:
            pared = prim('plano', "pared", loc=(0, y_fondo + cm(60), cm(120)), rot=(math.radians(90), 0, 0), escala=(tam[0] * 1.6, cm(300), 1))
            pon_mat(pared, mat_simple("pared_m", (0.004, 0.006, 0.009), 0.85))
            r["pared"] = pared
            r["pilotos"] = luces_fondo(70, ((-tam[0] * 0.5, y_fondo * 0.6, 0.4), (tam[0] * 0.5, y_fondo + cm(50), cm(110))),
                                       [PAL["pantalla"], PAL["pantalla"], hexa("#7fffb0"), hexa("#4aa8ff")], radio=(0.02, 0.05), fuerza=(5.0, 18.0), semilla=semilla)
        if con_bruma:
            r["bruma"] = bruma("bruma", (0, cm(20), cm(40)), (tam[0], tam[1] * 1.2, cm(80)), mat_volumen("bruma_m", 0.012, (0.7, 0.82, 1.0), 0.45, ruido_escala=0.2))
    elif ambiente == 'guarida':
        # el cuarto de «Default» (Carolina del Norte): la luz del porche entra a rayas por la persiana, la torre da un
        # azul de LED por la izquierda y la sombra del ventilador de techo pasa despacio sobre la mesa
        pon_mat(mesa, mat_mesa("mesa_m", (0.012, 0.012, 0.014), (0.03, 0.03, 0.034), (0.2, 0.5)))
        r["porche"] = luz('SPOT', "L_porche", loc=(cm(150), cm(110), cm(95)), energia=14000, color=hexa("#ffb060"), cono=30, mezcla=0.4,
                          blando=0.012, objetivo=(0, cm(2), 0))
        persiana = vacio("persiana", (cm(118), cm(86), cm(74)))
        for i in range(16):                                  # las lamas: lo que corta la luz en rayas
            lama = caja(f"lama_{i:02d}", (cm(90), cm(0.3), cm(2.6)), loc=(0, 0, cm(-30 + i * 4.0)), rot=(math.radians(-8), 0, 0))
            lama.parent = persiana
            pon_mat(lama, mat_simple("lama_m", (0.02, 0.02, 0.02), 0.8))
        persiana.rotation_euler = (0, 0, math.radians(-36))
        r["persiana"] = persiana
        r["led"] = luz('AREA', "L_led", loc=(-cm(95), cm(30), cm(22)), energia=260, color=hexa("#3f7dff"), tam=cm(30), tam_y=cm(46),
                       objetivo=(0, 0, cm(2)))
        r["pantalla"] = luz('AREA', "L_pantalla", loc=(cm(10), cm(72), cm(40)), energia=170, color=PAL["pantalla"], tam=cm(90), tam_y=cm(30),
                            objetivo=(0, 0, cm(2)))
        r["relleno"] = luz('AREA', "L_relleno", loc=(cm(30), -cm(110), cm(70)), energia=230, color=(0.66, 0.74, 1.0), tam=cm(120), objetivo=(0, 0, cm(3)))
        # el ventilador: cuatro palas que giran entre una luz cenital tenue y la mesa (solo se ve su sombra)
        r["cenital"] = luz('SPOT', "L_cenital", loc=(0, cm(10), cm(190)), energia=2600, color=(0.7, 0.78, 1.0), cono=70, mezcla=0.8, blando=0.03,
                           objetivo=(0, cm(10), 0))
        eje = vacio("ventilador", (0, cm(10), cm(150)))
        for i in range(4):
            pala = caja(f"pala_{i}", (cm(58), cm(13), cm(0.8)), loc=(cm(34) * math.cos(i * math.pi / 2), cm(34) * math.sin(i * math.pi / 2), 0),
                        rot=(0, 0, i * math.pi / 2))
            pala.parent = eje
            pon_mat(pala, mat_simple("pala_m", (0.02, 0.02, 0.02), 0.7))
        sc = bpy.context.scene
        clave(eje, "rotation_euler", [(sc.frame_start, 0.0), (sc.frame_start + 240, math.radians(-360 * 0.9 * 10))], indice=2, interp='LINEAR')
        for fc in fcurvas(eje):
            fc.extrapolation = 'LINEAR'
        r["ventilador"] = eje
        if con_fondo:
            pared = prim('plano', "pared", loc=(0, y_fondo + cm(60), cm(120)), rot=(math.radians(90), 0, 0), escala=(tam[0] * 1.6, cm(300), 1))
            pon_mat(pared, mat_simple("pared_m", (0.006, 0.006, 0.008), 0.9))
            r["pared"] = pared
            r["pilotos"] = luces_fondo(26, ((-tam[0] * 0.45, y_fondo * 0.7, 0.4), (tam[0] * 0.45, y_fondo + cm(40), cm(70))),
                                       [hexa("#3f7dff"), hexa("#3f7dff"), PAL["pantalla"], hexa("#ffb060"), hexa("#7fffb0")], semilla=semilla)
        if con_bruma:
            r["bruma"] = bruma("bruma", (0, cm(20), cm(40)), (tam[0], tam[1] * 1.2, cm(80)), mat_volumen("bruma_m", 0.012, (0.8, 0.82, 0.95), 0.4, ruido_escala=0.22))

    elif ambiente == 'sumario':
        # las detenciones y los tribunales: luz gris de amanecer por un ventanal alto, fría y sin dramatismo, un flexo
        # pequeño al fondo que la contradice y un piloto rojo
        pon_mat(mesa, mat_mesa("mesa_m", (0.016, 0.017, 0.018), (0.036, 0.038, 0.04), (0.24, 0.5)))
        r["ventanal"] = luz('AREA', "L_ventanal", loc=(-cm(120), cm(70), cm(150)), energia=3400, color=(0.78, 0.86, 1.0), tam=cm(150), tam_y=cm(90),
                            objetivo=(0, 0, 0))
        r["flexo"] = luz('SPOT', "L_flexo", loc=(cm(64), cm(40), cm(34)), energia=1300, color=hexa("#ffc98a"), cono=60, mezcla=0.7, blando=0.05,
                         objetivo=(cm(40), cm(10), 0))
        r["relleno"] = luz('AREA', "L_relleno", loc=(cm(10), -cm(110), cm(70)), energia=200, color=(0.82, 0.88, 1.0), tam=cm(120), objetivo=(0, 0, cm(3)))
        if con_fondo:
            pared = prim('plano', "pared", loc=(0, y_fondo + cm(60), cm(120)), rot=(math.radians(90), 0, 0), escala=(tam[0] * 1.6, cm(300), 1))
            pon_mat(pared, mat_simple("pared_m", (0.012, 0.013, 0.015), 0.9))
            r["pared"] = pared
            r["pilotos"] = luces_fondo(12, ((-tam[0] * 0.45, y_fondo * 0.7, 0.6), (tam[0] * 0.45, y_fondo + cm(40), cm(80))),
                                       [PAL["rojo"], hexa("#ffc98a"), (0.8, 0.88, 1.0), (0.8, 0.88, 1.0)], fuerza=(3.0, 9.0), semilla=semilla)
        if con_bruma:
            r["bruma"] = bruma("bruma", (0, cm(20), cm(40)), (tam[0], tam[1] * 1.2, cm(80)), mat_volumen("bruma_m", 0.014, (0.85, 0.9, 1.0), 0.5, ruido_escala=0.2))
    else:
        raise ValueError(f"ambiente desconocido: {ambiente}")

    if con_motas:
        r["motas"] = motas(n=220, caja_=((-cm(90), -cm(60), cm(1)), (cm(90), cm(70), cm(55))), semilla=semilla)
    return r


AMBIENTE_BASE = {"c01": "cuarto", "c02": "cuarto", "c03": "cuarto", "c04": "despacho", "c05": "despacho", "c06": "frio"}
AMBIENTE_DE_CAPITULO = dict(AMBIENTE_BASE)      # los módulos lo consultan; hacer.py y el compositor lo fijan plano a plano


def ambiente_de(e):
    """El ambiente de UN plano: el de quien protagoniza esa frase (tresd/ambientes.json, {id: ambiente}); si no está
    apuntado, el de su capítulo. Los cinco: cuarto, guarida, despacho, sumario, frio."""
    import json
    import os
    ruta = os.path.join(TRESD, "ambientes.json")
    if os.path.exists(ruta):
        with open(ruta, encoding="utf-8") as fh:
            amb = json.load(fh).get(e["id"])
        if amb:
            return amb
    return AMBIENTE_BASE.get(e["cap"], "cuarto")
