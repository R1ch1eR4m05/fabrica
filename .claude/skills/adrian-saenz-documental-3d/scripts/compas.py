"""El compás de una pista de música: cómo sube, dónde golpea y a qué tempo va.

    python compas.py --archivo musica/opciones/846.mp3 [--desde 0 --hasta 90] [--json]

Quien monta no oye la música: esto la mide para poder cortar con ella. Sirve para elegir entre varias candidatas
(¿cuál arranca contenida, sube y rompe?) y para colocar la intro: el título cae en el golpe más fuerte, los cortes
en los golpes del compás, y la narración entra en los tramos contenidos.

Devuelve, de la pista (o del tramo pedido):
  duracion · tempo (pulsos por minuto) y pulso (segundos entre dos pulsos)
  curva: la sonoridad de cada segundo, en dB respecto al tramo más fuerte (0 = lo más fuerte)
  golpes: los ataques más fuertes (bombo, timbal, entrada de la orquesta), con su segundo y su fuerza (0-1)
  rompe: el segundo en que más sube la energía de golpe (la entrada fuerte: ahí va un título)
  cumbre: el segundo en que la pista está más alta
  cuerpo: cuánto hay de instrumento con altura (cuerda, metal, coro) frente a pura percusión (0-1)

No usa nada más que FFmpeg y numpy.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from comun import asegurar_utf8, ejecutable, entorno_con_herramientas  # noqa: E402

FS = 22050


def leer(archivo: Path, desde: float = 0.0, hasta: float | None = None):
    import numpy as np  # noqa: PLC0415
    ff = ejecutable("ffmpeg") or "ffmpeg"
    cmd = [ff, "-hide_banner", "-loglevel", "error", "-ss", f"{max(0.0, desde):.3f}"]
    if hasta is not None:
        cmd += ["-t", f"{max(0.1, hasta - desde):.3f}"]
    cmd += ["-i", str(archivo), "-vn", "-ac", "1", "-ar", str(FS), "-f", "f32le", "-"]
    r = subprocess.run(cmd, capture_output=True, timeout=600, env=entorno_con_herramientas())
    if r.returncode != 0 or not r.stdout:
        raise SystemExit(f"No puedo leer {archivo}: {(r.stderr or b'').decode('utf-8', 'replace')[-300:]}")
    return np.frombuffer(r.stdout, dtype="<f4").astype("float64")


def medir(x, desde: float = 0.0) -> dict:
    import numpy as np  # noqa: PLC0415
    n, salto = 1024, 512
    if len(x) < n * 4:
        raise SystemExit("La pista es demasiado corta para medirla")
    cuadros = 1 + (len(x) - n) // salto
    ventana = np.hanning(n)
    idx = np.arange(n)[None, :] + salto * np.arange(cuadros)[:, None]
    espectro = np.abs(np.fft.rfft(x[idx] * ventana, axis=1))
    frec = np.fft.rfftfreq(n, 1.0 / FS)
    paso = salto / FS                                              # segundos por cuadro
    grave, medio = frec < 180, (frec >= 180) & (frec < 4000)
    e_total = (espectro ** 2).sum(axis=1) + 1e-12
    e_grave = (espectro[:, grave] ** 2).sum(axis=1)
    e_medio = (espectro[:, medio] ** 2).sum(axis=1)
    # ataques: cuánto crece el espectro de un cuadro al siguiente (solo lo que sube), en logaritmo
    log = np.log1p(40 * espectro)
    flujo = np.maximum(0.0, np.diff(log, axis=0, prepend=log[:1]))
    ataque = flujo.sum(axis=1)
    ataque_grave = flujo[:, grave].sum(axis=1)
    ataque = ataque / (ataque.max() + 1e-12)
    ataque_grave = ataque_grave / (ataque_grave.max() + 1e-12)
    # tempo: la periodicidad de los ataques entre 60 y 180 pulsos por minuto
    a = ataque - ataque.mean()
    corr = np.correlate(a, a, mode="full")[len(a) - 1:]
    lo, hi = int(round(60 / 180 / paso)), int(round(60 / 60 / paso))
    k = lo + int(np.argmax(corr[lo:hi + 1])) if hi < len(corr) else lo
    pulso = k * paso
    # curva de sonoridad por segundo, respecto a lo más fuerte
    por_s = int(round(1.0 / paso))
    segundos = cuadros // por_s
    db = 10 * np.log10(e_total[:segundos * por_s].reshape(segundos, por_s).mean(axis=1))
    db = db - db.max()
    suave = np.convolve(db, np.ones(4) / 4, mode="same")
    # golpes: picos del ataque (con peso del grave), separados al menos un tercio de segundo
    fuerza = 0.55 * ataque_grave + 0.45 * ataque
    umbral = fuerza.mean() + 1.6 * fuerza.std()
    golpes, ultimo = [], -1e9
    for i in range(2, cuadros - 2):
        if fuerza[i] >= umbral and fuerza[i] == fuerza[i - 2:i + 3].max():
            t = i * paso
            if t - ultimo < 0.33:
                if golpes and fuerza[i] > golpes[-1][1]:
                    golpes[-1] = (t, float(fuerza[i]))
                    ultimo = t
                continue
            golpes.append((t, float(fuerza[i])))
            ultimo = t
    tope = max((g[1] for g in golpes), default=1.0)
    # dónde rompe: la mayor subida de energía entre los 3 s de antes y los 3 s de después
    rompe, salto_db = 0, 0.0
    for s in range(3, segundos - 3):
        dif = db[s:s + 3].mean() - db[s - 3:s].mean()
        if dif > salto_db:
            rompe, salto_db = s, float(dif)
    return {
        "duracion": round(len(x) / FS, 1), "tempo": round(60.0 / pulso, 1) if pulso > 0 else 0.0, "pulso": round(pulso, 3),
        "curva": [round(float(v), 1) for v in db],
        "golpes": [{"t": round(desde + t, 2), "fuerza": round(f / tope, 2)} for t, f in golpes],
        "rompe": {"t": round(desde + rompe, 1), "sube_db": round(salto_db, 1)},
        "cumbre": round(desde + float(np.argmax(suave)), 1),
        "cuerpo": round(float(e_medio.sum() / (e_medio.sum() + e_grave.sum() + 1e-12)), 2),
    }


def barras(curva: list[float], cada: int = 2) -> str:
    """La curva en una línea: un signo por cada `cada` segundos, de lo más bajo (·) a lo más alto (█)."""
    signos = "·▁▂▃▄▅▆▇█"
    salida = ""
    for i in range(0, len(curva), cada):
        v = max(curva[i:i + cada])
        salida += signos[max(0, min(len(signos) - 1, int(round((v + 24) / 24 * (len(signos) - 1)))))]
    return salida


def main() -> None:
    asegurar_utf8()
    ap = argparse.ArgumentParser(description="Mide una pista de música: curva, golpes y tempo.")
    ap.add_argument("--archivo", required=True, action="append", help="se puede repetir para comparar varias")
    ap.add_argument("--desde", type=float, default=0.0)
    ap.add_argument("--hasta", type=float, default=None)
    ap.add_argument("--json", action="store_true", help="todo el detalle (por defecto, un resumen legible)")
    a = ap.parse_args()
    salida = {}
    for ruta in a.archivo:
        m = medir(leer(Path(ruta), a.desde, a.hasta), a.desde)
        m["dibujo"] = barras(m["curva"])
        fuertes = sorted(m["golpes"], key=lambda g: -g["fuerza"])[:8]
        m["golpes_mas_fuertes"] = sorted(fuertes, key=lambda g: g["t"])
        salida[Path(ruta).name] = m if a.json else {k: m[k] for k in ("duracion", "tempo", "pulso", "cuerpo", "rompe", "cumbre",
                                                                    "dibujo", "golpes_mas_fuertes")}
        salida[Path(ruta).name]["n_golpes"] = len(m["golpes"])
    print(json.dumps(salida, ensure_ascii=False, indent=None if a.json else 1))


if __name__ == "__main__":
    main()
