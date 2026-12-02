"""Caja de herramientas 3D de la skill de documentales (Blender 5.2, EEVEE). Esta copia es la de ESTE vídeo:
se puede ampliar, pero lo que es del vídeo (paleta, tipografías) se cambia en tresd/mundo.json.

Todo el 3D del vídeo se escribe en Python sobre esta caja. Un guion de plano hace:

    import sys, os; sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "lib"))
    from comun import *
    esc = reinicia(); render_cfg(1, 96) ... ; termina("c01p004")

Convenios
- 1920x1080, a los fotogramas por segundo del montaje. UNA unidad de Blender = 10 cm (el escenario es una superficie
  con objetos vista en macro: `cm(1.8)` es una tecla). Z hacia arriba; la superficie del escenario («la mesa», «el
  tablero», sea de lo que sea en este vídeo) es el plano Z=0; «hacia el fondo» es +Y.
- Colores: siempre con `hexa("#ffd60a")` (pasa de sRGB a lineal). La paleta del vídeo está en PAL (tresd/mundo.json).
- Nada se quema: luces bajas, negros profundos, el brillo solo en bordes y prácticos (ver BIBLIA.md).
- `termina(plano)` entiende: --stills 1,24,48 [--pct 50] [--muestras 16] · --anim [--desde A --hasta B] [--paso 2]
  [--jpg] · --guarda (deja el .blend). Nunca se lanza Blender a mano: siempre con el rb.py de la skill (un render cada vez).
"""
import bpy, bmesh, math, os, sys, random, json, time
from mathutils import Vector, Euler, Matrix

TRESD = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROY = os.path.dirname(TRESD)
FUENTES = os.path.join(PROY, "fuentes")
ESC = 10.0                      # unidades de Blender por metro


def _lee_mundo():
    """tresd/mundo.json: lo que es de ESTE vídeo (fotogramas por segundo, paleta, tipografías). {} si no está."""
    try:
        with open(os.path.join(TRESD, "mundo.json"), encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return {}


MUNDO = _lee_mundo()
FPS = int(float(MUNDO.get("fps") or 24))
# Formato del cuadro: 16:9 (documental) o 9:16 (short vertical de la fábrica: `"formato": "9:16"` en mundo.json).
# En vertical, la cámara de cada pieza se piensa para un cuadro alto: lo que se lee, en el tercio central.
VERTICAL = str(MUNDO.get("formato", "16:9")) == "9:16"
RES = (1080, 1920) if VERTICAL else (1920, 1080)


def cm(x):
    """Centímetros reales → unidades de la escena."""
    return x * ESC / 100.0


def seg(t, ini=1):
    """Segundos desde el principio del plano → fotograma (el plano empieza en el fotograma `ini`)."""
    return ini + t * FPS


def hexa(h, alfa=None):
    """'#ffd60a' (sRGB) → (r, g, b) lineal; con `alfa`, (r, g, b, a)."""
    h = h.lstrip("#")
    v = [int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
    lin = tuple(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in v)
    return lin if alfa is None else (*lin, alfa)


# La paleta de ESTE vídeo. Los nombres son PAPELES, no colores: `acento` es lo que se nombra (sea amarillo, verde o
# bermellón), `corte` lo que se rompe o se cierra, `calida` y `fria` las dos luces que se enfrentan en cada cuadro.
# Se cambia en tresd/mundo.json → "paleta"; ahí se añaden también los colores propios del vídeo (PAL["bronce"]).
_PALETA = {"fondo": "#0b1016", "fondo2": "#141b24", "texto": "#e9edf1", "acento": "#ffd60a", "corte": "#ff5340",
           "calida": "#ff9a3c", "fria": "#9fc4ff", "papel": "#dfe5ea"}
_PALETA.update({k: v for k, v in (MUNDO.get("paleta") or {}).items() if isinstance(v, str) and v.startswith("#")})
PAL = {k: hexa(v) for k, v in _PALETA.items()}


def _familias():
    """Las tipografías de ESTE vídeo: tresd/mundo.json → "fuentes": {"titular": {"400": "Archivo-400.ttf", "700": …},
    "mono": {…}, "texto": {…, "cursiva": …}}. Los archivos están en <PROYECTO>/fuentes/ (los trae fuentes.py)."""
    out = {}
    for nombre, pesos in (MUNDO.get("fuentes") or {}).items():
        if isinstance(pesos, dict):
            out[nombre] = {(int(k) if str(k).isdigit() else k): v for k, v in pesos.items() if isinstance(v, str)}
    return out


FUENTES_DE = _familias()
F_TITULAR = FUENTES_DE.get("titular", {})      # titulares y rótulos
F_MONO = FUENTES_DE.get("mono", {})            # etiquetas, datos, lo que se teclea
F_TEXTO = FUENTES_DE.get("texto", {})          # lo que dice un documento (lleva la cursiva)


def letra(familia="titular", peso=700):
    """El archivo de la tipografía `familia` más cercano a ese peso (o 'cursiva'), o None si el vídeo no la tiene."""
    d = FUENTES_DE.get(familia) or {}
    if peso in d:
        return d[peso]
    nums = [k for k in d if isinstance(k, int)]
    if nums and isinstance(peso, int):
        return d[min(nums, key=lambda k: abs(k - peso))]
    return next(iter(d.values()), None)

# ───────────────────────────── escena y render ─────────────────────────────


def reinicia():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    _FUENTES.clear()                    # las fuentes cargadas no sobreviven a una escena nueva
    sc = bpy.context.scene
    sc.render.fps = FPS
    return sc


def render_cfg(ini=1, fin=48, res=None, muestras=32, mb=True, obturador=0.5, trazado=True,
               vol_tesela='8', vol_muestras=48, vol_ini=0.05, vol_fin=120.0,
               look='AgX - Medium High Contrast', exposicion=0.0):
    sc = bpy.context.scene
    sc.render.engine = 'BLENDER_EEVEE'
    sc.render.resolution_x, sc.render.resolution_y = res or RES
    sc.render.resolution_percentage = 100
    sc.render.fps = FPS
    sc.frame_start, sc.frame_end = int(ini), int(fin)
    ee = sc.eevee
    ee.taa_render_samples = muestras
    ee.use_raytracing = trazado
    for k, v in (("ray_tracing_method", 'SCREEN'),):
        try:
            setattr(ee, k, v)
        except Exception:
            pass
    try:
        ee.ray_tracing_options.resolution_scale = '2'
        ee.ray_tracing_options.use_denoise = True
    except Exception:
        pass
    ee.use_shadows = True
    for k, v in (("shadow_ray_count", 2), ("shadow_step_count", 8), ("use_fast_gi", True),
                 ("fast_gi_method", 'GLOBAL_ILLUMINATION'), ("volumetric_tile_size", vol_tesela),
                 ("volumetric_samples", vol_muestras), ("volumetric_start", vol_ini), ("volumetric_end", vol_fin),
                 ("use_volumetric_shadows", True), ("volumetric_shadow_samples", 16), ("clamp_surface_indirect", 10.0),
                 ("motion_blur_steps", 1), ("shadow_pool_size", '1024')):
        try:
            setattr(ee, k, v)
        except Exception as e:
            print("[render_cfg] no pude poner", k, e)
    sc.render.use_motion_blur = mb
    sc.render.motion_blur_shutter = obturador
    sc.view_settings.view_transform = 'AgX'
    try:
        sc.view_settings.look = look
    except Exception as e:
        print("[render_cfg] look", e)
    sc.view_settings.exposure = exposicion
    sc.render.image_settings.file_format = 'PNG'
    sc.render.image_settings.color_depth = '8'
    sc.render.image_settings.compression = 15
    aplica_perfil(sc)
    return sc


# Lo que cambia según dónde se renderiza (`blender.py --perfil`; llega en DOCUMENTAL_PERFIL_3D). Los valores son los de
# scripts/tresd/_base.py → PERFILES; un vídeo entero va con un solo perfil.
_PERFILES = {
    "local-seguro": {"muestras_min": 32, "muestras_max": 64, "shadow_pool_size": '512', "volumetric_tile_size": '16',
                     "volumetric_samples_max": 32},
    "nube-ultra": {"muestras_min": 64, "muestras_max": 128, "shadow_pool_size": '2048', "volumetric_samples_min": 64},
}


def aplica_perfil(sc=None):
    nombre = os.environ.get("DOCUMENTAL_PERFIL_3D", "normal")
    pf = _PERFILES.get(nombre)
    if not pf:
        return
    sc = sc or bpy.context.scene
    ee = sc.eevee
    m = ee.taa_render_samples
    ee.taa_render_samples = max(pf.get("muestras_min", m), min(pf.get("muestras_max", m), m))
    for k in ("shadow_pool_size", "volumetric_tile_size"):
        if k in pf:
            try:
                setattr(ee, k, pf[k])
            except Exception as e:
                print("[render_cfg] perfil: no pude poner", k, e)
    try:
        v = ee.volumetric_samples
        ee.volumetric_samples = max(pf.get("volumetric_samples_min", v), min(pf.get("volumetric_samples_max", v), v))
    except Exception:
        pass
    print(f"[render_cfg] perfil {nombre}: {ee.taa_render_samples} muestras")


def _pon(node, nombre, val):
    try:
        node.inputs[nombre].default_value = val
    except Exception as e:
        print("[comp] no pude poner", node.name, nombre, val, e)


def _hombro(tree, img, rodilla=0.6, tope=1.8):
    """Nada se quema: el canal más alto de cada píxel se enrolla con suavidad de `rodilla` a `tope` (lineal de escena)
    y se escala el RGB por igual, de modo que el tono sobrevive."""
    def m(op, a, b=None):
        n = tree.nodes.new("ShaderNodeMath")
        n.operation = op
        for i, v in ((0, a), (1, b)):
            if v is None:
                continue
            if isinstance(v, (int, float)):
                n.inputs[i].default_value = v
            else:
                tree.links.new(v, n.inputs[i])
        return n.outputs[0]
    sep = tree.nodes.new("CompositorNodeSeparateColor")
    tree.links.new(img, sep.inputs['Image'])
    mx = m('MAXIMUM', m('MAXIMUM', sep.outputs['Red'], sep.outputs['Green']), sep.outputs['Blue'])
    tramo = tope - rodilla
    exceso = m('MAXIMUM', m('SUBTRACT', mx, rodilla), 0.0)
    enrollado = m('ADD', m('MINIMUM', mx, rodilla),
                  m('MULTIPLY', m('SUBTRACT', 1.0, m('EXPONENT', m('DIVIDE', exceso, -tramo))), tramo))
    factor = m('DIVIDE', enrollado, m('MAXIMUM', mx, 1e-4))
    comb = tree.nodes.new("CompositorNodeCombineColor")
    for ch in ('Red', 'Green', 'Blue'):
        tree.links.new(factor, comb.inputs[ch])
    comb.inputs['Alpha'].default_value = 1.0
    mul = tree.nodes.new("ShaderNodeMix")
    mul.data_type = 'RGBA'
    mul.blend_type = 'MULTIPLY'
    mul.inputs['Factor'].default_value = 1.0
    tree.links.new(img, mul.inputs[6])
    tree.links.new(comb.outputs['Image'], mul.inputs[7])
    return mul.outputs[2]


def compositor(bloom=0.08, umbral=1.0, tam=0.55, dispersion=0.004, distorsion=0.0, hombro=True, rodilla=0.6, tope=1.8):
    """Post en lineal de escena: hombro de altas luces + un halo apenas visible + una pizca de dispersión de lente.
    El grano, la halación y el etalonaje final se hacen después, sobre el vídeo montado (acabado.py), iguales para todo él."""
    bloom = min(bloom, 0.14)
    sc = bpy.context.scene
    tree = bpy.data.node_groups.new("Comp", "CompositorNodeTree")
    sc.compositing_node_group = tree
    sc.render.use_compositing = True
    tree.interface.new_socket(name="Image", in_out='OUTPUT', socket_type='NodeSocketColor')
    rl = tree.nodes.new("CompositorNodeRLayers")
    out = tree.nodes.new("NodeGroupOutput")
    cur = rl.outputs['Image']
    if hombro:
        cur = _hombro(tree, cur, rodilla, tope)
    if bloom > 0:
        g = tree.nodes.new("CompositorNodeGlare")
        _pon(g, 'Type', 'Bloom')
        _pon(g, 'Quality', 'High')
        _pon(g, 'Threshold', max(umbral, 0.8))
        _pon(g, 'Strength', bloom)
        _pon(g, 'Size', tam)
        tree.links.new(cur, g.inputs['Image'])
        cur = g.outputs['Image']
    if dispersion > 0 or distorsion != 0:
        ld = tree.nodes.new("CompositorNodeLensdist")
        _pon(ld, 'Distortion', distorsion)
        _pon(ld, 'Dispersion', dispersion)
        tree.links.new(cur, ld.inputs['Image'])
        cur = ld.outputs['Image']
    tree.links.new(cur, out.inputs[0])
    return tree


def mundo(color=(0.004, 0.005, 0.007), fuerza=1.0):
    w = bpy.data.worlds.new("Mundo")
    try:
        w.use_nodes = True
    except Exception:
        pass
    bg = w.node_tree.nodes.get("Background")
    if bg is None:
        nt = w.node_tree
        for n in list(nt.nodes):
            nt.nodes.remove(n)
        out = nt.nodes.new("ShaderNodeOutputWorld")
        bg = nt.nodes.new("ShaderNodeBackground")
        nt.links.new(bg.outputs[0], out.inputs['Surface'])
    bg.inputs[0].default_value = (*color, 1)
    bg.inputs[1].default_value = fuerza
    bpy.context.scene.world = w
    return w

# ───────────────────────────── objetos ─────────────────────────────


def enlaza(obj, col=None):
    (col or bpy.context.scene.collection).objects.link(obj)
    return obj


def coleccion(nombre):
    c = bpy.data.collections.new(nombre)
    bpy.context.scene.collection.children.link(c)
    return c


def suaviza(o, angulo=30.0):
    for p in o.data.polygons:
        p.use_smooth = True
    try:
        mod = o.modifiers.new("Suave", 'NODES')
        o.modifiers.remove(mod)
    except Exception:
        pass
    try:
        with bpy.context.temp_override(object=o, active_object=o, selected_objects=[o]):
            bpy.ops.object.shade_auto_smooth(angle=math.radians(angulo))
    except Exception:
        pass
    return o


def malla(nombre, verts, caras, col=None, suave=True, angulo=30.0):
    me = bpy.data.meshes.new(nombre)
    me.from_pydata([tuple(v) for v in verts], [], [tuple(f) for f in caras])
    me.update()
    o = bpy.data.objects.new(nombre, me)
    enlaza(o, col)
    if suave:
        suaviza(o, angulo)
    return o


def de_bmesh(nombre, bm, col=None, suave=True, angulo=30.0):
    me = bpy.data.meshes.new(nombre)
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(nombre, me)
    enlaza(o, col)
    if suave:
        suaviza(o, angulo)
    return o


def prim(tipo, nombre="obj", loc=(0, 0, 0), rot=(0, 0, 0), escala=(1, 1, 1), col=None, suave=True, **kw):
    """tipo: 'cubo' | 'plano' | 'cilindro' | 'esfera' | 'ico' | 'toro' | 'cono' | 'rejilla' | 'circulo'.
    El cubo mide 1 de lado y el plano 1x1 (se dimensionan con `escala`); el cilindro, radio 1 y altura 1."""
    bm = bmesh.new()
    if tipo == 'cubo':
        bmesh.ops.create_cube(bm, size=1.0)
    elif tipo == 'plano':
        bmesh.ops.create_grid(bm, x_segments=kw.get('seg', 1), y_segments=kw.get('seg', 1), size=0.5)
    elif tipo == 'rejilla':
        bmesh.ops.create_grid(bm, x_segments=kw.get('sx', 20), y_segments=kw.get('sy', 20), size=0.5)
    elif tipo == 'cilindro':
        bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=kw.get('seg', 48), radius1=1.0, radius2=1.0, depth=1.0)
    elif tipo == 'cono':
        bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=kw.get('seg', 48), radius1=1.0,
                              radius2=kw.get('r2', 0.0), depth=1.0)
    elif tipo == 'esfera':
        bmesh.ops.create_uvsphere(bm, u_segments=kw.get('seg', 48), v_segments=kw.get('aros', 24), radius=1.0)
    elif tipo == 'ico':
        bmesh.ops.create_icosphere(bm, subdivisions=kw.get('sub', 3), radius=1.0)
    elif tipo == 'circulo':
        bmesh.ops.create_circle(bm, cap_ends=True, segments=kw.get('seg', 64), radius=1.0)
    elif tipo == 'toro':
        R, r = kw.get('R', 1.0), kw.get('r', 0.1)
        nu, nv = kw.get('seg', 96), kw.get('seg2', 16)
        vs = []
        for i in range(nu):
            a = 2 * math.pi * i / nu
            for j in range(nv):
                b = 2 * math.pi * j / nv
                vs.append(bm.verts.new(((R + r * math.cos(b)) * math.cos(a), (R + r * math.cos(b)) * math.sin(a), r * math.sin(b))))
        for i in range(nu):
            for j in range(nv):
                bm.faces.new((vs[i * nv + j], vs[((i + 1) % nu) * nv + j], vs[((i + 1) % nu) * nv + (j + 1) % nv], vs[i * nv + (j + 1) % nv]))
    else:
        raise ValueError(tipo)
    uv = bm.loops.layers.uv.verify()
    if tipo in ('plano', 'rejilla'):
        for f in bm.faces:
            for l in f.loops:
                l[uv].uv = (l.vert.co.x + 0.5, l.vert.co.y + 0.5)
    o = de_bmesh(nombre, bm, col, suave=suave and tipo not in ('cubo', 'plano', 'rejilla'))
    o.location, o.rotation_euler, o.scale = loc, rot, escala
    return o


def caja(nombre, tam, loc=(0, 0, 0), rot=(0, 0, 0), bisel_r=0.0, seg=3, col=None):
    """Un bloque de `tam`=(x, y, z) con las aristas biseladas (la luz se agarra a los bordes)."""
    o = prim('cubo', nombre, loc=loc, rot=rot, escala=tam, col=col)
    aplica_escala(o)
    if bisel_r > 0:
        bisel(o, bisel_r, seg)
    return o


def aplica_escala(o):
    me = o.data
    mat = Matrix.Diagonal((*o.scale, 1.0))
    me.transform(mat)
    o.scale = (1, 1, 1)
    me.update()
    return o


def bisel(o, ancho=0.01, seg=3, angulo=35.0):
    m = o.modifiers.new("Bisel", 'BEVEL')
    m.width = ancho
    m.segments = seg
    m.limit_method = 'ANGLE'
    m.angle_limit = math.radians(angulo)
    try:
        m.harden_normals = True
    except Exception:
        pass
    suaviza(o, 40.0)
    return m


def subdiv(o, niveles=2):
    m = o.modifiers.new("Sub", 'SUBSURF')
    m.levels = niveles
    m.render_levels = niveles
    return m


def pon_mat(o, mat):
    if hasattr(o.data, "materials"):
        o.data.materials.clear()
        o.data.materials.append(mat)
    return o


def emparenta(hijo, padre):
    hijo.parent = padre
    return hijo


def vacio(nombre, loc=(0, 0, 0), col=None):
    e = bpy.data.objects.new(nombre, None)
    e.empty_display_size = 0.2
    enlaza(e, col)
    e.location = loc
    return e


def tubo(nombre, puntos, radio=0.02, res=12, col=None, bisel_res=6, cierra=False):
    """Un cable: curva Bézier suave por `puntos` [(x,y,z),…] con sección redonda de `radio`."""
    cu = bpy.data.curves.new(nombre, 'CURVE')
    cu.dimensions = '3D'
    cu.resolution_u = res
    cu.bevel_depth = radio
    cu.bevel_resolution = bisel_res
    cu.use_fill_caps = True
    sp = cu.splines.new('BEZIER')
    sp.bezier_points.add(len(puntos) - 1)
    for bp, p in zip(sp.bezier_points, puntos):
        bp.co = p
        bp.handle_left_type = bp.handle_right_type = 'AUTO'
    sp.use_cyclic_u = cierra
    o = bpy.data.objects.new(nombre, cu)
    enlaza(o, col)
    return o

# ───────────────────────────── animación ─────────────────────────────


def fcurvas(idblock):
    ad = idblock.animation_data
    if not ad or not ad.action:
        return []
    act = ad.action
    if hasattr(act, 'fcurves') and len(getattr(act, 'fcurves', [])):
        return list(act.fcurves)
    out = []
    try:
        for layer in act.layers:
            for strip in layer.strips:
                for cb in strip.channelbags:
                    out.extend(cb.fcurves)
    except Exception:
        pass
    return out


def clave(o, ruta, pares, indice=None, interp='BEZIER', suav='AUTO'):
    """pares: [(fotograma, valor), …]. `valor` es un número (con `indice` si el canal es un vector) o una tupla."""
    for f, v in pares:
        if indice is None:
            setattr(o, ruta, v)
            o.keyframe_insert(ruta, frame=f)
        else:
            getattr(o, ruta)[indice] = v
            o.keyframe_insert(ruta, index=indice, frame=f)
    for fc in fcurvas(o):
        if fc.data_path == ruta and (indice is None or fc.array_index == indice):
            for kp in fc.keyframe_points:
                kp.interpolation = interp
                kp.easing = suav
                if interp == 'BEZIER':
                    kp.handle_left_type = kp.handle_right_type = 'AUTO_CLAMPED'


def interp(o, interp_='BEZIER', suav='AUTO', ruta=None):
    for fc in fcurvas(o):
        if ruta and fc.data_path != ruta:
            continue
        for kp in fc.keyframe_points:
            kp.interpolation = interp_
            kp.easing = suav


def visible_desde(o, f, hijos=True):
    """El objeto no existe (ni en render ni en reflejos) hasta el fotograma f."""
    objs = [o] + (list(o.children_recursive) if hijos else [])
    for x in objs:
        x.hide_render = True
        x.keyframe_insert("hide_render", frame=max(0, f - 1))
        x.hide_render = False
        x.keyframe_insert("hide_render", frame=f)
        for fc in fcurvas(x):
            if fc.data_path == "hide_render":
                for kp in fc.keyframe_points:
                    kp.interpolation = 'CONSTANT'


def temblor(o, amp=0.004, rot_amp=0.0015, escala=14.0, semilla=0):
    """Pulso de cámara al hombro (ruido en las curvas). Poca cosa: se tiene que sentir, no ver."""
    sc = bpy.context.scene
    hay = {(fc.data_path, fc.array_index) for fc in fcurvas(o)}
    for ruta, a in (('location', amp), ('rotation_euler', rot_amp)):
        if a <= 0:
            continue
        for i in range(3):
            if (ruta, i) not in hay:
                o.keyframe_insert(ruta, index=i, frame=sc.frame_start)
    for fc in fcurvas(o):
        if fc.data_path not in ('location', 'rotation_euler'):
            continue
        a = amp if fc.data_path == 'location' else rot_amp
        if a <= 0:
            continue
        m = fc.modifiers.new('NOISE')
        m.scale = escala
        m.strength = a
        m.phase = semilla * 13.7 + fc.array_index * 5.1 + (0 if fc.data_path == 'location' else 50)


def mira(o, objetivo):
    t = Vector(objetivo) if not hasattr(objetivo, 'location') else objetivo.matrix_world.translation
    d = t - o.location
    o.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()


def sigue(o, objetivo):
    c = o.constraints.new('TRACK_TO')
    c.target = objetivo
    c.track_axis = 'TRACK_NEGATIVE_Z'
    c.up_axis = 'UP_Y'
    return c

# ───────────────────────────── cámara y luces ─────────────────────────────


def camara(nombre="Cam", loc=(0, -5, 1), objetivo=None, lente=50, fstop=None, foco=None, sensor=36.0, recorte=(0.005, 400)):
    cd = bpy.data.cameras.new(nombre)
    cd.lens = lente
    cd.sensor_width = sensor
    cd.clip_start, cd.clip_end = recorte
    c = bpy.data.objects.new(nombre, cd)
    enlaza(c)
    c.location = loc
    if objetivo is not None:
        mira(c, objetivo)
    if fstop:
        cd.dof.use_dof = True
        cd.dof.aperture_fstop = fstop
        cd.dof.aperture_blades = 7
        if hasattr(foco, 'location'):
            cd.dof.focus_object = foco
        elif foco is not None:
            cd.dof.focus_distance = foco
    bpy.context.scene.camera = c
    return c


def camara_viaje(nombre, paradas, lente=50, fstop=1.2, sensor=36.0, tiembla=0.003, suav='AUTO'):
    """Una cámara que viaja: `paradas` = [(fotograma, posición, punto_que_mira[, lente[, punto_de_foco]]), …].
    Crea la cámara, un vacío al que mira y otro en el que enfoca (si no se da, enfoca donde mira), con curvas suaves.
    Devuelve (cam, vacío_mira, vacío_foco)."""
    f0, p0, m0 = paradas[0][0], paradas[0][1], paradas[0][2]
    obj_mira = vacio(nombre + "_mira", m0)
    obj_foco = vacio(nombre + "_foco", paradas[0][4] if len(paradas[0]) > 4 and paradas[0][4] is not None else m0)
    cam = camara(nombre, loc=p0, lente=lente, fstop=fstop, foco=obj_foco, sensor=sensor)
    sigue(cam, obj_mira)
    clave(cam, "location", [(p[0], p[1]) for p in paradas], suav=suav)
    clave(obj_mira, "location", [(p[0], p[2]) for p in paradas], suav=suav)
    clave(obj_foco, "location", [(p[0], (p[4] if len(p) > 4 and p[4] is not None else p[2])) for p in paradas], suav=suav)
    if any(len(p) > 3 and p[3] for p in paradas):
        clave(cam.data, "lens", [(p[0], (p[3] if len(p) > 3 and p[3] else lente)) for p in paradas], suav=suav)
    if tiembla:
        temblor(cam, amp=tiembla, rot_amp=0.0)
    return cam, obj_mira, obj_foco


def cortes(lista):
    """lista: [(fotograma, cámara), …] → marcadores que cambian de cámara dentro del plano."""
    sc = bpy.context.scene
    for f, cam in lista:
        mk = sc.timeline_markers.new(f"corte_{f}_{cam.name}", frame=f)
        mk.camera = cam
    sc.camera = lista[0][1]


def luz(tipo='AREA', nombre='L', loc=(0, 0, 3), rot=(0, 0, 0), energia=100.0, color=(1, 1, 1), tam=1.0, tam_y=None,
        cono=45.0, mezcla=0.3, blando=0.05, objetivo=None, volumen=1.0, sombra=True):
    ld = bpy.data.lights.new(nombre, tipo)
    ld.energy = energia
    ld.color = color
    try:
        ld.volume_factor = volumen
        ld.use_shadow = sombra
    except Exception:
        pass
    if tipo == 'AREA':
        ld.shape = 'RECTANGLE' if tam_y else 'SQUARE'
        ld.size = tam
        if tam_y:
            ld.size_y = tam_y
    elif tipo == 'SPOT':
        ld.spot_size = math.radians(cono)
        ld.spot_blend = mezcla
        ld.shadow_soft_size = blando
    elif tipo == 'POINT':
        ld.shadow_soft_size = blando
    elif tipo == 'SUN':
        ld.angle = math.radians(tam)
    o = bpy.data.objects.new(nombre, ld)
    enlaza(o)
    o.location = loc
    o.rotation_euler = rot
    if objetivo is not None:
        mira(o, objetivo)
    return o

# ───────────────────────────── materiales ─────────────────────────────


class NB:
    """Constructor mínimo de materiales con nodos: NB("nombre").pon('Roughness', 0.4) …"""

    def __init__(self, nombre):
        self.mat = bpy.data.materials.new(nombre)
        try:
            self.mat.use_nodes = True
        except Exception:
            pass
        self.nt = self.mat.node_tree
        self.bsdf = next((n for n in self.nt.nodes if n.type == 'BSDF_PRINCIPLED'), None)
        self.out = next((n for n in self.nt.nodes if n.type == 'OUTPUT_MATERIAL'), None)
        if self.bsdf is None:
            for n in list(self.nt.nodes):
                self.nt.nodes.remove(n)
            self.out = self.nt.nodes.new('ShaderNodeOutputMaterial')
            self.bsdf = self.nt.nodes.new('ShaderNodeBsdfPrincipled')
            self.nt.links.new(self.bsdf.outputs[0], self.out.inputs['Surface'])
        self._coord = None

    def n(self, tipo, **props):
        nd = self.nt.nodes.new(tipo)
        for k, v in props.items():
            setattr(nd, k, v)
        return nd

    def une(self, a, b):
        self.nt.links.new(a, b)
        return self

    def pon(self, entrada, valor, nodo=None):
        """Pone un valor o conecta una salida a una entrada del Principled (o del nodo que se diga)."""
        nodo = nodo or self.bsdf
        sock = nodo.inputs[entrada]
        if hasattr(valor, 'links') or isinstance(valor, bpy.types.NodeSocket):
            self.nt.links.new(valor, sock)
        else:
            if isinstance(valor, (tuple, list)) and len(valor) == 3 and hasattr(sock.default_value, '__len__') and len(sock.default_value) == 4:
                valor = (*valor, 1.0)
            sock.default_value = valor
        return self

    def coord(self, cual='Object'):
        if self._coord is None:
            self._coord = self.n('ShaderNodeTexCoord')
        return self._coord.outputs[cual]

    def ruido(self, escala=5.0, detalle=4.0, rugos=0.55, coord='Object', distor=0.0):
        nz = self.n('ShaderNodeTexNoise')
        nz.inputs['Scale'].default_value = escala
        nz.inputs['Detail'].default_value = detalle
        nz.inputs['Roughness'].default_value = rugos
        nz.inputs['Distortion'].default_value = distor
        self.une(self.coord(coord), nz.inputs['Vector'])
        return nz

    def rango(self, valor, de=(0, 1), a=(0, 1)):
        mr = self.n('ShaderNodeMapRange')
        self.une(valor, mr.inputs['Value'])
        mr.inputs['From Min'].default_value, mr.inputs['From Max'].default_value = de
        mr.inputs['To Min'].default_value, mr.inputs['To Max'].default_value = a
        return mr.outputs['Result']

    def rampa(self, valor, paradas):
        """paradas: [(pos, (r,g,b)), …]"""
        cr = self.n('ShaderNodeValToRGB')
        el = cr.color_ramp.elements
        while len(el) < len(paradas):
            el.new(0.5)
        for e, (pos, col) in zip(el, paradas):
            e.position = pos
            e.color = (*col, 1.0) if len(col) == 3 else col
        self.une(valor, cr.inputs['Fac'])
        return cr.outputs['Color']

    def mezcla(self, a, b, fac=0.5, modo='MIX'):
        mx = self.n('ShaderNodeMix')
        mx.data_type = 'RGBA'
        mx.blend_type = modo
        for sock, v in ((mx.inputs[0], fac), (mx.inputs[6], a), (mx.inputs[7], b)):
            if isinstance(v, bpy.types.NodeSocket):
                self.une(v, sock)
            elif isinstance(v, (tuple, list)):
                sock.default_value = (*v, 1.0) if len(v) == 3 else v
            else:
                sock.default_value = v
        return mx.outputs[2]

    def relieve(self, altura, fuerza=0.2, distancia=0.01):
        bp = self.n('ShaderNodeBump')
        bp.inputs['Strength'].default_value = fuerza
        bp.inputs['Distance'].default_value = distancia
        self.une(altura, bp.inputs['Height'])
        self.une(bp.outputs['Normal'], self.bsdf.inputs['Normal'])
        return self


def mat_simple(nombre, color=(0.5, 0.5, 0.5), rugos=0.5, metal=0.0, barniz=0.0, emite=None, fuerza=0.0):
    b = NB(nombre)
    b.pon('Base Color', color).pon('Roughness', rugos).pon('Metallic', metal)
    if barniz:
        b.pon('Coat Weight', barniz)
    if emite:
        b.pon('Emission Color', emite).pon('Emission Strength', fuerza)
    return b.mat


def mat_emision(nombre, color=(1, 0.84, 0.04), fuerza=3.0):
    """Luz propia. Fuerzas bajas (1-6): un práctico se lee como una fuente con color, nunca como una barra blanca."""
    b = NB(nombre)
    b.pon('Base Color', (0.0, 0.0, 0.0)).pon('Roughness', 0.4)
    b.pon('Emission Color', color).pon('Emission Strength', fuerza)
    return b.mat


def mat_letra(nombre="letra", color=None, luz=0.85, rugos=0.5):
    """El material de las letras con cuerpo: metacrilato que se lee SIEMPRE (una pizca de luz propia) y aun así recibe
    la luz y las sombras de la escena. El color de texto del vídeo por defecto; para la palabra clave usa mat_letra_clave()."""
    color = color or PAL["texto"]
    b = NB(nombre)
    b.pon('Base Color', color).pon('Roughness', rugos)
    b.pon('Emission Color', color).pon('Emission Strength', luz)
    return b.mat


def mat_letra_clave(nombre="letra_clave", color=None, luz=2.2):
    """La palabra clave: el color de acento del vídeo, encendido (tiñe la superficie a su alrededor)."""
    return mat_letra(nombre, color or PAL["acento"], luz, 0.4)


def mat_plastico(nombre, color=(0.02, 0.022, 0.026), rugos=(0.32, 0.5), escala=40.0, relieve=0.03):
    """Plástico ABS con el desgaste de las manos: rugosidad con ruido y un grano fino."""
    b = NB(nombre)
    nz = b.ruido(escala, 3.0, 0.6)
    b.pon('Base Color', color)
    b.pon('Roughness', b.rango(nz.outputs['Fac'], (0.3, 0.7), rugos))
    fino = b.ruido(escala * 30, 2.0, 0.5)
    b.relieve(fino.outputs['Fac'], relieve, 0.002)
    return b.mat


def mat_metal(nombre, color=(0.55, 0.56, 0.58), rugos=(0.18, 0.4), escala=30.0, cepillado=0.0):
    b = NB(nombre)
    nz = b.ruido(escala, 4.0, 0.6)
    b.pon('Base Color', color).pon('Metallic', 1.0)
    b.pon('Roughness', b.rango(nz.outputs['Fac'], (0.3, 0.7), rugos))
    if cepillado:
        mp = b.n('ShaderNodeMapping')
        mp.inputs['Scale'].default_value = (1.0, 220.0, 1.0)
        b.une(b.coord('Object'), mp.inputs['Vector'])
        rz = b.n('ShaderNodeTexNoise')
        rz.inputs['Scale'].default_value = 6.0
        b.une(mp.outputs['Vector'], rz.inputs['Vector'])
        b.relieve(rz.outputs['Fac'], cepillado, 0.002)
    return b.mat


def mat_goma(nombre, color=(0.012, 0.012, 0.014), rugos=0.7):
    b = NB(nombre)
    nz = b.ruido(60.0, 2.0, 0.5)
    b.pon('Base Color', color).pon('Roughness', rugos)
    b.relieve(nz.outputs['Fac'], 0.05, 0.002)
    return b.mat


def mat_vidrio(nombre, tinte=(0.9, 0.95, 1.0), rugos=0.02, ior=1.45):
    b = NB(nombre)
    b.pon('Base Color', tinte).pon('Roughness', rugos).pon('IOR', ior).pon('Transmission Weight', 1.0)
    try:
        b.mat.use_raytrace_refraction = True
    except Exception:
        pass
    return b.mat


def mat_mesa(nombre="Mesa", color=(0.012, 0.014, 0.018), color2=(0.03, 0.034, 0.042), rugos=(0.22, 0.55), escala=1.0):
    """El tablero del escritorio: laminado oscuro con el uso encima (huellas, roces, polvo). Se ve en macro: el
    detalle está en la rugosidad, que es lo que rompe los reflejos de las pantallas."""
    b = NB(nombre)
    grande = b.ruido(0.6 * escala, 5.0, 0.6, distor=0.4)
    medio = b.ruido(7.0 * escala, 6.0, 0.65)
    fino = b.ruido(160.0 * escala, 3.0, 0.5)
    b.pon('Base Color', b.rampa(grande.outputs['Fac'], [(0.3, color), (0.75, color2)]))
    r1 = b.rango(medio.outputs['Fac'], (0.32, 0.72), rugos)
    mp = b.n('ShaderNodeMapping')
    mp.inputs['Scale'].default_value = (1.0, 60.0, 1.0)
    mp.inputs['Rotation'].default_value = (0, 0, 0.5)
    b.une(b.coord('Object'), mp.inputs['Vector'])
    ray = b.n('ShaderNodeTexNoise')
    ray.inputs['Scale'].default_value = 9.0 * escala
    ray.inputs['Detail'].default_value = 2.0
    b.une(mp.outputs['Vector'], ray.inputs['Vector'])
    rayas = b.rango(ray.outputs['Fac'], (0.66, 0.72), (0.0, 0.12))
    suma = b.n('ShaderNodeMath')
    suma.operation = 'ADD'
    suma.use_clamp = True
    b.une(r1, suma.inputs[0]).une(rayas, suma.inputs[1])
    b.pon('Roughness', suma.outputs[0])
    b.pon('Specular IOR Level', 0.5)
    b.relieve(fino.outputs['Fac'], 0.04, 0.002)
    return b.mat


def _imagen(ruta):
    return bpy.data.images.load(ruta, check_existing=True)


def mat_imagen(nombre, ruta, rugos=0.6, emision=0.0, barniz=0.0, extension='CLIP', alfa=False):
    """Una imagen como color (papel impreso, foto, etiqueta). Con `emision`, además da luz (una pantalla)."""
    b = NB(nombre)
    tex = b.n('ShaderNodeTexImage')
    tex.image = _imagen(ruta)
    tex.extension = extension
    b.une(b.coord('UV'), tex.inputs['Vector'])
    b.pon('Base Color', tex.outputs['Color']).pon('Roughness', rugos)
    if emision:
        b.pon('Emission Color', tex.outputs['Color']).pon('Emission Strength', emision)
    if barniz:
        b.pon('Coat Weight', barniz)
    if alfa:
        b.pon('Alpha', tex.outputs['Alpha'])
        try:
            b.mat.surface_render_method = 'DITHERED'
        except Exception:
            pass
    return b.mat, tex


def mat_papel(nombre, ruta=None, color=(0.78, 0.8, 0.82), rugos=0.78, fibra=0.04):
    """Papel de oficina: mate, con fibra. Con `ruta`, lleva impresa esa imagen (texturas.py la pinta)."""
    b = NB(nombre)
    tex = None
    if ruta:
        tex = b.n('ShaderNodeTexImage')
        tex.image = _imagen(ruta)
        tex.extension = 'EXTEND'
        b.une(b.coord('UV'), tex.inputs['Vector'])
        b.pon('Base Color', tex.outputs['Color'])
    else:
        b.pon('Base Color', color)
    b.pon('Roughness', rugos)
    try:
        b.pon('Sheen Weight', 0.15)
    except Exception:
        pass
    fib = b.ruido(380.0, 3.0, 0.6)
    onda = b.ruido(3.0, 2.0, 0.5)
    suma = b.mezcla(fib.outputs['Fac'], onda.outputs['Fac'], 0.35)
    b.relieve(suma, fibra, 0.003)
    return b.mat, tex


def mat_pantalla(nombre, ruta=None, fuerza=1.6, video=False, fotogramas=0, desfase=0, trama=0.0, rugos=0.12):
    """Una pantalla encendida: la imagen (o el vídeo) EMITE luz y encima hay un cristal que refleja la habitación.
    `video=True`: `ruta` es un mp4 (`fotogramas` = cuántos tiene; `desfase` = en qué fotograma del vídeo empieza).
    `trama` > 0 dibuja la rejilla de subpíxeles (para los macros pegados al cristal).
    Devuelve (material, nodo_de_imagen): para un vídeo, usa `fotograma_video(tex, f)` en cada fotograma del render."""
    b = NB(nombre)
    b.pon('Base Color', (0.0, 0.0, 0.0)).pon('Roughness', rugos).pon('Coat Weight', 0.6)
    try:
        b.pon('Coat Roughness', 0.05)
    except Exception:
        pass
    tex = None
    if ruta:
        tex = b.n('ShaderNodeTexImage')
        img = _imagen(ruta)
        tex.image = img
        tex.extension = 'EXTEND'
        if video:
            img.source = 'MOVIE'
            tex.image_user.frame_duration = max(1, int(fotogramas) or 1)
            tex.image_user.frame_start = 1
            tex.image_user.frame_offset = int(desfase)
            tex.image_user.use_auto_refresh = True
            tex.image_user.use_cyclic = False
        b.une(b.coord('UV'), tex.inputs['Vector'])
        color = tex.outputs['Color']
        if trama > 0:
            ola = b.n('ShaderNodeTexWave')
            ola.wave_type = 'BANDS'
            ola.bands_direction = 'X'
            ola.inputs['Scale'].default_value = trama
            b.une(b.coord('UV'), ola.inputs['Vector'])
            color = b.mezcla(color, b.rango(ola.outputs['Fac'], (0.0, 1.0), (0.35, 1.0)), 1.0, 'MULTIPLY')
        b.pon('Emission Color', color)
    else:
        b.pon('Emission Color', PAL["fria"])
    b.pon('Emission Strength', fuerza)
    return b.mat, tex


def fotograma_video(tex, f_video):
    """Fija qué fotograma del vídeo enseña una pantalla (llámalo desde `por_fotograma` de termina())."""
    iu = tex.image_user
    iu.frame_start = bpy.context.scene.frame_current
    iu.frame_offset = max(0, int(f_video) - 1)
    iu.frame_current = bpy.context.scene.frame_current


def mat_volumen(nombre='Bruma', densidad=0.02, color=(0.7, 0.8, 0.9), anisotropia=0.35, ruido_escala=None, contraste=(0.4, 0.7)):
    """Bruma fina y localizada (un haz, una nube baja de polvo). Nunca una sopa que levante los negros."""
    m = bpy.data.materials.new(nombre)
    try:
        m.use_nodes = True
    except Exception:
        pass
    nt = m.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    vp = nt.nodes.new('ShaderNodeVolumePrincipled')
    vp.inputs['Color'].default_value = (*color, 1)
    vp.inputs['Anisotropy'].default_value = anisotropia
    if ruido_escala:
        tc = nt.nodes.new('ShaderNodeTexCoord')
        nz = nt.nodes.new('ShaderNodeTexNoise')
        nz.inputs['Scale'].default_value = ruido_escala
        nz.inputs['Detail'].default_value = 6
        nt.links.new(tc.outputs['Object'], nz.inputs['Vector'])
        mr = nt.nodes.new('ShaderNodeMapRange')
        mr.inputs['From Min'].default_value, mr.inputs['From Max'].default_value = contraste
        mr.inputs['To Min'].default_value, mr.inputs['To Max'].default_value = 0.0, densidad
        nt.links.new(nz.outputs['Fac'], mr.inputs['Value'])
        nt.links.new(mr.outputs['Result'], vp.inputs['Density'])
    else:
        vp.inputs['Density'].default_value = densidad
    nt.links.new(vp.outputs['Volume'], out.inputs['Volume'])
    return m


def bruma(nombre, loc, tam, mat):
    o = prim('cubo', nombre, loc=loc, escala=tam, suave=False)
    pon_mat(o, mat)
    return o

# ───────────────────────────── texto ─────────────────────────────

_FUENTES = {}


def fuente(archivo):
    """La tipografía cargada, o None si el archivo no está en <PROYECTO>/fuentes/ (se avisa una vez y el texto sale con
    la letra de serie de Blender: vale para probar, no para entregar)."""
    if archivo not in _FUENTES:
        ruta = os.path.join(FUENTES, archivo) if archivo else ""
        if ruta and os.path.exists(ruta):
            _FUENTES[archivo] = bpy.data.fonts.load(ruta)
        else:
            print(f"[aviso] falta la tipografía {archivo or '(ninguna: rellena tresd/mundo.json, fuentes)'} en fuentes/: "
                  "uso la de serie de Blender")
            _FUENTES[archivo] = None
    return _FUENTES[archivo]


def texto(cadena, nombre=None, archivo=None, tam=1.0, fondo=0.06, bisel_r=0.006, mat=None, loc=(0, 0, 0), rot=(0, 0, 0),
          alinea='CENTER', alinea_y='BOTTOM_BASELINE', espaciado=1.0, interlinea=1.0, col=None, malla_=False):
    """Letras con cuerpo. Por defecto están TUMBADAS sobre la mesa leyéndose desde -Y (como impresas en el tablero);
    con rot=(math.radians(90), 0, 0) quedan DE PIE mirando a -Y. `fondo` es el grosor (extrusión) y `bisel_r` el canto.
    `archivo`: una de las fuentes de PROY/fuentes (por defecto, la titular del vídeo en negrita: `letra("titular", 700)`)."""
    cu = bpy.data.curves.new(nombre or ("T_" + cadena[:12]), 'FONT')
    cu.body = cadena
    _tipografia = fuente(archivo or letra("titular", 700))
    if _tipografia is not None:
        cu.font = _tipografia
    cu.size = tam
    cu.extrude = fondo / 2.0
    cu.bevel_depth = bisel_r
    cu.bevel_resolution = 2
    cu.align_x = alinea
    cu.align_y = alinea_y
    cu.space_character = espaciado
    cu.space_line = interlinea
    cu.resolution_u = 6
    o = bpy.data.objects.new(nombre or ("T_" + cadena[:12]), cu)
    enlaza(o, col)
    o.location, o.rotation_euler = loc, rot
    if mat:
        cu.materials.append(mat)
    if malla_:
        o = a_malla(o)
    return o


def a_malla(o):
    """Convierte un texto o una curva en malla (para biselarla, partirla o pesarla)."""
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(o.evaluated_get(dg))
    nuevo = bpy.data.objects.new(o.name + "_m", me)
    for c in o.users_collection:
        c.objects.link(nuevo)
    nuevo.matrix_world = o.matrix_world.copy()
    for m in o.data.materials:
        me.materials.append(m)
    bpy.data.objects.remove(o, do_unlink=True)
    return nuevo


def ancho(o):
    """Anchura real (X local) de un texto ya creado."""
    bpy.context.view_layer.update()
    return o.dimensions.x


def palabras(frase, tiempos=None, ini=1, tam=1.0, archivo=None, mat=None, mat_clave=None, loc=(0, 0, 0), rot=(0, 0, 0),
             fondo=0.06, bisel_r=0.006, hueco=0.26, interlinea=1.12, alinea='CENTER', entrada='sube', dur=7, padre=None,
             base='abajo'):
    """Una frase que ENTRA PALABRA A PALABRA con la voz, hecha de letras con cuerpo.

    `frase`: «Lo del correo / era *verdad*» ( / parte el renglón, *así* la palabra clave, que lleva `mat_clave`).
    `base`: 'abajo' = el ÚLTIMO renglón apoya su línea base en el origen y los demás se apilan encima (letras de pie
    sobre la mesa); 'centro' = el bloque centrado en el origen (letras tumbadas o en una pantalla).
    `tiempos`: segundos (desde el principio del plano) en que se dice cada palabra, en orden; None = todas desde el principio.
    `entrada`: 'sube' (de pie: emerge de la mesa), 'aflora' (tumbada: aflora del tablero), 'cae' (cae desde arriba y
    asienta), 'gira' (se levanta sobre su base) o 'luz' (crece desde plana).
    Devuelve (padre, [objetos de palabra]). El padre es un vacío en `loc` con `rot`: muévelo o anímalo entero."""
    raiz = padre or vacio("frase", loc)
    if padre is None:
        raiz.rotation_euler = rot
    renglones = [r.strip().split() for r in frase.split("/")]
    objs, k = [], 0
    n_reng = len(renglones)
    for i, reng in enumerate(renglones):
        piezas, x = [], 0.0
        for pal in reng:
            clave_ = pal.startswith("*") and pal.rstrip(".,;:!?»").endswith("*")
            limpia = pal.replace("*", "")
            o = texto(limpia, nombre=f"pal_{k:02d}", archivo=archivo, tam=tam, fondo=fondo, bisel_r=bisel_r,
                      mat=(mat_clave if clave_ and mat_clave else mat), alinea='LEFT')
            w = ancho(o)
            piezas.append((o, x, w))
            x += w + hueco * tam
            k += 1
        total = x - hueco * tam
        x0 = {'CENTER': -total / 2.0, 'LEFT': 0.0, 'RIGHT': -total}[alinea]
        if base == 'abajo':
            y = (n_reng - 1 - i) * tam * interlinea
        else:
            y = -(i - (n_reng - 1) / 2.0) * tam * interlinea - tam * 0.36
        for o, px, w in piezas:
            o.parent = raiz
            o.location = (x0 + px, y, 0.0)
            objs.append(o)
    if tiempos:
        for j, o in enumerate(objs):
            t = tiempos[min(j, len(tiempos) - 1)]
            entra(o, seg(t, ini), entrada, dur)
    return raiz, objs


def entra(o, f, modo='sube', dur=7):
    """Hace que `o` no exista hasta el fotograma f y entre entonces con peso (asienta, no rebota como goma)."""
    f = int(round(f))
    visible_desde(o, f, hijos=False)
    x, y, z = o.location
    bpy.context.view_layer.update()
    alto = max(o.dimensions.y, 0.05)
    if modo == 'sube':            # letras de pie: emergen del tablero (suben por su eje Y local)
        clave(o, "location", [(f, (x, y - 1.25 * alto, z)), (f + dur, (x, y, z))], suav='EASE_OUT')
        interp(o, 'BACK', 'EASE_OUT', 'location')
    elif modo == 'aflora':        # letras tumbadas: afloran del tablero (suben por su eje Z local)
        fondo_ = max(o.dimensions.z, 0.02)
        clave(o, "location", [(f, (x, y, z - 1.3 * fondo_)), (f + dur, (x, y, z))], suav='EASE_OUT')
        interp(o, 'BACK', 'EASE_OUT', 'location')
    elif modo == 'cae':           # letras de pie: caen desde arriba y asientan
        clave(o, "location", [(f, (x, y + 4.0 * alto, z)), (f + dur, (x, y, z))])
        interp(o, 'BOUNCE', 'EASE_OUT', 'location')
    elif modo == 'gira':
        rx, ry, rz = o.rotation_euler
        clave(o, "rotation_euler", [(f, (rx - math.radians(88), ry, rz)), (f + dur, (rx, ry, rz))])
        interp(o, 'BACK', 'EASE_OUT', 'rotation_euler')
    elif modo == 'luz':
        clave(o, "scale", [(f, (1, 1, 0.02)), (f + max(2, dur // 2), (1, 1, 1))], suav='EASE_OUT')

# ───────────────────────────── piezas hechas ─────────────────────────────


def hoja(nombre, ancho_, alto, imagen=None, loc=(0, 0, 0.002), rot_z=0.0, rizo=0.012, seg=24, grosor=0.0012, mat=None):
    """Una hoja de papel sobre la mesa (ancho_ x alto, en unidades), con un rizo leve en una esquina y la imagen impresa.
    El origen está en el centro de la hoja. Devuelve el objeto."""
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=seg, y_segments=seg, size=0.5)
    uv = bm.loops.layers.uv.verify()
    rnd = random.Random(__import__('zlib').crc32(str(nombre).encode('utf-8')) & 0xffff)   # estable entre ejecuciones (hash() no lo es): un render reanudado no da saltos
    ex, ey = rnd.choice([(1, 1), (-1, 1), (1, -1), (-1, -1)])
    for v in bm.verts:
        u, w = v.co.x + 0.5, v.co.y + 0.5
        d = max(0.0, (v.co.x * ex + v.co.y * ey) - 0.35) / 0.65
        v.co.z = rizo * (d ** 2.2) * 6.0 + 0.0015 * math.sin(u * 5.1 + 1.3) * math.sin(w * 3.7)
        v.co.x *= ancho_
        v.co.y *= alto
    for f in bm.faces:
        for l in f.loops:
            l[uv].uv = (l.vert.co.x / ancho_ + 0.5, l.vert.co.y / alto + 0.5)
    o = de_bmesh(nombre, bm)
    sol = o.modifiers.new("Grosor", 'SOLIDIFY')
    sol.thickness = grosor
    sol.offset = 1.0
    o.location = loc
    o.rotation_euler = (0, 0, rot_z)
    if mat is None:
        mat, _ = mat_papel("papel_" + nombre, imagen)
    pon_mat(o, mat)
    return o


def pantalla(nombre, ancho_, alto, loc=(0, 0, 1), rot=(math.radians(90), 0, 0), mat=None, marco=0.02, fondo=0.02,
             mat_marco=None):
    """Un panel con marco: el cristal mide ancho_ x alto y mira a -Y con la rotación por defecto.
    Devuelve (raíz, cristal). El cristal lleva UV 0-1 para la imagen o el vídeo de `mat_pantalla`."""
    raiz = vacio(nombre, loc)
    raiz.rotation_euler = rot
    cristal = prim('plano', nombre + "_cristal", escala=(ancho_, alto, 1))
    cristal.parent = raiz
    cristal.location = (0, 0, 0.0008)
    if mat:
        pon_mat(cristal, mat)
    cuerpo = caja(nombre + "_marco", (ancho_ + 2 * marco, alto + 2 * marco, fondo), loc=(0, 0, -fondo / 2.0), bisel_r=min(marco, fondo) * 0.3)
    cuerpo.parent = raiz
    pon_mat(cuerpo, mat_marco or mat_plastico(nombre + "_plast", (0.008, 0.009, 0.011), (0.3, 0.45)))
    return raiz, cristal


def motas(nombre="motas", n=260, caja_=((-6, -4, 0.05), (6, 4, 3.0)), radio=(0.0015, 0.005), semilla=7, fuerza=0.0,
          color=(0.9, 0.85, 0.75)):
    """Polvo en el aire: pocas motas, diminutas, casi todas fuera de foco, que solo se ven cuando cruzan un haz."""
    rnd = random.Random(semilla)
    bm = bmesh.new()
    (x0, y0, z0), (x1, y1, z1) = caja_
    for _ in range(n):
        r = rnd.uniform(*radio)
        m = Matrix.Translation((rnd.uniform(x0, x1), rnd.uniform(y0, y1), rnd.uniform(z0, z1))) @ Matrix.Scale(r, 4)
        bmesh.ops.create_icosphere(bm, subdivisions=1, radius=1.0, matrix=m)
    o = de_bmesh(nombre, bm)
    b = NB(nombre + "_mat")
    b.pon('Base Color', color).pon('Roughness', 0.9)
    if fuerza:
        b.pon('Emission Color', color).pon('Emission Strength', fuerza)
    pon_mat(o, b.mat)
    return o

# ───────────────────────────── texturas pintadas y encuadres ─────────────────────────────


def pinta(nombre, **datos):
    """Pide una textura 2D a tresd/pinta.py (Pillow, con el Python del sistema) y devuelve la ruta del PNG.
    `nombre` = "modulo.funcion" → tresd/pinta_<modulo>.py:funcion(**datos). Se guarda con la huella de los datos, así
    que pedir dos veces lo mismo no repinta. Si la función devuelve (imagen, datos), `pinta_datos(ruta)` lee esos datos."""
    import subprocess, tempfile
    tmp = tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8")
    json.dump(datos, tmp, ensure_ascii=False)
    tmp.close()
    entorno = {k: v for k, v in os.environ.items() if not k.upper().startswith("PYTHON")}
    entorno["PYTHONIOENCODING"] = "utf-8"
    r = subprocess.run([os.environ.get("PY_SISTEMA", "python"), os.path.join(TRESD, "pinta.py"), nombre, "@" + tmp.name],
                       capture_output=True, text=True, encoding="utf-8", errors="replace", env=entorno)
    os.unlink(tmp.name)
    if r.returncode != 0 or not r.stdout.strip():
        raise RuntimeError("pinta " + nombre + " falló: " + r.stderr[-1500:])
    return r.stdout.strip().splitlines()[-1]


def pinta_datos(ruta):
    """Los datos que una función de pinta devolvió junto a la imagen (cajas de cada renglón, medidas…), o {}."""
    lateral = os.path.splitext(ruta)[0] + ".json"
    if os.path.exists(lateral):
        with open(lateral, encoding="utf-8") as fh:
            return json.load(fh)
    return {}


def encuadre_exacto(plano_obj, lente=50.0, sensor=36.0, holgura=1.0):
    """Dónde hay que poner una cámara de esa `lente` para que un plano 16:9 (una pantalla, una foto) LLENE el cuadro
    justo, mirándolo de frente. Devuelve (posición, rotación_euler). Con `holgura` 1.1 queda un 10 % más lejos.
    Es la base de las transiciones «entrar en la pantalla» y «salir de la foto»: el último fotograma del 3D es la imagen."""
    bpy.context.view_layer.update()
    mw = plano_obj.matrix_world
    centro = mw.translation
    normal = (mw.to_3x3() @ Vector((0, 0, 1))).normalized()
    ancho_real = plano_obj.dimensions.x
    dist = (ancho_real / 2.0) / (sensor / (2.0 * lente)) * holgura
    return centro + normal * dist, mw.to_euler()

# ───────────────────────────── salida ─────────────────────────────


def _argv():
    a = sys.argv
    return a[a.index('--') + 1:] if '--' in a else []


def arg(nombre, defecto=None, tipo=str):
    a = _argv()
    if nombre in a:
        i = a.index(nombre)
        if i + 1 < len(a) and not a[i + 1].startswith('--'):
            return tipo(a[i + 1])
        return True
    return defecto


def termina(plano, por_fotograma=None):
    """Cierra un guion de plano: según los argumentos, saca fotogramas sueltos (tresd/pruebas) o la secuencia entera
    (tresd/renders/<plano>/####.png). `por_fotograma(f)` se llama antes de renderizar cada fotograma (vídeo en
    pantallas, texto que se teclea…)."""
    sc = bpy.context.scene
    muestras = arg('--muestras', None, int)
    if muestras:
        sc.eevee.taa_render_samples = muestras
    sc.render.resolution_percentage = arg('--pct', 100, int)
    if arg('--guarda'):
        os.makedirs(os.path.join(TRESD, 'blend'), exist_ok=True)
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(TRESD, 'blend', f'{plano}.blend'))
    isf = sc.render.image_settings

    def uno(f, ruta):
        sc.frame_set(int(f))
        if por_fotograma:
            por_fotograma(int(f))
        sc.render.filepath = ruta
        t0 = time.time()
        bpy.ops.render.render(write_still=True)
        return time.time() - t0

    stills = arg('--stills', None)
    if stills:
        os.makedirs(os.path.join(TRESD, 'pruebas'), exist_ok=True)
        marca = arg('--marca', '')
        isf.file_format = 'JPEG'
        isf.quality = 92
        for f in [int(x) for x in str(stills).split(',')]:
            ruta = os.path.join(TRESD, 'pruebas', f'{plano}{marca}_f{f:04d}.jpg')
            dt = uno(f, ruta)
            print(f'[still] {ruta}  {dt:.1f}s')
    if arg('--anim'):
        a = arg('--desde', sc.frame_start, int)
        b = arg('--hasta', sc.frame_end, int)
        paso = arg('--paso', 1, int)
        carpeta = arg('--carpeta', os.path.join(TRESD, 'renders', plano))
        if not os.path.isabs(carpeta):
            carpeta = os.path.join(TRESD, carpeta)
        os.makedirs(carpeta, exist_ok=True)
        ext = 'png'
        if arg('--jpg'):
            isf.file_format = 'JPEG'
            isf.quality = 88
            ext = 'jpg'
        else:
            isf.file_format = 'PNG'
        t0, hechos = time.time(), 0
        for f in range(a, b + 1, paso):
            ruta = os.path.join(carpeta, f'{f:04d}.{ext}')
            if os.path.exists(ruta) and not arg('--pisa'):
                continue
            uno(f, ruta)
            hechos += 1
            if hechos % 24 == 0:
                print(f'[anim] {plano} f{f}/{b}  {(time.time() - t0) / hechos:.2f}s/fotograma', flush=True)
        print(f'[anim] hecho {carpeta}  {hechos} fotogramas  {(time.time() - t0) / max(1, hechos):.2f}s/fotograma')
