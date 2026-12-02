"""Mapas vectoriales para el montaje: países de Natural Earth proyectados a píxeles de pantalla.

No dibuja nada por sí solo: `construir.py` le pide una vista (centro, ancho en km) y recibe los
trazados SVG de los países y una función para pasar de latitud/longitud a píxeles.

Proyección: azimutal equivalente de Lambert centrada en la vista (las regiones salen sin
deformar, estén donde estén); para vistas de más de 9.000 km de ancho, Equal Earth (mundo).
"""
from __future__ import annotations

import json
import math
import unicodedata
from functools import lru_cache
from pathlib import Path

MOTOR = Path(__file__).resolve().parent.parent / "motor"
R_KM = 6371.0
MUNDO_KM = 9000.0          # a partir de este ancho, vista de mundo

# nombres en español (y variantes) → nombre de Natural Earth
ALIAS = {
    "francia": "France", "austria": "Austria", "espana": "Spain", "alemania": "Germany", "italia": "Italy",
    "reino unido": "United Kingdom", "inglaterra": "United Kingdom", "uk": "United Kingdom", "portugal": "Portugal",
    "suiza": "Switzerland", "belgica": "Belgium", "paises bajos": "Netherlands", "holanda": "Netherlands",
    "estados unidos": "United States of America", "eeuu": "United States of America", "usa": "United States of America",
    "united states": "United States of America", "rusia": "Russia", "china": "China", "japon": "Japan",
    "mexico": "Mexico", "brasil": "Brazil", "argentina": "Argentina", "chile": "Chile", "colombia": "Colombia",
    "peru": "Peru", "venezuela": "Venezuela", "cuba": "Cuba", "canada": "Canada", "india": "India",
    "turquia": "Turkey", "grecia": "Greece", "egipto": "Egypt", "marruecos": "Morocco", "sudafrica": "South Africa",
    "nigeria": "Nigeria", "kenia": "Kenya", "tunez": "Tunisia", "argelia": "Algeria", "libia": "Libya",
    "arabia saudi": "Saudi Arabia", "arabia saudita": "Saudi Arabia", "iran": "Iran", "irak": "Iraq", "israel": "Israel",
    "siria": "Syria", "ucrania": "Ukraine", "polonia": "Poland", "suecia": "Sweden", "noruega": "Norway",
    "finlandia": "Finland", "dinamarca": "Denmark", "irlanda": "Ireland", "hungria": "Hungary", "chequia": "Czechia",
    "republica checa": "Czechia", "rumania": "Romania", "bulgaria": "Bulgaria", "serbia": "Serbia", "croacia": "Croatia",
    "corea del norte": "North Korea", "corea del sur": "South Korea", "australia": "Australia",
    "nueva zelanda": "New Zealand", "indonesia": "Indonesia", "filipinas": "Philippines", "vietnam": "Vietnam",
    "tailandia": "Thailand", "pakistan": "Pakistan", "afganistan": "Afghanistan", "etiopia": "Ethiopia",
    "luxemburgo": "Luxembourg", "monaco": "Monaco", "islandia": "Iceland", "bielorrusia": "Belarus",
}


def normal(s: str) -> str:
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode("ascii")
    return " ".join(s.lower().replace(".", " ").split())


@lru_cache(maxsize=4)
def _topologia(detalle: str) -> dict:
    return json.loads((MOTOR / "mapa" / f"countries-{detalle}.json").read_text(encoding="utf-8"))


@lru_cache(maxsize=4)
def _arcos(detalle: str) -> list[list[tuple[float, float]]]:
    """Arcos de TopoJSON ya decodificados a (lon, lat)."""
    topo = _topologia(detalle)
    sx, sy = topo["transform"]["scale"]
    tx, ty = topo["transform"]["translate"]
    salida = []
    for arco in topo["arcs"]:
        x = y = 0
        pts = []
        for dx, dy in arco:
            x += dx
            y += dy
            pts.append((x * sx + tx, y * sy + ty))
        salida.append(pts)
    return salida


def _anillo(indices: list[int], arcos) -> list[tuple[float, float]]:
    pts: list[tuple[float, float]] = []
    for i in indices:
        tramo = arcos[i] if i >= 0 else arcos[~i][::-1]
        pts.extend(tramo if not pts else tramo[1:])
    return pts


@lru_cache(maxsize=4)
def paises(detalle: str) -> list[dict]:
    """[{id, nombre, anillos: [[(lon, lat), …], …]}] de todos los países."""
    topo = _topologia(detalle)
    arcos = _arcos(detalle)
    salida = []
    for g in topo["objects"]["countries"]["geometries"]:
        poligonos = [g["arcs"]] if g["type"] == "Polygon" else g.get("arcs", [])
        anillos = [_anillo(anillo, arcos) for pol in poligonos for anillo in pol]
        salida.append({"id": str(g.get("id", "")), "nombre": g["properties"]["name"], "anillos": anillos})
    return salida


def buscar_pais(nombre: str, detalle: str = "50m") -> dict | None:
    n = normal(nombre)
    objetivo = normal(ALIAS.get(n, nombre))
    for p in paises(detalle):
        if normal(p["nombre"]) == objetivo or p["id"] == nombre.strip():
            return p
    for p in paises(detalle):
        if objetivo and objetivo in normal(p["nombre"]):
            return p
    return None


class Vista:
    """Una vista del mapa: centro (lat, lon) y ancho en km sobre un lienzo de ancho×alto píxeles."""

    def __init__(self, lat: float, lon: float, ancho_km: float, ancho: int = 1920, alto: int = 1080):
        self.lat0, self.lon0 = math.radians(lat), math.radians(lon)
        self.ancho_km, self.ancho, self.alto = float(ancho_km), ancho, alto
        self.mundo = ancho_km >= MUNDO_KM
        self.detalle = "110m" if ancho_km >= 5200 else "50m"
        if self.mundo:
            # Equal Earth: el mundo entero mide 2·2,7066 de ancho en unidades de la proyección
            self.k = ancho * (40000.0 / max(ancho_km, MUNDO_KM)) / (2 * 2.7066) * 0.94
        else:
            self.k = ancho / ancho_km * R_KM
        self.clave = f"{lat:.2f}_{lon:.2f}_{ancho_km:.0f}"

    def punto(self, lat: float, lon: float) -> tuple[float, float] | None:
        """Píxeles de un punto, o None si queda en la otra cara del planeta."""
        fi, la = math.radians(lat), math.radians(lon)
        if self.mundo:
            la0 = 0.0
            dl = la - la0
            a1, a2, a3, a4 = 1.340264, -0.081106, 0.000893, 0.003796
            th = math.asin(math.sqrt(3) / 2 * math.sin(fi))
            t2 = th * th
            t6 = t2 * t2 * t2
            x = 2 * math.sqrt(3) * dl * math.cos(th) / (3 * (9 * a4 * t6 * t2 + 7 * a3 * t6 + 3 * a2 * t2 + a1))
            y = th * (a4 * t6 * t2 + a3 * t6 + a2 * t2 + a1)
            # centra verticalmente en la latitud pedida (para poder subir o bajar el encuadre)
            th0 = math.asin(math.sqrt(3) / 2 * math.sin(self.lat0))
            y0 = th0 * (a4 * th0 ** 8 + a3 * th0 ** 6 + a2 * th0 ** 2 + a1)
            x0 = 2 * math.sqrt(3) * self.lon0 * math.cos(th0) / (3 * (9 * a4 * th0 ** 8 + 7 * a3 * th0 ** 6 + 3 * a2 * th0 ** 2 + a1))
            return self.ancho / 2 + (x - x0) * self.k, self.alto / 2 - (y - y0) * self.k
        dl = la - self.lon0
        cosc = math.sin(self.lat0) * math.sin(fi) + math.cos(self.lat0) * math.cos(fi) * math.cos(dl)
        if cosc < -0.35:
            return None
        k = math.sqrt(2.0 / (1.0 + cosc))
        x = k * math.cos(fi) * math.sin(dl)
        y = k * (math.cos(self.lat0) * math.sin(fi) - math.sin(self.lat0) * math.cos(fi) * math.cos(dl))
        return self.ancho / 2 + x * self.k, self.alto / 2 - y * self.k

    def trazado(self, anillos: list[list[tuple[float, float]]], margen: float = 0.35) -> str:
        """Atributo d de SVG para un país; '' si no cae en el lienzo (con margen)."""
        mx, my = self.ancho * margen, self.alto * margen
        partes: list[str] = []
        for anillo in anillos:
            pts = []
            fuera = False
            for lon, lat in anillo:
                p = self.punto(lat, lon)
                if p is None:
                    fuera = True
                    break
                pts.append(p)
            if fuera or len(pts) < 3:
                continue
            xs = [p[0] for p in pts]
            ys = [p[1] for p in pts]
            if max(xs) < -mx or min(xs) > self.ancho + mx or max(ys) < -my or min(ys) > self.alto + my:
                continue
            if max(xs) - min(xs) < 1.6 and max(ys) - min(ys) < 1.6:
                continue
            if self.mundo and max(xs) - min(xs) > self.ancho * 0.9:
                continue                       # anillo partido por el antimeridiano
            trozo = [f"M{pts[0][0]:.1f},{pts[0][1]:.1f}"]
            ux, uy = pts[0]
            for x, y in pts[1:]:
                if abs(x - ux) + abs(y - uy) < 0.7:
                    continue
                trozo.append(f"L{x:.1f},{y:.1f}")
                ux, uy = x, y
            if len(trozo) >= 3:
                partes.append("".join(trozo) + "Z")
        return "".join(partes)

    def base(self) -> list[tuple[str, str, str]]:
        """[(id, nombre, d)] de todos los países que se ven en la vista."""
        salida = []
        for p in paises(self.detalle):
            d = self.trazado(p["anillos"])
            if d:
                salida.append((p["id"], p["nombre"], d))
        return salida

    def reticula(self, paso: int = 10) -> str:
        """Meridianos y paralelos cada `paso` grados, como un solo trazado."""
        partes = []
        for lon in range(-180, 181, paso):
            tramo = []
            for lat in range(-80, 81, 2):
                p = self.punto(lat, lon)
                if p and -400 < p[0] < self.ancho + 400 and -400 < p[1] < self.alto + 400:
                    tramo.append(p)
                else:
                    if len(tramo) > 1:
                        partes.append("M" + "L".join(f"{x:.0f},{y:.0f}" for x, y in tramo))
                    tramo = []
            if len(tramo) > 1:
                partes.append("M" + "L".join(f"{x:.0f},{y:.0f}" for x, y in tramo))
        for lat in range(-80, 81, paso):
            tramo = []
            for lon in range(-180, 181, 2):
                p = self.punto(lat, lon)
                if p and -400 < p[0] < self.ancho + 400 and -400 < p[1] < self.alto + 400:
                    tramo.append(p)
                else:
                    if len(tramo) > 1:
                        partes.append("M" + "L".join(f"{x:.0f},{y:.0f}" for x, y in tramo))
                    tramo = []
            if len(tramo) > 1:
                partes.append("M" + "L".join(f"{x:.0f},{y:.0f}" for x, y in tramo))
        return "".join(partes)


def km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Distancia en km por el círculo máximo."""
    f1, f2 = math.radians(lat1), math.radians(lat2)
    dl = math.radians(lon2 - lon1)
    a = math.sin((f2 - f1) / 2) ** 2 + math.cos(f1) * math.cos(f2) * math.sin(dl / 2) ** 2
    return 2 * R_KM * math.asin(math.sqrt(a))


def arco(a: tuple[float, float], b: tuple[float, float], curva: float = 0.18, pasos: int = 24):
    """Curva entre dos puntos de pantalla: (d de SVG, puntos a lo largo de ella)."""
    (x1, y1), (x2, y2) = a, b
    mx, my = (x1 + x2) / 2, (y1 + y2) / 2
    dx, dy = x2 - x1, y2 - y1
    largo = math.hypot(dx, dy) or 1.0
    # el control se aparta de la recta hacia arriba (y menor) para que el arco "vuele"
    nx, ny = -dy / largo, dx / largo
    if ny > 0:
        nx, ny = -nx, -ny
    cx, cy = mx + nx * largo * curva, my + ny * largo * curva
    pts = []
    for i in range(pasos + 1):
        t = i / pasos
        pts.append([round((1 - t) ** 2 * x1 + 2 * (1 - t) * t * cx + t * t * x2, 1),
                    round((1 - t) ** 2 * y1 + 2 * (1 - t) * t * cy + t * t * y2, 1)])
    return f"M{x1:.1f},{y1:.1f}Q{cx:.1f},{cy:.1f} {x2:.1f},{y2:.1f}", pts
