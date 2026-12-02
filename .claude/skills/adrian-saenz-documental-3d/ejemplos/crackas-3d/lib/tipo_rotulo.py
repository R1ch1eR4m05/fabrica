"""Rótulos PINTADOS para las piezas de TIPOGRAFÍA: el texto del encargo como parte de un objeto (la pantalla de un
portátil, una hoja sellada, una placa grabada, una tarjeta), y la manera de que ENTRE CON LA VOZ.

La textura la pinta `tresd/pinta_tipo.py` (Pillow, fuera de Blender) en tres capas del mismo tamaño:
  base    lo que ya estaba (el papel con sus renglones ilegibles, la interfaz de la pantalla)            sRGB
  tinta   lo que entra, del color que sea (RGBA: alfa = cuánta tinta)                                     sRGB + alfa
  cuando  en qué momento entra cada trozo: la palabra k vale (k+1)/(n_pal+2)                              datos
`mat_rotulo()` las junta en un material con un valor `reloj`; `voz_reloj()` devuelve la `por_fotograma` que lo mueve
con `e["palabras"]`. `panel()` es el rectángulo con UV que lo lleva y `puntos_uv()` da las esquinas de una caja de
texto de la textura en el mundo, que es lo que necesita `tipo_util.Rig` para encajar la cámara y medir la legibilidad.
"""
import bpy
from mathutils import Vector

from comun import NB, aplica_escala, pon_mat, prim


def _img(ruta, datos=False):
    im = bpy.data.images.load(ruta, check_existing=True)
    if datos:
        try:
            im.colorspace_settings.name = 'Non-Color'
        except Exception:
            pass
    return im


def mat_rotulo(nombre, base=None, tinta=None, cuando=None, n_pal=0, emite=0.0, rugos=0.6, metal=0.0, barniz=0.0, fibra=0.0,
               relieve=None, fuerza_relieve=0.4, color_base=(0.5, 0.5, 0.5), modo='MIX', oscurece=1.0, cristal=False, blando=1.0, espec=None):
    """El material de algo impreso, estampado, grabado o en pantalla.
    `base`: la imagen de fondo (o `color_base` liso). `tinta` (RGBA): lo que ENTRA; `cuando` (datos): cuándo entra cada
    trozo. El valor `reloj` (ctl["reloj"]) vale K/(n_pal+2): están puestas las K primeras palabras (K con decimales = la
    que está entrando; sin `cuando`, reloj 0-1 funde toda la tinta a la vez). `modo='MULTIPLY'`: la tinta TIÑE el papel
    (rotulador, sello); 'MIX': lo tapa (tóner, píxeles). `emite` > 0: es una pantalla, lo pintado da luz (ctl["brillo"],
    0-1, la enciende o la apaga entera). `relieve`: mapa de alturas (grabado, troquel). `cristal`: barniz de vidrio.
    Devuelve (material, ctl)."""
    b = NB(nombre)
    uv = b.coord('UV')
    ctl = {"n_pal": n_pal}
    if base:
        tb = b.n('ShaderNodeTexImage')
        tb.image = _img(base)
        tb.extension = 'EXTEND'
        b.une(uv, tb.inputs['Vector'])
        color = tb.outputs['Color']
    else:
        rg = b.n('ShaderNodeRGB')
        rg.outputs[0].default_value = (*color_base, 1.0)
        color = rg.outputs[0]
    if oscurece != 1.0:
        color = b.mezcla(color, (oscurece, oscurece, oscurece), 1.0, 'MULTIPLY')
    if tinta:
        tt = b.n('ShaderNodeTexImage')
        tt.image = _img(tinta)
        tt.extension = 'EXTEND'
        b.une(uv, tt.inputs['Vector'])
        reloj = b.n('ShaderNodeValue')
        reloj.label = reloj.name = "reloj"
        reloj.outputs[0].default_value = 1.0
        ctl["reloj"] = reloj
        if cuando:
            tc = b.n('ShaderNodeTexImage')
            tc.image = _img(cuando, datos=True)
            tc.extension = 'EXTEND'
            tc.interpolation = 'Closest'
            b.une(uv, tc.inputs['Vector'])
            dif = b.n('ShaderNodeMath')
            dif.operation = 'SUBTRACT'
            b.une(reloj.outputs[0], dif.inputs[0]).une(tc.outputs['Color'], dif.inputs[1])
            esc = b.n('ShaderNodeMath')
            esc.operation = 'MULTIPLY_ADD'
            esc.use_clamp = True
            b.une(dif.outputs[0], esc.inputs[0])
            # vis = (K - k - 0,08) / 0,84: con margen, porque la capa «cuando» es de 8 bits y un 1 % de tinta ya se ve en negro
            esc.inputs[1].default_value = float(n_pal + 2) / (0.84 * max(blando, 1e-3))
            esc.inputs[2].default_value = 0.92 / 0.84
            vis = esc.outputs[0]
        else:
            vis = reloj.outputs[0]
        mul = b.n('ShaderNodeMath')
        mul.operation = 'MULTIPLY'
        mul.use_clamp = True
        b.une(tt.outputs['Alpha'], mul.inputs[0]).une(vis, mul.inputs[1])
        fac = mul.outputs[0]
        ctl["fac"] = fac
        if modo == 'MULTIPLY':
            color = b.mezcla(color, b.mezcla((1.0, 1.0, 1.0), tt.outputs['Color'], fac), 1.0, 'MULTIPLY')
        else:
            color = b.mezcla(color, tt.outputs['Color'], fac)
    if emite:
        brillo = b.n('ShaderNodeValue')
        brillo.label = brillo.name = "brillo"
        brillo.outputs[0].default_value = 1.0
        ctl["brillo"] = brillo
        mb = b.n('ShaderNodeMath')
        mb.operation = 'MULTIPLY'
        mb.inputs[1].default_value = emite
        b.une(brillo.outputs[0], mb.inputs[0])
        b.pon('Base Color', (0.0, 0.0, 0.0))
        b.pon('Emission Color', color).pon('Emission Strength', mb.outputs[0])
    else:
        b.pon('Base Color', color)
    b.pon('Roughness', rugos).pon('Metallic', metal)
    if espec is not None:           # cuánto espejea (0.5 = lo normal): una pantalla mate apenas devuelve las luces de la habitación
        b.pon('Specular IOR Level', espec)
    if barniz or cristal:
        b.pon('Coat Weight', barniz or 0.6)
        try:
            b.pon('Coat Roughness', 0.05 if cristal else 0.3)
        except Exception:
            pass
    if relieve:
        tr = b.n('ShaderNodeTexImage')
        tr.image = _img(relieve, datos=True)
        tr.extension = 'EXTEND'
        b.une(uv, tr.inputs['Vector'])
        b.relieve(tr.outputs['Color'], fuerza_relieve, 0.004)
    elif fibra:
        fib = b.ruido(380.0, 3.0, 0.6)
        onda = b.ruido(3.0, 2.0, 0.5)
        b.relieve(b.mezcla(fib.outputs['Fac'], onda.outputs['Fac'], 0.35), fibra, 0.003)
    ctl["mat"] = b.mat
    return b.mat, ctl


def voz_reloj(ctls, tiempos, dur=2.0, adelanto=0.0, desde=0):
    """→ por_fotograma(f_local): mueve el `reloj` de uno o varios `mat_rotulo` para que la palabra k entre en el segundo
    `tiempos[k]` del plano (tarda `dur` fotogramas en acabar de entrar). `desde`: cuántas están ya puestas al empezar."""
    ctls = ctls if isinstance(ctls, (list, tuple)) else [ctls]
    fs = [1.0 + t * 24.0 - adelanto for t in (tiempos or [])]

    def por_fotograma(f):
        K = float(desde) + sum(min(1.0, max(0.0, (f - fk) / float(dur) + 1.0 / float(dur))) for fk in fs[desde:])
        for c in ctls:
            c["reloj"].outputs[0].default_value = K / float(c.get("n_pal", len(fs)) + 2)
    return por_fotograma


def pon_reloj(ctl, k):
    """Pone el reloj de un rótulo en «las k primeras palabras están puestas» (k puede llevar decimales)."""
    ctl["reloj"].outputs[0].default_value = float(k) / float(ctl.get("n_pal", 0) + 2)


def junta(*fns):
    """Varias `por_fotograma` en una (las que sean None se ignoran)."""
    fns = [f for f in fns if f]
    if not fns:
        return None

    def por_fotograma(f):
        for fn in fns:
            fn(f)
    return por_fotograma


def panel(nombre, ancho, alto, mat=None, loc=(0, 0, 0), rot=(0, 0, 0), padre=None, seg=1):
    """Un rectángulo con UV 0-1 (una pantalla, una etiqueta, una hoja rígida), centrado en su origen. Por defecto está
    tumbado en XY mirando a +Z y se lee desde -Y; con rot=(radians(90), 0, 0) queda de pie mirando a -Y."""
    o = prim('plano', nombre, loc=loc, rot=rot, escala=(ancho, alto, 1), seg=seg)
    aplica_escala(o)
    if mat:
        pon_mat(o, mat)
    if padre is not None:
        o.parent = padre
    return o


def puntos_uv(o, cajas):
    """Las esquinas en el mundo de unas cajas (u0, v0, u1, v1) de la textura (v = 0 ABAJO, como las UV) pintadas sobre
    un `panel`: lo que hay que darle a `Rig.encaja()` y a `legibilidad_px()` para un texto pintado."""
    bpy.context.view_layer.update()
    xs = [v.co.x for v in o.data.vertices]
    ys = [v.co.y for v in o.data.vertices]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    mw = o.matrix_world
    out = []
    for (u0, v0, u1, v1) in cajas:
        for u in (u0, u1):
            for v in (v0, v1):
                out.append(mw @ Vector((x0 + (x1 - x0) * u, y0 + (y1 - y0) * v, 0.0)))
    return out


def legibilidad_px(rig, puntos_caja, alto_mayus, etiqueta="texto", desde=1, minimo=60.0, hasta=None):
    """Escribe en el registro la altura de mayúscula (px a 1080) de un texto PINTADO y lo que ocupa en el cuadro.
    `puntos_caja`: las esquinas (mundo) del bloque de texto (`puntos_uv`); `alto_mayus`: la altura de su mayúscula en
    unidades de escena (alto del panel x fracción que ocupa la mayúscula en la textura)."""
    fs = [f for f in rig.fotogramas() if f >= desde and (hasta is None or f <= hasta)] or [rig.n]
    c = sum(puntos_caja, Vector((0, 0, 0))) / float(len(puntos_caja))
    caps = [rig.cap_px(f, c, alto_mayus) for f in fs]
    u0, u1, v0, v1 = rig.extremos(puntos_caja, fs)
    ok = "bien" if min(caps) >= minimo and u0 >= 0.05 and u1 <= 0.95 and v0 >= 0.05 and v1 <= 0.95 else "REVISAR"
    print(f"[info] legib {etiqueta}: mayúscula {min(caps):.0f}-{max(caps):.0f} px (mín. {minimo:.0f}) · cuadro u {u0:.2f}-{u1:.2f} "
          f"v {v0:.2f}-{v1:.2f} => {ok}")
    return min(caps)
