"""Animación con código para «Historia en tinta» (17 dic 2026).
Da vida a una ilustración fija sin Flow: cada personaje (máscara de ISNet) se separa del fondo
(el hueco se rellena con inpaint), respira y se balancea anclado en los pies, con su propio ritmo;
la cámara mueve el fondo y los personajes a distinta velocidad (paralaje) y encima va la
atmósfera que pide la escena (polvo/humo que corre, brasas, motas de luz). Nada de temblar.

Uso: python animar.py <json>   con {imagen, mascara|null, salida, w, h, fps, frames, offset, total,
      camara: "acercar|alejar|izquierda|derecha|arriba", texto: prompt de la escena, ffmpeg, semilla}
Escribe un MP4 (H.264, sin audio) de w×h y `frames` cuadros. Solo numpy + OpenCV (CPU).
"""
import json, math, subprocess, sys
import numpy as np
import cv2


def cargar(cfg):
    img = cv2.imread(cfg["imagen"], cv2.IMREAD_COLOR)
    if img is None:
        raise SystemExit("no pude leer la imagen")
    H, W = img.shape[:2]
    alfa = None
    if cfg.get("mascara"):
        m = cv2.imread(cfg["mascara"], cv2.IMREAD_UNCHANGED)
        if m is not None:
            m = m[..., 3] if m.ndim == 3 and m.shape[2] == 4 else (cv2.cvtColor(m, cv2.COLOR_BGR2GRAY) if m.ndim == 3 else m)
            alfa = cv2.resize(m, (W, H), interpolation=cv2.INTER_LINEAR).astype(np.float32) / 255.0
    return img, alfa


def sin_margen(img, alfa):
    """Flow a veces entrega la viñeta con margen de papel: se recorta para que no salga una franja blanca"""
    g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY).astype(np.float32)
    H, W = g.shape
    def lisa(v):  # renglón/columna casi de un solo tono
        return v.std() < 9
    t = 0
    while t < H * 0.12 and lisa(g[t]): t += 1
    b = H
    while H - b < H * 0.12 and lisa(g[b - 1]): b -= 1
    l = 0
    while l < W * 0.12 and lisa(g[:, l]): l += 1
    r = W
    while W - r < W * 0.12 and lisa(g[:, r - 1]): r -= 1
    if t == 0 and l == 0 and b == H and r == W:
        return img, alfa
    m = 4  # un poco más para quitar la orilla del recuadro
    t, l = min(t + m, H // 4), min(l + m, W // 4); b, r = max(b - m, 3 * H // 4), max(r - m, 3 * W // 4)
    return img[t:b, l:r].copy(), (alfa[t:b, l:r].copy() if alfa is not None else None)


def personajes(alfa, semilla):
    """componentes grandes de la máscara: cada uno se mueve por su cuenta"""
    H, W = alfa.shape
    bin_ = (alfa > 0.5).astype(np.uint8)
    bin_ = cv2.morphologyEx(bin_, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8))
    n, lab, st, _ = cv2.connectedComponentsWithStats(bin_, 8)
    rnd = np.random.default_rng(semilla)
    out = []
    for i in range(1, n):
        x, y, w, h, area = st[i]
        if area < 0.012 * W * H or h < 0.12 * H:
            continue
        out.append(dict(i=i, x=x, y=y, w=w, h=h, pie=y + h, cx=x + w / 2,
                        fase=rnd.uniform(0, 2 * math.pi), vel=rnd.uniform(0.75, 1.15),
                        lado=rnd.choice([-1, 1])))
    out.sort(key=lambda c: -c["w"] * c["h"])
    out = out[:6]
    sel = np.isin(lab, [c["i"] for c in out]).astype(np.uint8)
    sel = cv2.dilate(sel, np.ones((7, 7), np.uint8))
    # solo los personajes elegidos se separan; lo demás (multitudes, pedazos sueltos) se queda pintado en el fondo
    return out, np.clip((alfa - 0.3) / 0.35, 0, 1).astype(np.float32) * sel


def fondo_limpio(img, alfa):
    """quita a los personajes del fondo (inpaint a media resolución) para que al moverse no quede un fantasma"""
    H, W = alfa.shape
    hueco = (cv2.dilate((alfa > 0.25).astype(np.uint8), np.ones((15, 15), np.uint8)) * 255)
    f = 2
    chico = cv2.resize(img, (W // f, H // f), interpolation=cv2.INTER_AREA)
    hc = cv2.resize(hueco, (W // f, H // f), interpolation=cv2.INTER_NEAREST)
    rell = cv2.inpaint(chico, hc, 9, cv2.INPAINT_TELEA)
    rell = cv2.GaussianBlur(cv2.resize(rell, (W, H), interpolation=cv2.INTER_CUBIC), (0, 0), 2)
    k = (hueco > 0)[..., None]
    return np.where(k, rell, img)


def ruido(h, w, rnd, octavas=4, base=6):
    """ruido fractal suave (0..1) hecho con capas de ruido escaladas"""
    acc = np.zeros((h, w), np.float32)
    amp, tot = 1.0, 0.0
    for o in range(octavas):
        n = base * (2 ** o)
        r = rnd.random((max(2, n * h // w), n)).astype(np.float32)
        acc += amp * cv2.resize(r, (w, h), interpolation=cv2.INTER_CUBIC)
        tot += amp
        amp *= 0.5
    acc /= tot
    return np.clip((acc - acc.min()) / (np.ptp(acc) + 1e-6), 0, 1)


def atmosfera(texto):
    t = (texto or "").lower()
    a = {"polvo": 0.0, "humo": 0.0, "brasas": 0, "motas": 14, "luz": 0.025, "calido": False}
    if any(k in t for k in ("dust", "plow", "plough", "desert", "road", "march")):
        a["polvo"] = 0.22
    if any(k in t for k in ("smoke", "battle", "war", "burn", "siege", "fog", "mist", "steam")):
        a["humo"] = 0.30
    if any(k in t for k in ("fire", "torch", "candle", "lamp", "forge", "burn", "embers", "campfire")):
        a["brasas"] = 40; a["luz"] = 0.06; a["calido"] = True
    if any(k in t for k in ("sunset", "dusk", "golden", "dawn")):
        a["calido"] = True; a["motas"] = 26
    a["cielo"] = any(k in t for k in ("sky", "cloud", "sunset", "dusk", "dawn", "storm", "horizon"))
    if any(k in t for k in ("night", "dark", "moon")):
        a["motas"] = 6
    if any(k in t for k in ("sea", "ocean", "ship", "storm", "shipwreck", "waves")):
        a["humo"] = max(a["humo"], 0.18)
    return a


def main():
    cfg = json.load(open(sys.argv[1], encoding="utf-8"))
    W, H, fps = int(cfg["w"]), int(cfg["h"]), float(cfg["fps"])
    N, off, T = int(cfg["frames"]), int(cfg.get("offset", 0)), int(cfg.get("total") or cfg["frames"])
    rnd = np.random.default_rng(int(cfg.get("semilla", 7)))
    img, alfa = cargar(cfg)
    img, alfa = sin_margen(img, alfa)
    sh, sw = img.shape[:2]
    pers = []
    if alfa is not None:
        pers, alfa = personajes(alfa, int(cfg.get("semilla", 7)))
    bg = fondo_limpio(img, alfa) if pers else img
    imgf = img.astype(np.float32)
    bgf = bg.astype(np.float32)

    # rejilla base del warp de personajes (resolución de la imagen fuente: barato)
    yy, xx = np.mgrid[0:sh, 0:sw].astype(np.float32)
    # «tela»: ruido lento que ondula un poco ropa y pelo (solo dentro de los personajes)
    tela = [ruido(sh // 8, sw // 8, rnd, 3, 3) for _ in range(2)]
    tela = [cv2.resize(t, (sw, sh), interpolation=cv2.INTER_CUBIC) * 2 - 1 for t in tela]

    # cámara: el fondo se mueve poco, los personajes un poco más (paralaje)
    cam = cfg.get("camara", "acercar")
    escala = max(W / sw, H / sh)

    def afin(z, dx, dy):
        s = escala * z
        tx = (W - sw * s) / 2 + dx * W
        ty = (H - sh * s) / 2 + dy * H
        return np.float32([[s, 0, tx], [0, s, ty]])

    def camara(p, prof):
        e = p * p * (3 - 2 * p)  # suave
        z, dx, dy = 1.06, 0.0, 0.0
        if cam == "alejar":
            z = 1.16 - 0.10 * e
        elif cam == "izquierda":
            z, dx = 1.12, 0.035 - 0.07 * e
        elif cam == "derecha":
            z, dx = 1.12, -0.035 + 0.07 * e
        elif cam in ("arriba", "subir"):
            z, dy = 1.12, -0.03 + 0.06 * e
        elif cam == "quieto":
            z = 1.04 + 0.03 * e
        else:
            z = 1.05 + 0.10 * e
        # prof > 1: más cerca de la cámara → se mueve y crece más
        return 1 + (z - 1) * prof, dx * prof, dy * prof

    atm = atmosfera(cfg.get("texto", ""))
    # cielo: la franja de arriba (sin personajes) corre despacio, como nubes
    cielo_k = np.clip((0.30 * sh - yy) / (0.12 * sh), 0, 1)[..., None]
    if alfa is not None:
        cielo_k = cielo_k * (1 - np.clip(cv2.dilate(alfa, np.ones((25, 25), np.uint8)), 0, 1))[..., None]
    capa_humo = ruido(H // 6, W // 3, rnd, 3, 2) if (atm["humo"] or atm["polvo"]) else None
    polvo_color = np.array([185, 215, 232], np.float32)  # BGR crema de papel
    tinta = np.array([60, 90, 120] if not atm["calido"] else [40, 110, 190], np.float32)  # BGR ocre / cálido
    motas = rnd.random((atm["motas"], 4)).astype(np.float32)   # x, y, tamaño, fase
    brasas = rnd.random((atm["brasas"], 4)).astype(np.float32)
    grano = (rnd.standard_normal((H // 2, W // 2)).astype(np.float32))
    grano = cv2.resize(grano, (W, H), interpolation=cv2.INTER_LINEAR)[..., None] * 4.0

    ff = subprocess.Popen([cfg.get("ffmpeg", "ffmpeg"), "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24",
                           "-s", f"{W}x{H}", "-r", str(fps), "-i", "-", "-c:v", "libx264", "-preset", "veryfast",
                           "-crf", "16", "-pix_fmt", "yuv420p", cfg["salida"]], stdin=subprocess.PIPE)
    for i in range(N):
        f = i + off
        t = f / fps
        p = f / max(1, T - 1)
        # --- personajes: respiran y se balancean anclados en los pies
        if pers:
            mx = np.zeros((sh, sw), np.float32)
            my = np.zeros((sh, sw), np.float32)
            for c in pers:
                y0 = max(0, c["y"] - 20); y1 = min(sh, c["pie"] + 4)
                x0 = max(0, int(c["x"]) - 40); x1 = min(sw, int(c["x"] + c["w"]) + 40)
                ry = np.clip((c["pie"] - yy[y0:y1, x0:x1]) / max(1, c["h"]), 0, 1.15)  # 0 pies → 1 cabeza
                w = 2 * math.pi * 0.42 * c["vel"]
                sway = 0.016 * c["h"] * math.sin(w * t + c["fase"]) * c["lado"]
                resp = 0.010 * c["h"] * (0.5 + 0.5 * math.sin(2 * w * t + c["fase"]))
                cabeza = np.clip((ry - 0.72) / 0.28, 0, 1)
                nod = 0.006 * c["h"] * math.sin(1.7 * w * t + c["fase"] + 1)
                # el mapa dice de dónde viene cada pixel: se resta el movimiento
                mx[y0:y1, x0:x1] -= sway * ry ** 1.6 + 0.4 * nod * cabeza * c["lado"]
                my[y0:y1, x0:x1] += resp * ry + nod * cabeza
            fl = 1.6 * math.sin(t * 2.1)
            mx += tela[0] * fl * (alfa > 0.1)
            my += tela[1] * 0.6 * fl * (alfa > 0.1)
            src_x, src_y = xx + mx, yy + my
            fg = cv2.remap(imgf, src_x, src_y, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
            a = cv2.remap(alfa, src_x, src_y, cv2.INTER_LINEAR, borderValue=0)
            zb, dxb, dyb = camara(p, 1.0)
            zf, dxf, dyf = camara(p, 1.45)
            if atm["cielo"]:
                desl = t * 7.0
                movido = cv2.warpAffine(bgf, np.float32([[1, 0, desl], [0, 1, 0]]), (sw, sh), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
                bgx = bgf * (1 - cielo_k) + movido * cielo_k
            else:
                bgx = bgf
            B = cv2.warpAffine(bgx, afin(zb, dxb, dyb), (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
            F = cv2.warpAffine(fg, afin(zf, dxf, dyf), (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
            A = cv2.warpAffine(a, afin(zf, dxf, dyf), (W, H), flags=cv2.INTER_LINEAR, borderValue=0)[..., None]
            out = B * (1 - A) + F * A
        else:
            zb, dxb, dyb = camara(p, 1.25)
            out = cv2.warpAffine(imgf, afin(zb, dxb, dyb), (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)

        # --- atmósfera
        if capa_humo is not None:
            hh, hw = capa_humo.shape
            sx = int((t * 18) % hw)
            h1 = np.roll(capa_humo, -sx, axis=1)
            h2 = np.roll(capa_humo[::-1], int(t * 9) % hw, axis=1)
            hm = cv2.resize((h1 * 0.6 + h2 * 0.4), (W, H), interpolation=cv2.INTER_LINEAR)
            grad = np.clip((np.linspace(0, 1, H, dtype=np.float32) - 0.45) / 0.4, 0, 1)[:, None]  # solo en la parte de abajo
            k = min(0.35, atm["humo"] + atm["polvo"]) * np.clip((hm - 0.4) * 1.8, 0, 1) * grad
            out = out * (1 - k[..., None]) + polvo_color[None, None, :] * k[..., None]
        for m in motas:
            x = (m[0] * W + 25 * math.sin(t * 0.6 + m[3] * 6)) % W
            y = (m[1] * H - t * 22 * (0.5 + m[2])) % H
            r = 1.5 + 2.5 * m[2]
            v = 0.25 + 0.25 * math.sin(t * 2 + m[3] * 9)
            cv2.circle(out, (int(x), int(y)), int(r), (200, 230, 245), -1, cv2.LINE_AA) if v > 0.42 else None
        for b in brasas:
            x = (b[0] * W + 40 * math.sin(t * 1.3 + b[3] * 7)) % W
            y = (H - ((b[1] * H + t * 90 * (0.6 + b[2])) % H))
            cv2.circle(out, (int(x), int(y)), int(1 + 3 * b[2]), (40, 140, 255), -1, cv2.LINE_AA)
        luz = 1.0 + atm["luz"] * math.sin(t * 2.3) * math.sin(t * 0.7 + 1)
        out = out * luz + grano * (1 if (f // 2) % 2 else -1) * 0.5
        ff.stdin.write(np.clip(out, 0, 255).astype(np.uint8).tobytes())
    ff.stdin.close()
    ff.wait()
    if ff.returncode:
        raise SystemExit("ffmpeg falló")


if __name__ == "__main__":
    main()
