"""Ejemplo mínimo de pintor: una hoja impresa con un titular (el texto del encargo) y renglones ilegibles debajo.

Desde una pieza:

    ruta = pinta("demo.hoja", texto=e["texto"], clave="palabra")      # → PNG en tresd/tex/
    datos = pinta_datos(ruta)                                          # {"titular": [x0, y0, x1, y1], "ancho": …, "alto": …}
    papel = hoja("papel", cm(21), cm(29.7), imagen=ruta)               # comun.hoja: el papel sobre la superficie

Cada familia escribe el suyo (`pinta_<modulo>.py`) con lo que necesite: una etiqueta, la interfaz de un aparato, un
sello, un mapa. Lo que tiene que entrar CON LA VOZ no se pinta aquí «ya puesto»: se pinta en una capa aparte (otro PNG,
o un canal que diga cuándo aparece cada trozo) y la pieza la descubre en su fotograma.
"""
from pinta import PALETA, barras, fuente, lienzo, parte_lineas


def hoja(texto: str = "Titular", clave: str = "", ancho: int = 1400, alto: int = 1980):
    im, d = lienzo(ancho, alto)
    margen = round(ancho * 0.09)
    f = fuente("titular", round(ancho * 0.085))
    y = margen
    caja = [margen, y, margen, y]
    for renglon in parte_lineas(d, texto, f, ancho - 2 * margen):
        x = margen
        for palabra in renglon.split():
            color = PALETA["corte"] if clave and palabra.strip(".,;:«»¿?¡!").lower() == clave.lower() else PALETA["tinta"]
            d.text((x, y), palabra, font=f, fill=color)
            x += d.textlength(palabra + " ", font=f)
        caja[2] = max(caja[2], round(x))
        y += round(ancho * 0.1)
    caja[3] = y
    # lo demás de la hoja es texto que no conocemos: barras, nunca frases inventadas
    barras(d, (margen, y + margen // 2, ancho - margen, alto - margen), alto=round(ancho * 0.011), hueco=round(ancho * 0.014), color="#8a9098")
    return im, {"titular": caja, "ancho": ancho, "alto": alto}
