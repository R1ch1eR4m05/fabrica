"""Lo que hay que pedirle a Higgsfield, ya escrito: de plan.txt a tandas listas para mandar.

  python plan.py produccion --proyecto <carpeta> [--lote 12]
  python produccion.py recoger --proyecto <carpeta> --resultados <archivo.json>

`produccion` mira qué falta (voces, fichas de personaje, lugares, fotos y clips) y escribe en
higgsfield/tandas/ un archivo por llamada, con el campo `requests` tal cual lo pide la
herramienta de Higgsfield que toca (`herramienta`). Solo salen las tandas que ya se pueden
mandar: las fotos y los clips esperan a que existan sus fichas y lugares, porque los llevan
de referencia.

`recoger` baja lo generado y lo deja con su nombre en su sitio. resultados.json es la lista
de trabajos terminados: [{"index": 12, "job_id": "…", "url": "https://…"}, …]. El `index` es el
de la petición; no hace falta nada más. Con los clips, además, busca sus cortes y apunta qué
plano del guion es cada trozo (higgsfield/produccion.json).

Proveedor: de serie `comfy` (las tandas las manda `comfy.py producir`: imágenes con MiniMax H3 Image y clips con
MiniMax H3 en Comfy Cloud o en un ComfyUI propio, y la voz con la API de ElevenLabs; ver references/comfy.md). Con
`@modelos proveedor=higgsfield` en plan.txt se vuelve al conector de Higgsfield: imágenes `seedream_5_5` (1.5k), clips
`minimax_h3` (2K), voz `text2speech_v2` (elevenlabs), y las tandas se mandan con su conector como siempre.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from comun import asegurar_utf8, descargar, escribir_json, leer_json, log  # noqa: E402
from voz import coste_peticion, peticion_voz, texto_peticion  # noqa: E402

MODELOS = {"proveedor": "comfy", "imagen": "seedream_5_5", "resolucion_imagen": "1.5k", "video": "minimax_h3",
           "resolucion_video": "2K", "voz": "text2speech_v2", "variante_voz": "elevenlabs"}


def es_comfy(modelos: dict) -> bool:
    return str((modelos or {}).get("proveedor", MODELOS["proveedor"])).lower() != "higgsfield"


def _archivo_imagen(proy: Path, registro: dict, nombre: str) -> Path | None:
    """La imagen ya generada (o aportada) de una ficha, un lugar o una ilustración: lo que ComfyUI usa de referencia."""
    r = registro.get(nombre) or {}
    if r.get("archivo") and Path(r["archivo"]).is_file():
        return Path(r["archivo"])
    for ext in ("png", "jpg", "jpeg", "webp"):
        c = proy / "higgsfield" / "imagenes" / f"{nombre}.{ext}"
        if c.is_file():
            return c
    return None
COSTE = {"imagen": 2.5, "video_s": 2.0}
SIN_TEXTO = "No text, no captions, no logos, no watermark."

LOOKS = {
    "3d": ("High-end 3D animated documentary still, stylized realistic CGI render with physically based materials, "
           "slightly simplified faces, cinematic low-key lighting with one motivated light source, volumetric haze, "
           "shallow depth of field, 35mm lens, muted desaturated palette"),
    "cine": "Photoreal cinematic film still, anamorphic 35mm film look with natural grain, low-key motivated lighting, shallow depth of field",
}


def look_de(plan: dict) -> str:
    look = (plan.get("look") or "").strip()
    if look.lower() in LOOKS:
        return LOOKS[look.lower()]
    return look or LOOKS["3d"]


def prompt_ficha(plan: dict, pj: dict) -> str:
    return (f"{look_de(plan)}. Character reference sheet: the same person shown three times side by side against a plain "
            f"mid-grey studio backdrop, soft even light: full body front view, three-quarter view and side profile, with "
            f"identical face, hair, clothes and proportions in all three. {pj['nombre']}: {pj['desc']}. Neutral standing pose, "
            f"mouth closed. {SIN_TEXTO}")


def prompt_lugar(plan: dict, lg: dict) -> str:
    return (f"{look_de(plan)}. Wide establishing shot of a location, fully dressed and lit, with depth and atmosphere: "
            f"{lg['desc']}. No people in frame. {SIN_TEXTO}")


def _reparto(plan: dict, pjs: list[str], primera_ref: int) -> str:
    partes = []
    for i, pid in enumerate(pjs):
        pj = plan["personajes"][pid]
        partes.append(f"{pj['nombre']} is the person of reference image {primera_ref + i} (same face, hair and clothes: {pj['desc']})")
    return "; ".join(partes)


def prompt_foto(plan: dict, f: dict) -> str:
    partes = [look_de(plan) + "."]
    n = 1
    if f["lugar"]:
        partes.append(f"The place is the location of reference image 1 ({plan['lugares'][f['lugar']]['desc']}), seen from a new camera position.")
        n = 2
    if f["personajes"]:
        partes.append(_reparto(plan, f["personajes"], n) + ".")
    partes.append(f"THE SHOT: {f['desc'].rstrip('.')}.")
    partes.append("A complete, finished frame with foreground, subject and background; nobody talks, mouths closed. " + SIN_TEXTO)
    return " ".join(partes)


def prompt_clip(plan: dict, c: dict) -> str:
    partes = [look_de(plan) + ", in motion."]
    n = 1
    if c["lugar"]:
        partes.append(f"Reference image 1 is the location: {plan['lugares'][c['lugar']]['desc']}. Keep its architecture, light and palette.")
        n = 2
    if c["personajes"]:
        partes.append(_reparto(plan, c["personajes"], n) + ".")
    planos = c["planos"]
    if len(planos) == 1:
        partes.append(f"One continuous {c['duracion']}-second shot, a single unbroken take with no cuts: {planos[0]['desc'].rstrip('.')}. "
                      f"The camera move is smooth and deliberate and lasts the whole shot, from the first frame to the last.")
    else:
        partes.append(f"A {c['duracion']}-second sequence of {len(planos)} separate shots joined by HARD CUTS, each from a clearly "
                      f"different camera size and angle. The shots have different lengths: keep each one exactly within its "
                      f"time range, and let the camera move described in a shot last for that whole shot:")
        t = 0.0
        for i, p in enumerate(planos):
            seg = float(p.get("seg", 2.0))
            # quién de los personajes con ficha sale en el plano (si no sale ninguno, no se dice nada: puede haber figurantes)
            quien = ", ".join(plan["personajes"][x]["nombre"] for x in p.get("personajes") or [])
            partes.append(f"SHOT {i + 1} ({t:.1f}-{t + seg:.1f}s){' [' + quien + ']' if quien else ''}: {p['desc'].rstrip('.')}."
                          + (" HARD CUT." if i < len(planos) - 1 else ""))
            t += seg
    partes.append("Movement starts on the very first frame of every shot. Nobody talks: mouths closed, only gestures and looks. "
                  "Ambient sound only, no music, no voice. " + SIN_TEXTO)
    return " ".join(partes)


def prompt_ilustracion(a: dict) -> str:
    """Un motivo aislado para fundirlo con una pieza del montaje. No lleva el look del metraje: su descripción
    dice el medio (acuarela botánica, grabado, óleo…), que es parte del estilo del vídeo."""
    fondo = "black" if a["fondo"] == "negro" else "white"
    cambio = ("The same subject, in the same drawing style, position and size as reference image 1, with this change: "
              if a.get("como") else "")
    return (f"{cambio}{a['desc'].rstrip('.')}. A single isolated subject, centred and complete inside the frame with a clear empty "
            f"margin all around it, on a perfectly plain, flat, pure {fondo} background. No ground, no cast shadow, no frame, "
            f"no border, no paper texture, no vignette, nothing else in the picture. {SIN_TEXTO}")


def _refs(registro: dict, lugar: str, pjs: list[str], proy: Path | None = None) -> tuple[list[dict], list[str]]:
    """Las referencias de una foto o un clip. Con Higgsfield, sus job_id; con ComfyUI, la ruta de cada imagen."""
    medias, faltan = [], []
    for nombre in ([f"lugar-{lugar}"] if lugar else []) + [f"ficha-{p}" for p in pjs]:
        if proy is not None:
            archivo = _archivo_imagen(proy, registro, nombre)
            if archivo:
                medias.append({"role": "image_references", "value": str(archivo.resolve())})
            else:
                faltan.append(nombre)
            continue
        r = registro.get(nombre)
        if r and r.get("job_id"):
            medias.append({"role": "image_references", "value": r["job_id"]})
        else:
            faltan.append(nombre)
    return medias, faltan


def orden_produccion(proy: Path, lote: int = 12) -> dict:
    import plan as pl  # noqa: PLC0415
    plan, mat, _ = pl.cargar(proy)
    modelos = dict(MODELOS)
    modelos.update(plan.get("modelos") or {})
    comfy = es_comfy(modelos)
    pref = proy if comfy else None                      # con ComfyUI las referencias son archivos, no job_id
    nec = pl.necesidades(plan, mat, proy)
    hf = proy / "higgsfield"
    tandas = hf / "tandas"
    tandas.mkdir(parents=True, exist_ok=True)
    for viejo in tandas.glob("*.json"):
        viejo.unlink()
    registro = leer_json(hf / "registro.json", {}) or {}
    pedidos = leer_json(hf / "pedidos.json", {}) or {}      # index (texto) → qué es
    siguiente = max([int(k) for k in pedidos] + [0]) + 1
    formato = plan["video"].get("formato", "16:9")

    def nuevo(clase: str, nombre: str, extra: dict | None = None) -> int:
        nonlocal siguiente
        for k, v in pedidos.items():                         # mismo pedido aún sin recoger: mismo número
            if v["clase"] == clase and v["nombre"] == nombre and not v.get("hecho"):
                v.update(extra or {})
                return int(k)
        n = siguiente
        siguiente += 1
        pedidos[str(n)] = {"clase": clase, "nombre": nombre, **(extra or {})}
        return n

    img, vid, aud, espera = [], [], [], []
    # voz
    voz = pl.orden_voz(proy)
    if voz["por_generar"] and not plan["voz"].get("id"):
        espera.append("la voz: falta @voz tipo=preset id=<voice_id> en plan.txt (elige una con list_voices)")
    elif voz["por_generar"]:
        for t in leer_json(proy / "voz" / "tanda.json", []) or []:
            n = nuevo("voz", t["nombre"], {"huella": t["huella"]})
            # por bloques, cada petición es un bloque de varias tomas (voz/bloques/b-<huella>-<versión>); `@voz variante=`
            # cambia el motor para una cata
            aud.append({"index": n, "params": peticion_voz(plan["voz"], modelos, t["texto"])})
    caracteres = sum(len(texto_peticion(r["params"])) for r in aud)
    # fichas y lugares
    pendientes_il = 0
    for a in nec["activos"]:
        if a["hecho"] and (comfy or a["clase"] in ("textura", "ilustracion") or registro.get(a["id"], {}).get("job_id")):
            continue
        if a["clase"] == "ilustracion":
            medias = []
            if a.get("como"):                                   # parte de otra ilustración: espera a que exista
                if comfy:
                    archivo = _archivo_imagen(proy, registro, f"ilustracion-{a['como']}")
                    ref = str(archivo.resolve()) if archivo else None
                else:
                    ref = registro.get(f"ilustracion-{a['como']}", {}).get("job_id")
                if not ref:
                    pendientes_il += 1
                    continue
                medias = [{"role": "image_references", "value": ref}]
            n = nuevo("activo", a["id"])
            img.append({"index": n, "params": {"model": modelos["imagen"], "resolution": modelos["resolucion_imagen"],
                                               "aspect_ratio": a.get("forma", "1:1"), "prompt": prompt_ilustracion(a),
                                               **({"medias": medias} if medias else {})}})
            continue
        if a["clase"] == "textura":
            n = nuevo("activo", a["id"])
            img.append({"index": n, "params": {"model": modelos["imagen"], "resolution": modelos["resolucion_imagen"], "aspect_ratio": "1:1",
                                               "prompt": f"Top-down flat photograph of a surface filling the entire frame edge to edge: {a['desc'].rstrip('.')}. "
                                                         f"Soft even diffuse lighting, no vignette, no cast shadows, uniform material texture with subtle "
                                                         f"variation, no objects on it, no frame. {SIN_TEXTO}"}})
            continue
        if a["hecho"]:                                 # (con ComfyUI ya se ha saltado arriba: la imagen basta)
            espera.append(f"{a['id']}: la imagen existe pero no tiene job_id en higgsfield/registro.json (súbela con media_upload y apúntalo)")
            continue
        fuente = plan["personajes"][a["id"][6:]] if a["clase"] == "personaje" else plan["lugares"][a["id"][6:]]
        n = nuevo("activo", a["id"])
        img.append({"index": n, "params": {"model": modelos["imagen"], "resolution": modelos["resolucion_imagen"],
                                           "aspect_ratio": formato,
                                           "prompt": prompt_ficha(plan, fuente) if a["clase"] == "personaje" else prompt_lugar(plan, fuente)}})
    # fotos y clips (solo cuando sus referencias existen)
    pendientes_ref = pendientes_il
    for f in nec["fotos"]:
        medias, faltan = _refs(registro, f["lugar"], f["personajes"], pref)
        if faltan:
            pendientes_ref += 1
            continue
        n = nuevo("foto", f["clave"])
        img.append({"index": n, "params": {"model": modelos["imagen"], "resolution": modelos["resolucion_imagen"],
                                           "aspect_ratio": formato, "prompt": prompt_foto(plan, f), "medias": medias}})
    for c in nec["clips"]:
        medias, faltan = _refs(registro, c["lugar"], c["personajes"], pref)
        if faltan:
            pendientes_ref += 1
            continue
        claves = [p["clave"] for p in c["planos"]]
        n = nuevo("clip", "+".join(claves), {"claves": claves, "segundos": [p.get("seg", 2.0) for p in c["planos"]]})
        vid.append({"index": n, "params": {"model": modelos["video"], "duration": c["duracion"],
                                           "resolution": modelos["resolucion_video"], "aspect_ratio": formato,
                                           "prompt": prompt_clip(plan, c), "medias": medias[:7]}})
    escribir_json(hf / "pedidos.json", pedidos)

    archivos = []
    for nombre, herramienta, lista in (("voz", "generate_audio_batch", aud), ("imagenes", "generate_image_batch", img),
                                      ("video", "generate_video_batch", vid)):
        for i in range(0, len(lista), max(1, lote)):
            ruta = tandas / f"{nombre}-{i // max(1, lote) + 1:02d}.json"
            escribir_json(ruta, {"herramienta": herramienta, "requests": lista[i:i + lote]})
            archivos.append(str(ruta))
    coste = {"voz": round(sum(coste_peticion(r["params"]) for r in aud), 2), "imagenes": round(len(img) * COSTE["imagen"], 1),
             "video": round(sum(r["params"]["duration"] for r in vid) * COSTE["video_s"], 1)}
    coste["total"] = round(sum(coste.values()), 1)
    # lo que vendrá después de esta vuelta (fotos y clips que esperan a sus fichas)
    despues = {"imagenes": sum(1 for f in nec["fotos"] if _refs(registro, f["lugar"], f["personajes"], pref)[1]) * COSTE["imagen"],
               "video": sum(c["duracion"] for c in nec["clips"] if _refs(registro, c["lugar"], c["personajes"], pref)[1]) * COSTE["video_s"]}
    res = {"proveedor": "comfy" if comfy else "higgsfield", "tandas": archivos,
           "peticiones": {"voz": len(aud), "imagenes": len(img), "clips": len(vid)},
           "coste_de_estas_tandas": coste, "esperan_a_sus_referencias": pendientes_ref,
           "coste_de_lo_que_espera": round(sum(despues.values()), 1), "avisos": espera + nec["avisos"],
           "terminado": not archivos and not pendientes_ref and not espera}
    if comfy:
        import comfy as cf  # noqa: PLC0415
        # los créditos de arriba son los de Higgsfield (para comparar); lo que cuesta de verdad es esto
        res["coste_de_estas_tandas"] = {"creditos_higgsfield_equivalentes": coste,
                                        **cf.estimar(aud + img + vid)}
        res["siguiente"] = ("comfy.py producir --proyecto <PROYECTO> enseña el coste; con el sí del usuario, "
                            "lo mismo con --confirmo")
    return res


def casar_planos(planos: list[dict], segundos: list[float]) -> tuple[list[dict], str]:
    """Casa los trozos que se han detectado en un clip con los planos que se pidieron, por su duración.

    El modelo no siempre corta donde se le dice: a veces parte en dos una toma larga (dos trozos que son un solo
    plano pedido) y a veces no llega a cortar. Si hay trozos de más, se juntan los seguidos que mejor reproducen
    las duraciones pedidas; si hay de menos, se parte por donde tocaba. Devuelve los planos ya casados (uno por
    plano pedido, en su orden) y una nota de lo que ha tenido que hacer, para que alguien mire la hoja.
    """
    m, n = len(planos), len(segundos)
    if n == 0 or m == 0 or m == n:
        return planos, ""
    if m > n:
        dur = [q["salida"] - q["entrada"] for q in planos]
        inf = float("inf")
        coste = [[inf] * (n + 1) for _ in range(m + 1)]
        desde = [[0] * (n + 1) for _ in range(m + 1)]
        coste[0][0] = 0.0
        for i in range(1, m + 1):
            for j in range(1, min(i, n) + 1):
                for k in range(j - 1, i):
                    c = coste[k][j - 1] + abs(sum(dur[k:i]) - segundos[j - 1])
                    if c < coste[i][j]:
                        coste[i][j], desde[i][j] = c, k
        grupos, i = [], m
        for j in range(n, 0, -1):
            k = desde[i][j]
            grupos.append((k, i))
            i = k
        grupos.reverse()
        nuevos, juntados = [], []
        for j, (a, b) in enumerate(grupos, start=1):
            q = {"n": j, "entrada": planos[a]["entrada"], "salida": planos[b - 1]["salida"]}
            if b - a > 1:
                q["cortes_dentro"] = [round(planos[x]["salida"], 2) for x in range(a, b - 1)]
                juntados.append(f"el plano {j} lleva {b - a - 1} corte(s) dentro")
            nuevos.append(q)
        return nuevos, "había más cortes de los pedidos: " + "; ".join(juntados)
    # menos trozos que planos: se parte donde tocaba (a escala), aprovechando los cortes que sí existen
    fin = planos[-1]["salida"]
    escala = fin / max(0.1, sum(segundos))
    reales = [q["salida"] for q in planos[:-1]]
    fronteras, falsos = [], 0
    acum = 0.0
    for seg in segundos[:-1]:
        acum += seg * escala
        cerca = min(reales, key=lambda x: abs(x - acum), default=None)
        if cerca is not None and abs(cerca - acum) <= 0.6 and cerca not in fronteras:
            fronteras.append(cerca)
        else:
            fronteras.append(round(acum, 3))
            falsos += 1
    fronteras = sorted(fronteras)
    bordes = [0.0] + fronteras + [fin]
    nuevos = [{"n": j, "entrada": round(a + (0.04 if j > 1 else 0.0), 3), "salida": round(b - (0.04 if j < n else 0.0), 3)}
              for j, (a, b) in enumerate(zip(bordes, bordes[1:]), start=1)]
    return nuevos, f"había menos cortes de los pedidos: {falsos} plano(s) se han partido sin corte (míralos en la hoja)"


def recoger(proy: Path, resultados: Path) -> dict:
    import clips as cl  # noqa: PLC0415
    hf = proy / "higgsfield"
    pedidos = leer_json(hf / "pedidos.json", {}) or {}
    registro = leer_json(hf / "registro.json", {}) or {}
    tabla = leer_json(hf / "produccion.json", {}) or {}
    huellas = leer_json(proy / "voz" / "huellas.json", {}) or {}
    datos = leer_json(resultados, []) or []
    (hf / "imagenes").mkdir(parents=True, exist_ok=True)
    (hf / "clips").mkdir(parents=True, exist_ok=True)
    (proy / "voz").mkdir(parents=True, exist_ok=True)
    hechos, fallos, clips_nuevos = [], [], []
    for r in datos:
        p = pedidos.get(str(r.get("index")))
        if not p or not r.get("url"):
            fallos.append(f"index {r.get('index')}: sin pedido o sin url")
            continue
        ext = re.sub(r"\?.*$", "", r["url"]).rsplit(".", 1)[-1].lower()
        if p["clase"] in ("activo", "foto"):
            destino = hf / "imagenes" / f"{p['nombre']}.{ext if ext in ('png', 'jpg', 'jpeg', 'webp') else 'png'}"
        elif p["clase"] == "clip":
            n = max([int(m.group(1)) for f in (hf / "clips").glob("k*.mp4") if (m := re.match(r"k(\d+)$", f.stem))] + [0]) + 1
            destino = hf / "clips" / f"k{n:02d}.mp4"
        else:
            # un bloque de varias tomas (b-…) va a voz/bloques/ y se trocea al final; una frase suelta, a voz/
            carpeta_voz = proy / "voz" / "bloques" if p["nombre"].startswith("b-") else proy / "voz"
            carpeta_voz.mkdir(parents=True, exist_ok=True)
            for viejo in carpeta_voz.glob(f"{p['nombre']}.*"):
                if viejo.suffix != ".json" or viejo.name.endswith(".palabras.json"):
                    viejo.unlink()
            destino = carpeta_voz / f"{p['nombre']}.{ext if ext in ('mp3', 'wav', 'm4a', 'flac') else 'mp3'}"
        if not descargar(r["url"], destino):
            fallos.append(f"index {r['index']} ({p['nombre']}): no se pudo descargar")
            continue
        p["hecho"] = True
        if p["clase"] in ("activo", "foto"):
            registro[p["nombre"]] = {"job_id": r.get("job_id", ""), "archivo": str(destino)}
        elif p["clase"] == "clip":
            clips_nuevos.append((destino, p["claves"], p.get("segundos") or []))
        else:
            huellas[p["nombre"]] = p.get("huella", "")
        hechos.append(destino.name)
    revisar = []
    if clips_nuevos:
        previo = leer_json(hf / "clips" / "clips.json", {}) or {}
        for destino, claves, segundos in clips_nuevos:
            info = cl.planos_de(destino, 0.15)
            info["umbral"] = 0.15
            detectados = len(info["planos"])
            if detectados != len(claves) and len(segundos) == len(claves):
                # los cortes no salen donde se pidieron: se casan por duración (una toma larga partida en dos, etc.)
                info["planos"], nota = casar_planos(info["planos"], [float(x) for x in segundos])
                revisar.append(f"{destino.stem}: se pidieron {len(claves)} planos y tenía {detectados} trozos; {nota}")
            elif detectados != len(claves):
                revisar.append(f"{destino.stem}: se pidieron {len(claves)} planos y tiene {detectados} cortes"
                               + (" (los que faltan se volverán a pedir)" if detectados < len(claves) else ""))
            previo[destino.stem] = info
            for clave, plano in zip(claves, info["planos"]):
                tabla[clave] = f"{destino.stem}.{plano['n']}"
        escribir_json(hf / "clips" / "clips.json", previo)
        cl.hojas(previo, hf / "clips")
    escribir_json(hf / "pedidos.json", pedidos)
    escribir_json(hf / "registro.json", registro)
    escribir_json(hf / "produccion.json", tabla)
    escribir_json(proy / "voz" / "huellas.json", huellas)
    voz_nota: dict = {}
    try:                                              # los bloques de voz se trocean en sus tomas en cuanto llegan
        import plan as pl  # noqa: PLC0415
        plan_ = pl.leer(proy / "plan.txt")
        cortadas = pl.juntar_voces(proy, plan_)
        if cortadas:
            voz_nota["tomas_listas"] = len(cortadas)
        estado = leer_json(proy / "voz" / "bloques.json", {}) or {}
        from voz import bloques_de  # noqa: PLC0415
        actuales = {b["h"] for b in bloques_de(plan_, proy)}
        avisos = [a for h, b in (estado.get("bloques") or {}).items() if h in actuales for a in (b.get("avisos") or [])]
        partidos = [f"tomas {b['tomas'][0]}-{b['tomas'][-1]}" for b in (estado.get("bloques") or {}).values()
                    if b.get("estado") == "partir" and b.get("tomas")]
        if avisos:
            voz_nota["avisos"] = avisos
        if partidos:
            voz_nota["bloques_a_repetir_partidos"] = partidos     # la voz no paró entre dos tomas: salen solos en la vuelta siguiente
    except Exception as e:  # noqa: BLE001
        log(f"[produccion] no pude preparar las tomas de voz: {e}")
    res = {"recogidos": len(hechos), "fallos": fallos, "clips_a_revisar": revisar}
    if voz_nota:
        res["voz"] = voz_nota
    if clips_nuevos:
        res["hojas_de_clips"] = [str(x) for x in sorted((hf / "clips").glob("hoja-*.jpg"))]
    return res


def main() -> None:
    asegurar_utf8()
    ap = argparse.ArgumentParser(description="Tandas para Higgsfield y recogida de resultados.")
    ap.add_argument("orden", choices=["tandas", "recoger"])
    ap.add_argument("--proyecto", required=True)
    ap.add_argument("--resultados", default="")
    ap.add_argument("--lote", type=int, default=12)
    a = ap.parse_args()
    proy = Path(a.proyecto).resolve()
    if a.orden == "tandas":
        res = orden_produccion(proy, a.lote)
    else:
        if not a.resultados:
            raise SystemExit("Falta --resultados <archivo.json>")
        res = recoger(proy, Path(a.resultados).resolve())
        log(f"[produccion] {res['recogidos']} archivos recogidos")
    print(json.dumps(res, ensure_ascii=False))


if __name__ == "__main__":
    main()
