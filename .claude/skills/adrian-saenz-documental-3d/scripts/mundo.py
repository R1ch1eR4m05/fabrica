"""El mundo de un capítulo: coloca las piezas (fotos, documentos, recortes, notas…) sobre un
tablero grande y calcula por dónde viaja la cámara. Lo usa construir.py.

Cada plano `O …` del guion técnico es una parada de la cámara: crea su pieza (o vuelve a una
que ya existe) y la encuadra. Las piezas se colocan solas, siguiendo el orden en que se
visitan, para que el viaje sea corto y siempre hacia delante. Las animaciones están en
motor/mundo.js; aquí solo se decide dónde está cada cosa y cuándo pasa.
"""
from __future__ import annotations

import html
import json
import math
import random
import re
import zlib
from pathlib import Path

import mapa as mp

TAM = {"foto": (900, 527), "papel": (1000, 1280), "recorte": (980, 1200), "nota": (500, 380), "año": (1500, 430),
       "texto": (1560, 560), "cifra": (1250, 470), "mapa": (1500, 960), "etiqueta": (820, 320), "resto": (380, 300)}
PROFUNDIDAD = {"foto": 60, "papel": 20, "recorte": 30, "nota": 110, "año": 0, "texto": 0, "cifra": 150, "mapa": 14}
CON_CHINCHETA = {"foto", "papel", "recorte", "nota", "mapa", "texto"}
LLENADO = {"cerca": 0.97, "medio": 0.82, "lejos": 0.56}
MARGEN = 1500
TEXTURAS = Path(__file__).resolve().parent.parent / "motor" / "texturas"


def e(s) -> str:
    return html.escape(str(s), quote=True)


def n3(x: float) -> str:
    return f"{x:.3f}".rstrip("0").rstrip(".")


def ventana(t: float, d: float, fps: int = 24, entrada: float | None = None, ritmo: float = 1.0) -> tuple[str, str, str]:
    """Los tiempos de un clip (inicio, duración y punto del vídeo de origen), con los bordes a medio
    fotograma de cada corte.

    Los tiempos se escriben con tres decimales. Si el borde de un clip cae justo en un fotograma, el
    redondeo puede dejar ese fotograma sin dueño (uno acaba en 4,166, el fotograma está en 4,16667 y el
    siguiente empieza en 4,167) y durante un fotograma se ve lo que haya debajo. Con cada borde medio
    fotograma antes de su corte, ningún fotograma puede caer en ese hueco. El punto de origen del vídeo
    se corrige lo mismo, para que en cada fotograma se vea el mismo instante que antes.
    """
    f0 = max(0.0, (round(t * fps) - 0.5) / fps)
    f1 = max(f0 + 1.0 / fps, (round((t + d) * fps) - 0.5) / fps)
    origen = "" if entrada is None else n3(max(0.0, entrada - ritmo * (t - f0)))
    return n3(f0), n3(f1 - f0), origen


def marcar(texto: str) -> str:
    """[[frase]] → trozo que llevará una marca a mano."""
    return re.sub(r"\[\[(.+?)\]\]", r'<span class="mk">\1</span>', e(texto))


class Mundo:
    def __init__(self, cap: dict, estilo: dict, rec, sonido):
        self.cap, self.estilo, self.rec, self.sonido = cap, estilo, rec, sonido
        self.cid = cap["id"]
        self.conf = cap.get("mundo") or {"tipo": "corcho"}
        self.rnd = random.Random(f"mundo-{cap['id']}")
        self.piezas: dict[str, dict] = {}        # id → geometría y html
        self.orden: list[str] = []
        self.cfg: dict = {"sel": f"#{self.cid}w", "piezas": [], "paradas": [], "hilos": [], "marcas": [], "maquinas": [],
                          "sellos": [], "ruedas": [], "anos": [], "rutas": [], "inicio": {}, "semilla": zlib.crc32(cap["id"].encode()) % 9973 + 11}
        self.hilos_svg: list[str] = []
        self.videos: list[str] = []
        self.ultimo: str | None = None           # última pieza principal (para colocar la siguiente)
        self.ultimo_hilo: str | None = None
        self.cursor = (0.0, 0.0)
        self.n = 0

    # ───────────────────────── colocar ─────────────────────────
    def _libre(self, x: float, y: float, w: float, h: float) -> bool:
        for p in self.piezas.values():
            if abs(x - p["x"]) < (w + p["w"]) / 2 + 50 and abs(y - p["y"]) < (h + p["h"]) / 2 + 40:
                return False
        return True

    def _sitio(self, w: float, h: float) -> tuple[float, float]:
        if not self.piezas:
            return 0.0, 0.0
        previa = self.piezas[self.ultimo] if self.ultimo else None
        px, py = (previa["grupo"][0], previa["grupo"][1]) if previa else self.cursor
        pw = previa["grupo"][2] if previa else 900
        angulos = [-24, 26, -8, 34, 12, -34, 20, -16]
        base = angulos[self.n % len(angulos)] + self.rnd.uniform(-7, 7)
        for intento in range(14):
            a = math.radians(base + (intento // 2) * (9 if intento % 2 else -9))
            dist = pw / 2 + w / 2 + 170 + intento * 150
            x, y = px + math.cos(a) * dist, py + math.sin(a) * dist * 1.25
            if self._libre(x, y, w, h):
                return x, y
        return px + pw / 2 + w / 2 + 2600, py

    def _nueva(self, tipo: str, cuerpo: str, w: int, h: int, clase: str = "", x: float | None = None, y: float | None = None,
               rot: float | None = None, principal: bool = True) -> str:
        self.n += 1
        pid = f"{self.cid}z{self.n}"
        if x is None or y is None:
            x, y = self._sitio(w, h)
        if rot is None:
            rot = self.rnd.uniform(-3.2, 3.2) if tipo in CON_CHINCHETA else 0.0
            if tipo in ("papel", "recorte", "mapa"):
                rot *= 0.6
        con_chincheta = tipo in CON_CHINCHETA and self.conf.get("tipo") != "archivo" and self.conf.get("chinchetas", "si") != "no"
        chincheta = '<div class="chincheta"></div>' if con_chincheta else ""
        marco = (f'<div class="pz pz-{tipo.replace("ñ", "n")} {clase}" id="{pid}" '
                 f'style="left:{x - w / 2:.0f}px;top:{y - h / 2:.0f}px;width:{w}px;height:{h}px;opacity:0">'
                 f'<div class="cuerpo">{chincheta}{cuerpo}</div></div>')
        if tipo in ("año", "cifra"):
            marco = (f'<div class="pz pz-{tipo.replace("ñ", "n")} {clase}" id="{pid}" '
                     f'style="left:{x - w / 2:.0f}px;top:{y - h / 2:.0f}px;width:{w}px;height:{h}px;opacity:0">{cuerpo}</div>')
        self.piezas[pid] = {"id": pid, "tipo": tipo, "x": x, "y": y, "w": w, "h": h, "rot": round(rot, 2),
                            "z": PROFUNDIDAD.get(tipo, 0) + self.rnd.randint(0, 24), "html": marco, "grupo": [x, y, w, h],
                            "satelites": []}
        self.orden.append(pid)
        if self.conf.get("piezas", "puestas") != "caen" or tipo == "resto":
            self.cfg["inicio"][pid] = 1
        if principal:
            self.ultimo = pid
            self._atrezo(pid)
        return pid

    def _atrezo(self, pid: str) -> None:
        """Uno o dos papeles sueltos junto a la pieza, para que el tablero no quede desnudo."""
        if self.conf.get("atrezo", "si") == "no":
            return
        base = self.piezas[pid]
        w, h = TAM["resto"]
        for _ in range(self.rnd.choice([1, 1, 2])):
            for _intento in range(8):
                a = self.rnd.uniform(0, math.tau)
                x = base["x"] + math.cos(a) * (base["w"] / 2 + w / 2 + self.rnd.randint(30, 220))
                y = base["y"] + math.sin(a) * (base["h"] / 2 + h / 2 + self.rnd.randint(20, 160))
                if self._libre(x, y, w, h):
                    color = self.rnd.choice(["#e9e2cf", "#dfd6bd", "#f0e9d6", "#d9cfae"])
                    self.n += 1
                    rid = f"{self.cid}z{self.n}"
                    cuerpo = (f'<div class="papel" style="background-color:{color}">{self._falso(self.rnd.randint(4, 7))}</div>')
                    self.piezas[rid] = {"id": rid, "tipo": "resto", "x": x, "y": y, "w": w, "h": h, "rot": round(self.rnd.uniform(-9, 9), 2),
                                        "z": self.rnd.randint(0, 12), "grupo": [x, y, w, h], "satelites": [],
                                        "html": (f'<div class="pz pz-resto" id="{rid}" style="left:{x - w / 2:.0f}px;top:{y - h / 2:.0f}px;'
                                                 f'width:{w}px;height:{h}px;opacity:0"><div class="cuerpo"><div class="chincheta"></div>{cuerpo}</div></div>')}
                    self.orden.append(rid)
                    self.cfg["inicio"][rid] = 1
                    break

    # ───────────────────────── piezas ─────────────────────────
    def _foto(self, p: dict, x=None, y=None, principal=True, escala: float = 1.0) -> str:
        w = int(900 * escala)
        alto_img = int((w - 48) * 9 / 16)
        if p.get("video") and "t" not in p["video"]:
            p = dict(p)
            p.pop("video")
        con_pie = bool(p.get("pie") or p.get("apunte"))
        h = alto_img + 48 + (72 if con_pie else 0)
        src = self.rec.imagen(p["img"], 1920)
        video = ""
        if p.get("video"):
            v = p["video"]
            vid = f"{self.cid}v{len(self.videos) + 1}"
            ritmo = f' data-playback-rate="{n3(v["ritmo"])}"' if abs(v["ritmo"] - 1) > 0.01 else ""
            ini, dur, origen = ventana(v["t"], v["d"], getattr(self, "fps", 24), v["entrada"], v["ritmo"])
            video = (f'<video class="clip" id="{vid}" src="{self.rec.archivo(v["archivo"])}" data-start="{ini}" '
                     f'data-duration="{dur}" data-media-start="{origen}"{ritmo} data-track-index="0" muted playsinline></video>')
            self.videos.append(vid)
        pie = f'<div class="pie">{e(p["pie"])}</div>' if p.get("pie") else ""
        apunte = f'<div class="apunte">{e(p["apunte"])}</div>' if p.get("apunte") else ""
        cuerpo = f'<div class="img"><div class="trat"><img src="{src}" alt="" />{video}</div></div>{pie}{apunte}'
        clase = ("con-pie " if con_pie else "") + ("color" if p.get("color") else "")
        pid = self._nueva("foto", cuerpo, w, h, clase, x, y, principal=principal)
        self.piezas[pid]["img"] = [0.0, -(36 if con_pie else 0), w - 48, alto_img]     # zona de imagen, relativa al centro
        self.piezas[pid]["ref"] = p.get("ref") or p.get("img")
        return pid

    def _falso(self, lineas: int) -> str:
        return '<div class="falso">' + "".join(f'<i style="width:{self.rnd.randint(62, 100)}%"></i>' for _ in range(lineas)) + "</div>"

    def _papel(self, p: dict) -> str:
        w, h = TAM["papel"]
        memb = ""
        if p.get("membrete"):
            a, _, b = str(p["membrete"]).partition(" / ")
            memb = f'<div class="membrete">{e(a)}{"<small>" + e(b) + "</small>" if b else ""}</div>'
        lineas = "".join(f"<div>{e(x)}</div>" for x in p.get("lineas") or [])
        firma = f'<div class="firma">{e(p["firma"])}</div>' if p.get("firma") else ""
        usado = len(p.get("texto", "")) / 34 + len(p.get("lineas") or []) * 1.3 + (4 if memb else 0) + (3 if firma else 0)
        cuerpo = (f'<div class="papel{" con-marcas" if "[[" in p.get("texto", "") else ""}">{memb}'
                  f'<div class="cuerpo-txt">{marcar(p.get("texto", ""))}</div>'
                  f'{"<div class=lineas>" + lineas + "</div>" if lineas else ""}{firma}{self._falso(max(0, int((17 - usado) * 0.9)))}'
                  f'<svg class="marcas"></svg></div>')
        return self._nueva("papel", cuerpo, w, h)

    def _recorte(self, p: dict) -> str:
        w, h = TAM["recorte"]
        cab = ""
        if p.get("cabecera"):
            a, _, b = str(p["cabecera"]).partition(" / ")
            cab = f'<div class="cabecera"><span>{e(a)}</span><span>{e(b)}</span></div>'
        sub = f'<div class="subt">{e(p["sub"])}</div>' if p.get("sub") else ""
        # borde rasgado arriba y abajo
        pts = [f"{i * 4}% {self.rnd.uniform(0, 1.1):.2f}%" for i in range(26)] + \
              [f"{100 - i * 4}% {100 - self.rnd.uniform(0, 1.1):.2f}%" for i in range(26)]
        cuerpo = (f'<div class="papel{" con-marcas" if "[[" in p.get("texto", "") else ""}" style="clip-path:polygon({",".join(pts)})">'
                  f'{cab}<h3>{e(p["titulo"])}</h3>{sub}'
                  f'<div class="regla"></div><div class="cuerpo-txt">{marcar(p.get("texto", ""))}</div>'
                  f'<div class="columnas">{self._falso(5)}{self._falso(5)}</div><svg class="marcas"></svg></div>')
        return self._nueva("recorte", cuerpo, w, h)

    def _mapa(self, p: dict, t: float, d: float) -> str:
        w, h = TAM["mapa"]
        lat, lon = p["centro"]
        v = mp.Vista(float(lat), float(lon), float(p.get("ancho_km", 2600)), ancho=w, alto=h)
        resaltados = {mp.buscar_pais(n, v.detalle)["id"] for n in p.get("resaltar") or [] if mp.buscar_pais(n, v.detalle)}
        caminos = "".join(f'<path class="pais-p{" on" if pid in resaltados else ""}" d="{dd}"/>' for pid, _, dd in v.base())
        pid = f"{self.cid}z{self.n + 1}"
        sitios, pines, rutas = {}, "", ""
        for i, pin in enumerate(p.get("pines") or []):
            xy = v.punto(float(pin["lat"]), float(pin["lon"]))
            if xy:
                sitios[mp.normal(pin["n"])] = (xy, f"{pid}n{i}", pin)
        ruta_cfg = None
        for i, r in enumerate(p.get("rutas") or []):
            a, b = sitios.get(mp.normal(r["de"])), sitios.get(mp.normal(r["a"]))
            if not a or not b:
                continue
            dd, pts = mp.arco(a[0], b[0], float(r.get("curva", 0.16)))
            rid = f"{pid}r{i}"
            rutas += (f'<mask id="{rid}k0" maskUnits="userSpaceOnUse" x="0" y="0" width="{w}" height="{h}">'
                      f'<path id="{rid}" d="{dd}" fill="none" stroke="#fff" stroke-width="26" stroke-linecap="round" pathLength="1" '
                      f'stroke-dasharray="1 1.2" stroke-dashoffset="1.1"/></mask><path class="ruta-p" d="{dd}" mask="url(#{rid}k0)"/>')
            tr, dr = t + 0.75, max(0.7, min(1.8, d * 0.45))
            if r.get("llegada") is not None:                     # la ruta llega cuando se nombra el destino
                dr = max(0.6, min(1.8, float(r["llegada"]) - 0.4))
                tr = t + max(0.25, float(r["llegada"]) - dr)
            ruta_cfg = {"id": rid, "t": round(tr, 3), "d": round(dr, 3),
                        "pines": [{"id": a[1], "t": round(t + 0.5, 3)}, {"id": b[1], "t": round(tr + dr - 0.1, 3)}]}
            if r.get("km"):
                dist = mp.km(float(a[2]["lat"]), float(a[2]["lon"]), float(b[2]["lat"]), float(b[2]["lon"]))
                medio = pts[len(pts) // 2]
                pines += (f'<div class="km" id="{rid}k" style="left:{medio[0]:.0f}px;top:{medio[1] - 40:.0f}px">'
                          f'{e(f"{round(dist / 10) * 10:,.0f} km".replace(",", "."))}</div>')
                ruta_cfg["km"] = f"{rid}k"
            self.cfg["rutas"].append(ruta_cfg)
            self.sonido(tr, "trazo-largo", 0.7)
        con_ruta = {x["id"] for r in self.cfg["rutas"] for x in r.get("pines", [])}
        sueltos = []
        lados: dict[str, str] = {}
        for r in p.get("rutas") or []:
            a_, b_ = sitios.get(mp.normal(r["de"])), sitios.get(mp.normal(r["a"]))
            if a_ and b_:
                # el nombre de cada extremo, hacia fuera de la ruta
                derecha = b_[0][0] >= a_[0][0]
                lados[a_[1]] = "izq" if derecha else ""
                lados[b_[1]] = "" if derecha else "izq"
        for clave, (xy, nid, pin) in sitios.items():
            lado = lados.get(nid, "izq" if xy[0] > w * 0.68 else "")
            pines += f'<div class="pin-p {lado}" id="{nid}" style="left:{xy[0]:.0f}px;top:{xy[1]:.0f}px"><b></b><span>{e(pin["n"])}</span></div>'
            if nid not in con_ruta:
                sueltos.append({"id": nid, "t": round(t + 0.5 + len(sueltos) * 0.3, 3)})
        if sueltos:
            self.cfg["rutas"].append({"id": f"{pid}nada", "t": t, "d": 0.01, "pines": sueltos})
        titulo = ""
        if p.get("leyenda"):
            le = p["leyenda"]
            titulo = f'<div class="titulo-m">{e(le["a"])}{"<small>" + e(le["b"]) + "</small>" if le.get("b") else ""}</div>'
        cuerpo = (f'<div class="papel"><svg viewBox="0 0 {w} {h}">{caminos}{rutas}'
                  f'<path id="{pid}nada" d="M0,0L1,1" fill="none" stroke="none" pathLength="1" stroke-dasharray="1"/></svg>{pines}{titulo}</div>')
        return self._nueva("mapa", cuerpo, w, h)

    def _ano(self, p: dict) -> str:
        letras = "".join(f"<span>{e(c)}</span>" for c in str(p["texto"]))
        sub = f'<div class="sub">{e(p["sub"])}</div>' if p.get("sub") else ""
        if self.conf.get("tipo") == "archivo":
            w, h = TAM["año"]
            return self._nueva("año", f'<div class="fila"><i></i><div class="num">{letras}</div><i></i></div>{sub}', w, h)
        # en un tablero físico el año va mecanografiado en una etiqueta de cartón
        w, h = TAM["etiqueta"]
        return self._nueva("año", f'<div class="cartela"><i class="ojal"></i><div class="num">{letras}</div>{sub}</div>', w, h, "tag",
                           rot=self.rnd.uniform(-5, 5))

    def _texto(self, p: dict) -> str:
        w, h = TAM["texto"]
        texto = str(p["texto"])
        # cada letra es un trozo (se teclean una a una); las palabras no se parten al cambiar de línea
        letras = "".join(
            (f'<span class="pal">{"".join(f"<span class=l>{e(c)}</span>" for c in trozo)}</span>' if not trozo.isspace()
             else "".join('<span class="l"> </span>' for _ in trozo))
            for trozo in re.findall(r"\S+|\s+", texto))
        util, tam, lineas = w - 170, 92, 1
        if len(texto) * 0.66 * tam > util:
            tam = int(util / (len(texto) * 0.66))
            if tam < 60:                                  # no cabe en una línea a tamaño legible: dos líneas
                lineas, tam = 2, int(min(92, util / ((len(texto) / 2 + 4) * 0.66)))
        letras = f'<div class="maq" style="font-size:{tam}px;white-space:{"normal" if lineas > 1 else "nowrap"}">' + letras
        raya = '<i class="raya"></i>' if p.get("tachar") and lineas == 1 else ""
        luego = f'<div class="luego{" mano" if p.get("mano") else ""}">{e(p["luego"])}</div>' if p.get("luego") else ""
        return self._nueva("texto", f'<div class="tarjeta">{letras}{raya}</div>{luego}</div>', w, h,
                           rot=self.rnd.uniform(-2, 2))

    def _cifra(self, p: dict) -> str:
        w, h = TAM["cifra"]
        cols, k = "", 0
        # las alturas van en `em` (doc: mundo.css, .pz-cifra .n): la rueda sigue a la letra que elija el estilo del vídeo
        for ch in str(p["valor"]):
            if ch.isdigit():
                serie = list(range(10)) * min(k, 2) + list(range(int(ch) + 1))
                cols += ('<span class="rd"><span class="tira">' + "".join(f"<span>{x}</span>" for x in serie) + "</span></span>")
                k += 1
            elif ch.isspace():
                cols += '<span class="sep esp"></span>'
            else:
                cols += f'<span class="sep">{e(ch)}</span>'
        eti = f'<div class="eti">{e(p["etiqueta"])}</div>' if p.get("etiqueta") else ""
        unidad = str(p.get("unidad") or "").strip()
        if unidad and all(c in "%€$£°‰" for c in unidad):
            # un signo es parte de la cifra: va pegado al número y a su tamaño (3,5 %), no como una palabra aparte
            cols += f'<span class="sep esp"></span><span class="sep">{e(unidad)}</span>'
            unidad = ""
        uni = f'<div class="u">{e(unidad)}</div>' if unidad else ""
        return self._nueva("cifra", f'<div class="caja">{eti}<div class="fila"><div class="n">{cols}</div>{uni}</div></div>', w, h)

    # ───────────────────────── paradas ─────────────────────────
    def parada(self, p: dict, corte: bool) -> None:
        """Un plano O: crea su pieza (o vuelve a una) y manda la cámara allí."""
        t, d, pieza = p["t"], p["d"], p["pieza"]
        foco: list[str] = []
        marca_t = t + float(p.get("resalte_t", min(1.0, d * 0.45)))
        if pieza == "vista":
            # plano de conjunto: todo el tablero o un grupo de piezas con nombre
            ids = [self._objetivo(x) for x in p.get("ids") or []]
            ids = [x for x in ids if x] or [k for k, v in self.piezas.items() if v["tipo"] != "resto"]
            if not ids:
                return
            xs = [c for i in ids for c in (self.piezas[i]["x"] - self.piezas[i]["w"] / 2, self.piezas[i]["x"] + self.piezas[i]["w"] / 2)]
            ys = [c for i in ids for c in (self.piezas[i]["y"] - self.piezas[i]["h"] / 2, self.piezas[i]["y"] + self.piezas[i]["h"] / 2)]
            if not corte and self.cfg["paradas"]:
                self.sonido(t - 0.5, "whoosh-suave", 0.5)
            self.cfg["paradas"].append({"t": round(t, 3), "caja": [(min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2, max(xs) - min(xs), max(ys) - min(ys)],
                                        "f": LLENADO.get(str(p.get("zoom", "")), 0.9), "foco": ids,
                                        "rot": float(p.get("inclina", self.rnd.uniform(-1.5, 1.5))), "tx": round(self.rnd.uniform(-3, 3), 2),
                                        "ty": round(self.rnd.uniform(-4, 4), 2), "corte": corte})
            return
        if pieza in ("sello", "vuelve"):
            pid = self._objetivo(p.get("sobre"))
            if not pid:
                return
            if pieza == "sello":
                sid = f"{pid}s{len(self.cfg['sellos'])}"
                rot = round(self.rnd.uniform(-16, -7), 1)
                # dónde cae: sobre una foto, en el centro (es el gesto); sobre una pieza con texto, en la esquina
                # de abajo, para no taparlo. `sitio: centro | arriba | abajo | esquina` lo cambia
                sitio = p.get("sitio") or ("centro" if self.piezas[pid]["tipo"] == "foto" else "esquina")
                if sitio == "esquina":
                    lugar = "right:4%;bottom:6%;font-size:72px"
                else:
                    alto = {"arriba": self.rnd.randint(5, 11), "abajo": self.rnd.randint(64, 72)}.get(sitio, self.rnd.randint(30, 44))
                    lugar = f"left:0;right:0;top:{alto}%;margin:0 auto"
                sello = (f'<div class="sello" id="{sid}" style="{lugar};width:max-content;opacity:0">{e(p["texto"])}</div>')
                self.piezas[pid]["html"] = self.piezas[pid]["html"].replace('<div class="cuerpo">', '<div class="cuerpo">' + sello, 1)
                golpe = t + float(p.get("golpe_t", 0.44))            # el sello cae justo en su palabra
                self.cfg["sellos"].append({"id": sid, "t": round(golpe - 0.14, 3), "rot": rot})
                self.sonido(golpe - 0.02, "golpe", 1.0)
        else:
            if pieza == "foto":
                if p.get("video"):
                    # foto viva: el clip corre dentro del marco y se queda en su último fotograma
                    v, ritmo = p["video"], 0.75
                    dv = round(min((v["salida"] - v["entrada"]) / ritmo, max(1.0, d + 0.3)), 3)
                    p = dict(p)
                    p["video"] = {"archivo": v["archivo"], "entrada": v["entrada"], "ritmo": ritmo, "t": round(t, 3), "d": dv}
                    p["img"] = self.rec.fotograma(v["archivo"], v["entrada"] + dv * ritmo - 0.04)
                pid = self._foto(p)
                if p.get("pie_t") is not None:                    # el nombre aparece cuando se dice
                    self.cfg.setdefault("pies", []).append({"id": pid, "t": round(t + float(p["pie_t"]), 3)})
                    self.sonido(t + float(p["pie_t"]), "tic", 0.6)
            elif pieza == "papel":
                pid = self._papel(p)
            elif pieza == "recorte":
                pid = self._recorte(p)
            elif pieza == "mapa":
                pid = self._mapa(p, t, d)
            elif pieza == "nota":
                pid = self._nueva("nota", f'<div class="papel">{e(p["texto"])}</div>', *TAM["nota"])
            elif pieza == "año":
                pid = self._ano(p)
                self.cfg["anos"].append({"id": pid, "t": round(t + 0.1, 3)})
                self.sonido(t + 0.1, "golpe-grave", 0.5)
            elif pieza == "texto":
                pid = self._texto(p)
                n = len(str(p["texto"]))
                dt = min(1.5, 0.055 * n, d * 0.5)
                # si la frase está en la narración, cada palabra se teclea cuando se dice
                teclas = [[int(c), round(t + float(x), 3)] for c, x in p.get("teclas") or []]
                fin_tecleo = (teclas[-1][1] + 0.3) if teclas else t + 0.3 + dt
                tach = t + float(p["tachar_t"]) if p.get("tachar_t") is not None else fin_tecleo + 0.35
                self.cfg["maquinas"].append({"id": pid, "t": round(t + 0.3, 3), "d": round(dt, 3), "teclas": teclas or None,
                                             "tachar": round(tach, 3) if p.get("tachar") else None,
                                             "luego": round(tach + 0.3, 3) if p.get("luego") else None})
                for tk in ([x[1] for x in teclas] or [t + 0.3] + ([t + 1.0] if dt > 0.9 else [])):
                    self.sonido(tk, "tic" if teclas else "tecleo", 0.75)
                if p.get("tachar"):
                    self.sonido(tach, "trazo", 0.9)
            elif pieza == "cifra":
                pid = self._cifra(p)
                gira = t + max(0.2, float(p.get("texto_t") or 0.0))          # la cifra rueda cuando se dice
                self.cfg["ruedas"].append({"id": pid, "t": round(gira, 3), "alto": 190})
                self.sonido(gira, "ruedas", 0.8)
            elif pieza == "libre":
                # una pieza escrita por el director para este vídeo: su HTML tal cual, con su tamaño
                pid = self._nueva("libre", f'<div class="libre">{self.rec.incrustar(p["html"], p.get("recursos"))}</div>',
                                  int(p.get("w", 1100)), int(p.get("h", 760)),
                                  rot=self.rnd.uniform(-2, 2) if p.get("gira", True) else 0.0)
                cuando = {k: round(t + v, 3) for k, v in (p.get("cuando") or {}).items()}
                cuando["__texto"] = round(t + float(p.get("texto_t") or 0.0), 3)     # cuándo se dice el texto de la pieza
                if p.get("voz"):                                 # textos con data-con="voz": el segundo de cada palabra
                    cuando["__voz"] = {k: [round(t + x, 3) for x in v] for k, v in p["voz"].items()}
                self.cfg.setdefault("libres", []).append({"id": pid, "t": round(t, 3), "d": round(d, 3), "cuando": cuando})
                for v in sorted((p.get("cuando") or {}).values()):
                    self.sonido(t + v, "tic", 0.5)
            else:
                raise ValueError(f"pieza desconocida: {pieza}")
            if pieza in ("recorte", "papel", "nota", "cifra") and float(p.get("texto_t") or 0.0) > 0.05:
                # lo que se lee en la pieza no está a la vista antes de que se diga: entra con su palabra
                self.cfg.setdefault("textos", []).append({"id": pid, "t": round(t + float(p["texto_t"]), 3)})
            if p.get("idp"):
                self.piezas[pid]["alias"] = mp.normal(p["idp"])
            # satélites: fotos pequeñas alrededor de la pieza principal
            base = self.piezas[pid]
            lados = [(-1, -0.42), (1, -0.42), (-1, 0.42), (1, 0.42), (-1, 0.0), (1, 0.0)]
            for i, s in enumerate(p.get("con") or []):
                lx, ly = lados[i % len(lados)]
                sx = base["x"] + lx * (base["w"] / 2 + 330 + self.rnd.randint(0, 40))
                sy = base["y"] + ly * base["h"] * 0.62 + self.rnd.randint(-30, 30)
                sid = self._foto(s, sx, sy, principal=False, escala=0.62)
                base["satelites"].append(sid)
            if base["satelites"]:
                xs = [base["x"] - base["w"] / 2, base["x"] + base["w"] / 2]
                ys = [base["y"] - base["h"] / 2, base["y"] + base["h"] / 2]
                for sid in base["satelites"]:
                    s = self.piezas[sid]
                    xs += [s["x"] - s["w"] / 2, s["x"] + s["w"] / 2]
                    ys += [s["y"] - s["h"] / 2, s["y"] + s["h"] / 2]
                base["grupo"] = [(min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2, max(xs) - min(xs), max(ys) - min(ys)]
                # hilos de la pieza a cada satélite
                for j, sid in enumerate(base["satelites"]):
                    self._hilo(pid, sid, t + 0.25 + j * 0.12, 0.45)
            # hilo desde la pieza anterior del recorrido
            if base["tipo"] in CON_CHINCHETA:
                if self.ultimo_hilo and self.conf.get("hilos", "si") != "no":
                    self._hilo(self.ultimo_hilo, pid, t - 0.55, 0.75)
                    self.sonido(t - 0.5, "trazo", 0.45)
                self.ultimo_hilo = pid
            if self.conf.get("piezas", "puestas") == "caen":
                self.sonido(t - 0.08, "papel" if base["tipo"] in ("papel", "recorte", "mapa", "nota") else "pop", 0.7)
            if "[[" in str(p.get("texto", "")):
                self.cfg["marcas"].append({"pieza": pid, "parada": len(self.cfg["paradas"]), "tipo": p.get("marca") or "subraya",
                                           "t": round(marca_t, 3)})
                self.sonido(marca_t, "trazo", 0.9)
        base = self.piezas[pid]
        foco = [pid] + base["satelites"]
        llenado = LLENADO.get(str(p.get("zoom", "")), None)
        if base["satelites"]:
            caja, f = list(base["grupo"]), llenado or 0.9
        elif base["tipo"] in ("papel", "recorte"):
            # de un documento se encuadra la parte de arriba: titular y primeras líneas, a tamaño de lectura
            caja, f = [base["x"], base["y"] - base["h"] * 0.17, base["w"], base["h"] * 0.62], llenado or 0.94
        else:
            caja, f = [base["x"], base["y"], base["w"], base["h"]], llenado or (0.93 if base["tipo"] == "mapa" else 0.8 if base["tipo"] in CON_CHINCHETA else 0.86)
        if not corte and self.cfg["paradas"]:
            self.sonido(t - 0.5, "whoosh-suave", 0.5)
        self.cfg["paradas"].append({"t": round(t, 3), "caja": [round(x, 1) for x in caja], "f": f, "foco": foco,
                                    "rot": float(p["inclina"]) if p.get("inclina") is not None else round(-base["rot"] * 0.5 + self.rnd.uniform(-1.1, 1.1), 2),
                                    "tx": round(self.rnd.uniform(-2.4, 2.4), 2), "ty": round(self.rnd.uniform(-3.4, 3.4), 2),
                                    "corte": corte})
        if pieza not in ("sello", "vuelve") and not p.get("hueco"):
            # para la revisión de textos cortados (el hueco de una foto que falta no se mira): cuándo está ya entera esta pieza y cuál es
            # (`t`: todo lo suyo ya ha aparecido; `tc`: la cámara está parada sobre ella, antes de irse a la siguiente)
            con_marca = "[[" in str(p.get("texto", ""))
            self.__dict__.setdefault("puntos", []).append({
                "ln": p.get("_ln", 0), "id": p.get("id", pid), "sel": f"#{pid}", "pieza": pieza,
                "t": round(t + min(max(d * 0.8, 0.5), max(0.1, d - 0.25)), 3),
                "tc": round(min(marca_t + 0.6, t + max(0.3, d - 0.2)) if con_marca else t + min(0.7, d * 0.5), 3)})

    def entrar(self, ref_img: str, t: float) -> bool:
        """La cámara se mete en una foto hasta llenar la pantalla (justo antes de un plano a pantalla completa)."""
        for pid in reversed(self.orden):
            pz = self.piezas[pid]
            if pz["tipo"] == "foto" and pz.get("ref") == ref_img and pz.get("img"):
                ix, iy, iw, ih = pz["img"]
                self.cfg["paradas"].append({"t": round(t, 3), "caja": [pz["x"] + ix, pz["y"] + iy, iw, ih], "f": 1.0, "foco": [pid],
                                            "rot": round(-pz["rot"], 2), "tx": 0, "ty": 0, "entrar": pid, "cubrir": True})
                self.sonido(t - 0.55, "whoosh", 0.7)
                return True
        return False

    def _objetivo(self, nombre: str | None) -> str | None:
        if nombre:
            clave = mp.normal(nombre)
            for pid, pz in self.piezas.items():
                if pz.get("alias") == clave:
                    return pid
        return self.ultimo

    def _hilo(self, a: str, b: str, t: float, d: float) -> None:
        pa, pb = self.piezas[a], self.piezas[b]
        x1, y1 = pa["x"], pa["y"] - pa["h"] / 2 + 26
        x2, y2 = pb["x"], pb["y"] - pb["h"] / 2 + 26
        comba = 60 + math.hypot(x2 - x1, y2 - y1) * 0.09
        hid = f"{self.cid}h{len(self.cfg['hilos'])}"
        self.hilos_svg.append((x1, y1, (x1 + x2) / 2, (y1 + y2) / 2 + comba, x2, y2, hid))
        self.cfg["hilos"].append({"id": hid, "t": round(max(0.0, t), 3), "d": d})

    # ───────────────────────── salida ─────────────────────────
    def html(self, total: float) -> tuple[str, str]:
        if not self.piezas:
            return "", ""
        x0 = min(p["x"] - p["w"] / 2 for p in self.piezas.values()) - MARGEN
        y0 = min(p["y"] - p["h"] / 2 for p in self.piezas.values()) - MARGEN
        ancho = max(p["x"] + p["w"] / 2 for p in self.piezas.values()) + MARGEN - x0
        alto = max(p["y"] + p["h"] / 2 for p in self.piezas.values()) + MARGEN - y0
        cuerpo = ""
        for pid in self.orden:
            pz = self.piezas[pid]
            pz["x"] -= x0
            pz["y"] -= y0
            marco = re.sub(r"left:-?\d+px;top:-?\d+px", f"left:{pz['x'] - pz['w'] / 2:.0f}px;top:{pz['y'] - pz['h'] / 2:.0f}px", pz["html"], count=1)
            cuerpo += marco
            self.cfg["piezas"].append({"id": pid, "x": round(pz["x"], 1), "y": round(pz["y"], 1), "w": pz["w"], "h": pz["h"],
                                       "rot": pz["rot"], "z": pz["z"]})
        for parada in self.cfg["paradas"]:
            parada["caja"][0] = round(parada["caja"][0] - x0, 1)
            parada["caja"][1] = round(parada["caja"][1] - y0, 1)
        hilos = ""
        for x1, y1, cx, cy, x2, y2, hid in self.hilos_svg:
            hilos += (f'<path id="{hid}" d="M{x1 - x0:.0f},{y1 - y0:.0f}Q{cx - x0:.0f},{cy - y0:.0f} {x2 - x0:.0f},{y2 - y0:.0f}" fill="none" '
                      f'stroke="{self.estilo["hilo"]}" stroke-width="6" stroke-linecap="round" pathLength="1" stroke-dasharray="1 1.2" stroke-dashoffset="1.1" '
                      f'style="filter:drop-shadow(0 8px 6px rgba(0,0,0,.45))"/>')
        self.cfg["fin"] = round(total, 3)
        self.cfg["cuadro"] = round(1.0 / getattr(self, "fps", 24), 5)
        filtro = str(self.estilo.get("foto_filtro", "none"))
        if filtro.strip().lower() != "none":
            # el mismo filtro "apagado" (para que una foto recupere el color al entrar en ella)
            def apagado(m):
                return m.group(1) + ("(1)" if m.group(1) in ("contrast", "brightness", "saturate", "opacity") else
                                     "(0px)" if m.group(1) == "blur" else "(0deg)" if m.group(1) == "hue-rotate" else "(0)")
            self.cfg["fotoFiltro"] = filtro
            self.cfg["fotoNeutro"] = re.sub(r"([a-z-]+)\([^)]*\)", apagado, filtro)
        tipo = self.conf.get("tipo", "corcho")
        fondo = ""
        if not self.conf.get("fondo") and (TEXTURAS / f"{tipo}.jpg").exists():
            self.conf["fondo"] = str(TEXTURAS / f"{tipo}.jpg")
        if self.conf.get("fondo"):
            ruta_fondo = str(self.conf["fondo"])
            es_textura = Path(ruta_fondo).stem.startswith("textura-") and Path(ruta_fondo).parent != TEXTURAS
            url = self.rec.mosaico(ruta_fondo) if es_textura else self.rec.imagen(ruta_fondo, 2600)
            fondo = f' con-imagen" style="left:0;top:0;width:{ancho:.0f}px;height:{alto:.0f}px;background-image:url({url})'
        else:
            fondo = f'" style="left:0;top:0;width:{ancho:.0f}px;height:{alto:.0f}px'
        rotulo = ""
        if self.conf.get("rotulo"):
            rotulo = (f'<div class="hud"><i class="a"></i><i class="b"></i><i class="c"></i><i class="d"></i>'
                      f'<div class="eti"><b></b>{e(self.conf["rotulo"])}</div></div>')
        dom = (f'<div class="escena mundo-{e(tipo)}" id="{self.cid}w"><div class="temblor" style="position:absolute;inset:0">'
               f'<div class="cam3d"><div class="tilt"><div class="mundo" style="width:{ancho:.0f}px;height:{alto:.0f}px">'
               f'<div class="suelo{fondo}"></div>'
               f'<svg class="hilos" width="{ancho:.0f}" height="{alto:.0f}" viewBox="0 0 {ancho:.0f} {alto:.0f}">{hilos}</svg>'
               f'{cuerpo}</div></div></div></div><div class="luz-foco"></div>{rotulo}</div>')
        js = f'Mundo.construir(tl, {json.dumps(self.cfg, ensure_ascii=False, separators=(",", ":"))});'
        return dom, js
