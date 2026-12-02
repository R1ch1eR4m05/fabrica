"""El acento de la locución, medido: ¿la voz dice igual las eses y las zetas en todas las tomas?

Quien dirige el vídeo no oye el audio. Esto mide lo que sí se puede medir del acento castellano,
para que un cambio de acento entre tomas no llegue al usuario sin que nadie lo haya visto:

  · **z/c frente a s** (distinción): en castellano de España la z de «cinco» o «Zaragoza» es un
    soplo flojo y la s un silbido fuerte. Si una z/c suena con la fuerza de una s, esa palabra
    se ha dicho con seseo (acento andaluz o americano).
  · **eses de final de sílaba**: la s de «los rotos» o de «historia». Si no suena, la palabra se
    ha dicho con la s aspirada o caída («loh rotoh»).
  · **vocales estiradas**: una palabra que dura más de 0,38 s por sílaba es un tropiezo de la voz.

Cómo: con el segundo en que empieza y acaba cada palabra (el transcriptor) se busca dentro de
cada una el sitio de su s o su z, y ahí se mide el silbido (la energía por encima de 5 kHz)
respecto a la vocal más fuerte de la palabra. La vara de medir son las eses del propio locutor:
no hay umbrales absolutos, así que vale para cualquier voz. Solo ffmpeg y Python.

  python acento.py proyecto --proyecto <carpeta> [--frases]    todas las tomas (o cada frase suelta)
  python acento.py audio --audio toma.mp3 --texto "lo que dice" [--idioma es] [--proyecto <carpeta> | --vara -7.0]

Un audio suelto y corto puede no traer eses fuertes con las que medirse: con `--proyecto` usa la
vara que ya se midió en ese proyecto (voz/acento.json); con `--vara`, la que se le diga.

`proyecto` deja el resultado en voz/acento.json y lo resume: contraste medio, las palabras con
seseo o con la s caída y cuánto se mueve el acento de una toma a otra. Necesita transcriptor
(faster-whisper o DOCUMENTAL_STT_URL); sin él no puede colocar las palabras y lo dice.

Voz seseante (español de México o de América): con `@voz … acento=mx` en plan.txt (o DOCUMENTAL_ACENTO=mx) el
seseo es lo correcto y no se cuenta como fallo; se siguen midiendo las eses caídas y las vocales estiradas, que es lo
que delata que una toma se ha ido a otro acento.

Lo que NO mide: la entonación, el timbre ni lo «cerrado» del acento. Para eso, la cata
(`references/voz.md`): el usuario escucha y elige.
"""
from __future__ import annotations

import array
import difflib
import json
import math
import re
import statistics
import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from comun import asegurar_utf8, ejecutable, escribir_json, leer_json, log  # noqa: E402
from voz import palabras_de, sin_tildes  # noqa: E402

SR = 24000                 # basta para ver hasta 12 kHz
PASO = 240                 # 10 ms por cuadro
DT = PASO / SR
SESEO_DB = 5.0             # una z/c a menos de esto de las eses del locutor suena a s
DUDA_DB = 8.0              # entre los dos, dudosa (no cuenta como fallo)
CAIDA_DB = 14.0            # una s tan por debajo de las eses fuertes del locutor apenas suena…
CAIDA_TONO = -3.0          # …y si además lo que queda es más grave que agudo, no es un silbido: no ha sonado
CAIDA_SEGURA_DB = 24.0     # tan abajo no hay s, tenga el color que tenga
ESTIRADA_S, ESTIRADA_AVISO_S = 0.38, 0.30       # segundos de voz por sílaba (umbral del SOP de referencia)
VOCALES = "aeiou"
SESEANTES = {"mx", "mexico", "méxico", "mexicano", "latam", "latino", "americano", "neutro", "seseo"}
_SESEANTE = os.environ.get("DOCUMENTAL_ACENTO", "").strip().lower() in SESEANTES


def configurar(plan: dict | None) -> bool:
    """Lee `@voz … acento=` del plan: con un acento seseante (mx, latam…) la z/c que suena a s no es un fallo."""
    global _SESEANTE  # noqa: PLW0603
    acento = str(((plan or {}).get("voz") or {}).get("acento", "")).strip().lower()
    if acento:
        _SESEANTE = acento in SESEANTES
    return _SESEANTE


def seseante() -> bool:
    return _SESEANTE


# ───────────────────────── el audio en bandas ─────────────────────────

def bandas(audio: Path) -> dict | None:
    """Energía por cuadro de 10 ms en cuatro bandas: grave (voz), media, aguda (silbido) y total."""
    ff = ejecutable("ffmpeg") or "ffmpeg"
    grafo = (f"[0:a]aresample={SR},aformat=sample_fmts=flt:channel_layouts=mono,asplit=4[a][b][c][d];"
             "[a]highpass=f=120,lowpass=f=1000,lowpass=f=1000,aformat=channel_layouts=FL[l];"
             "[b]highpass=f=2500,highpass=f=2500,lowpass=f=5000,lowpass=f=5000,aformat=channel_layouts=FR[m];"
             "[c]highpass=f=5200,highpass=f=5200,aformat=channel_layouts=FC[h];"
             "[d]highpass=f=80,aformat=channel_layouts=LFE[t];"
             "[l][m][h][t]amerge=inputs=4[o]")
    try:
        r = subprocess.run([ff, "-hide_banner", "-loglevel", "error", "-i", str(audio), "-filter_complex", grafo,
                            "-map", "[o]", "-f", "f32le", "-"], capture_output=True, timeout=600)
    except (OSError, subprocess.TimeoutExpired) as e:
        log(f"[acento] ffmpeg no pudo leer {audio.name}: {e}")
        return None
    crudo = r.stdout
    if r.returncode != 0 or len(crudo) < 16 * PASO:
        log(f"[acento] ffmpeg no pudo leer {audio.name}: {(r.stderr or b'')[-200:].decode('utf-8', 'replace')}")
        return None
    crudo = crudo[: len(crudo) // 16 * 16]
    res: dict = {"dt": DT}
    try:
        import numpy as np  # type: ignore  # noqa: PLC0415
        x = np.frombuffer(crudo, dtype="<f4").reshape(-1, 4)
        n = x.shape[0] // PASO
        e = (x[: n * PASO].astype("float64") ** 2).reshape(n, PASO, 4).mean(axis=1)
        for k, nombre in enumerate("LMHT"):
            res[nombre] = e[:, k].tolist()
    except ImportError:
        datos = array.array("f")
        datos.frombytes(crudo)
        if sys.byteorder != "little":
            datos.byteswap()
        for k, nombre in enumerate("LMHT"):
            canal = datos[k::4]
            res[nombre] = [sum(v * v for v in canal[i:i + PASO]) / PASO for i in range(0, len(canal) - PASO + 1, PASO)]
    res["n"] = len(res["T"])
    return res


def _db(x: float) -> float:
    return 10.0 * math.log10(max(x, 1e-14))


def _suave(v: list[float], i: int) -> float:
    a, b = max(0, i - 1), min(len(v), i + 2)
    return sum(v[a:b]) / max(1, b - a)


# ───────────────────────── las palabras y sus sonidos ─────────────────────────

def alinear(texto: str, oidas: list[dict]) -> tuple[list[dict], int]:
    """Las palabras del guion que el transcriptor ha oído tal cual, con su principio y su final."""
    guion = [(m.start(), m.end(), m.group(0)) for m in re.finditer(r"[^\W_]+", texto, flags=re.UNICODE)]
    oido = [(o, re.sub(r"[^a-z0-9]", "", sin_tildes(o["word"]))) for o in oidas]
    oido = [x for x in oido if x[1]]
    sm = difflib.SequenceMatcher(a=[sin_tildes(g[2]) for g in guion], b=[x[1] for x in oido], autojunk=False)
    res = []
    for bl in sm.get_matching_blocks():
        for k in range(bl.size):
            i = bl.a + k
            o = oido[bl.b + k][0]
            ini, fin = float(o["start"]), float(o.get("end", o["start"]))
            if fin - ini < 0.04:
                continue
            sig = guion[i + 1][2] if i + 1 < len(guion) else ""
            entre = texto[guion[i][1]: guion[i + 1][0]] if i + 1 < len(guion) else texto[guion[i][1]:]
            res.append({"i": i, "car": guion[i][0], "palabra": guion[i][2], "ini": ini, "fin": fin,
                        "sig": sin_tildes(sig), "signo": bool(re.search(r"[,.;:!?…]", entre)) or not sig})
    return res, len(guion)


def _unidades(p: str) -> list[tuple[str, float]]:
    """La palabra en sonidos aproximados, con lo que pesa cada uno al decirlo (para saber dónde cae cada letra)."""
    u: list[tuple[str, float]] = []
    i = 0
    while i < len(p):
        c, sig = p[i], p[i + 1] if i + 1 < len(p) else ""
        if c + sig in ("ch", "ll", "rr"):
            u.append((c + sig, 0.9))
            i += 2
            continue
        if c == "h":
            i += 1
            continue
        if c == "u" and i > 0 and p[i - 1] in "qg" and sig in ("e", "i"):
            i += 1
            continue
        u.append((c, 1.0 if c in VOCALES else 0.85))
        i += 1
    return u


def sonidos(p: str) -> list[dict]:
    """Las eses y las zetas de una palabra: dónde caen (de 0 a 1) y de qué clase son."""
    u = _unidades(p)
    total = sum(w for _, w in u) or 1.0
    res, ac = [], 0.0
    for k, (c, w) in enumerate(u):
        centro = (ac + w / 2) / total
        ac += w
        sig = u[k + 1][0] if k + 1 < len(u) else ""
        ant = u[k - 1][0] if k else ""
        if c == "z" or (c == "c" and sig[:1] in ("e", "i")):
            if ant == "s" or sig == "":                      # «escena» (s+z seguidas) y la z final («vez») no sirven de vara
                continue
            res.append({"clase": "z", "pos": centro, "k": k, "n": len(u)})
        elif c == "s":
            if sig[:1] in ("z", "s") or (sig == "c" and k + 2 < len(u) and u[k + 2][0][:1] in ("e", "i")):
                continue
            if sig == "":
                clase = "s_final"
            elif sig[:1] in VOCALES:
                clase = "s"
            else:
                clase = "s_coda"
            res.append({"clase": clase, "pos": centro, "k": k, "n": len(u)})
    return res


def silabas(p: str) -> int:
    """Sílabas aproximadas: grupos de vocales (dos fuertes seguidas cuentan dos)."""
    p = sin_tildes(p)
    n, i = 0, 0
    while i < len(p):
        if p[i] in VOCALES:
            n += 1
            j = i + 1
            while j < len(p) and p[j] in VOCALES:
                if p[j] in "aeo" and p[j - 1] in "aeo":
                    n += 1
                j += 1
            i = j
        else:
            i += 1
    return max(1, n)


# ───────────────────────── medir un audio ─────────────────────────

def medir_audio(audio: Path, texto: str, idioma: str = "es", oidas: list[dict] | None = None) -> dict | None:
    """Cada s y cada z del audio con su silbido medido, y las palabras estiradas. None si no hay transcriptor."""
    if oidas is None:
        oidas = palabras_de(audio, idioma)
    if not oidas:
        return None
    b = bandas(audio)
    if not b:
        return None
    n = b["n"]
    pico_total = max(b["T"]) or 1e-9
    umbral_voz = pico_total * 10 ** (-38 / 10)            # por debajo, silencio
    palabras, total = alinear(texto, oidas)

    def cuadro(t: float) -> int:
        return max(0, min(n - 1, int(round(t / DT))))

    marcas, estiradas = [], []
    for w in palabras:
        a, z = cuadro(w["ini"]), cuadro(w["fin"])
        while a < z - 3 and b["T"][a] < umbral_voz:        # el transcriptor adelanta la palabra que sigue a un silencio
            a += 1
        while z > a + 3 and b["T"][z] < umbral_voz:
            z -= 1
        if z - a < 4:
            continue
        norm = sin_tildes(w["palabra"])
        voz_s = sum(1 for i in range(a, z + 1) if b["T"][i] >= umbral_voz) * DT
        por_silaba = voz_s / silabas(w["palabra"])
        if por_silaba > ESTIRADA_AVISO_S and not norm.isdigit():
            estiradas.append({"palabra": w["palabra"], "t": round(a * DT, 2), "s_por_silaba": round(por_silaba, 2)})
        son = sonidos(norm)
        if not son:
            continue
        vocal = max(_suave(b["L"], i) for i in range(a, z + 1))
        if vocal <= 0:
            continue
        dur = z - a
        centros = [a + s["pos"] * dur for s in son]
        for j, s in enumerate(son):
            medio = max(6.0, min(12.0, 0.25 * dur))
            ini = centros[j] - medio if j == 0 else max(centros[j] - medio, (centros[j - 1] + centros[j]) / 2)
            fin = centros[j] + medio if j == len(son) - 1 else min(centros[j] + medio, (centros[j] + centros[j + 1]) / 2)
            if s["k"] == 0:
                ini = a - 6
            if s["k"] == s["n"] - 1:
                fin = z + (6 if w["signo"] else 3)
                if not w["signo"] and (w["sig"][:1] in ("s", "z") or (w["sig"][:1] == "c" and w["sig"][1:2] in ("e", "i"))):
                    continue                                # «los señores»: la s final y la que sigue son una sola
            i0, i1 = max(0, int(ini)), min(n - 1, int(math.ceil(fin)))
            if i1 <= i0:
                continue
            p = max(range(i0, i1 + 1), key=lambda i: _suave(b["H"], i))
            agudo, medio_db = _db(_suave(b["H"], p)), _db(_suave(b["M"], p))
            marcas.append({"palabra": w["palabra"], "clase": s["clase"], "t": round(p * DT, 2),
                           "silbido": round(agudo - _db(vocal), 1), "tono": round(agudo - medio_db, 1),
                           "ante_pausa": bool(w["signo"]) and s["k"] == s["n"] - 1})
    return {"palabras": total, "casadas": len(palabras), "marcas": marcas, "estiradas": estiradas}


# ───────────────────────── juzgar ─────────────────────────

def vara(mediciones: list[dict]) -> float | None:
    """El silbido de las eses fuertes del locutor (principio de sílaba): la vara con la que se mide todo lo demás."""
    eses = [m["silbido"] for med in mediciones for m in med["marcas"] if m["clase"] == "s"]
    return statistics.median(eses) if len(eses) >= 3 else None


def juzgar(med: dict, ref: float | None) -> dict:
    """Lo que se oye mal en un audio, dada la vara del locutor."""
    res = {"casa": round(med["casadas"] / max(1, med["palabras"]), 2), "sin_casar": med["palabras"] - med["casadas"], "zetas": 0, "eses": 0, "eses_finales": 0,
           "seseo": [], "dudosas": [], "caidas": [], "flojas": 0, "contraste_db": None, "brillo_s": None,
           "estiradas": [e for e in med["estiradas"] if e["s_por_silaba"] > ESTIRADA_S],
           "casi_estiradas": [e for e in med["estiradas"] if e["s_por_silaba"] <= ESTIRADA_S]}
    zs = [m for m in med["marcas"] if m["clase"] == "z"]
    ss = [m for m in med["marcas"] if m["clase"] == "s"]
    fin = [m for m in med["marcas"] if m["clase"] in ("s_final", "s_coda")]
    res["zetas"], res["eses"], res["eses_finales"] = len(zs), len(ss), len(fin)
    if ss:
        res["brillo_s"] = round(statistics.median(m["tono"] for m in ss), 1)
    if ref is None:
        return res
    if zs:
        res["contraste_db"] = round(ref - statistics.median(m["silbido"] for m in zs), 1)
    for m in ([] if _SESEANTE else zs):                  # en una voz seseante la z/c como s es lo correcto
        d = ref - m["silbido"]
        if d < SESEO_DB:
            res["seseo"].append(f"{m['palabra']} ({-d:+.0f} dB, {m['t']:.1f} s)")
        elif d < DUDA_DB:
            res["dudosas"].append(f"{m['palabra']} ({-d:+.0f} dB)")
    for m in fin + ss:
        d = ref - m["silbido"]
        if d > CAIDA_SEGURA_DB or (d > CAIDA_DB and m["tono"] < CAIDA_TONO):
            res["caidas"].append(f"{m['palabra']} ({-d:+.0f} dB, {m['t']:.1f} s)")
        elif d > CAIDA_DB:
            res["flojas"] += 1                              # floja pero con silbido: final de frase, voz que se apaga
    return res


def nota(j: dict) -> float:
    """Cuanto más baja, mejor versión: primero que diga el texto (cada palabra que el transcriptor no reconoce pesa
    más que cualquier fallo de acento), después sin seseo, sin eses caídas y sin vocales estiradas.

    Solo sirve para comparar versiones del MISMO texto: las cifras escritas con letras nunca casan con lo que el
    transcriptor escribe en número, y eso pesa igual en todas."""
    return round(15.0 * j["sin_casar"] + 8.0 * len(j["seseo"]) + 4.0 * len(j["caidas"]) + 2.0 * len(j["dudosas"])
                 + 50.0 * len(j["estiradas"])
                 + sum(40.0 * (e["s_por_silaba"] - ESTIRADA_AVISO_S) for e in j["casi_estiradas"]), 2)


def elegir(candidatas: list[tuple[Path, str]], idioma: str = "es", ref: float | None = None) -> dict:
    """De varias tomas del mismo texto, la mejor medida. candidatas: [(audio, texto)]."""
    meds = [medir_audio(a, t, idioma) for a, t in candidatas]
    if not any(meds):
        return {"elegida": 0, "motivo": "sin transcriptor: no se han podido comparar; se usa la primera", "notas": []}
    ref = ref if ref is not None else vara([m for m in meds if m])
    notas = []
    for m in meds:
        notas.append(nota(juzgar(m, ref)) if m else 999.0)
    mejor = min(range(len(notas)), key=lambda i: notas[i])
    return {"elegida": mejor, "notas": notas, "vara": ref,
            "juicios": [juzgar(m, ref) if m else None for m in meds]}


# ───────────────────────── el proyecto entero ─────────────────────────

def _cache(proy: Path) -> tuple[Path, dict]:
    ruta = proy / "voz" / "acento-medidas.json"
    return ruta, (leer_json(ruta, {}) or {})


def medir_con_cache(proy: Path, audio: Path, texto: str, idioma: str) -> dict | None:
    ruta, cache = _cache(proy)
    marca = f"a2|{audio.name}|{audio.stat().st_size}|{sin_tildes(texto)[:300]}"
    if cache.get(audio.name, {}).get("marca") == marca:
        return cache[audio.name]["medida"]
    med = medir_audio(audio, texto, idioma)
    if med:
        ruta, cache = _cache(proy)
        cache[audio.name] = {"marca": marca, "medida": med}
        ruta.parent.mkdir(parents=True, exist_ok=True)
        escribir_json(ruta, cache)
    return med


def _audio(carpeta: Path, nombre: str) -> Path | None:
    return next((carpeta / f"{nombre}{e}" for e in (".mp3", ".wav", ".m4a", ".flac") if (carpeta / f"{nombre}{e}").exists()), None)


def resumen_proyecto(proy: Path, plan: dict, por_frases: bool = False) -> dict:
    """Mide todas las tomas (o cada frase suelta, si se locutaron una a una) y dice cuánto se mueve el acento."""
    import plan as pl  # noqa: PLC0415
    configurar(plan)
    idioma = plan["video"].get("idioma", "es")
    piezas: list[tuple[str, Path, str]] = []
    for cap in plan["capitulos"]:
        for seg in cap["segmentos"]:
            if seg["tipo"] != "toma":
                continue
            frases = seg.get("frases") or [{"texto": seg["texto"]}]
            sueltas = [(n, _audio(proy / "voz", n), f["texto"]) for n, f in zip(pl.nombres_de_frases(seg), frases)]
            if por_frases and len(frases) > 1 and all(a for _, a, _ in sueltas):
                piezas += [(n, a, t) for n, a, t in sueltas]
            else:
                a = _audio(proy / "voz", f"t{seg['n']:03d}")
                if a:
                    piezas.append((f"t{seg['n']:03d}", a, seg["texto"]))
    if not piezas:
        return {"ok": False, "motivo": "todavía no hay audio de voz"}
    meds = {n: medir_con_cache(proy, a, t, idioma) for n, a, t in piezas}
    if not any(meds.values()):
        return {"ok": False, "motivo": "hace falta un transcriptor (faster-whisper o DOCUMENTAL_STT_URL) para colocar las palabras"}
    ref = vara([m for m in meds.values() if m])
    textos = {n: t for n, _, t in piezas}
    filas, seseo, caidas, estiradas = {}, [], [], []
    for n, m in meds.items():
        if not m:
            continue
        j = juzgar(m, ref)
        filas[n] = {"texto": textos[n][:70], **{k: j[k] for k in ("casa", "zetas", "eses", "eses_finales", "contraste_db", "brillo_s", "flojas")},
                    "seseo": j["seseo"], "dudosas": j["dudosas"], "caidas": j["caidas"],
                    "estiradas": [f"{e['palabra']} ({e['s_por_silaba']:.2f} s/sílaba, {e['t']:.1f} s)" for e in j["estiradas"]]}
        seseo += [f"{n}: {x}" for x in j["seseo"]]
        caidas += [f"{n}: {x}" for x in j["caidas"]]
        estiradas += [f"{n}: {x}" for x in filas[n]["estiradas"]]
    todas_z = [x["silbido"] for m in meds.values() if m for x in m["marcas"] if x["clase"] == "z"]
    todas_fin = [x["silbido"] for m in meds.values() if m for x in m["marcas"] if x["clase"] in ("s_final", "s_coda")]
    brillos = [f["brillo_s"] for f in filas.values() if f["brillo_s"] is not None and f["eses"] >= 2]
    con_z = [n for n, f in filas.items() if f["zetas"]]
    con_fin = [n for n, f in filas.items() if f["eses_finales"]]
    res = {"ok": True, "piezas": len(filas), "unidad": "frase" if por_frases else "toma",
           "vara_s_db": round(ref, 1) if ref is not None else None,
           "contraste_z_s_db": round(ref - statistics.median(todas_z), 1) if ref is not None and todas_z else None,
           "eses_finales_db": round(statistics.median(todas_fin) - ref, 1) if ref is not None and todas_fin else None,
           "zetas_medidas": len(todas_z), "eses_finales_medidas": len(todas_fin),
           "seseo": seseo, "eses_caidas": caidas, "estiradas": estiradas,
           "reparto": {"con_seseo": sorted({x.split(":")[0] for x in seseo}), "de_las_que_tienen_z": len(con_z),
                       "con_eses_caidas": sorted({x.split(":")[0] for x in caidas}), "de_las_que_tienen_s_final": len(con_fin)},
           "brillo_s": {"de": round(min(brillos), 1), "a": round(max(brillos), 1),
                        "desviacion_db": round(statistics.pstdev(brillos), 1)} if len(brillos) > 1 else None,
           "filas": filas}
    res["lectura"] = lectura(res)
    escribir_json(proy / "voz" / "acento.json", res)
    return res


def lectura(res: dict) -> str:
    """El resultado en dos frases, para quien dirige."""
    if res.get("vara_s_db") is None:
        return "Hay muy pocas eses para medir el acento de esta voz."
    partes = []
    c = res.get("contraste_z_s_db")
    if _SESEANTE:
        partes.append("voz seseante (acento de México o América): la z/c como s no cuenta como fallo")
    elif c is not None:
        partes.append(f"de fondo, la z/c suena {c:.0f} dB más floja que la s" + (" (distingue: castellano de España)" if c >= DUDA_DB
                      else " (apenas distingue: suena a seseo)"))
    rep, u = res["reparto"], res["unidad"]
    if res["seseo"]:
        partes.append(f"pero {len(res['seseo'])} de {res['zetas_medidas']} z/c se dicen como s, en {len(rep['con_seseo'])} "
                      f"{u}(s): {', '.join(rep['con_seseo'])}")
    if res["eses_caidas"]:
        partes.append(f"{len(res['eses_caidas'])} de {res['eses_finales_medidas']} eses de final de sílaba no suenan, en "
                      f"{len(rep['con_eses_caidas'])} {u}(s): {', '.join(rep['con_eses_caidas'])}")
    if res["estiradas"]:
        partes.append(f"{len(res['estiradas'])} palabra(s) estirada(s)")
    if res["seseo"] or res["eses_caidas"]:
        partes.append("el acento no es el mismo en todas: esas son las que suenan a otro sitio")
    elif not res["estiradas"]:
        partes.append("sin seseo, eses caídas ni vocales estiradas: el acento se mantiene")
    return "; ".join(partes) + "."


def main() -> None:
    asegurar_utf8()
    import argparse  # noqa: PLC0415
    ap = argparse.ArgumentParser(description="Mide el acento de la locución: z/c frente a s, eses finales y vocales estiradas.")
    ap.add_argument("orden", choices=["proyecto", "audio"])
    ap.add_argument("--proyecto")
    ap.add_argument("--frases", action="store_true", help="cada frase suelta (t001a, t001b…) en vez de la toma unida")
    ap.add_argument("--audio")
    ap.add_argument("--texto")
    ap.add_argument("--idioma", default="es")
    ap.add_argument("--volcado", action="store_true", help="con `audio`: cada s y cada z medida")
    ap.add_argument("--vara", type=float, help="con `audio`: el silbido de las eses del locutor, si ya se conoce")
    a = ap.parse_args()
    if a.orden == "audio":
        if not a.audio or not a.texto:
            raise SystemExit("faltan --audio y --texto")
        med = medir_audio(Path(a.audio), a.texto, a.idioma)
        if not med:
            print(json.dumps({"ok": False, "motivo": "sin transcriptor o sin audio legible"}, ensure_ascii=False))
            return
        ref = a.vara
        if ref is None and a.proyecto:
            ref = (leer_json(Path(a.proyecto).resolve() / "voz" / "acento.json", {}) or {}).get("vara_s_db")
        if ref is None:
            ref = vara([med])
        j = juzgar(med, ref)
        j["vara_s_db"] = ref
        if ref is None:
            j["aviso"] = ("este audio trae muy pocas eses fuertes para medirse con ellas: no se ha podido juzgar ni el seseo ni "
                          "las eses caídas (pasa --proyecto o --vara con la del locutor)")
        if a.volcado:
            j["marcas"] = med["marcas"]
        print(json.dumps({"ok": True, **j, "nota": nota(j)}, ensure_ascii=False))
        return
    if not a.proyecto:
        raise SystemExit("falta --proyecto")
    import plan as pl  # noqa: PLC0415
    proy = Path(a.proyecto).resolve()
    res = resumen_proyecto(proy, pl.leer(proy / "plan.txt"), a.frases)
    corto = {k: v for k, v in res.items() if k != "filas"}
    corto["detalle"] = str(proy / "voz" / "acento.json")
    print(json.dumps(corto, ensure_ascii=False))


if __name__ == "__main__":
    main()
