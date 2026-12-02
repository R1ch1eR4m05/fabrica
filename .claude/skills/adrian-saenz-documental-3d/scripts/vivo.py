"""Lo que hace que dentro de un plano pasen cosas: texto que entra palabra a palabra con la voz, el fondo
vivo (el metraje anterior, desenfocado, debajo de un gráfico) y los datos que necesitan los efectos.

Lo usan plan.py (pone los tiempos) y construir.py (escribe el HTML). No dibuja nada por sí mismo: el aspecto
y el movimiento de cada cosa los decide cada vídeo en su estilo.css, en sus piezas y en su efectos.js.
"""
from __future__ import annotations

import re
import unicodedata

POSICIONES = ("centro", "arriba", "abajo", "izq", "der")


def _plana(s: str) -> str:
    return unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode("ascii").lower()


def palabras_toma(toma: str) -> list[tuple[str, int]]:
    """Las palabras de la toma, sin tildes ni mayúsculas, con el carácter en que empieza cada una."""
    salida = []
    for m in re.finditer(r"[^\W_]+", toma, flags=re.UNICODE):
        salida.append((_plana(m.group(0)), m.start()))
    return salida


def unidades(texto: str) -> list[str]:
    """Las palabras que se enseñan, tal como se escriben (sin las marcas *…*, [[…]] ni las barras de salto)."""
    limpio = re.sub(r"\[\[|\]\]|\*", "", texto or "")
    return [w for w in re.split(r"\s+", limpio.replace(" / ", " ")) if w]


HUECO_PALABRAS = 3          # palabras que el narrador dice entre dos del texto sin que estén en él…
HUECO_S = 0.9               # …y segundos que pasan entre una y otra: desde ahí, lo ya escrito se queda colgado
PASO_COLGADAS = 0.12        # lo que esperaba entra escalonado, justo antes de la palabra que lo completa


def descolgar(tiempos: list, casadas: list) -> list[int]:
    """Que ninguna palabra se quede colgada: cambia `tiempos` en su sitio y devuelve dónde ha cortado.

    Un hueco es un tramo en que el narrador dice otras cosas (tres palabras o más, casi un segundo) entre dos palabras
    seguidas del texto. Lo escrito antes del hueco se quedaría solo en pantalla, a medias, mientras se habla de otra
    cosa. Si es poco (una o dos palabras, o menos de lo que falta por escribir), no entra con su palabra: espera y
    entra con lo que sigue, escalonado justo antes. Si es casi todo el texto, se queda como está: lo que llega
    después es el remate, y un remate que cae con su palabra es lo que se busca. Una pausa del narrador no es un
    hueco: ahí el texto calla con él.
    """
    cortes = []
    con_hora = [i for i, c in enumerate(casadas) if c is not None]
    for a, b in zip(con_hora, con_hora[1:]):
        saltadas = casadas[b][0] - (casadas[a][0] + casadas[a][1])
        if saltadas < HUECO_PALABRAS or tiempos[b] - tiempos[a] < HUECO_S:
            continue
        if b <= 2 or b < len(tiempos) - b:
            for x in range(b):
                tiempos[x] = tiempos[b] - PASO_COLGADAS * (b - x)
            cortes.append(b)
    return cortes


def tiempos_palabras(texto: str, toma: str, car_a_t, T: float, ini: float, d: float, dicho=None,
                     desde: int = 0) -> list[float] | None:
    """Segundo, contado desde que entra el plano, en que el narrador dice cada palabra de `texto`.

    Casa palabra con palabra y en orden (no por trozos: «de» no es «desde»). Una cifra escrita en número se
    busca como se dice («5.000» → «cinco mil») y aterriza con su primera palabra. Las que no se dicen se
    reparten entre sus vecinas. Devuelve None si no se reconoce ni la mitad: entonces el texto no repite al
    narrador y quien monta lo reparte a ritmo fijo.

    El texto se lee como una frase, así que se casa **en bloque**: si una palabra suya se dice varias veces («se
    prometió en una taberna, y se quedó en un papel», para «Se quedó / en un papel»), vale la vez que está pegada
    a las siguientes, no la primera. Y **nada se queda colgado**: si aun así el narrador dice otras cosas entre el
    principio del texto y el resto, ese principio no entra con su palabra para quedarse solo en pantalla; espera y
    entra con lo que sigue (ver `descolgar`).
    """
    us = unidades(texto)
    if not us:
        return None
    dichas = palabras_toma(toma)
    inicio = next((i for i, (_, c) in enumerate(dichas) if c >= desde), 0)
    claves_de = []
    for u in us:
        habladas = None
        if dicho and re.search(r"\d", u):
            h = dicho(u)
            habladas = [_plana(x) for x in re.findall(r"[^\W_]+", h or "")] or None
        claves_de.append(habladas or [_plana(x) for x in re.findall(r"[^\W_]+", u)])

    def casar(arranque: int) -> list:
        """Cada palabra del texto con la primera vez que se dice desde `arranque`, en orden, y luego en bloque: de
        atrás adelante, cada una se queda con la última vez que se dice antes de la siguiente.
        Devuelve [(palabra dicha, cuántas ocupa, la primera) o None]."""
        k, casadas = arranque, []
        for claves in claves_de:
            j = next((i for i in range(k, len(dichas)) if dichas[i][0] == claves[0]), None) if claves else None
            if j is None:
                casadas.append(None)
                continue
            casadas.append((j, len(claves), claves[0]))
            k = j + len(claves)
        sig = None
        for i in range(len(casadas) - 1, -1, -1):
            if casadas[i] is None:
                continue
            j, n, primera = casadas[i]
            if sig is not None:
                j = next((x for x in range(sig - n, j, -1) if dichas[x][0] == primera), j)
                casadas[i] = (j, n, primera)
            sig = j
        return casadas

    def nota(casadas: list) -> tuple:
        """Cuántas palabras casa y lo juntas que quedan (lo que ocupan entre la primera y la última)."""
        con = [c for c in casadas if c is not None]
        return (len(con), -(con[-1][0] - con[0][0]) if con else 0)

    # `desde` es la palabra que ancla el plano, y suele ser la primera con contenido: el texto puede empezar un poco
    # antes («No fue dinero», anclado en «dinero»). Se prueba a arrancar hasta tantas palabras antes como tiene el
    # texto, y se queda el arranque que casa más palabras y, a igualdad, el que las deja más juntas y más cerca del
    # ancla. Solo si así no se reconoce ni la mitad se busca desde el principio de la toma
    minimo = max(1, len(us) * 0.5)
    mejor = max((casar(s) for s in range(inicio, max(0, inicio - len(us)) - 1, -1)), key=nota)
    if nota(mejor)[0] < minimo:
        mejor = casar(0)
    casadas, hallados = mejor, nota(mejor)[0]
    if hallados < minimo:
        return None
    tiempos = [None if c is None else T + car_a_t(dichas[c[0]][1]) - ini for c in casadas]
    descolgar(tiempos, casadas)
    # huecos: se reparten entre la palabra anterior y la siguiente que sí se dicen
    n = len(tiempos)
    for i in range(n):
        if tiempos[i] is not None:
            continue
        a = next((x for x in range(i - 1, -1, -1) if tiempos[x] is not None), None)
        b = next((x for x in range(i + 1, n) if tiempos[x] is not None), None)
        if a is not None and b is not None:
            tiempos[i] = tiempos[a] + (tiempos[b] - tiempos[a]) * (i - a) / (b - a)
        elif a is not None:
            tiempos[i] = tiempos[a] + 0.16 * (i - a)
        else:
            tiempos[i] = tiempos[b] - 0.16 * (b - i)
    # dentro del plano y sin volver atrás (lo que se dijo antes de entrar se lee nada más llegar, escalonado)
    salida, previo = [], -1.0
    for i, t in enumerate(tiempos):
        t = max(0.0, min(t - 0.05, max(0.0, d - 0.2)))
        t = max(t, previo + 0.045)
        salida.append(round(t, 3))
        previo = t
    return salida


def capa_dice(txt: str) -> dict:
    """`dice: Y sobre todo, / ¿qué hay de *verdad*? @abajo nitido #apunte` → la capa de texto que acompaña a la voz.

    `#nombre` es la voz con la que se escribe (una clase `dice-nombre` y un efecto `dice-nombre` del vídeo): sin ella,
    la de serie."""
    resto, pos, nitido, como = txt.strip(), "centro", False, ""
    while True:
        m = re.search(r"\s+(@(?:%s)|nitido|#[a-z][a-z0-9-]*)\s*$" % "|".join(POSICIONES), resto)
        if not m:
            break
        marca = m.group(1)
        if marca == "nitido":
            nitido = True
        elif marca.startswith("#"):
            como = marca[1:]
        else:
            pos = marca[1:]
        resto = resto[:m.start()]
    capa = {"tipo": "dice", "a": resto.strip(), "pos": pos, "nitido": nitido}
    if como:
        capa["como"] = como
    return capa


def textos_con_voz(html_txt: str) -> list[str]:
    """Los textos de una pieza propia que piden entrar con la voz (data-con="voz"), como los leerá el navegador."""
    salida = []
    for m in re.finditer(r"<([a-zA-Z0-9]+)\b[^>]*\bdata-con=\"voz\"[^>]*>(.*?)</\1>", html_txt or "", flags=re.S):
        texto = " ".join(re.sub(r"<[^>]*>", " ", m.group(2)).split())
        if texto and texto not in salida:
            salida.append(texto)
    return salida


def html_dice(texto: str, escapar) -> str:
    """Las palabras de una capa `dice`, cada una en su caja; *así* va la palabra clave y ` / ` parte el renglón."""
    renglones = []
    for renglon in re.split(r"\s+/\s+", texto.strip()):
        trozos = re.split(r"(\*[^*]+\*)", renglon)
        palabras = []
        for trozo in trozos:
            clave = trozo.startswith("*") and trozo.endswith("*") and len(trozo) > 2
            for w in (trozo[1:-1] if clave else trozo).split():
                clases = "u" + (" clave" if clave else "") + (" num" if re.search(r"\d", w) else "")     # .num: para vestir las cifras
                palabras.append(f'<span class="{clases}">{escapar(w)}</span>')
        renglones.append('<span class="renglon">' + " ".join(palabras) + "</span>")
    return "".join(renglones)
