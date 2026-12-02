"""Genera los efectos de sonido del montaje (síntesis propia, sin descargar nada).

  python generar.py            deja los .wav junto a este archivo

Los .wav ya vienen hechos con la skill; este script solo hace falta si se quiere cambiar
algún sonido. Solo usa la biblioteca estándar de Python.
"""
from __future__ import annotations

import math
import random
import struct
import wave
from pathlib import Path

SR = 48000
AQUI = Path(__file__).resolve().parent
rnd = random.Random(1925)


def ruido(n: int) -> list[float]:
    return [rnd.uniform(-1.0, 1.0) for _ in range(n)]


def filtro(x: list[float], fc, q: float = 0.8, modo: str = "banda") -> list[float]:
    """Filtro de estado variable; fc puede ser un número o una función del tiempo en segundos."""
    bajo = banda = 0.0
    y = []
    for i, v in enumerate(x):
        f = fc(i / SR) if callable(fc) else fc
        k = 2.0 * math.sin(math.pi * min(f, SR / 6.5) / SR)
        bajo += k * banda
        alto = v - bajo - q * banda
        banda += k * alto
        y.append(banda if modo == "banda" else (bajo if modo == "bajo" else alto))
    return y


def seno(n: int, f) -> list[float]:
    fase, y = 0.0, []
    for i in range(n):
        fr = f(i / SR) if callable(f) else f
        fase += 2 * math.pi * fr / SR
        y.append(math.sin(fase))
    return y


def env(x: list[float], e) -> list[float]:
    return [v * e(i / SR) for i, v in enumerate(x)]


def suma(*pistas: list[float]) -> list[float]:
    n = max(len(p) for p in pistas)
    return [sum(p[i] for p in pistas if i < len(p)) for i in range(n)]


def desplaza(x: list[float], seg: float) -> list[float]:
    return [0.0] * int(seg * SR) + x


def borde(x: list[float], ms: float = 4.0) -> list[float]:
    n = int(ms / 1000 * SR)
    y = list(x)
    for i in range(min(n, len(y))):
        y[i] *= i / n
        y[-1 - i] *= i / n
    return y


def guardar(nombre: str, izq: list[float], der: list[float] | None = None, pico: float = 0.7) -> None:
    der = der if der is not None else izq
    n = min(len(izq), len(der))
    izq, der = borde(izq[:n]), borde(der[:n])
    maximo = max(max(abs(v) for v in izq), max(abs(v) for v in der), 1e-9)
    g = pico / maximo
    with wave.open(str(AQUI / f"{nombre}.wav"), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        datos = bytearray()
        for a, b in zip(izq, der):
            datos += struct.pack("<hh", int(max(-1, min(1, math.tanh(a * g * 1.1))) * 32767),
                                 int(max(-1, min(1, math.tanh(b * g * 1.1))) * 32767))
        w.writeframes(bytes(datos))
    print(f"{nombre}.wav  {n / SR:.2f} s")


def campana(t: float, total: float, cima: float = 0.5) -> float:
    """Sube hasta `cima` (fracción) y baja: forma de un paso de aire."""
    x = t / total
    if x <= 0 or x >= 1:
        return 0.0
    return math.sin(math.pi * (x / cima) / 2) ** 2 if x < cima else math.cos(math.pi * ((x - cima) / (1 - cima)) / 2) ** 2


def whoosh(nombre: str, dur: float, f0: float, f1: float, f2: float, pico: float) -> None:
    n = int(dur * SR)

    def fc(t):
        x = t / dur
        return f0 + (f1 - f0) * (x / 0.55) ** 1.6 if x < 0.55 else f1 + (f2 - f1) * ((x - 0.55) / 0.45)
    base = env(filtro(ruido(n), fc, 0.75), lambda t: campana(t, dur, 0.55))
    aire = env(filtro(ruido(n), lambda t: fc(t) * 2.3, 1.1), lambda t: 0.35 * campana(t, dur, 0.6))
    s = suma(base, aire)
    izq = [v * (0.75 - 0.4 * i / n) for i, v in enumerate(s)]
    der = [v * (0.35 + 0.4 * i / n) for i, v in enumerate(s)]
    guardar(nombre, izq, der, pico)


def golpe(nombre: str, dur: float, f_fin: float, f_caida: float, tau_f: float, tau_a: float, pico: float) -> None:
    n = int(dur * SR)
    cuerpo = env(seno(n, lambda t: f_fin + f_caida * math.exp(-t / tau_f)), lambda t: math.exp(-t / tau_a))
    chasquido = env(filtro(ruido(n), 1700, 0.9, "bajo"), lambda t: 0.5 * math.exp(-t / 0.018))
    cola = env(filtro(ruido(n), 85, 0.7, "bajo"), lambda t: 2.2 * math.exp(-t / (tau_a * 0.9)))
    guardar(nombre, suma(cuerpo, chasquido, cola), None, pico)


def tic_muestras(f: float = 2400.0, vol: float = 1.0) -> list[float]:
    n = int(0.09 * SR)
    a = env(seno(n, f), lambda t: math.exp(-t / 0.011))
    b = env(seno(n, f * 1.51), lambda t: 0.35 * math.exp(-t / 0.007))
    c = env(filtro(ruido(n), 5200, 1.0, "alto"), lambda t: 0.4 * math.exp(-t / 0.0025))
    return [v * vol for v in suma(a, b, c)]


def main() -> None:
    whoosh("whoosh", 0.55, 260, 3200, 700, 0.75)
    whoosh("whoosh-suave", 0.85, 180, 1500, 420, 0.5)
    golpe("golpe", 0.7, 44, 95, 0.04, 0.17, 0.9)
    golpe("golpe-grave", 1.3, 33, 52, 0.07, 0.4, 0.95)
    guardar("tic", tic_muestras(), None, 0.45)

    n = int(0.13 * SR)
    guardar("pop", env(seno(n, lambda t: 420 + 420 * min(1, t / 0.05)), lambda t: math.exp(-t / 0.03)), None, 0.5)

    n = int(0.42 * SR)
    # papel: ruido agudo con golpecitos irregulares
    nivel, objetivo, mod = 0.0, 0.0, []
    for i in range(n):
        if i % 420 == 0:
            objetivo = rnd.uniform(0.1, 1.0) ** 2
        nivel += (objetivo - nivel) * 0.02
        mod.append(nivel)
    papel = filtro(ruido(n), 3300, 1.3)
    guardar("papel", [v * mod[i] * campana(i / SR, 0.42, 0.25) for i, v in enumerate(papel)], None, 0.5)

    for nombre, dur, f0, f1, pico in (("trazo", 0.5, 1300, 1900, 0.45), ("trazo-largo", 1.3, 900, 1700, 0.36)):
        n = int(dur * SR)
        x = filtro(ruido(n), lambda t, a=f0, b=f1, d=dur: a + (b - a) * t / d, 1.1)
        x = env(x, lambda t, d=dur: campana(t, d, 0.2) * (0.82 + 0.18 * math.sin(2 * math.pi * 31 * t)))
        guardar(nombre, x, None, pico)

    def clic(f: float, vol: float) -> list[float]:
        m = int(0.06 * SR)
        return suma(env(filtro(ruido(m), 4200, 1.0, "alto"), lambda t: vol * math.exp(-t / 0.004)),
                    env(seno(m, f), lambda t: vol * 0.7 * math.exp(-t / 0.009)))
    guardar("obturador", suma(clic(1800, 1.0), desplaza(clic(1150, 0.8), 0.07)), None, 0.6)

    dur = 1.25
    n = int(dur * SR)
    aire = env(filtro(ruido(n), lambda t: 280 * (15 ** (t / dur)), 0.7), lambda t: (t / dur) ** 2.4)
    tono = env(seno(n, lambda t: 170 * (5.5 ** (t / dur))), lambda t: 0.3 * (t / dur) ** 2.0)
    guardar("subida", suma(aire, tono), None, 0.6)

    ruedas: list[float] = []
    for k in range(13):
        ruedas = suma(ruedas, desplaza(tic_muestras(1500 + 40 * k, 0.5 + 0.04 * k), 0.95 * (1 - (1 - k / 12) ** 2)))
    guardar("ruedas", ruedas, None, 0.4)

    glitch: list[float] = []
    t = 0.0
    while t < 0.26:
        tramo = rnd.uniform(0.015, 0.04)
        m = int(tramo * SR)
        if rnd.random() < 0.55:
            f = rnd.choice([110, 220, 440, 880, 1760, 2640])
            trozo = [1.0 if math.sin(2 * math.pi * f * i / SR) > 0 else -1.0 for i in range(m)]
        else:
            trozo = [round(v * 8) / 8 for v in ruido(m)]
        if rnd.random() < 0.25:
            trozo = [0.0] * m
        glitch += trozo
        t += tramo
    guardar("glitch", filtro(glitch, 6000, 0.9, "bajo"), None, 0.4)

    tecleo: list[float] = []
    t = 0.0
    for _ in range(8):
        tecleo = suma(tecleo, desplaza(clic(rnd.uniform(700, 1000), rnd.uniform(0.6, 1.0)), t))
        t += rnd.uniform(0.06, 0.13)
    guardar("tecleo", tecleo, None, 0.42)


if __name__ == "__main__":
    main()
