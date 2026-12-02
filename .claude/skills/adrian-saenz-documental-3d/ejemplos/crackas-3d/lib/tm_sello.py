"""Motivo «sello» (registro OFICIAL): un sello de caucho que estampa la palabra en tinta roja sobre papel de expediente.
El MISMO sello en los cuatro planos; cambia el papel, el encuadre y el ritmo (lo dice `e["idea"]["puesta"]`):

  sentencia (c01p017, golpe)  cae sobre una hoja de sentencia ilegible; al levantarse deja la palabra torcida, con la
                              tinta desigual y lo marcado («Ciber») más cargado. Cámara alta, tres cuartos.
  cita      (c05p009, golpe)  un golpe seco sobre una hoja impresa; plano más corto y más cenital, el bolígrafo rueda.
  carpetas  (c06p002, dice)   tres carpetas de expediente en abanico: el sello cae tres veces, al ritmo de la voz, y solo
                              la tercera huella se lee («cumplieron»); «Los tres», a máquina en la pestaña de la primera.
  ley       (c06p021, golpe)  la portada de una ley (ilegible salvo su número, grande) y debajo de la huella un fechador
                              con el `sub`.
`pieza_prorroga` (la usa `tm_calendario`, c06p024): una hoja oficial de prórroga; el plazo entra a máquina en su casilla
con la voz, lo marcado pasado a rotulador amarillo, y al final cae un sello de registro (mudo: no dice nada).

Todo lo que no es texto del encargo es mudo (barras). La huella aparece cuando el sello pega (fotograma local 5 en los
golpes) y se ve al levantarse. El papel se expone como gris claro, no como una sábana.
"""
import math
import random

import bpy
from mathutils import Vector

import atrezo
import tipo_rotulo as R
import tipo_util as T
from comun import PAL, caja, clave, luz, mat_metal, mat_simple, pinta, pinta_datos, pon_mat, prim, vacio
from tm_pantalla import sin_cortados

F_GOLPE = 5
A4 = (2.1, 2.97)


def _sello(raiz, ancho_cm, fondo_cm, nombre="sello"):
    """El sello de `atrezo` (raíz en la cara que estampa); si no está, uno sencillo con la misma idea."""
    try:
        s = atrezo.sello_caucho((0, 0, 0), 0.0, nombre=nombre, forma='rect', ancho=ancho_cm, fondo=fondo_cm, almohadilla=False, tinta=(0.45, 0.04, 0.03))
        s = s[0] if isinstance(s, (tuple, list)) else s
    except Exception as ex:
        print("[aviso] sello: atrezo.sello_caucho no vale (", ex, "): uso el mío")
        s = vacio(nombre)
        taco = caja(nombre + "_taco", (ancho_cm / 10.0, fondo_cm / 10.0, 0.22), loc=(0, 0, 0.13), bisel_r=0.02)
        pon_mat(taco, mat_simple(nombre + "_haya", (0.35, 0.2, 0.09), 0.5)).parent = s
        goma = caja(nombre + "_goma", (ancho_cm / 10.0 - 0.04, fondo_cm / 10.0 - 0.04, 0.03), loc=(0, 0, 0.015))
        pon_mat(goma, mat_simple(nombre + "_gm", (0.3, 0.03, 0.02), 0.7)).parent = s
        mango = prim('cilindro', nombre + "_mango", loc=(0, 0, 0.55), escala=(0.13, 0.13, 0.6), seg=24)
        pon_mat(mango, mat_simple(nombre + "_haya2", (0.3, 0.17, 0.08), 0.4)).parent = s
    s.parent = raiz
    return s


def _estampa(sello, f, pos, giro, lado, alto=2.3, f_ant=None, sale=True, desde=None, reposo=None, lejos=(2.5, 1.6, 1.4)):
    """Anima el sello: viene por el aire, pega en `pos` en el fotograma `f` (de escena), aprieta tres fotogramas, cabecea
    y se levanta hacia un lado. `f_ant`: si venía de otro golpe, de dónde. Devuelve el fotograma en que deja ver la huella.
    `lejos`: cuánto más se aleja (hacia su lado, hacia el fondo, hacia arriba) después de salir del cuadro: donde se
    queda sigue dando sombra, así que tiene que quedar donde su sombra no caiga sobre la pieza."""
    x, y, z = pos
    arriba = Vector((x - lado * 0.5, y - 0.5, alto))
    loc = []
    if desde is not None:
        loc.append((f_ant, tuple(desde)))
    else:
        loc += [(f - 6, tuple(arriba + Vector((-lado * 0.3, -0.2, 0.9)))), (f - 4, tuple(arriba))]
    loc += [(f - 2, (x - lado * 0.12, y - 0.1, alto * 0.42)), (f, (x, y, z)), (f + 3, (x, y, z)), (f + 5, (x + lado * 0.05, y + 0.02, z + 0.25))]
    fuera = Vector((x + lado * 1.9, y + 0.9, alto * 0.95))
    if sale and reposo is not None:           # lo dejan de pie al lado del papel: sigue en cuadro, es el protagonista
        rp = Vector(reposo)
        loc += [(f + 9, ((x + rp.x) / 2.0, (y + rp.y) / 2.0, alto * 0.5)), (f + 13, (rp.x, rp.y, rp.z + 0.1)), (f + 15, tuple(rp)),
                (f + 16, (rp.x, rp.y, rp.z + 0.008)), (f + 17, tuple(rp))]
    elif sale:
        loc += [(f + 11, tuple(fuera)), (f + 22, tuple(fuera + Vector((lado * lejos[0], lejos[1], lejos[2]))))]
    clave(sello, "location", loc, interp='LINEAR')
    rz = math.radians(giro)
    rot = [(f - 4, (0.2, -lado * 0.25, rz + lado * 0.2)), (f - 1, (0.05, -lado * 0.05, rz)), (f, (0, 0, rz)), (f + 1, (0.03, 0, rz)),
           (f + 2, (-0.03, 0.02, rz)), (f + 3, (0, 0, rz)), (f + 5, (-0.14, lado * 0.1, rz))]
    rot.append((f + 13, (0.05, 0.0, rz + lado * 0.5)) if reposo is not None else (f + 11, (-0.3, lado * 0.3, rz + lado * 0.3)))
    if reposo is not None:
        rot.append((f + 15, (0.0, 0.0, rz + lado * 0.5)))
    clave(sello, "rotation_euler", rot, interp='LINEAR')
    return f + 6


def _hoja(raiz, nombre, base, tinta=None, loc=(0, 0, 0.006), rot_z=0.0, tam=A4, modo='MULTIPLY', cuando=None, n_pal=0, oscurece=0.36):
    mat, ctl = R.mat_rotulo(nombre + "_m", base=base, tinta=tinta, cuando=cuando, n_pal=n_pal, modo=modo, rugos=0.8, fibra=0.03, oscurece=oscurece)
    p = R.panel(nombre, tam[0], tam[1], mat, loc=loc, rot=(0, 0, rot_z), padre=raiz, seg=4)
    return p, ctl


def _baja_luces(amb, extra=1.0):
    """El papel llena el cuadro y se mira desde arriba: la luz del ambiente, a la mitad (el papel se expone como gris)."""
    k = {"frio": 0.24, "sumario": 0.36, "despacho": 0.3}.get(amb, 0.45) * extra

    def con_mesa(m):
        for nombre, o in m.items():
            if nombre != "relleno" and hasattr(o, "data") and hasattr(getattr(o, "data", None), "energy"):
                o.data.energy *= k
    return con_mesa


def _mundo(panel, uv, tam):
    """El punto del mundo de una posición (u, v desde ARRIBA) de la hoja."""
    bpy.context.view_layer.update()
    return panel.matrix_world @ Vector(((uv[0] - 0.5) * tam[0], (0.5 - uv[1]) * tam[1], 0.0))


def pieza(e, f0=0):
    ident = e["id"]
    rnd = random.Random(ident)
    n = int(e["fotogramas"])
    puesta = ((e.get("idea") or {}).get("puesta") or "").lower()
    tipo = "carpetas" if "carpetas" in puesta else ("ley" if " ley" in puesta else ("cita" if "cita anterior" in puesta else "sentencia"))
    lado = rnd.choice([-1, 1])
    amb = e.get("ambiente") or "despacho"
    raiz = vacio("sello_" + ident)
    sem = rnd.randint(1, 999)
    giro = rnd.uniform(4.0, 8.0) * rnd.choice([-1, 1])
    tiempos = e.get("palabras") or []
    por_f, golpes, extra_pts = [], [], []

    if tipo == "carpetas":
        # tres carpetas en abanico; «Los tres» a máquina en la pestaña de la primera; el sello cae en las tres
        lineas = [x.strip() for x in e["texto"].split(" / ")]
        cab, sellada = (lineas[0], lineas[-1]) if len(lineas) > 1 else ("", lineas[0])
        tam_c = (2.4, 3.2)
        centros = [(-1.55, 0.3, -0.2), (0.0, 0.0, 0.03), (1.55, 0.22, 0.22)]
        paneles, ctls, datos_s = [], [], None
        for i, (cx, cy, rz) in enumerate(centros):
            base = pinta("tipo.hoja", tipo="carpeta", ancho=1200, alto=1600, semilla=sem + i, _v=3)
            fuerte = i == 2
            t_ruta = pinta("tipo.sello", texto=sellada, ancho=1200, alto=1600, cx=0.5, cy=0.62, ancho_sello=0.86, giro=giro * (0.6 + 0.3 * i),
                           semilla=sem + i, _v=5 if fuerte else 6, flojo=not fuerte)
            p, ctl = _hoja(raiz, f"carp{i}", base, t_ruta, loc=(cx, cy, 0.0145 + 0.004 * i), rot_z=rz, tam=tam_c, oscurece=0.6)
            canto = caja(f"carp{i}_canto", (tam_c[0], tam_c[1], 0.012), loc=(cx, cy, 0.006 + 0.004 * i), rot=(0, 0, rz))
            pon_mat(canto, mat_simple("carp_canto_m", (0.3, 0.22, 0.12), 0.8)).parent = raiz
            R.pon_reloj(ctl, 0)
            ctl["reloj"].outputs[0].default_value = 0.0
            paneles.append(p)
            ctls.append(ctl)
            if fuerte:
                datos_s = pinta_datos(t_ruta)
        pts = R.puntos_uv(paneles[2], [datos_s["bloque"]])
        cap = datos_s["cap"] * tam_c[1]
        # la pestaña de la primera, con su rótulo a máquina (ya puesto: es lo primero que se dice)
        n_cab = len(cab.split())
        if cab:
            kw = dict(texto=cab, ancho=900, alto=300)
            et_base = pinta("tipo.etiqueta_pestana", capa="base", **kw)
            et_tinta = pinta("tipo.etiqueta_pestana", capa="tinta", **kw)
            et_cuando = pinta("tipo.etiqueta_pestana", capa="cuando", **kw)
            d_et = pinta_datos(et_base)
            cx, cy, rz = centros[0]
            m_et, c_et = R.mat_rotulo("carp_et_m", base=et_base, tinta=et_tinta, cuando=et_cuando, n_pal=n_cab, rugos=0.7, fibra=0.02, oscurece=0.6)
            pest = R.panel("carp_pestana", 3.0, 1.0, m_et, loc=(cx - 0.1, cy + tam_c[1] / 2.0 - 0.05, 0.03), rot=(0, 0, rz), padre=raiz)
            extra_pts = R.puntos_uv(pest, [d_et["bloque"]])
            por_f.append(R.voz_reloj(c_et, tiempos[:n_cab], dur=2.0, adelanto=1.0))
            cap_cab = d_et["cap"] * 1.0
        # el sello: tres golpes, el tercero con la última palabra
        sello = _sello(raiz, 16.0, 5.0)
        t3 = tiempos[-1] if tiempos else 0.4
        f3 = max(13, int(round(1 + t3 * 24)) + 2)
        fs = [f3 - 8, f3 - 4, f3]
        ant, f_ant = None, None
        for i, fg in enumerate(fs):
            pm = _mundo(paneles[i], (0.5, 0.62), tam_c)
            pm.z = 0.024 + 0.004 * i
            # (al irse, lejos: aparcado a 2,5 de las carpetas quedaba entre el ventanal y la pestaña, y su sombra —un
            # rectángulo quieto— tapaba «Los tres» hasta el final del plano)
            _estampa(sello, f0 + fg, pm, giro * (0.6 + 0.3 * i), lado, alto=1.5, f_ant=(f0 + f_ant) if f_ant else None, sale=(i == 2), desde=ant,
                     lejos=(7.0, 2.4, 1.4))
            ant, f_ant = Vector((pm.x + lado * 0.05, pm.y + 0.02, pm.z + 0.25)), fg + 5
            golpes.append(fg)

        def tinta_f(f, ctls=ctls, fs=fs):
            for c, fg in zip(ctls, fs):
                c["reloj"].outputs[0].default_value = 1.0 if f >= fg else 0.0
        por_f.append(tinta_f)
        C = Vector((0.1, 0.55, 0.0))
        lente, ancho_v = 50.0, 3.6
        luz('SPOT', "L_huella", loc=(pts[0].x + lado * 1.0, pts[0].y + 2.4, 3.2), energia=520.0, color=(1.0, 0.95, 0.86), cono=26, mezcla=1.0, blando=0.1,
            objetivo=tuple(sum(pts, Vector((0, 0, 0))) / 4.0)).parent = raiz
        el, az = (58.0, 62.0), (lado * 9.0, -lado * 5.0)
        caja_ = ((-3.0, -1.7), (3.0, 2.4))
        la = 4
        f_lee = f3 + 6
    else:
        hoja_t = {"sentencia": "sentencia", "cita": "sentencia", "ley": "ley"}[tipo]
        numero = "702" if tipo == "ley" else ""
        cy = {"sentencia": 0.47, "cita": 0.5, "ley": 0.66}[tipo]
        base = pinta("tipo.hoja", tipo=hoja_t, semilla=sem, numero=numero, hueco=[cy - 0.11, cy + 0.11] if tipo != "ley" else None, _v=4)
        t_ruta = pinta("tipo.sello", texto=e["texto"], cx=0.5, cy=cy, ancho_sello=0.84 if tipo != "cita" else 0.8, giro=giro, semilla=sem,
                       sub=(e.get("sub") or "") if tipo == "ley" else "", _v=4)
        datos = pinta_datos(t_ruta)
        rz = math.radians(rnd.uniform(-5, 5))
        for k in range(2):                                   # dos hojas debajo, descolocadas: un fajo, no una hoja suelta
            b2 = pinta("tipo.hoja", tipo="sentencia", semilla=sem + 10 + k, _v=2)
            _hoja(raiz, f"sello_fajo{k}", b2, loc=(rnd.uniform(-0.12, 0.12), rnd.uniform(-0.1, 0.1), 0.002 + 0.002 * k),
                  rot_z=rz + rnd.uniform(-0.12, 0.12), oscurece=0.27)
        hoja, ctl = _hoja(raiz, "sello_hoja", base, t_ruta, rot_z=rz)
        ctl["reloj"].outputs[0].default_value = 0.0
        pts = R.puntos_uv(hoja, [datos["bloque"]])
        if datos.get("sub"):
            extra_pts = R.puntos_uv(hoja, [datos["sub"]])
            cap_cab = datos["cap_sub"] * A4[1]
        cap = datos["cap"] * A4[1]
        ancho_s = (pts[2] - pts[0]).length
        w_sello = max(6.0, ancho_s * 10.0 * 0.96)             # en cm
        sello = _sello(raiz, w_sello, 4.6 if tipo != "ley" else 5.2)
        pm = _mundo(hoja, (0.5, cy), A4)
        pm.z = 0.012
        _estampa(sello, f0 + F_GOLPE, pm, giro + math.degrees(rz), lado, alto=2.2,
                 reposo=(pm.x + lado * (ancho_s / 2.0 + 0.62), pm.y - 0.35, 0.0))
        golpes.append(F_GOLPE)
        def tinta_f(f, c=ctl):
            c["reloj"].outputs[0].default_value = 1.0 if f >= F_GOLPE else 0.0
        por_f.append(tinta_f)
        # el fajo da un respingo; un bolígrafo rueda
        T.sacude(hoja, f0 + F_GOLPE, amp=0.006, giro=0.004, dur=8, rnd=rnd)
        try:
            boli = atrezo.boligrafo((pm.x - lado * (A4[0] / 2.0 + 0.5), pm.y - 0.3, 0), rot_z=rnd.uniform(1.1, 1.5), nombre="sello_boli")
            boli = boli[0] if isinstance(boli, (tuple, list)) else boli
            boli.parent = raiz
            x, y, z = boli.location
            clave(boli, "location", [(f0 + F_GOLPE, (x, y, z)), (f0 + F_GOLPE + 3, (x - lado * 0.05, y, z + 0.012)), (f0 + F_GOLPE + 26, (x - lado * 0.22, y, z))])
        except Exception as ex:
            print("[aviso] sello: sin bolígrafo:", ex)
        C = sum(pts + extra_pts, Vector((0, 0, 0))) / float(len(pts + extra_pts))
        lente = {"sentencia": 65.0, "cita": 80.0, "ley": 58.0}[tipo]
        ancho_v = ancho_s / {"sentencia": 0.56, "cita": 0.62, "ley": 0.5}[tipo]
        el = {"sentencia": (57.0, 61.0), "cita": (70.0, 66.0), "ley": (63.0, 60.0)}[tipo]
        az = {"sentencia": (lado * 14.0, -lado * 4.0), "cita": (-lado * 6.0, lado * 8.0), "ley": (lado * 5.0, -lado * 12.0)}[tipo]
        # la huella es la de TODA la pieza: el fajo, el sello ya posado a su lado y el bolígrafo (con lo que rueda). Con
        # solo el fajo, el compositor podía vestir justo donde se posa el sello y este acababa DENTRO de un objeto
        r_s = math.hypot(w_sello / 20.0, 0.26) + 0.05
        rp_x, rp_y = pm.x + lado * (ancho_s / 2.0 + 0.62), pm.y - 0.35
        b_x = pm.x - lado * (A4[0] / 2.0 + 0.5)
        xs = (-1.5, 1.5, rp_x - r_s, rp_x + r_s, b_x - 0.62, b_x + 0.62)
        ys = (-1.9, 1.9, rp_y - r_s, rp_y + r_s, pm.y - 1.1, pm.y + 0.5)
        caja_ = ((min(xs), min(ys)), (max(xs), max(ys)))
        la = 4
        f_lee = F_GOLPE + 7
        x0, x1 = pm.x - ancho_s / 2.0, pm.x + ancho_s / 2.0
        por_f.append(T.polvo_golpe(x0, x1, pm.y, F_GOLPE, fuerza=0.55, rnd=rnd, f0=f0, fondo=2.6,
                                   luz_color={"despacho": (1.0, 0.9, 0.78)}.get(amb, (0.85, 0.9, 1.0))))

    d = T.dist_para(ancho_v, lente, 1.0)
    ritmo = lambda f: 0.45 * T.frena((f - 1) / 14.0, 2.2) + 0.55 * T.en_marcha((f - 1) / float(max(1, n - 1)))
    pos, mira = T.camara_polar(n, C, d, az=az, el=el, zoom=(1.08, 0.97), la=la, ls=5, llega=(lado * 6.0, -6.0, 1.3), sale=(-lado * 5.0, -3.0, 0.93),
                               ritmo=ritmo)
    rig = T.Rig(n, pos, mira, lambda f: C, lente)
    rig.golpes = [(g, 0.006 * d) for g in golpes]
    asentada = [f for f in rig.fotogramas() if f >= f_lee]
    rig.encaja(pts + extra_pts, mx=0.4, my=0.36, fotogramas=asentada, agranda=False)
    N = rig.fstop(pts + extra_pts, asentada, limites=(1.4, 4.0))
    R.legibilidad_px(rig, pts, cap, "sello " + tipo, desde=f_lee)
    if extra_pts:
        R.legibilidad_px(rig, extra_pts, cap_cab, "sello, segundo texto", desde=f_lee, minimo=60.0 if tipo == "carpetas" else 33.0)
    # una luz rasante para el papel: la fibra y el canto del sello
    luz('SPOT', "L_sello", loc=(C.x - lado * 2.6, C.y + 2.2, 3.4), energia=800.0, color={"despacho": (1.0, 0.9, 0.76)}.get(amb, (0.86, 0.9, 1.0)),
        cono=30, mezcla=1.0, blando=0.12, objetivo=(C.x, C.y, 0)).parent = raiz        # un charco de luz sobre la huella: el resto del papel cae
    return sin_cortados({"raiz": raiz, "caja": caja_, "camara": rig.funcion(N), "llegada": la, "despedida": 5, "por_fotograma": R.junta(*por_f),
                         "con_mesa": _baja_luces(amb)}, n, nombre=ident)


def pieza_prorroga(e, f0=0):
    """La hoja oficial de prórroga (c06p024): el plazo entra a máquina con la voz; al final cae un sello de registro."""
    ident = e["id"]
    rnd = random.Random(ident)
    n = int(e["fotogramas"])
    lado = rnd.choice([-1, 1])
    amb = e.get("ambiente") or "despacho"
    raiz = vacio("prorroga_" + ident)
    sem = rnd.randint(1, 999)
    tiempos = e.get("palabras") or []
    n_pal = len(tiempos) or len(e["texto"].replace("/", " ").split())
    kw = dict(texto=e["texto"], semilla=sem)
    base = pinta("tipo.prorroga", capa="base", **kw)
    tinta = pinta("tipo.prorroga", capa="tinta", **kw)
    cuando = pinta("tipo.prorroga", capa="cuando", **kw)
    datos = pinta_datos(base)
    rz = math.radians(rnd.uniform(-4, 4))
    b2 = pinta("tipo.hoja", tipo="sentencia", semilla=sem + 3, _v=2)
    _hoja(raiz, "pro_fajo", b2, loc=(0.14, -0.1, 0.002), rot_z=rz + 0.1, oscurece=0.27)
    hoja, ctl = _hoja(raiz, "pro_hoja", base, tinta, rot_z=rz, cuando=cuando, n_pal=n_pal, oscurece=0.2)
    voz = R.voz_reloj(ctl, tiempos, dur=2.0, adelanto=1.0)
    # el sello de registro, mudo, en azul: cae cuando ya se ha dicho todo
    s_ruta = pinta("tipo.sello_mudo", semilla=sem)
    f_s = min(n - 16, int(round(1 + (tiempos[-1] if tiempos else 1.0) * 24)) + 12)
    pm = _mundo(hoja, (0.72, 0.8), A4)
    sello = _sello(raiz, 7.5, 4.5, nombre="sello_reg")
    pm.z = 0.012
    _estampa(sello, f0 + f_s, pm, math.degrees(rz) + 7.0, lado, alto=1.8)
    # la huella: una calcomanía fina sobre la hoja, visible desde el golpe
    cal = R.panel("pro_calco", 0.75, 0.45, None, loc=(pm.x, pm.y, 0.0072), rot=(0, 0, rz + math.radians(7.0)), padre=raiz)
    from comun import NB, visible_desde
    b = NB("pro_calco_alfa")
    tex = b.n('ShaderNodeTexImage')
    tex.image = R._img(s_ruta)
    b.une(b.coord('UV'), tex.inputs['Vector'])
    b.pon('Base Color', (0.03, 0.06, 0.25)).pon('Roughness', 0.8).pon('Alpha', tex.outputs['Alpha'])
    try:
        b.mat.surface_render_method = 'DITHERED'
    except Exception:
        pass
    pon_mat(cal, b.mat)
    visible_desde(cal, f0 + f_s, hijos=False)
    pts = R.puntos_uv(hoja, [datos["bloque"]])
    cap = datos["cap"] * A4[1]
    C = sum(pts, Vector((0, 0, 0))) / 4.0
    lente = 62.0
    d = T.dist_para((pts[2] - pts[0]).length / 0.56, lente, 1.0)
    la = 4 if (tiempos and tiempos[0] < 0.3) else 8
    pos, mira = T.camara_polar(n, C, d, az=(-lado * 12.0, lado * 6.0), el=(64.0, 59.0), zoom=(1.12, 0.96), la=la, ls=5,
                               llega=(-lado * 6.0, -8.0, 1.3), sale=(lado * 5.0, -3.0, 0.93))
    rig = T.Rig(n, pos, mira, lambda f: C, lente)
    rig.golpes = [(f_s, 0.004 * d)]
    asentada = [f for f in rig.fotogramas() if f >= la]
    rig.encaja(pts, mx=0.38, my=0.34, fotogramas=asentada, agranda=False)
    N = rig.fstop(pts, asentada, limites=(1.4, 4.0))
    R.legibilidad_px(rig, pts, cap, "prórroga", desde=la)
    luz('SPOT', "L_prorroga", loc=(C.x + lado * 2.2, C.y + 1.8, 3.6), energia=1180.0, color={"despacho": (1.0, 0.9, 0.76)}.get(amb, (0.86, 0.9, 1.0)),
        cono=21, mezcla=1.0, blando=0.12, objetivo=(C.x + 0.15, C.y - 0.1, 0)).parent = raiz
    return sin_cortados({"raiz": raiz, "caja": ((-1.5, -1.9), (1.5, 1.9)), "camara": rig.funcion(N), "llegada": la, "despedida": 5,
                         "por_fotograma": voz, "con_mesa": _baja_luces(amb, 0.5)}, n, nombre=ident)
