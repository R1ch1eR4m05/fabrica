"""Blender para la fase 3D: comprueba si está, mira la gráfica y, con el sí del usuario, lo instala.

    "$PY" blender.py --comprobar     informe JSON: dónde está Blender (o que falta y cuánto pesa bajarlo), la gráfica y si llega
    "$PY" blender.py --instalar      baja la versión fijada de la web oficial, comprueba su huella y la deja lista
    "$PY" blender.py --medir <segundos por fotograma>     apunta lo que tarda ESTE ordenador (lo mide la primera prueba)
    "$PY" blender.py --perfil local-seguro|nube-ultra|normal    dónde se renderiza (muestras, memoria, codificador)
    "$PY" blender.py --probar-gpu    renderiza un fotograma EEVEE de prueba y dice si va por la GPU o cae al procesador
                                     (imprescindible en un servidor sin pantalla: RunPod, Vast.ai) y con qué backend

Blender se instala «portátil»: descomprimido en la carpeta propia de la skill (<carpeta de la skill>/herramientas/), sin
instalador, sin permisos de administrador y sin tocar un Blender que el usuario ya tenga. La versión está fijada
(la caja 3D está escrita y probada con ella: entre versiones cambia la interfaz de Python) y la descarga se comprueba
contra la huella SHA-256 publicada por blender.org.

ANTES de `--instalar` se pregunta al usuario: son unos 400 MB de descarga y 1,5 GB en disco. `--comprobar` no baja nada.

La gráfica: el mínimo es una NVIDIA RTX 4060 Ti o equivalente (8 GB de memoria gráfica). Con menos funciona más despacio
y con más riesgo de quedarse sin memoria; el informe lo dice y la decisión de seguir es del usuario.
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _base  # noqa: E402

V = _base.BLENDER_VERSION
URL = f"https://download.blender.org/release/Blender{_base.BLENDER_SERIE}/"
# huellas SHA-256 publicadas por blender.org para esta versión (blender-5.2.4.sha256)
PAQUETES = {
    ("windows", "x64"): (f"blender-{V}-windows-x64.zip", "bbd78f8931dc940444da4ff2983374930f9f5c092ae0e330588e9760bb9d967c"),
    ("windows", "arm64"): (f"blender-{V}-windows-arm64.zip", "7e5227cbea71e06dd19b1b564640768d4517b097a3115d800c92eccaae39a992"),
    ("mac", "arm64"): (f"blender-{V}-macos-arm64.dmg", "e73d564f97061b2496ccc5a0bd738937d2d3d0acae23621a00bbc7534dfd135f"),
    ("linux", "x64"): (f"blender-{V}-linux-x64.tar.xz", "2fd14c50987426897ba60237ee996edf2b4151f4b1a72a460ca20be58c1d2d86"),
}
MINIMO = "NVIDIA RTX 4060 Ti o equivalente (8 GB de memoria gráfica)"
MEMORIA_MINIMA_MB = 7600            # una tarjeta de «8 GB» anuncia algo menos


def sistema() -> tuple[str, str]:
    c = _base.skill()
    so = "windows" if c.ES_WINDOWS else ("mac" if c.ES_MAC else "linux")
    return so, c.arquitectura()


def grafica_detalle() -> dict:
    """La gráfica, con más detalle que la guardia de la cola: nombre, memoria y un veredicto para el usuario."""
    g = _base.grafica()
    so, arq = sistema()
    if g["responde"] is None:
        nombre = ""
        try:
            if so == "mac":
                r = subprocess.run(["system_profiler", "SPDisplaysDataType", "-json"], capture_output=True, text=True, timeout=60)
                datos = json.loads(r.stdout or "{}").get("SPDisplaysDataType") or []
                nombre = " / ".join(str(x.get("sppci_model") or x.get("_name") or "") for x in datos).strip(" /")
            elif so == "windows":
                r = subprocess.run(["powershell", "-NoProfile", "-Command",
                                    "Get-CimInstance Win32_VideoController | ForEach-Object { $_.Name }"],
                                   capture_output=True, text=True, timeout=60)
                nombre = " / ".join(x.strip() for x in (r.stdout or "").splitlines() if x.strip())
        except (OSError, subprocess.TimeoutExpired, ValueError):
            pass
        g = {"responde": None, "nombre": nombre or "desconocida", "detalle": "no es NVIDIA o no tiene sus utilidades: no puedo medir su memoria"}
        if so == "mac":
            g["veredicto"] = ("Mac con Apple Silicon: Blender usa su gráfica integrada. Equivale al mínimo a partir de los chips Pro/Max; "
                              "con uno básico funciona, más despacio. No está probado: mide con la primera prueba." if arq == "arm64"
                              else "Mac con procesador Intel: esta versión de Blender no lo admite.")
        else:
            g["veredicto"] = f"No puedo comprobar si llega al mínimo ({MINIMO}). Pregunta al usuario qué gráfica tiene; la primera prueba dirá lo que tarda."
        return g
    if g["responde"] is False:
        g["veredicto"] = "La gráfica NO responde ahora mismo (" + g.get("detalle", "") + "). Hay que reiniciar el equipo antes de renderizar nada."
        return g
    mem = g.get("memoria_mb") or 0
    nivel = nivel_nvidia(g.get("nombre") or "")
    if nivel == "desconocida":
        nivel = "llega" if mem >= 11500 else "justa"
    g["nivel"] = "llega" if (nivel == "llega" and mem >= MEMORIA_MINIMA_MB) else ("no llega" if (nivel == "no llega" or mem < 5600) else "justa")
    if g["nivel"] == "llega":
        g["veredicto"] = f"{g.get('nombre')} con {mem / 1024:.0f} GB: llega. El mínimo es {MINIMO}."
    elif g["nivel"] == "justa":
        g["veredicto"] = (f"{g.get('nombre')} con {mem / 1024:.0f} GB: por debajo del mínimo ({MINIMO}). Puede funcionar, más despacio; con una "
                          "tarjeta así es todavía más importante no lanzar nunca dos renders a la vez. Díselo al usuario, mide con la "
                          "primera prueba y decidid con el tiempo real delante.")
    else:
        g["veredicto"] = (f"{g.get('nombre')} con {mem / 1024:.0f} GB: no llega al mínimo ({MINIMO}). La fase 3D no es para este ordenador: "
                          "propón al usuario el vídeo sin 3D (la versión ligera).")
    return g


def nivel_nvidia(nombre: str) -> str:
    """«llega», «justa», «no llega» o «desconocida» a partir del nombre de una NVIDIA (el listón: RTX 4060 Ti)."""
    n = nombre.upper()
    # Las profesionales (Quadro RTX 4000, RTX A4000, RTX 5000 Ada…) se llaman con cuatro cifras que NO son la serie: la
    # «Quadro RTX 4000» es de la generación de las RTX 20, no una «serie 40». Las decide su memoria y la primera prueba.
    if "QUADRO" in n or re.search(r"RTX\s*(A\d{3,4}|PRO|\d{4}\s*(ADA|BLACKWELL))", n) or re.search(r"RTX\s*\d000\b", n):
        return "desconocida"
    if "GTX" in n or re.search(r"(?<![A-Z])(MX|GT)\s?\d", n):
        return "no llega"
    m = re.search(r"RTX\s*(\d)0(\d)0\s*(TI|SUPER)?", n)
    if not m:
        return "desconocida"                  # una profesional (RTX A4000…) u otra que no conozco: decide su memoria y la prueba
    serie, gama, extra = int(m.group(1)), int(m.group(2)), (m.group(3) or "")
    if serie >= 4:
        return "llega" if (gama >= 7 or (gama == 6 and extra == "TI")) else ("justa" if gama == 6 else "no llega")
    if serie == 3:
        return "llega" if gama >= 7 else ("justa" if gama == 6 else "no llega")
    if serie == 2:
        return "llega" if (gama == 8 and extra) else ("justa" if gama >= 7 else "no llega")
    return "desconocida"


def comprobar() -> dict:
    c = _base.skill()
    so, arq = sistema()
    ruta = _base.blender()
    otro = None if ruta else _base.blender(cualquiera=True)
    paquete = PAQUETES.get((so, arq))
    inst = c.leer_instalacion() or {}
    info = {"listo": bool(ruta), "blender": ruta, "version": _base.version_blender(ruta) if ruta else None,
            "version_fijada": V, "sistema": f"{so}-{arq}", "grafica": grafica_detalle(), "minimo": MINIMO,
            "s_por_fotograma": inst.get("blender_s_por_fotograma"), "perfil": _base.perfil(),
            "gpu_backend": inst.get("blender_gpu_backend") or "defecto"}
    if not ruta:
        if otro:
            info["otro_blender"] = {"ruta": otro, "version": _base.version_blender(otro),
                                    "nota": f"Hay un Blender de otra versión. La caja 3D está escrita para la {_base.BLENDER_SERIE}: se instala la "
                                            "portátil al lado, sin tocar esa."}
        if paquete:
            info["descarga"] = {"url": URL + paquete[0], "archivo": paquete[0], "origen": "blender.org (web oficial)",
                                "tamano": "unos 400 MB de descarga y 1,5 GB en disco",
                                "donde": str(c.HOME / "herramientas")}
            info["que_hacer"] = "Pregunta al usuario si puedes bajarlo (di tamaño y origen). Con su sí: blender.py --instalar"
        else:
            info["que_hacer"] = f"No hay Blender {V} para este sistema ({so}-{arq})."
    libre = shutil.disk_usage(str(c.HOME)).free
    info["disco_libre_gb"] = round(libre / 1e9, 1)
    if libre < 30e9:
        info["aviso_disco"] = ("Poco disco libre: cada fotograma renderizado ocupa unos 2 MB, así que 8 minutos de 3D son unos 25 GB "
                               "mientras se trabaja (se pueden borrar al entregar).")
    return info


def instalar() -> int:
    c = _base.skill()
    sys.path.insert(0, str(_base.SCRIPTS))
    import instalar as I  # noqa: PLC0415,E741  (las descargas comprobadas del preparador de la skill)

    so, arq = sistema()
    if _base.blender():
        print(json.dumps(comprobar(), ensure_ascii=False, indent=1))
        return 0
    paquete = PAQUETES.get((so, arq))
    if not paquete:
        print(f"No hay Blender {V} para este sistema ({so}-{arq}).", file=sys.stderr)
        return 1
    archivo, huella = paquete
    herr = c.HOME / "herramientas"
    herr.mkdir(parents=True, exist_ok=True)
    destino = herr / archivo.rsplit(".", 2 if archivo.endswith(".tar.xz") else 1)[0]       # blender-5.2.4-windows-x64
    try:
        I.paso(f"Bajando Blender {V} de blender.org…")
        bajado = I.bajar(URL + archivo, c.CACHE / "descargas" / archivo, sha256=huella)
        I.paso("Descomprimiendo…")
        tmp = herr / "_blender_tmp"
        if archivo.endswith(".dmg"):
            # En Mac viene en una imagen de disco: se monta sin abrir ventana, se copia la aplicación y se desmonta
            I._borrar(tmp)
            tmp.mkdir(parents=True)
            montado = tmp / "imagen"
            subprocess.run(["hdiutil", "attach", str(bajado), "-nobrowse", "-readonly", "-mountpoint", str(montado)], check=True, capture_output=True)
            try:
                I._borrar(destino)
                destino.mkdir(parents=True)
                subprocess.run(["cp", "-R", str(montado / "Blender.app"), str(destino / "Blender.app")], check=True)
            finally:
                subprocess.run(["hdiutil", "detach", str(montado), "-quiet"], capture_output=True)
            I._borrar(tmp)
            ejecutable = destino / "Blender.app" / "Contents" / "MacOS" / "Blender"
        else:
            I.extraer(bajado, tmp)
            dentro = next((p for p in tmp.iterdir() if p.is_dir()), tmp)
            I._mover(dentro, destino)
            I._borrar(tmp)
            ejecutable = destino / ("blender.exe" if so == "windows" else "blender")
            I._ejecutable(ejecutable)
    except Exception as e:  # noqa: BLE001
        print(f"No he podido instalar Blender: {e}", file=sys.stderr)
        return 1
    version = _base.version_blender(ejecutable)
    if not version:
        print(f"Blender se ha descomprimido en {destino} pero no arranca.", file=sys.stderr)
        return 1
    inst = c.leer_instalacion() or {}
    inst["blender"] = str(ejecutable)
    inst["blender_version"] = version
    c.guardar_instalacion(inst)
    print(json.dumps(comprobar(), ensure_ascii=False, indent=1))
    return 0


PRUEBA_GPU = r"""
import bpy, gpu, time, sys
sc = bpy.context.scene
sc.render.engine = 'BLENDER_EEVEE'
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = 640, 360, 100
sc.eevee.taa_render_samples = 16
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)
bpy.ops.mesh.primitive_cube_add(size=2)
bpy.ops.object.light_add(type='AREA', location=(3, -3, 4)); bpy.context.object.data.energy = 800
bpy.ops.object.camera_add(location=(5, -5, 4), rotation=(1.0, 0, 0.785)); sc.camera = bpy.context.object
w = bpy.data.worlds.new("w"); sc.world = w; w.color = (0.2, 0.2, 0.25)
sc.render.filepath = sys.argv[-1]
t = time.time(); bpy.ops.render.render(write_still=True); t = time.time() - t
img = bpy.data.images.load(sys.argv[-1]); px = img.pixels[:]
media = sum(px[i] for i in range(0, len(px), 4)) / max(1, len(px) // 4)
try:
    rend = gpu.platform.renderer_get(); back = gpu.platform.backend_type_get()
except Exception as e:
    rend, back = "desconocido (" + str(e)[:60] + ")", "?"
print("[prueba-gpu]", repr(rend), back, round(t, 2), round(media, 4))
"""


def probar_gpu() -> dict:
    """Un fotograma EEVEE de 640×360: con qué tarjeta y backend dibuja Blender, cuánto tarda y si sale algo (no negro).

    En un servidor sin pantalla (un pod de RunPod o Vast.ai) EEVEE necesita un contexto gráfico de la NVIDIA (EGL o
    Vulkan). Si no lo encuentra, o falla o cae a un dibujado por procesador (llvmpipe), que es inservible para horas de
    render. Se prueba el backend por defecto, después Vulkan y después OpenGL, y se apunta el primero que vaya bien."""
    import tempfile  # noqa: PLC0415
    ej = _base.blender()
    if not ej:
        return {"ok": False, "motivo": "no hay Blender: blender.py --instalar (con permiso)"}
    resultados = []
    with tempfile.TemporaryDirectory() as tmp:
        guion = Path(tmp) / "prueba.py"
        guion.write_text(PRUEBA_GPU, encoding="utf-8")
        for backend in (None, "vulkan", "opengl"):
            salida = Path(tmp) / f"prueba-{backend or 'defecto'}.png"
            orden = [ej, "-b", "--factory-startup"] + (["--gpu-backend", backend] if backend else []) + \
                    ["--python", str(guion), "--", str(salida)]
            try:
                r = subprocess.run(orden, capture_output=True, text=True, timeout=600, encoding="utf-8", errors="replace",
                                   env=_base.entorno())
            except subprocess.TimeoutExpired:
                resultados.append({"backend": backend or "defecto", "ok": False, "motivo": "más de 10 minutos"})
                continue
            linea = next((x for x in (r.stdout or "").splitlines() if x.startswith("[prueba-gpu]")), "")
            m = re.match(r"\[prueba-gpu\] '(.*)' (\S+) ([\d.]+) ([\d.]+)", linea)
            if not m:
                cola = ((r.stdout or "") + (r.stderr or "")).strip().splitlines()[-6:]
                resultados.append({"backend": backend or "defecto", "ok": False, "motivo": " | ".join(cola)[:400]})
                continue
            rend, tipo, seg, media = m.group(1), m.group(2), float(m.group(3)), float(m.group(4))
            software = any(x in rend.lower() for x in ("llvmpipe", "softpipe", "swrast", "software", "lavapipe"))
            ok = (not software) and media > 0.01
            resultados.append({"backend": backend or "defecto", "ok": ok, "tarjeta": rend, "api": tipo, "segundos": seg,
                               "brillo_medio": media,
                               **({"motivo": "dibuja con el PROCESADOR, no con la gráfica"} if software else
                                  {"motivo": "sale negro"} if media <= 0.01 else {})})
            if ok:
                break
    bueno = next((x for x in resultados if x["ok"]), None)
    c = _base.skill()
    inst = c.leer_instalacion() or {}
    if bueno:
        if bueno["backend"] == "defecto":
            inst.pop("blender_gpu_backend", None)
        else:
            inst["blender_gpu_backend"] = bueno["backend"]
        c.guardar_instalacion(inst)
    return {"ok": bool(bueno), "elegido": bueno["backend"] if bueno else None, "intentos": resultados,
            "que_hacer": None if bueno else
            ("EEVEE no consigue la gráfica en esta máquina. En un pod: imagen con los controladores gráficos de NVIDIA "
             "(NVIDIA_DRIVER_CAPABILITIES=all, libEGL de NVIDIA) o una instancia tipo VM; si no, el 3D se renderiza en el portátil.")}


def main() -> int:
    _base.utf8()
    ap = argparse.ArgumentParser(description="Blender para la fase 3D: comprobar, instalar, apuntar lo que tarda.")
    ap.add_argument("--comprobar", action="store_true")
    ap.add_argument("--instalar", action="store_true")
    ap.add_argument("--medir", type=float, default=0.0, help="segundos por fotograma a tamaño completo medidos en este ordenador")
    ap.add_argument("--perfil", choices=sorted(_base.PERFILES), help="dónde se renderiza: local-seguro, nube-ultra o normal")
    ap.add_argument("--probar-gpu", action="store_true", help="un fotograma EEVEE de prueba: ¿GPU o procesador? ¿qué backend?")
    a = ap.parse_args()
    if a.perfil:
        c = _base.skill()
        inst = c.leer_instalacion() or {}
        inst["perfil_3d"] = a.perfil
        c.guardar_instalacion(inst)
        print(json.dumps({"perfil": a.perfil, **_base.PERFILES[a.perfil],
                          "nvenc": _base.hay_nvenc() if _base.PERFILES[a.perfil].get("codificador") == "h264_nvenc" else None},
                         ensure_ascii=False, indent=1))
        return 0
    if a.probar_gpu:
        r = probar_gpu()
        print(json.dumps(r, ensure_ascii=False, indent=1))
        return 0 if r["ok"] else 1
    if a.medir > 0:
        c = _base.skill()
        inst = c.leer_instalacion() or {}
        inst["blender_s_por_fotograma"] = round(a.medir, 2)
        c.guardar_instalacion(inst)
        print(f"Apuntado: {a.medir:.2f} s por fotograma. Un minuto de 3D ({60 * 24} fotogramas a 24 fps) son unos {a.medir * 60 * 24 / 60:.0f} minutos de render.")
        return 0
    if a.instalar:
        return instalar()
    print(json.dumps(comprobar(), ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
