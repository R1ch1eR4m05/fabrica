"""El reloj de la narración: en qué segundo se dice cada palabra de cada toma.

Lo usa plan.py para que un plano entre justo cuando se nombra lo que enseña (`en: "palabra"`).
Hay dos formas de saberlo, de mejor a peor:

  1. Con un transcriptor (Whisper): tiempos reales de cada palabra, casados con el texto del
     guion. Se usa si está instalado `faster-whisper` o si la variable DOCUMENTAL_STT_URL apunta
     a un servicio compatible con OpenAI (…/v1/audio/transcriptions).
  2. Sin transcriptor: se miden los silencios de la toma y se casan con la puntuación del texto;
     entre silencio y silencio se reparte según lo que se tarda en decir cada trozo (las cifras
     cuentan por lo que duran dichas, no por sus dígitos). Error típico: 0,1-0,3 s.

  python voz.py medir --proyecto <carpeta>      mide las tomas nuevas y dice con qué método

Y la voz por bloques (lo que mantiene el mismo acento de principio a fin): la locución se pide
a Higgsfield en párrafos largos, no frase a frase, y aquí se trocea de vuelta en sus tomas
cortando en los silencios (`bloques_de`, `trocear_bloque`, `montar_bloques`). El porqué y el
manejo, en references/voz.md.

  python voz.py cata --proyecto <carpeta> [--capitulo 1]            tandas para probar la voz antes de locutar todo
  python voz.py cata-recoger --proyecto <carpeta> --resultados r.json
"""
from __future__ import annotations

import difflib
import json
import os
import re
import sys
import unicodedata
import urllib.request
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from comun import asegurar_utf8, correr, duracion, ejecutable, escribir_json, leer_json, log  # noqa: E402

PALABRAS_S = {"es": 2.55, "en": 2.7, "fr": 2.6, "de": 2.3, "it": 2.6, "pt": 2.6}
PUNTUACION = re.compile(r"[,.;:!?…]+[\"'»)\]]*(?:\s+|$)")


def sin_tildes(s: str) -> str:
    return unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode("ascii").lower()


# ───────────────────────── lo que pesa cada carácter al decirlo ─────────────────────────

def pesos(texto: str) -> list[float]:
    """Peso de cada carácter: 1 por letra; las cifras, lo que ocupan dichas en voz alta."""
    w = [1.0 if not c.isspace() else 0.6 for c in texto]
    for m in re.finditer(r"\d[\d.,]*\d|\d", texto):
        cifra = m.group(0)
        digitos = [c for c in cifra if c.isdigit()]
        no_cero = sum(1 for c in digitos if c != "0")
        dicho = 3.0 + 7.0 * no_cero + (4.0 if len(digitos) >= 4 and no_cero < len(digitos) else 0.0)
        for i in range(m.start(), m.end()):
            w[i] = dicho / (m.end() - m.start())
    return w


def acumulado(w: list[float]) -> list[float]:
    ac, s = [0.0], 0.0
    for x in w:
        s += x
        ac.append(s)
    return ac


# ───────────────────────── medir una toma ─────────────────────────

def pausas_de(audio: Path) -> list[tuple[float, float]]:
    return silencios(audio)


def silencios(audio: Path, ruido_db: float = -34.0, minimo: float = 0.16) -> list[tuple[float, float]]:
    ff = ejecutable("ffmpeg") or "ffmpeg"
    r = correr([ff, "-hide_banner", "-i", str(audio), "-af", f"silencedetect=noise={ruido_db:g}dB:d={minimo:g}", "-f", "null", "-"],
               timeout=300)
    ini = [float(x) for x in re.findall(r"silence_start: (-?[0-9.]+)", r.stderr or "")]
    fin = [float(x) for x in re.findall(r"silence_end: (-?[0-9.]+)", r.stderr or "")]
    unidas: list[tuple[float, float]] = []
    for a, b in zip(ini, fin):
        if unidas and a - unidas[-1][1] < 0.08:        # un chasquido de milisegundos no parte un silencio en dos
            unidas[-1] = (unidas[-1][0], b)
        else:
            unidas.append((a, b))
    return unidas


_modelo = None


def _whisper_local(audio: Path, idioma: str) -> list[dict] | None:
    global _modelo
    try:
        from faster_whisper import WhisperModel  # type: ignore
    except Exception:  # noqa: BLE001
        return None
    try:
        if _modelo is None:
            _modelo = WhisperModel(os.environ.get("DOCUMENTAL_WHISPER", "base"), device="cpu", compute_type="int8")
        segmentos, _ = _modelo.transcribe(str(audio), language=idioma or None, word_timestamps=True)
        return [{"word": p.word, "start": float(p.start), "end": float(p.end)} for s in segmentos for p in (s.words or [])]
    except Exception as e:  # noqa: BLE001
        log(f"[voz] faster-whisper no pudo con {audio.name}: {e}")
        return None


def _whisper_servicio(audio: Path, idioma: str, url: str) -> list[dict] | None:
    """Servicio compatible con OpenAI: POST <url>/v1/audio/transcriptions (multipart)."""
    limite = uuid.uuid4().hex
    campos = {"model": "whisper-1", "response_format": "verbose_json", "timestamp_granularities[]": "word"}
    if idioma:
        campos["language"] = idioma
    cuerpo = b""
    for k, v in campos.items():
        cuerpo += f'--{limite}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode()
    cuerpo += (f'--{limite}\r\nContent-Disposition: form-data; name="file"; filename="{audio.name}"\r\n'
               f"Content-Type: application/octet-stream\r\n\r\n").encode() + audio.read_bytes() + f"\r\n--{limite}--\r\n".encode()
    req = urllib.request.Request(url.rstrip("/") + "/v1/audio/transcriptions", data=cuerpo,
                                 headers={"Content-Type": f"multipart/form-data; boundary={limite}",
                                          "Authorization": "Bearer " + os.environ.get("DOCUMENTAL_STT_KEY", "local")})
    try:
        with urllib.request.urlopen(req, timeout=600) as r:
            datos = json.load(r)
    except Exception as e:  # noqa: BLE001
        log(f"[voz] el transcriptor de {url} no respondió: {e}")
        return None
    palabras = datos.get("words") or [w for s in datos.get("segments", []) for w in s.get("words", [])]
    return [{"word": w.get("word", ""), "start": float(w.get("start", 0)), "end": float(w.get("end", w.get("start", 0)))}
            for w in palabras] or None


def palabras_de(audio: Path, idioma: str) -> list[dict] | None:
    url = os.environ.get("DOCUMENTAL_STT_URL", "").strip()
    if url:
        p = _whisper_servicio(audio, idioma, url)
        if p:
            return p
    return _whisper_local(audio, idioma)


def casar(texto: str, oidas: list[dict]) -> list[list[float]]:
    """Empareja las palabras del guion con las oídas → [[posición del carácter, segundo], …]."""
    del_guion = [(m.start(), sin_tildes(m.group(0))) for m in re.finditer(r"[^\W_]+", texto, flags=re.UNICODE)]
    del_audio = [(float(o["start"]), re.sub(r"[^a-z0-9]", "", sin_tildes(o["word"]))) for o in oidas]
    del_audio = [x for x in del_audio if x[1]]
    sm = difflib.SequenceMatcher(a=[g[1] for g in del_guion], b=[a[1] for a in del_audio], autojunk=False)
    puntos = []
    for bloque in sm.get_matching_blocks():
        for k in range(bloque.size):
            puntos.append([del_guion[bloque.a + k][0], round(del_audio[bloque.b + k][0], 3)])
    # monótono: una palabra nunca empieza antes que la anterior
    limpio: list[list[float]] = []
    for c, t in puntos:
        if not limpio or (c > limpio[-1][0] and t >= limpio[-1][1]):
            limpio.append([c, t])
    return limpio


def ajustar_a_silencios(texto: str, puntos: list[list[float]], pausas: list[tuple[float, float]]) -> list[list[float]]:
    """Corrige con los silencios medidos lo que el transcriptor coloca mal alrededor de una pausa.

    Un transcriptor reparte el silencio entre las dos palabras que lo rodean, y casi siempre adelanta la que viene
    después: la primera palabra de una frase sale hasta medio segundo antes de que suene, y todo lo que se ancle a
    ella (un corte, un texto) llega pronto. Pero una palabra no puede empezar en mitad de un silencio, así que:

      · la que cae dentro de uno, o pegada a su principio viniendo de un signo de puntuación, empieza cuando acaba;
      · lo anterior se termina de decir donde el silencio empieza;
      · en un tramo sin palabras reconocidas (una cifra que el transcriptor escribió con números), los signos de
        puntuación se casan en orden con los silencios que quedan dentro.
    """
    if not pausas or not puntos:
        return puntos
    COLA = 0.03                                        # el ataque de una consonante suave queda bajo el umbral
    palabras = list(re.finditer(r"\S+", texto))
    fin_previa = {m.start(): (palabras[i - 1].end() if i else 0) for i, m in enumerate(palabras)}

    def inicio_de(c: int) -> int:
        """Principio de la palabra del guion que contiene el carácter c (los puntos casan letras, no signos)."""
        for m in palabras:
            if m.start() <= c < m.end():
                return m.start()
        return c

    def tras_signo(c: int) -> bool:
        antes = texto[:inicio_de(c)].rstrip()
        return bool(antes) and antes[-1] in ",.;:!?…"

    pts = [[int(c), float(t)] for c, t in puntos]
    extra: list[list[float]] = []
    usadas: set[int] = set()
    for i, (c, t) in enumerate(pts):
        sig = pts[i + 1][1] if i + 1 < len(pts) else None
        for j, (a, b) in enumerate(pausas):
            dentro = a - 0.02 <= t < b - COLA
            pegada = b - a >= 0.2 and a - 0.3 <= t < a and tras_signo(c) and (sig is None or sig >= b - 0.1)
            if dentro or pegada:
                pts[i][1] = round(b - COLA, 3)
                usadas.add(j)
                previa = fin_previa.get(inicio_de(c), 0)
                if previa:
                    extra.append([previa, round(a, 3)])
                break
    # tramos sin palabras reconocidas: signos con silencios, en orden
    cotas = [[0, 0.0]] + pts
    for (c0, t0), (c1, t1) in zip(cotas, cotas[1:]):
        libres = [(a, b) for j, (a, b) in enumerate(pausas) if j not in usadas and t0 < a and b <= t1 + COLA]
        signos = []
        for m in re.finditer(r"[,.;:!?…]+[\"'»)\]]*\s+", texto[c0:c1]):
            sigue = c0 + m.end()
            if sigue < inicio_de(c1):
                signos.append((c0 + m.start(), sigue))
        if libres and len(libres) == len(signos):
            for (ca, cb), (a, b) in zip(signos, libres):
                extra += [[ca, round(a, 3)], [cb, round(b - COLA, 3)]]
    todos = sorted(pts + extra, key=lambda x: (x[0], x[1]))
    limpio: list[list[float]] = []
    for c, t in todos:
        if not limpio or (c > limpio[-1][0] and t >= limpio[-1][1]):
            limpio.append([c, t])
    return limpio


def medir(audio: Path, texto: str, idioma: str, con_palabras: bool = True) -> dict:
    d = duracion(audio)
    pausas = pausas_de(audio)
    habla_ini = pausas[0][1] if pausas and pausas[0][0] <= 0.05 else 0.0
    habla_fin = pausas[-1][0] if pausas and pausas[-1][1] >= d - 0.06 else d
    internas = [(a, b) for a, b in pausas if a > habla_ini + 0.05 and b < habla_fin - 0.05]
    med = {"dur": round(d, 3), "ini": round(max(0.0, habla_ini - 0.04), 3), "fin": round(min(d, habla_fin + 0.08), 3),
           "pausas": [[round(a, 3), round(b, 3)] for a, b in internas], "metodo": "silencios"}
    if con_palabras:
        oidas = palabras_de(audio, idioma)
        if oidas:
            puntos = casar(texto, oidas)
            n_palabras = len(re.findall(r"[^\W_]+", texto, flags=re.UNICODE))
            if len(puntos) >= max(2, n_palabras * 0.6):
                med["palabras"] = ajustar_a_silencios(texto, puntos, internas)
                med["metodo"] = "transcriptor"
    return med


# ───────────────────────── el reloj ─────────────────────────

def reloj(texto: str, med: dict | None, idioma: str):
    """(segundos de habla, función posición-de-carácter → segundo desde que empieza a hablar)."""
    n = len(texto)
    ac = acumulado(pesos(texto))
    total = ac[-1] or 1.0
    if not med:
        d = max(1.2, total / (PALABRAS_S.get(idioma, 2.6) * 5.6))
        return d, lambda i: d * ac[max(0, min(n, i))] / total
    ini = med["ini"]
    d = med["fin"] - ini
    # puntos fijos (carácter → segundo): principio, fin y lo que se sepa en medio
    fijos: list[tuple[float, float]] = [(0.0, 0.0)]
    if med.get("palabras"):
        for c, t in med["palabras"]:
            fijos.append((ac[int(c)], max(0.0, t - ini)))
    else:
        marcas = [m for m in PUNTUACION.finditer(texto) if m.end() < n]
        pausas = [(a - ini, b - ini) for a, b in med.get("pausas") or []]
        for m, (pa, pb) in emparejar(marcas, pausas, ac, total, d):
            fijos.append((ac[m.start()], pa))          # hasta la marca se habla; ahí empieza la pausa
            fijos.append((ac[m.end()], pb))            # la palabra siguiente arranca al acabar la pausa
    fijos.append((total, d))
    fijos.sort()
    limpio = [fijos[0]]
    for x, t in fijos[1:]:
        if x > limpio[-1][0] and t >= limpio[-1][1]:
            limpio.append((x, t))
        elif x == limpio[-1][0] and t > limpio[-1][1]:
            limpio.append((x + 1e-6, t))

    def f(i: int) -> float:
        x = ac[max(0, min(n, i))]
        for (xa, ta), (xb, tb) in zip(limpio, limpio[1:]):
            if x <= xb:
                return ta + (tb - ta) * (x - xa) / max(1e-9, xb - xa)
        return d
    return d, f


def emparejar(marcas: list, pausas: list[tuple[float, float]], ac: list[float], total: float, d: float):
    """Casa signos de puntuación con silencios, en orden, buscando que cada silencio caiga cerca
    de donde tocaría su signo si se hablara a ritmo constante. Programación dinámica."""
    if not marcas or not pausas:
        return []
    habla = max(0.5, d - sum(b - a for a, b in pausas))
    previstos = []
    for m in marcas:
        antes = sum(b - a for a, b in pausas if a < habla * ac[m.start()] / total + 0.01)
        previstos.append(habla * ac[m.start()] / total + min(antes, sum(b - a for a, b in pausas)))
    nm, npa = len(marcas), len(pausas)
    INF = 1e9
    coste = [[INF] * (npa + 1) for _ in range(nm + 1)]
    paso = [[None] * (npa + 1) for _ in range(nm + 1)]
    coste[0][0] = 0.0
    for i in range(nm + 1):
        for j in range(npa + 1):
            c = coste[i][j]
            if c >= INF:
                continue
            if i < nm and c + 0.45 < coste[i + 1][j]:                       # signo sin silencio (coma dicha de corrido)
                coste[i + 1][j], paso[i + 1][j] = c + 0.45, (i, j, False)
            if j < npa and c + 0.3 < coste[i][j + 1]:                       # silencio sin signo (respiración)
                coste[i][j + 1], paso[i][j + 1] = c + 0.3, (i, j, False)
            if i < nm and j < npa:
                desvio = abs(pausas[j][0] - previstos[i])
                fuerte = bool(re.match(r"[.!?…]", marcas[i].group(0)))
                larga = pausas[j][1] - pausas[j][0] >= 0.28
                extra = 0.0 if fuerte == larga else 0.12
                if desvio < 1.6 and c + desvio + extra < coste[i + 1][j + 1]:
                    coste[i + 1][j + 1], paso[i + 1][j + 1] = c + desvio + extra, (i, j, True)
    pares, i, j = [], nm, npa
    while (i, j) != (0, 0) and paso[i][j] is not None:
        pi, pj, casado = paso[i][j]
        if casado:
            pares.append((marcas[pi], pausas[pj]))
        i, j = pi, pj
    return list(reversed(pares))


def donde(frase: str, texto: str) -> int | None:
    """Posición de una frase dentro del texto de la toma (sin tildes ni mayúsculas)."""
    i = sin_tildes(texto).find(sin_tildes(frase.strip().strip('"«»')))
    return i if i >= 0 else None


def juntar_toma(destino: Path, partes: list[tuple[Path, float]]) -> None:
    """Une las frases de una toma (cada una recortada de silencios) dejando detrás de cada una su pausa."""
    import subprocess  # noqa: PLC0415
    ff = ejecutable("ffmpeg") or "ffmpeg"
    recorte = ("silenceremove=start_periods=1:start_threshold=-50dB:start_silence=0.02,areverse,"
               "silenceremove=start_periods=1:start_threshold=-50dB:start_silence=0.03,areverse")
    entradas, filtros = [], []
    for i, (ruta, pausa) in enumerate(partes):
        entradas += ["-i", str(ruta)]
        cola = f",apad=pad_dur={max(0.0, pausa):.3f}" if i < len(partes) - 1 else ""
        filtros.append(f"[{i}:a]aresample=44100,aformat=sample_fmts=fltp:channel_layouts=mono,{recorte}{cola}[a{i}]")
    filtro = ";".join(filtros) + ";" + "".join(f"[a{i}]" for i in range(len(partes))) + f"concat=n={len(partes)}:v=0:a=1[out]"
    r = subprocess.run([ff, "-hide_banner", "-loglevel", "error", "-y", *entradas, "-filter_complex", filtro, "-map", "[out]",
                        "-c:a", "libmp3lame", "-b:a", "160k", str(destino)], capture_output=True, text=True, timeout=600)
    if r.returncode != 0 or not destino.exists():
        raise RuntimeError(f"No pude unir las frases de {destino.name}: {(r.stderr or '')[-300:]}")


# ───────────────────────── la voz por bloques ─────────────────────────
#
# Una voz clonada vuelve a decidir el acento y la entonación en cada petición. Frase a frase (33 peticiones en un
# vídeo de dos minutos, algunas de tres palabras) el acento baila de una frase a otra; con un párrafo entero delante
# lo mantiene. Por eso la locución se pide en bloques de varias tomas y después se trocea aquí, cortando en silencio.

BLOQUE_CAR = 1100          # letras de un bloque como mucho (un párrafo largo; `@voz bloque=` lo cambia)
BLOQUE_MIN = 250           # un último bloque más corto que esto se reparte con el anterior
PAUSA_NATURAL_MAX = 1.1    # una pausa sin marcar no se deja más larga que esto
SEPARADOR = "\n\n"         # entre toma y toma, punto y aparte: la voz para, y ahí se corta
EXT_AUDIO = (".mp3", ".wav", ".m4a", ".flac")


def _audio_de(carpeta: Path, nombre: str) -> Path | None:
    return next((carpeta / f"{nombre}{e}" for e in EXT_AUDIO if (carpeta / f"{nombre}{e}").exists()), None)


def _sha(texto: str) -> str:
    import hashlib  # noqa: PLC0415
    return hashlib.sha1(texto.encode()).hexdigest()[:10]


def intentos(voz: dict) -> int:
    """Cuántas versiones de cada bloque se piden (`@voz tomas=2`): se mide cada una y se queda la mejor."""
    try:
        return max(1, min(3, int(float(voz.get("tomas", 1)))))
    except (TypeError, ValueError):
        return 1


def por_bloques(voz: dict) -> bool:
    return str(voz.get("por", "bloque")).lower() != "frase"


# Eleven v4 y su Turbo son modelos propios de Higgsfield (no variantes de text2speech_v2): el texto va en `dialogue`
MODELOS_DIALOGO = ("elevenlabs_v4", "elevenlabs_v4_turbo")


def peticion_voz(voz: dict, modelos: dict, texto: str, variante: str | None = None) -> dict:
    """Los parámetros de una petición de voz, según el motor (`@voz variante=`).

    Con el proveedor `comfy` (el de serie) sale una petición para la API de ElevenLabs (la manda comfy.py). Con
    `@modelos proveedor=higgsfield`, la de su conector: `text2speech_v2`, el de serie, lleva el texto en `prompt` y el motor en `variant` (elevenlabs, minimax,
    seed_speech, vibe_voice, cozy_voice). Con `variante=elevenlabs_v4` (o `elevenlabs_v4_turbo`) se pide el modelo
    Eleven v4: cada párrafo del bloque es un turno de `dialogue` con la misma voz, y admite `@voz estabilidad=` y
    `parecido=` (0-1; `stability` y `similarity_boost`): con más estabilidad, la voz cambia menos de una frase a otra.
    """
    var = variante or voz.get("variante") or modelos.get("variante_voz", "elevenlabs")
    tipo, vid = voz.get("tipo", "preset"), voz["id"]
    if str(modelos.get("proveedor", "comfy")).lower() != "higgsfield":
        # Con el proveedor comfy la voz va directa a la API de ElevenLabs (comfy.py la manda): `id` es el voice_id de
        # ElevenLabs; `modelo=` fuerza un model_id concreto; `codigo_idioma=es` fija el idioma si el modelo lo admite.
        # De serie Eleven v4 Turbo (mitad de precio que v4, el mismo que usa la fábrica); `variante=elevenlabs_v4` o
        # `elevenlabs_v2` para comparar en la cata
        modelos_eleven = {"elevenlabs": "eleven_v4_turbo", "elevenlabs_v4_turbo": "eleven_v4_turbo", "elevenlabs_v4": "eleven_v4",
                          "elevenlabs_v3": "eleven_v3", "elevenlabs_v2": "eleven_multilingual_v2"}
        q: dict = {"proveedor": "elevenlabs", "voice_id": vid,
                   "model_id": voz.get("modelo") or modelos_eleven.get(var, "eleven_v4_turbo"), "prompt": texto}
        for clave, campo in (("estabilidad", "stability"), ("parecido", "similarity_boost"), ("velocidad", "speed")):
            if voz.get(clave) not in (None, ""):
                try:
                    q[campo] = float(str(voz[clave]).replace(",", "."))
                except ValueError:
                    pass
        if voz.get("codigo_idioma"):
            q["language_code"] = voz["codigo_idioma"]
        return q
    if var in MODELOS_DIALOGO:
        turnos = [t.strip() for t in re.split(r"\n\s*\n", texto) if t.strip()] or [texto.strip()]
        # el conector exige `prompt` en toda petición; en Eleven v4 lo que se locuta (y lo que se cobra) es `dialogue`
        p: dict = {"model": var, "prompt": turnos[0][:200],
                   "dialogue": [{"text": t, "voice_type": tipo, "voice_id": vid} for t in turnos]}
        for clave, campo in (("estabilidad", "stability"), ("parecido", "similarity_boost")):
            if voz.get(clave) not in (None, ""):
                try:
                    p[campo] = max(0.0, min(1.0, float(str(voz[clave]).replace(",", "."))))
                except ValueError:
                    pass
        return p
    return {"model": modelos.get("voz", "text2speech_v2"), "variant": var, "voice_type": tipo, "voice_id": vid, "prompt": texto}


def texto_peticion(params: dict) -> str:
    """El texto que locuta una petición, lleve `prompt` o `dialogue` (para contar letras y coste)."""
    if params.get("dialogue"):
        return "\n\n".join(t.get("text", "") for t in params["dialogue"])
    return params.get("prompt") or ""


def coste_peticion(params: dict) -> float:
    """Créditos de una petición de voz (medido con `get_cost` el 16-11-2026): `text2speech_v2` cobra 0,15 por cada
    50 letras empezadas; Eleven v4, 0,23."""
    import math  # noqa: PLC0415
    tramo = 0.23 if params.get("model") in MODELOS_DIALOGO else 0.15
    return round(math.ceil(max(1, len(texto_peticion(params))) / 50) * tramo, 2)


def huella_bloque(texto: str, voz: dict) -> str:
    ajustes = "".join(f"|{k}={voz[k]}" for k in ("estabilidad", "parecido") if voz.get(k) not in (None, ""))
    return _sha("B1|" + texto.strip() + "|" + str(voz.get("id", "")) + "|" + str(voz.get("variante", "")) + ajustes)


def _frontera(a: dict, b: dict) -> str:
    return _sha(a["texto"] + "¦" + b["texto"])


def bloques_de(plan: dict, proy: Path | None = None) -> list[dict]:
    """Las tomas de cada capítulo agrupadas en bloques de hasta `BLOQUE_CAR` letras. Un bloque no cruza capítulos.

    Una toma con `voz: aparte` va sola en su bloque y no cuenta al agrupar las demás: los bloques de alrededor quedan
    igual que si no estuviera (misma huella), así que añadirla a un vídeo ya locutado no vuelve a pedir ninguna voz.

    Cada bloque: {"h": huella, "tomas": [segmentos], "texto": lo que se manda a la voz, "desde": [dónde empieza cada toma]}.
    """
    voz = plan.get("voz") or {}
    try:
        tope = max(200, int(float(voz.get("bloque", BLOQUE_CAR))))
    except (TypeError, ValueError):
        tope = BLOQUE_CAR
    partir = set((leer_json(proy / "voz" / "bloques.json", {}) or {}).get("partir", [])) if proy else set()

    def letras(g: list[dict]) -> int:
        return sum(len(x["texto"]) for x in g) + len(SEPARADOR) * max(0, len(g) - 1)

    bloques = []
    for cap in plan["capitulos"]:
        grupos: list[list[dict]] = []
        apartes: list[list[dict]] = []
        for seg in cap["segmentos"]:
            if seg["tipo"] != "toma":
                continue
            if seg.get("aparte"):
                apartes.append([seg])
                continue
            if (grupos and letras(grupos[-1]) + len(SEPARADOR) + len(seg["texto"]) <= tope
                    and _frontera(grupos[-1][-1], seg) not in partir):
                grupos[-1].append(seg)
            else:
                grupos.append([seg])
        if len(grupos) >= 2 and letras(grupos[-1]) < BLOQUE_MIN and _frontera(grupos[-2][-1], grupos[-1][0]) not in partir:
            ant, ult = grupos[-2], grupos[-1]
            if letras(ant) + len(SEPARADOR) + letras(ult) <= tope * 1.25:
                grupos[-2:] = [ant + ult]
            else:                                             # ni una frase suelta al final: se reparten a medias
                while len(ant) > 1 and letras(ult) + len(ant[-1]["texto"]) <= letras(ant) - len(ant[-1]["texto"]):
                    ult.insert(0, ant.pop())
        for g in grupos + apartes:
            desde, pos = [], 0
            for seg in g:
                desde.append(pos)
                pos += len(seg["texto"]) + len(SEPARADOR)
            texto = SEPARADOR.join(x["texto"] for x in g)
            bloques.append({"h": huella_bloque(texto, voz), "tomas": g, "texto": texto, "desde": desde})
    return bloques


def pedir_bloques(proy: Path, plan: dict) -> list[dict]:
    """Las peticiones de voz que faltan: una por bloque (o varias, con `@voz tomas=`)."""
    carpeta = proy / "voz" / "bloques"
    pedir = []
    for b in bloques_de(plan, proy):
        for k in range(1, intentos(plan["voz"]) + 1):
            nombre = f"b-{b['h']}-{k}"
            if not _audio_de(carpeta, nombre):
                pedir.append({"index": b["tomas"][0]["n"], "nombre": nombre, "texto": b["texto"], "huella": b["h"],
                              "tomas": [x["n"] for x in b["tomas"]]})
    return pedir


def _palabras_bloque(audio: Path, idioma: str) -> list[dict] | None:
    cache = audio.parent / (audio.stem + ".palabras.json")
    marca = f"{audio.name}|{audio.stat().st_size}"
    datos = leer_json(cache, {}) or {}
    if datos.get("marca") == marca:
        return datos.get("palabras") or None
    palabras = palabras_de(audio, idioma)
    if palabras:
        escribir_json(cache, {"marca": marca, "palabras": palabras})
    return palabras


def _silencio_en(c: int, puntos: list[list[float]], listas: list[list[tuple[float, float]]]) -> tuple[float, float] | None:
    """El silencio que separa lo que se dice antes del carácter c de lo que empieza en él (con tiempos del transcriptor)."""
    antes = [t for car, t in puntos if car < c]
    despues = [t for car, t in puntos if car >= c]
    if not antes or not despues:
        return None
    for lista in listas:
        # `antes[-1]` es el arranque de la última palabra anterior, o el punto en que acaba (el principio del silencio)
        cand = [(a, b) for a, b in lista if a >= antes[-1] - 0.02 and b <= despues[0] + 0.12]
        if cand:
            return max(cand, key=lambda p: (p[1] - p[0], p[1]))
    return None


def _silencio_cerca(t: float, lista: list[tuple[float, float]]) -> tuple[float, float] | None:
    """Sin transcriptor: el silencio más largo de los que caen cerca de donde tocaría la frontera."""
    cand = [(a, b) for a, b in lista if abs((a + b) / 2 - t) <= 0.8]
    return max(cand, key=lambda p: (p[1] - p[0]) - 0.5 * abs((p[0] + p[1]) / 2 - t)) if cand else None


def _escribir_toma(audio: Path, piezas: list[tuple[float, float, float]], destino: Path) -> None:
    """Une trozos del bloque (principio, final, silencio que se añade detrás) en el audio de una toma."""
    import subprocess  # noqa: PLC0415
    ff = ejecutable("ffmpeg") or "ffmpeg"
    n = len(piezas)
    grafo = [f"[0:a]asplit={n}" + "".join(f"[s{i}]" for i in range(n))] if n > 1 else []
    for i, (a, b, relleno) in enumerate(piezas):
        dur = max(0.03, b - a)
        f = ((f"[s{i}]" if n > 1 else "[0:a]")
             + f"atrim=start={max(0.0, a):.3f}:end={max(0.0, a) + dur:.3f},asetpts=PTS-STARTPTS,aresample=44100,"
               "aformat=sample_fmts=fltp:channel_layouts=mono,"
             + f"afade=t=in:st=0:d=0.006,afade=t=out:st={max(0.0, dur - 0.012):.3f}:d=0.012")
        if relleno > 0.001:
            f += f",apad=pad_dur={relleno:.3f}"
        grafo.append(f + f"[a{i}]")
    grafo.append("".join(f"[a{i}]" for i in range(n)) + f"concat=n={n}:v=0:a=1[out]")
    tmp = destino.with_name(destino.stem + ".nuevo.mp3")
    r = subprocess.run([ff, "-hide_banner", "-loglevel", "error", "-y", "-i", str(audio), "-filter_complex", ";".join(grafo),
                        "-map", "[out]", "-c:a", "libmp3lame", "-b:a", "160k", str(tmp)], capture_output=True, text=True, timeout=600)
    if r.returncode != 0 or not tmp.exists():
        raise RuntimeError(f"No pude cortar {destino.name} de {audio.name}: {(r.stderr or '')[-300:]}")
    for viejo in destino.parent.glob(destino.stem + ".*"):
        if viejo.suffix.lower() in EXT_AUDIO and viejo != tmp:
            viejo.unlink()
    tmp.replace(destino)


def trocear_bloque(audio: Path, bloque: dict, idioma: str, pausa_min: float, carpeta: Path,
                   solo: set[int] | None = None) -> dict:
    """Corta el audio de un bloque en sus tomas (voz/tNNN.mp3), siempre en silencio, y pone las pausas entre frases.

    Entre dos frases de una toma: `[0.8]` deja esa pausa exacta; sin marca se respeta la que hizo la voz, con un mínimo
    (`pausa_min`). Si entre dos tomas la voz no dejó un silencio donde cortar, no se corta: devuelve {"partir": […]}
    para que ese bloque se vuelva a pedir partido por ahí.
    """
    tomas = bloque["tomas"]
    texto = bloque["texto"]
    d = duracion(audio)
    pausas = pausas_de(audio)
    habla_ini = pausas[0][1] if pausas and pausas[0][0] <= 0.05 else 0.0
    habla_fin = pausas[-1][0] if pausas and pausas[-1][1] >= d - 0.06 else d

    def dentro(lista: list[tuple[float, float]]) -> list[tuple[float, float]]:
        return [(a, b) for a, b in lista if a > habla_ini + 0.05 and b < habla_fin - 0.05]

    internas = dentro(pausas)
    oidas = _palabras_bloque(audio, idioma)
    n_palabras = len(re.findall(r"[^\W_]+", texto, flags=re.UNICODE))
    puntos = casar(texto, oidas) if oidas else []
    if len(puntos) >= max(2, n_palabras * 0.6):
        puntos = ajustar_a_silencios(texto, puntos, internas)
        finas = dentro(silencios(audio, -36.0, 0.07))
        metodo = "transcriptor"

        def busca(c: int):
            return _silencio_en(c, puntos, [internas, finas])
    else:
        med = medir(audio, texto, idioma, con_palabras=False)
        _, car_a_t = reloj(texto, med, idioma)
        metodo = "silencios"

        def busca(c: int):
            return _silencio_cerca(med["ini"] + car_a_t(c), internas)

    cortes, fallan = [], []
    for k in range(1, len(tomas)):
        sil = busca(bloque["desde"][k])
        if sil is None or sil[1] - sil[0] < 0.08 or (cortes and cortes[-1] and sil[0] <= cortes[-1][0]):
            fallan.append(_frontera(tomas[k - 1], tomas[k]))
        cortes.append(sil)
    if fallan:
        return {"partir": fallan, "metodo": metodo}

    avisos, hechas = [], {}
    for k, seg in enumerate(tomas):
        t0 = cortes[k - 1][1] - min(0.05, (cortes[k - 1][1] - cortes[k - 1][0]) / 2) if k else max(0.0, habla_ini - 0.05)
        t1 = cortes[k][0] + min(0.08, (cortes[k][1] - cortes[k][0]) / 2) if k < len(tomas) - 1 else min(d, habla_fin + 0.10)
        frases = seg.get("frases") or [{"texto": seg["texto"], "pausa": None}]
        piezas, puestas, cur, pos = [], [], t0, bloque["desde"][k]
        for fr in frases[:-1]:
            pos += len(fr["texto"]) + 1
            sil = busca(pos)
            if sil and cur < sil[0] and sil[1] < t1 and sil[1] - sil[0] >= 0.06:
                natural = sil[1] - sil[0]
                if fr.get("pausa") is not None:
                    pausa = float(fr["pausa"])
                else:
                    pausa = min(max(natural, pausa_min), max(pausa_min, PAUSA_NATURAL_MAX))
                queda = min(natural, pausa)                    # del silencio de la voz se conserva lo que quepa
                piezas.append((cur, sil[0] + queda / 2, pausa - queda))
                cur = sil[1] - queda / 2
                puestas.append({"natural": round(natural, 2), "puesta": round(pausa, 2)})
            else:
                puestas.append({"natural": None, "puesta": None})
                if fr.get("pausa") is not None:
                    avisos.append(f"toma {seg['n']}: la pausa [{fr['pausa']}] tras «…{fr['texto'][-30:]}» no se ha podido "
                                  "fijar: la voz no para ahí (queda como la dijo; si hace falta, parte la toma en dos)")
        piezas.append((cur, t1, 0.0))
        if solo is None or seg["n"] in solo:
            _escribir_toma(audio, piezas, carpeta / f"t{seg['n']:03d}.mp3")
        hechas[seg["n"]] = puestas
    return {"tomas": hechas, "avisos": avisos, "metodo": metodo}


def _ordenar_candidatas(candidatas: list[Path], texto: str, idioma: str) -> tuple[list[int], list[float] | None]:
    """Con varias versiones de un bloque, de mejor a peor medida (texto bien dicho, sin seseo, eses caídas ni estirones)."""
    if len(candidatas) < 2:
        return [0], None
    import acento  # noqa: PLC0415
    meds = [acento.medir_audio(c, texto, idioma, _palabras_bloque(c, idioma)) for c in candidatas]
    if not any(meds):
        return list(range(len(candidatas))), None
    ref = acento.vara([m for m in meds if m])
    notas = [acento.nota(acento.juzgar(m, ref)) if m else 999.0 for m in meds]
    return sorted(range(len(candidatas)), key=lambda i: notas[i]), notas


def _firma_toma(audio: Path, seg: dict, pausa_min: float) -> str:
    """Con qué se cortó el archivo de una toma. Lleva el texto de la toma: las firmas se guardan por número
    (`t019`) y al añadir o quitar una toma los números se corren; sin el texto, la toma de al lado, del mismo bloque y
    con las mismas pausas, tenía la misma firma y su archivo viejo pasaba por bueno (así salió la toma 19 con el audio
    de la 20)."""
    pausas = ",".join("-" if f.get("pausa") is None else f"{float(f['pausa']):.2f}" for f in (seg.get("frases") or []))
    return f"B3|{audio.name}:{audio.stat().st_size}|{_sha(seg.get('texto', ''))[:12]}|{pausas}|{pausa_min:.2f}"


def _tomas_repetidas(proy: Path, numeros: list[int]) -> set[int]:
    """Las tomas cuyo archivo es idéntico, byte a byte, al de otra: dos frases distintas no pueden sonar igual, así que
    una de las dos tiene un audio que no es el suyo. Se vuelven a cortar las dos."""
    import hashlib  # noqa: PLC0415
    vistos: dict[str, list[int]] = {}
    for n in numeros:
        f = archivo_toma(proy, n)
        if f:
            vistos.setdefault(hashlib.md5(f.read_bytes()).hexdigest(), []).append(n)
    return {n for grupo in vistos.values() if len(grupo) > 1 for n in grupo}


def montar_bloques(proy: Path, plan: dict, pausa_min: float = 0.45) -> dict:
    """Trocea en tomas los bloques de voz que ya han llegado. Devuelve las tomas que salen de un bloque y los avisos."""
    try:
        import acento  # noqa: PLC0415
        acento.configurar(plan)                           # con `acento=mx`, el seseo no cuenta al elegir la mejor versión
    except ImportError:
        pass
    carpeta = proy / "voz"
    dirb = carpeta / "bloques"
    estado = leer_json(carpeta / "bloques.json", {}) or {}
    estado.setdefault("partir", [])
    estado.setdefault("bloques", {})
    uniones = leer_json(carpeta / "uniones.json", {}) or {}
    idioma = plan["video"].get("idioma", "es")
    n = intentos(plan["voz"])
    de_bloque: set[int] = set()
    cortadas, avisos, cambio = [], [], False
    bloques = bloques_de(plan, proy)
    for h in [h for h in estado["bloques"] if h not in {b["h"] for b in bloques}]:
        del estado["bloques"][h]                              # bloques de un texto que ya no está en el plan
        cambio = True
    repetidas = _tomas_repetidas(proy, [x["n"] for b in bloques for x in b["tomas"]])
    for nr in repetidas:                                      # una de cada pareja tiene un audio ajeno: se cortan otra vez
        uniones.pop(f"t{nr:03d}", None)
    if repetidas:
        avisos.append(f"las tomas {', '.join(str(x) for x in sorted(repetidas))} tenían el mismo archivo de audio: "
                      "se han vuelto a cortar de su bloque")
    for b in bloques:
        candidatas = [_audio_de(dirb, f"b-{b['h']}-{k}") for k in range(1, n + 1)]
        if not all(candidatas):
            continue
        info = estado["bloques"].get(b["h"]) or {}
        firma_c = "|".join(f"{c.name}:{c.stat().st_size}" for c in candidatas)
        if info.get("candidatas") == firma_c and info.get("estado") == "partir":
            continue
        nuevo = info.get("candidatas") != firma_c or not info.get("elegida")
        if nuevo:
            orden, notas = _ordenar_candidatas(candidatas, b["texto"], idioma)
            info = {"candidatas": firma_c, "orden": orden, "notas": notas, "tomas": [x["n"] for x in b["tomas"]]}
            cambio = True
        intentar = [candidatas[i] for i in info.get("orden", [0])] if nuevo else [dirb / info["elegida"]]
        for audio in intentar:
            if not audio.exists():
                continue
            pendientes = {x["n"] for x in b["tomas"]
                          if uniones.get(f"t{x['n']:03d}") != _firma_toma(audio, x, pausa_min) or not archivo_toma(proy, x["n"])}
            if not pendientes and not nuevo:
                info["estado"] = "ok"
                break
            r = trocear_bloque(audio, b, idioma, pausa_min, carpeta, None if nuevo else pendientes)
            if r.get("partir"):
                info.update({"estado": "partir", "partir": r["partir"]})
                continue
            info.update({"estado": "ok", "elegida": audio.name, "metodo": r["metodo"], "avisos": r["avisos"],
                         "pausas": {str(k): v for k, v in r["tomas"].items()}})
            info.pop("partir", None)
            for x in b["tomas"]:
                uniones[f"t{x['n']:03d}"] = _firma_toma(audio, x, pausa_min)
            cortadas += [f"t{x['n']:03d}" for x in b["tomas"] if nuevo or x["n"] in pendientes]
            cambio = True
            break
        if info.get("estado") == "partir":
            estado["partir"] = sorted(set(estado["partir"]) | set(info.get("partir") or []))
            avisos.append(f"el bloque de las tomas {info['tomas'][0]}-{info['tomas'][-1]} no trae silencio entre dos tomas: "
                          "se vuelve a pedir partido por ahí (plan.py produccion)")
            cambio = True
        elif info.get("estado") == "ok":
            de_bloque |= {x["n"] for x in b["tomas"]}
            avisos += info.get("avisos") or []
        estado["bloques"][b["h"]] = info
    if cambio:
        carpeta.mkdir(parents=True, exist_ok=True)
        escribir_json(carpeta / "bloques.json", estado)
        escribir_json(carpeta / "uniones.json", uniones)
    return {"tomas": de_bloque, "cortadas": cortadas, "avisos": avisos}


def archivo_toma(proy: Path, n: int) -> Path | None:
    for ext in (".wav", ".mp3", ".m4a", ".flac"):
        f = proy / "voz" / f"t{n:03d}{ext}"
        if f.exists():
            return f
    return None


def medir_todo(proy: Path, tomas: list[dict], idioma: str) -> dict:
    """tomas: [{"n": 1, "texto": "…"}]. Guarda y devuelve voz/medidas.json."""
    ruta = proy / "voz" / "medidas.json"
    medidas = leer_json(ruta, {}) or {}
    cambios = False
    for t in tomas:
        f = archivo_toma(proy, t["n"])
        if not f:
            continue
        k = f"t{t['n']:03d}"
        marca = f"r4|{f.name}|{f.stat().st_size}|{sin_tildes(t['texto'])[:400]}"     # r4: palabras ajustadas a los silencios
        if medidas.get(k, {}).get("marca") != marca:
            medidas[k] = {"marca": marca, **medir(f, t["texto"], idioma)}
            cambios = True
    if cambios:
        ruta.parent.mkdir(parents=True, exist_ok=True)
        escribir_json(ruta, medidas)
    return medidas


# ───────────────────────── la cata: probar la voz antes de locutar todo ─────────────────────────

def _bloque_suelto(tomas: list[dict], voz: dict) -> dict:
    desde, pos = [], 0
    for seg in tomas:
        desde.append(pos)
        pos += len(seg["texto"]) + len(SEPARADOR)
    texto = SEPARADOR.join(x["texto"] for x in tomas)
    return {"h": huella_bloque(texto, voz), "tomas": tomas, "texto": texto, "desde": desde}


def _capitulo_con_voz(plan: dict, numero: int) -> dict:
    caps = [c for c in plan["capitulos"] if any(s["tipo"] == "toma" for s in c["segmentos"])]
    if not 1 <= numero <= len(caps):
        raise SystemExit(f"El plan tiene {len(caps)} capítulo(s) con narración; --capitulo {numero} no existe.")
    return caps[numero - 1]


def cata_preparar(proy: Path, capitulo: int = 1,
                  variantes: tuple[str, ...] = ("elevenlabs", "elevenlabs_v4", "elevenlabs_v4@0.8"), lote: int = 1) -> dict:
    """Escribe las peticiones de una cata de voz: un capítulo locutado de varias maneras para que el usuario elija de oído.

    Cada entrada de `variantes` es un motor (`elevenlabs`) o un motor con su estabilidad (`elevenlabs_v4@0.8`) y da
    una versión por bloques. El motor del proyecto entra además frase a frase, con lo que ya esté grabado: es la
    referencia de «como estaba». No manda nada: deja voz/cata/tandas/*.json.
    """
    import plan as pl  # noqa: PLC0415
    from produccion import MODELOS  # noqa: PLC0415
    plan = pl.leer(proy / "plan.txt")
    voz = plan["voz"]
    if not voz.get("id"):
        raise SystemExit("Falta la voz en plan.txt (@voz tipo=element id=<voice_id>).")
    cap = _capitulo_con_voz(plan, capitulo)
    tomas = [s for s in cap["segmentos"] if s["tipo"] == "toma"]
    carpeta = proy / "voz" / "cata"
    (carpeta / "tandas").mkdir(parents=True, exist_ok=True)
    modelos = {**MODELOS, **(plan.get("modelos") or {})}
    del_proyecto = voz.get("variante") or modelos["variante_voz"]
    base = {"model": modelos["voz"], "voice_type": voz.get("tipo", "preset"), "voice_id": voz["id"]}
    hechas = leer_json(proy / "voz" / "huellas.json", {}) or {}
    versiones, peticiones, indice = {}, [], 9000
    letras = iter("ABCDEFGH")
    for modo in ("bloque", "frase"):
        for etiqueta in variantes:
            var, _, est = etiqueta.partition("@")
            if modo == "frase" and (est or var != del_proyecto):
                continue                                    # frase a frase solo se compara lo que ya había
            cfg = {**voz, "variante": var, **({"estabilidad": est} if est else {})}
            letra = next(letras)
            piezas = []
            if modo == "bloque":
                for i, b in enumerate(bloques_de({"voz": cfg, "capitulos": [cap]})):
                    piezas.append({"nombre": f"{letra}-b{i + 1}", "texto": b["texto"], "tomas": [s["n"] for s in b["tomas"]]})
            else:
                for seg in tomas:
                    frases = seg.get("frases") or [{"texto": seg["texto"], "pausa": None}]
                    for nombre, fr in zip(pl.nombres_de_frases(seg), frases):
                        ya = _audio_de(proy / "voz", nombre) if var == del_proyecto else None
                        if ya and len(frases) > 1 and hechas.get(nombre) != pl.huella(fr["texto"], voz):
                            ya = None
                        if ya and len(frases) == 1 and (leer_json(proy / "voz" / "uniones.json", {}) or {}).get(nombre, "").startswith("B2|"):
                            ya = None                           # esa toma salió de un bloque: no es una frase locutada suelta
                        piezas.append({"nombre": f"{letra}-{nombre}", "texto": fr["texto"], "toma": seg["n"],
                                       "pausa": fr.get("pausa"), "ya": str(ya) if ya else None})
            for pz in piezas:
                if pz.get("ya"):
                    continue
                indice += 1
                pz["index"] = indice
                peticiones.append({"index": indice, "params": peticion_voz(cfg, modelos, pz["texto"], var)})
            versiones[letra] = {"variante": etiqueta, "motor": var, "por": modo, "piezas": piezas,
                                "peticiones": sum(1 for pz in piezas if not pz.get("ya")),
                                "coste_creditos": round(sum(coste_peticion(peticion_voz(cfg, modelos, pz["texto"], var))
                                                            for pz in piezas if not pz.get("ya")), 2)}
    for viejo in (carpeta / "tandas").glob("*.json"):
        viejo.unlink()
    lote = max(1, lote)
    archivos = []
    for i in range(0, len(peticiones), lote):
        ruta = carpeta / "tandas" / f"cata-{i // lote + 1:02d}.json"
        escribir_json(ruta, {"herramienta": "generate_audio_batch", "requests": peticiones[i:i + lote]})
        archivos.append(str(ruta))
    orden = sorted(versiones, key=lambda v: _sha(v + cap["titulo"] + str(voz.get("id", ""))))     # a ciegas: orden que no dice cuál es cuál
    clave = {f"cata-{i + 1}": v for i, v in enumerate(orden)}
    total = round(sum(v["coste_creditos"] for v in versiones.values()), 2)
    escribir_json(carpeta / "cata.json", {"capitulo": capitulo, "titulo": cap["titulo"], "tomas": [s["n"] for s in tomas],
                                         "versiones": versiones, "clave": clave, "coste_creditos": total})
    return {"capitulo": cap["titulo"], "tomas": len(tomas), "letras": sum(len(s["texto"]) for s in tomas),
            "versiones": {k: {x: v[x] for x in ("variante", "por", "peticiones", "coste_creditos")} for k, v in versiones.items()},
            "peticiones": len(peticiones), "coste_creditos": total, "tandas": archivos, "manifiesto": str(carpeta / "cata.json")}


def cata_recoger(proy: Path, resultados: Path) -> dict:
    """Baja lo generado para la cata, monta un audio por versión (cata-1.mp3…, sin decir cuál es cuál) y mide su acento."""
    import plan as pl  # noqa: PLC0415
    import acento  # noqa: PLC0415
    from comun import descargar  # noqa: PLC0415
    carpeta = proy / "voz" / "cata"
    man = leer_json(carpeta / "cata.json", {}) or {}
    if not man:
        raise SystemExit("No hay cata preparada: primero `voz.py cata --proyecto …`.")
    plan = pl.leer(proy / "plan.txt")
    acento.configurar(plan)
    idioma = plan["video"].get("idioma", "es")
    pausa_min = float(plan["voz"].get("pausa_frase", pl.PAUSA_FRASE))
    segs = {s["n"]: s for c in plan["capitulos"] for s in c["segmentos"] if s["tipo"] == "toma" and s["n"] in man["tomas"]}
    (carpeta / "piezas").mkdir(parents=True, exist_ok=True)
    por_indice = {pz["index"]: pz for v in man["versiones"].values() for pz in v["piezas"] if pz.get("index")}
    fallos = []
    for r in leer_json(resultados, []) or []:
        pz = por_indice.get(r.get("index"))
        if not pz or not r.get("url"):
            fallos.append(f"index {r.get('index')}: no es de esta cata o no trae url")
            continue
        if not descargar(r["url"], carpeta / "piezas" / f"{pz['nombre']}.mp3"):
            fallos.append(f"index {r['index']} ({pz['nombre']}): no se pudo descargar")
    texto = " ".join(segs[n]["texto"] for n in man["tomas"])
    al_reves = {v: k for k, v in man["clave"].items()}
    filas, faltan = {}, {}
    for letra, v in man["versiones"].items():
        audios = {pz["nombre"]: (Path(pz["ya"]) if pz.get("ya") else carpeta / "piezas" / f"{pz['nombre']}.mp3") for pz in v["piezas"]}
        sin = [n for n, a in audios.items() if not a.exists()]
        if sin:
            faltan[letra] = sin
            continue
        tomas_dir = carpeta / f"tomas-{letra}"
        tomas_dir.mkdir(exist_ok=True)
        notas = []
        if v["por"] == "bloque":
            for pz in v["piezas"]:
                b = _bloque_suelto([segs[n] for n in pz["tomas"]], {**plan["voz"], "variante": v.get("motor", v["variante"])})
                r = trocear_bloque(audios[pz["nombre"]], b, idioma, pausa_min, tomas_dir)
                if r.get("partir"):
                    notas.append(f"el bloque {pz['nombre']} no trae silencio entre dos tomas: en un vídeo se repetiría partido")
                    shutil_copia = tomas_dir / f"t{pz['tomas'][0]:03d}.mp3"
                    shutil_copia.write_bytes(audios[pz["nombre"]].read_bytes())      # para la cata se escucha entero
                    for n in pz["tomas"][1:]:
                        (tomas_dir / f"t{n:03d}.mp3").unlink(missing_ok=True)
                else:
                    notas += r["avisos"]
        else:
            for n in man["tomas"]:
                partes = [(audios[pz["nombre"]], pz["pausa"] if pz.get("pausa") is not None else pausa_min)
                          for pz in v["piezas"] if pz["toma"] == n]
                juntar_toma(tomas_dir / f"t{n:03d}.mp3", partes)
        tomas = [(tomas_dir / f"t{n:03d}.mp3", float(segs[n].get("pausa", 0.28))) for n in man["tomas"] if (tomas_dir / f"t{n:03d}.mp3").exists()]
        final = carpeta / f"{al_reves[letra]}.mp3"
        juntar_toma(final, tomas)
        med = acento.medir_audio(final, texto, idioma)
        juicio = acento.juzgar(med, acento.vara([med])) if med else None
        filas[al_reves[letra]] = {"version": letra, "variante": v["variante"], "por": v["por"], "archivo": str(final),
                                  "segundos": round(duracion(final), 1), "notas": notas,
                                  "acento": {k: juicio[k] for k in ("contraste_db", "brillo_s", "seseo", "caidas", "flojas")} if juicio
                                  else "sin transcriptor: no medido"}
    res = {"escuchar": [f["archivo"] for _, f in sorted(filas.items())], "clave": man["clave"], "versiones": filas,
           "faltan": faltan, "fallos": fallos}
    escribir_json(carpeta / "resultado.json", res)
    return res


def main() -> None:
    asegurar_utf8()
    import argparse
    ap = argparse.ArgumentParser(description="La voz del proyecto: medir las tomas y preparar o recoger una cata de voz.")
    ap.add_argument("orden", choices=["medir", "cata", "cata-recoger"])
    ap.add_argument("--proyecto", required=True)
    ap.add_argument("--capitulo", type=int, default=1, help="cata: qué capítulo se locuta de prueba (1 = el del gancho)")
    ap.add_argument("--variantes", default="elevenlabs,elevenlabs_v4,elevenlabs_v4@0.8",
                    help="cata: motores que se comparan; motor@estabilidad en Eleven v4 (elevenlabs_v4@0.8)")
    ap.add_argument("--lote", type=int, default=1, help="cata: peticiones por tanda (1 con el plan gratis)")
    ap.add_argument("--resultados", help="cata-recoger: json con [{index, job_id, url}]")
    a = ap.parse_args()
    proy = Path(a.proyecto).resolve()
    if a.orden == "cata":
        print(json.dumps(cata_preparar(proy, a.capitulo, tuple(v.strip() for v in a.variantes.split(",") if v.strip()), a.lote),
                         ensure_ascii=False))
        return
    if a.orden == "cata-recoger":
        if not a.resultados:
            raise SystemExit("falta --resultados")
        print(json.dumps(cata_recoger(proy, Path(a.resultados)), ensure_ascii=False))
        return
    import plan as pl  # noqa: PLC0415
    p = pl.leer(proy / "plan.txt")
    pl.juntar_voces(proy, p)
    tomas = [{"n": s["n"], "texto": s["texto"]} for c in p["capitulos"] for s in c["segmentos"] if s["tipo"] == "toma"]
    med = medir_todo(proy, tomas, p["video"].get("idioma", "es"))
    metodos: dict[str, int] = {}
    for t in tomas:
        m = med.get(f"t{t['n']:03d}")
        metodos[m["metodo"] if m else "sin audio"] = metodos.get(m["metodo"] if m else "sin audio", 0) + 1
    print(json.dumps({"tomas": len(tomas), "metodos": metodos,
                      "segundos_de_voz": round(sum(m["fin"] - m["ini"] for m in med.values() if "fin" in m), 1)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
