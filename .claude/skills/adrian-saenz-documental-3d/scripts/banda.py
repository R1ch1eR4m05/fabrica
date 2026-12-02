"""La banda sonora del documental: una pista propia para la intro, cuadrada con el montaje, y una pista por tramo.

  python banda.py --proyecto <carpeta> [--medir]

Lee la música que pide el plan (`@musica`, ya en montaje/montaje.json después de `plan.py montar`) y las marcas
`musica:` de los planos:

  @musica intro=musica/opciones/543.mp3 [sube=5] [rompe=24.61 frase=7.5 cumbre=69.61]
  @musica pista=musica/opciones/597.mp3 desde=c02          (desde: c02, c05+12, 340, fin)
  @musica pista=musica/opciones/577.mp3 desde=c03
  @musica pista=musica/opciones/601.mp3 desde=fin          (fin: arranca para acabar con el vídeo; si la pista se
                                                            apaga sola y acaba muda, cuenta desde donde deja de sonar)
  @musica cruce=3 nivel=-18                                 (fundido entre pistas, s; sonoridad del resto, LUFS)

  V @k02.5 | trans: flash | musica: rompe | sfx: mazo       ← la intro rompe al entrar este plano (si no hay marca:
                                                              el primer plano con `trans: flash` del capítulo 1)
  T titulo | LA FIEBRE DE LOS TULIPANES | musica: cumbre    ← su cumbre cae aquí (si no: el último plano del capítulo 1)
  G piezas/x.html | … | musica: baja 0.5                    ← la música baja mientras dura el plano y vuelve
  G piezas/y.html | … | musica: baja 0.32 "Casi nada de eso es verdad" 2.0
                                                            ← baja cuando se dice la frase, esos segundos

LA INTRO. Una pista que arranca contenida, rompe y tiene una cumbre (búscala con compas.py). Si no le das `rompe`,
`frase` y `cumbre`, los mide: rompe en el golpe fuerte más cercano a la gran subida, una frase son cuatro compases
(16 pulsos) y la cumbre, el múltiplo de frase más cercano a lo más alto de la curva. Se coloca para que rompa en el
plano de `musica: rompe` y culmine en el de `musica: cumbre`. Entre los dos el montaje tiene unos segundos y la pista
otros: se repiten o se quitan medias frases (dos compases, empalmadas en el compás con 40 ms de fundido, nunca las del
arranque ni las de antes de la cumbre) y lo que quede, hasta un 3 %, se absorbe cambiando un pelo el tempo (atempo,
sin cambiar el tono). Si aún sobra o falta, dice cuánta pausa poner o quitar en la locución de la intro. Va `sube` dB
por encima del resto (5 por defecto) y se apaga cuando entra la primera pista.

EL RESTO. Cada pista suena desde su `desde` hasta la siguiente, llevada a `nivel` LUFS con una ganancia fija (medida
en el trozo que suena), con fundido cruzado de `cruce` segundos. Si una pista es más corta que su tramo, se encadena
consigo misma con un fundido largo.

Deja musica/musica.mp3 (la que usa render.py) y musica/musica.json (qué suena, en qué tramo y su licencia: para la
descripción). Se vuelve a lanzar cada vez que cambie la duración de un capítulo. La voz manda igual: render.py agacha
la música mientras se habla.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from comun import SKILL_DIR, asegurar_utf8, correr, duracion, ejecutable, escribir_json, ffmpeg, leer_json  # noqa: E402

ANTES = 0.03          # el corte de cada trozo, un pelo antes del golpe del compás
CRUZA = 0.04          # lo que se pisan dos trozos al empalmar (cada uno se alarga eso: no se pierde tiempo)
TOLERANCIA = 0.12     # lo que puede sobrar o faltar sin tocar el tempo (s)
ESTIRA_MAX = 0.03     # cuánto puede cambiar el tempo del tramo de la intro para cuadrar (3 %)


class ErrorBanda(Exception):
    pass


# ───────────────────────── la intro ─────────────────────────

def medir_intro(archivo: Path) -> dict:
    """rompe, frase y cumbre de una pista, medidos con compas.py."""
    import compas  # noqa: PLC0415
    m = compas.medir(compas.leer(archivo))
    rompe = float(m["rompe"]["t"])
    fuertes = [g["t"] for g in m["golpes"] if g["fuerza"] >= 0.5 and abs(g["t"] - rompe) <= 1.5]
    if fuertes:
        rompe = min(fuertes, key=lambda t: abs(t - rompe))
    frase = 16 * float(m["pulso"] or 0.5)
    while frase < 4.5:
        frase *= 2
    while frase > 16:
        frase /= 2
    # el pulso sale con la resolución del análisis (unos 23 ms): seis frases después ya son medio segundo. Se afina con
    # los golpes de verdad: los fuertes caen en múltiplos de frase desde que rompe; se ajusta la frase a ellos
    for _ in range(2):
        pares = [(round((g["t"] - rompe) / frase), g["t"] - rompe) for g in m["golpes"]
                 if g["fuerza"] >= 0.35 and g["t"] > rompe + frase / 2]
        pares = [(k, d) for k, d in pares if k >= 1 and abs(d - k * frase) <= 0.3]
        if len(pares) >= 2:
            frase = sum(k * d for k, d in pares) / sum(k * k for k, _ in pares)
    k = max(1, round((float(m["cumbre"]) - rompe) / frase))
    return {"rompe": round(rompe, 2), "frase": round(frase, 3), "cumbre": round(rompe + k * frase, 2), "tempo": m["tempo"],
            "sube_db_al_romper": m["rompe"]["sube_db"], "cumbre_medida": m["cumbre"], "duracion": m["duracion"]}


def _orden_repetibles(mitades: int) -> list[int]:
    """Qué medias frases se repiten (o se quitan) y en qué orden: por parejas (frases enteras) desde el centro del
    tramo, nunca las dos primeras (el arranque) ni las dos últimas (lo que lleva a la cumbre)."""
    parejas = [(k, k + 1) for k in range(2, mitades - 3, 2)]
    centro = (len(parejas) - 1) / 2
    orden = [p for _, p in sorted(enumerate(parejas), key=lambda ip: (abs(ip[0] - centro), ip[0]))]
    return [x for a, b in orden for x in (b, a)]


def plan_intro(intro: dict, golpe: float, titulo: float) -> dict:
    """Cómo se corta la pista de la intro para que rompa en `golpe` y culmine en `titulo` (segundos del vídeo)."""
    rompe, frase, cumbre = intro["rompe"], intro["frase"], intro["cumbre"]
    media = frase / 2
    mitades = round((cumbre - rompe) / media)
    hueco = titulo - golpe
    if hueco <= media * 2:
        raise ErrorBanda(f"entre el plano que rompe ({golpe:.2f} s) y el de la cumbre ({titulo:.2f} s) solo hay {hueco:.2f} s")
    repetibles = _orden_repetibles(mitades)
    n = round((hueco - mitades * media) / media)
    if abs(n) > len(repetibles):
        raise ErrorBanda(f"la intro tiene {hueco:.1f} s entre el golpe y el título y la pista {mitades * media:.1f} s entre que rompe "
                         f"y su cumbre: no se cuadra repitiendo o quitando frases. Elige otra pista o cambia la intro")
    orden = list(range(mitades))
    if n > 0:
        for f in sorted(repetibles[:n], reverse=True):
            orden.insert(orden.index(f) + 1, f)
    elif n < 0:
        for f in repetibles[:-n]:
            orden.remove(f)
    sale = len(orden) * media
    estira = sale / hueco                                    # atempo: > 1 acelera (más corto), < 1 frena
    if abs(sale - hueco) <= TOLERANCIA:
        estira = 1.0
    elif abs(estira - 1) > ESTIRA_MAX:
        falta = hueco - sale
        raise ErrorBanda(f"entre el golpe y el título hay {hueco:.2f} s y la pista da {sale:.2f} s: "
                         f"{'quita' if falta > 0 else 'añade'} {abs(falta):.2f} s de pausa en la locución de la intro "
                         "(`pausa:` de una toma o `[0.6]` entre frases) y vuelve a montar")
    return {"mitades": orden, "media": media, "repetidas": n, "estira": round(estira, 4), "hueco": round(hueco, 3)}


def filtro_intro(intro: dict, corte: dict, golpe: float) -> tuple[str, float]:
    """El filtro que corta y empalma la pista de la intro. Devuelve el filtro (de [0:a] a [intro0]) y el retardo con
    que entra en el vídeo (si el golpe cae más tarde de lo que la pista tarda en romper, la pista arranca después)."""
    rompe, cumbre, media = intro["rompe"], intro["cumbre"], corte["media"]
    desde = rompe - golpe                                    # segundo de la pista que suena en el segundo 0 del vídeo
    retardo = max(0.0, -desde)
    trozos: list[tuple[float, float | None, bool]] = [(max(0.0, desde), rompe - ANTES + CRUZA, False)]
    trozos += [(rompe + f * media - ANTES, rompe + (f + 1) * media - ANTES + CRUZA, True) for f in corte["mitades"]]
    trozos.append((cumbre - ANTES, None, False))
    partes = []
    for i, (a, b, central) in enumerate(trozos):
        tempo = f",atempo={corte['estira']:.4f}" if central and corte["estira"] != 1.0 else ""
        partes.append(f"[0:a]atrim={a:.4f}{'' if b is None else f':{b:.4f}'},asetpts=PTS-STARTPTS{tempo}[t{i}]")
    cadena = "[t0]"
    for i in range(1, len(trozos)):
        partes.append(f"{cadena}[t{i}]acrossfade=d={CRUZA:.2f}:c1=tri:c2=tri[x{i}]")
        cadena = f"[x{i}]"
    partes.append(f"{cadena}aresample=44100,aformat=sample_fmts=fltp:channel_layouts=stereo[intro0]")
    return ";".join(partes), retardo


def retrasar(entrada: str, segundos: float, salida: str, n: str) -> str:
    """`entrada` empieza `segundos` más tarde, con silencio delante. Con concat y no con `adelay`: en ffmpeg 8, un
    `adelay` detrás de un `acrossfade` (o de `loudnorm`) pone el silencio al final y deja la pista donde estaba."""
    if segundos <= 0.0005:
        return f"{entrada}anull[{salida}]"
    return (f"anullsrc=r=44100:cl=stereo,atrim=0:{segundos:.4f},aformat=sample_fmts=fltp:channel_layouts=stereo[sil{n}];"
            f"[sil{n}]{entrada}concat=n=2:v=0:a=1[{salida}]")


def sonoridad(archivo: Path, desde: float, dura: float) -> float:
    ff = ejecutable("ffmpeg") or "ffmpeg"
    r = correr([ff, "-hide_banner", "-nostats", "-ss", f"{max(0.0, desde):.2f}", "-t", f"{dura:.2f}", "-i", str(archivo),
                "-af", "ebur128", "-f", "null", "-"], timeout=300)
    m = re.findall(r"I:\s*(-?[0-9.]+) LUFS", r.stderr or "")
    return float(m[-1]) if m else -18.0


def cola_muda(archivo: Path, dura: float, umbral: float = -45.0) -> float:
    """Segundos mudos con que acaba una pista. Muchas de Mixkit se apagan solas y dejan 8-10 s de silencio: con
    `desde=fin` contados como música, la última frase del vídeo se quedaba sin ella (en los tulipanes lo tapaba el
    paréntesis de Audible del final; sin él, la frase de cierre sonaba a palo seco)."""
    ff = ejecutable("ffmpeg") or "ffmpeg"
    desde = max(0.0, dura - 40.0)
    r = correr([ff, "-hide_banner", "-nostats", "-ss", f"{desde:.2f}", "-i", str(archivo),
                "-af", f"silencedetect=noise={umbral:.0f}dB:d=0.5", "-f", "null", "-"], timeout=300)
    texto = r.stderr or ""
    inicios = [float(x) for x in re.findall(r"silence_start:\s*(-?[0-9.]+)", texto)]
    finales = [float(x) for x in re.findall(r"silence_end:\s*(-?[0-9.]+)", texto)]
    if not inicios:
        return 0.0
    # el último silencio cuenta si llega al final (ffmpeg cierra con silence_end al acabar el archivo, o no lo pone)
    if len(finales) >= len(inicios) and finales[-1] < (dura - desde) - 0.3:
        return 0.0
    return max(0.0, dura - (desde + inicios[-1]))


# ───────────────────────── el resto ─────────────────────────

def segundo(desde: str, caps: list[dict], total: float, dura_pista: float, cola: float = 0.0) -> float:
    """`c02`, `c05+12`, `340` o `fin` → segundo del vídeo en que arranca la pista. Con `fin`, lo que deja de sonar
    (la pista menos su `cola` muda, y al menos 2 s) cae con el final del vídeo."""
    d = str(desde or "").strip().lower()
    if d == "fin":
        return max(0.0, total - (dura_pista - max(2.0, cola)))
    m = re.fullmatch(r"(c\d+)\s*([+-]\s*[0-9.]+)?", d)
    if m:
        cap = next((c for c in caps if c["id"] == m.group(1)), None)
        if cap is None:
            raise ErrorBanda(f"@musica desde={desde}: no hay capítulo {m.group(1)}")
        return float(cap["inicio"]) + (float(m.group(2).replace(" ", "")) if m.group(2) else 0.0)
    try:
        return float(d.replace(",", "."))
    except ValueError:
        raise ErrorBanda(f"@musica desde={desde}: se espera c02, c05+12, un segundo o fin") from None


def valle(a: float, b: float, bajo: float, sube: float = 0.4, baja: float = 0.6) -> str:
    """Baja en `sube` s desde `a` hasta `bajo` y vuelve a 1 justo en `b` (empieza a subir `baja` s antes)."""
    c = max(a + sube, b - baja)
    return (f"if(lt(t,{a:.2f}),1,if(lt(t,{a + sube:.2f}),1-{1 - bajo:.3f}*(t-{a:.2f})/{sube:.2f},if(lt(t,{c:.2f}),{bajo:.3f},"
            f"if(lt(t,{b:.2f}),{bajo:.3f}+{1 - bajo:.3f}*(t-{c:.2f})/{max(0.05, b - c):.2f},1))))")


def info_pista(proy: Path, archivo: Path) -> dict:
    """Título, artista y licencia de una pista, si salió del catálogo de Mixkit (musica/opciones.json)."""
    mixkit = {"licencia": "Mixkit Stock Music Free License", "licencia_url": "https://mixkit.co/license/#musicFree"}
    for o in leer_json(proy / "musica" / "opciones.json", []) or []:
        if Path(o.get("archivo", "")).name == archivo.name:
            return {"titulo": o.get("titulo"), "artista": o.get("artista"), **mixkit}
    if archivo.stem.isdigit():                              # musica.py las guarda con su número de Mixkit
        for o in (leer_json(SKILL_DIR / "assets" / "mixkit-catalogo.json", {}) or {}).get("pistas", []):
            if str(o.get("id")) == archivo.stem:
                return {"titulo": o.get("titulo"), "artista": o.get("artista"), **mixkit}
    return {"titulo": archivo.stem, "artista": None, "licencia": "la del archivo (compruébala)"}


# ───────────────────────── todo junto ─────────────────────────

def banda(proy: Path, solo_medir: bool = False) -> dict:
    m = leer_json(proy / "montaje" / "montaje.json")
    if not m:
        raise ErrorBanda("falta montaje/montaje.json: lanza antes `plan.py montar`")
    mus = m.get("musica") or {}
    if not mus.get("intro") and not mus.get("pistas"):
        raise ErrorBanda("el plan no pide música: añade a la cabecera `@musica intro=…` y/o `@musica pista=… desde=…`")
    caps = m["capitulos"]
    total = float(m["duracion"])
    nivel = float(mus.get("nivel", -18.0))
    cruce = float(mus.get("cruce", 3.0))
    marcas = [(c, p, p["musica"]) for c in caps for p in c["planos"] if p.get("musica")]
    res: dict = {"duracion": round(total, 2)}
    entradas: list[str] = []
    filtros: list[str] = []
    capas: list[str] = []
    descripcion: list[dict] = []
    inicio_pistas = None

    # las pistas del resto: dónde arranca cada una y cuánto suena
    pistas = []
    for pz in mus.get("pistas") or []:
        archivo = (proy / pz["archivo"]).resolve() if not Path(pz["archivo"]).is_absolute() else Path(pz["archivo"])
        if not archivo.exists():
            raise ErrorBanda(f"no existe la pista {pz['archivo']}")
        d = duracion(archivo)
        cola = cola_muda(archivo, d) if str(pz["desde"] or "").strip().lower() == "fin" else 0.0
        if cola > 2.0:
            res["cola_muda_fin"] = round(cola, 1)
        pistas.append({"archivo": archivo, "dura": d, "desde": segundo(pz["desde"] or "0", caps, total, d, cola)})
    pistas.sort(key=lambda x: x["desde"])
    if pistas:
        inicio_pistas = pistas[0]["desde"]

    # 1. la intro
    if mus.get("intro"):
        cfg = mus["intro"]
        archivo = (proy / cfg["archivo"]).resolve() if not Path(cfg["archivo"]).is_absolute() else Path(cfg["archivo"])
        if not archivo.exists():
            raise ErrorBanda(f"no existe la pista de la intro {cfg['archivo']}")
        medida = medir_intro(archivo)
        intro = {k: float(cfg.get(k, medida[k])) for k in ("rompe", "frase", "cumbre")}
        c1 = caps[0]
        golpe_p = next((p for c, p, mk in marcas if c is c1 and mk["que"] == "rompe"), None) or \
            next((p for p in c1["planos"] if p.get("trans") == "flash"), None)
        if golpe_p is None:
            raise ErrorBanda("no sé dónde rompe la intro: marca el plano del golpe con `musica: rompe` (o ponle `trans: flash`)")
        cumbre_p = next((p for c, p, mk in marcas if c is c1 and mk["que"] == "cumbre"), None) or c1["planos"][-1]
        golpe = float(c1["inicio"]) + float(golpe_p["t"])
        titulo = float(c1["inicio"]) + float(cumbre_p["t"])
        corte = plan_intro(intro, golpe, titulo)
        res["intro"] = {"pista": archivo.name, "medida": medida, "usada": intro, "golpe_en": round(golpe, 2),
                        "cumbre_en": round(titulo, 2), "medias_frases": corte["repetidas"], "tempo_cambiado_pct":
                        round((corte["estira"] - 1) * 100, 2)}
        if solo_medir:
            return res
        filtro, retardo = filtro_intro(intro, corte, golpe)
        entradas += ["-i", str(archivo)]
        filtros.append(filtro)
        # cuánto se sube: su parte fuerte (desde que rompe), a la sonoridad del resto más `sube`
        tmp = proy / "musica" / ".intro.wav"
        ffmpeg("-i", str(archivo), "-filter_complex", filtro, "-map", "[intro0]", str(tmp), timeout=600)
        fuerte = sonoridad(tmp, golpe - retardo + 1.0, min(40.0, max(5.0, titulo - golpe)))
        tmp.unlink(missing_ok=True)
        ganancia = nivel + float(cfg.get("sube", 5.0)) - fuerte
        # después de la cumbre la pista se apaga sola: se la deja sonar (hasta 17,5 s, con fundido de 4 al final), pisando
        # la entrada en fundido de la primera pista
        cola = max(4.0, float(medida["duracion"]) - intro["cumbre"])
        fin_intro = min(total, titulo + min(cola, 17.5))
        filtros.append(retrasar("[intro0]", retardo, "intro1", "i"))
        filtros.append(f"[intro1]volume={ganancia:.2f}dB,afade=t=out:st={max(0.0, fin_intro - 4.0):.3f}:d=4,"
                       f"apad=whole_dur={total:.3f},atrim=0:{total:.3f}[intro]")
        capas.append("[intro]")
        res["intro"]["sube_db"] = round(ganancia, 1)
        descripcion.append({**info_pista(proy, archivo), "tramo": f"0:00-{int(fin_intro // 60)}:{int(fin_intro % 60):02d}",
                            "uso": "intro"})
    elif solo_medir:
        return {**res, "aviso": "el plan no lleva `@musica intro=`: no hay intro que medir"}

    # 2. el resto: cada pista de su `desde` a la siguiente, con fundido cruzado
    if pistas:
        bordes = [p["desde"] for p in pistas] + [total]
        etiquetas = []
        for i, pz in enumerate(pistas):
            largo = bordes[i + 1] - bordes[i] + (cruce if i < len(pistas) - 1 else 0.0)
            if largo <= cruce:
                raise ErrorBanda(f"la pista {pz['archivo'].name} empieza a los {pz['desde']:.1f} s y la siguiente casi a la vez")
            k = len(entradas) // 2
            entradas += ["-i", str(pz["archivo"])]
            veces = 1
            while veces * pz["dura"] - (veces - 1) * 4.0 < largo:
                veces += 1
            # a `nivel` LUFS con loudnorm, que además sube los arranques muy suaves de algunas pistas (una de clásica que
            # empieza casi en silencio dejaría el capítulo sin música diez segundos). Los retrasos van con concat
            # (`retrasar`), no con `adelay`, que detrás de loudnorm o acrossfade se descoloca
            base = (f"[{k}:a]loudnorm=I={nivel:.0f}:TP=-2:LRA=11,aresample=44100,"
                    "aformat=sample_fmts=fltp:channel_layouts=stereo")
            if veces == 1:
                filtros.append(f"{base},atrim=0:{largo:.3f},asetpts=PTS-STARTPTS[p{i}]")
            else:                                          # más corta que su tramo: se encadena consigo misma
                copias = "".join(f"[c{i}_{j}]" for j in range(veces))
                filtros.append(f"{base},asplit={veces}{copias}")
                cad = f"[c{i}_0]"
                for j in range(1, veces):
                    filtros.append(f"{cad}[c{i}_{j}]acrossfade=d=4:c1=tri:c2=tri[e{i}_{j}]")
                    cad = f"[e{i}_{j}]"
                filtros.append(f"{cad}atrim=0:{largo:.3f},asetpts=PTS-STARTPTS[p{i}]")
            etiquetas.append(f"[p{i}]")
            fin = bordes[i + 1]
            descripcion.append({**info_pista(proy, pz["archivo"]), "uso": "resto", "en_bucle": veces > 1,
                                "tramo": f"{int(pz['desde'] // 60)}:{int(pz['desde'] % 60):02d}-{int(fin // 60)}:{int(fin % 60):02d}"})
        cad = etiquetas[0]
        for i in range(1, len(etiquetas)):
            filtros.append(f"{cad}{etiquetas[i]}acrossfade=d={cruce:.2f}:c1=tri:c2=tri[r{i}]")
            cad = f"[r{i}]"
        entra = 6.0 if mus.get("intro") else 1.5
        filtros.append(f"{cad}afade=t=in:d={entra:.1f},afade=t=out:st={max(0.0, total - inicio_pistas - 4.0):.3f}:d=4[resto0]")
        filtros.append(retrasar("[resto0]", inicio_pistas, "resto1", "r"))
        filtros.append(f"[resto1]apad=whole_dur={total:.3f},atrim=0:{total:.3f}[resto]")
        capas.append("[resto]")
        res["cambios_de_pista_en"] = [round(p["desde"], 1) for p in pistas]

    # 3. donde baja: los planos con `musica: baja` (todo el plano, o al decirse su frase)
    valles, avisos = [], []
    for c, p, mk in marcas:
        if mk["que"] != "baja":
            continue
        t0 = float(c["inicio"]) + float(p["t"])
        if mk.get("en"):
            if mk.get("t") is None:
                avisos.append(f"línea {p.get('_ln', '?')}: no encuentro «{mk['en']}» en la locución: esa bajada no se hace")
                continue
            a = t0 + float(mk["t"]) - 0.25
            valles.append((a, a + float(mk.get("dura", 2.0)) + 0.25, float(mk.get("nivel", 0.32))))
        else:
            valles.append((t0, t0 + float(p["d"]), float(mk.get("nivel", 0.5))))
    volumen = "*".join(valle(a, b, bajo) for a, b, bajo in valles)
    mezcla = "".join(capas)
    if len(capas) > 1:
        mezcla += f"amix=inputs={len(capas)}:normalize=0:dropout_transition=0,"
    mezcla += f"atrim=0:{total:.3f}" + (f",volume='{volumen}':eval=frame" if volumen else "") + "[out]"
    filtros.append(mezcla)

    carpeta = proy / "musica"
    carpeta.mkdir(parents=True, exist_ok=True)
    guion = carpeta / ".banda.filtro.txt"
    guion.write_text(";\n".join(filtros), encoding="utf-8")
    salida = carpeta / "musica.mp3"
    ffmpeg(*entradas, "-filter_complex_script", str(guion), "-map", "[out]", "-c:a", "libmp3lame", "-b:a", "192k",
           str(salida), timeout=1800)                       # el filtro se queda en musica/.banda.filtro.txt, por si hay que mirarlo
    dura = duracion(salida)
    if abs(dura - total) > 0.3:
        avisos.append(f"la banda dura {dura:.2f} s y el vídeo {total:.2f} s")
    res.update({"archivo": str(salida), "bajadas": [[round(a, 2), round(b, 2), bajo] for a, b, bajo in valles], "avisos": avisos})
    escribir_json(carpeta / "musica.json", {"banda": True, "archivo": str(salida), "duracion": round(dura, 1), "pistas": descripcion,
                                            "licencia": "Mixkit Stock Music Free License (sin atribución obligatoria)"})
    return res


def main() -> None:
    asegurar_utf8()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--proyecto", required=True)
    ap.add_argument("--medir", action="store_true", help="solo mide la intro y dice cómo la cuadraría, sin escribir nada")
    a = ap.parse_args()
    try:
        res = banda(Path(a.proyecto).resolve(), a.medir)
    except ErrorBanda as e:
        print(json.dumps({"error": str(e)}, ensure_ascii=False))
        sys.exit(2)
    print(json.dumps(res, ensure_ascii=False))


if __name__ == "__main__":
    main()
