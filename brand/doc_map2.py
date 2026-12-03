"""Documentary map engine v2 (16:9): a graded Natural Earth relief map seen through a tilted, moving camera,
with empires of c. 600 CE, rivers, Urdu place names, a glowing journey, and cinematic title / name / year cards.

  python3 brand/doc_map2.py            -> videos/edited/doc_ep1_sample_v2.mp4   (the 30 s pilot, with title card)
  python3 brand/doc_map2.py --still 5,12,30

Map: Natural Earth I shaded relief 1:50m (public domain) in videos/work/geo/NE1_50M_SR_W.tif
     (download https://naciscdn.org/naturalearth/50m/raster/NE1_50M_SR_W.zip); rivers and land 1:50m in brand/geo/.
Aniconic throughout: geography, architecture-free light, lettering. No people.
Empire outlines are approximate (c. 600 CE) and drawn only on land.
"""
import math
import os
import subprocess
import sys

import numpy as np
import shapefile
from PIL import Image, ImageDraw, ImageFilter

Image.MAX_IMAGE_PIXELS = None
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import make_reel as R  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
W, H, FPS = 1920, 1080, 30
FW, FH = 2400, 1500                      # flat map render, then tilted onto the screen
COSL = math.cos(math.radians(30))
PPD = 30                                 # texture pixels per degree (NE 1:50m raster)
LON0, LON1, LAT0, LAT1 = -25, 150, -40, 72
GOLD = (236, 200, 132)
CREAM = (246, 236, 214)

# ---------------------------------------------------------------------------------------------- texture

def graded_texture():
    cache = os.path.join(ROOT, "videos", "work", "geo", "graded.npy")
    if os.path.exists(cache):
        return Image.fromarray(np.load(cache))
    im = Image.open(os.path.join(ROOT, "videos", "work", "geo", "NE1_50M_SR_W.tif")).convert("RGB")
    box = ((LON0 + 180) * PPD, (90 - LAT1) * PPD, (LON1 + 180) * PPD, (90 - LAT0) * PPD)
    a = np.asarray(im.crop(box)).astype(np.float32) / 255
    # water: the raster's blue; land: everything else
    water = np.clip((a[..., 2] - np.maximum(a[..., 0], a[..., 1]) - 0.02) / 0.10, 0, 1)
    lum = a @ np.array([0.3, 0.59, 0.11], np.float32)
    # land: warm antique parchment-bronze keeping the relief; sea: deep teal-navy
    land = np.stack([lum ** 1.15 * 0.95 + 0.05, lum ** 1.25 * 0.80 + 0.03, lum ** 1.5 * 0.55 + 0.02], -1)
    sea = np.stack([0.03 + lum * 0.05, 0.10 + lum * 0.10, 0.16 + lum * 0.14], -1)
    out = land * (1 - water[..., None]) + sea * water[..., None]
    rng = np.random.default_rng(7)
    paper = Image.fromarray((rng.random((out.shape[0] // 4, out.shape[1] // 4)) * 255).astype(np.uint8))
    paper = np.asarray(paper.resize((out.shape[1], out.shape[0]), Image.BICUBIC), np.float32) / 255
    out *= (0.94 + paper[..., None] * 0.08)
    out = (np.clip(out, 0, 1) * 255).astype(np.uint8)
    np.save(cache, out)
    return Image.fromarray(out)


TEX = None


def tex():
    global TEX
    if TEX is None:
        TEX = graded_texture()
    return TEX

# ---------------------------------------------------------------------------------------------- camera

class Cam:
    """a flat equirectangular view (FW x FH) centred on lon/lat, `width` degrees across, then tilted"""

    def __init__(self, lon, lat, width, tilt):
        self.lon, self.lat, self.width, self.tilt = lon, lat, width, tilt
        self.s = FW / (width * COSL)
        self.M = homography(tilt)

    def flat(self, lon, lat):
        return ((lon - self.lon) * COSL * self.s + FW / 2, -(lat - self.lat) * self.s + FH / 2)

    def screen(self, lon, lat):
        return apply_h(self.M, *self.flat(lon, lat))


def solve_h(src, dst):
    A, b = [], []
    for (x, y), (u, v) in zip(src, dst):
        A.append([x, y, 1, 0, 0, 0, -u * x, -u * y]); b.append(u)
        A.append([0, 0, 0, x, y, 1, -v * x, -v * y]); b.append(v)
    h = np.linalg.solve(np.array(A, float), np.array(b, float))
    return np.append(h, 1).reshape(3, 3)


def homography(tilt):
    """flat FWxFH -> screen WxH; tilt 0..1 narrows the far (top) edge like a camera looking across a table"""
    src = [(0, 0), (FW, 0), (FW, FH), (0, FH)]
    top = -H * 0.10 + H * 0.12 * tilt
    spread = 0.5 * tilt * W                       # the near (bottom) edge spreads wider: depth without gaps
    dst = [(-W * 0.08, top), (W * 1.08, top), (W * 1.08 + spread, H * 1.10), (-W * 0.08 - spread, H * 1.10)]
    return solve_h(src, dst)


def apply_h(M, x, y):
    p = M @ np.array([x, y, 1.0])
    return p[0] / p[2], p[1] / p[2]


def warp(flat_img, cam):
    Minv = np.linalg.inv(cam.M)
    c = (Minv / Minv[2, 2]).flatten()[:8]
    return flat_img.transform((W, H), Image.PERSPECTIVE, tuple(c), Image.BILINEAR)


def ease(x):
    x = min(max(x, 0.0), 1.0)
    return x * x * x * (x * (6 * x - 15) + 10)


def cam_at(t, keys):
    if t <= keys[0][0]:
        return Cam(*keys[0][1:])
    for (t0, *a), (t1, *b) in zip(keys, keys[1:]):
        if t0 <= t <= t1:
            k = ease((t - t0) / (t1 - t0))
            wd = math.exp(math.log(a[2]) + (math.log(b[2]) - math.log(a[2])) * k)
            return Cam(a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k, wd, a[3] + (b[3] - a[3]) * k)
    return Cam(*keys[-1][1:])

# ---------------------------------------------------------------------------------------------- map layers

def flat_map(cam, exposure):
    """sample the graded texture for this camera into the flat FWxFH image"""
    lon_w = FW / (COSL * cam.s)
    lat_h = FH / cam.s
    x0 = (cam.lon - lon_w / 2 - LON0) * PPD
    y0 = (LAT1 - (cam.lat + lat_h / 2)) * PPD
    img = tex().transform((FW, FH), Image.EXTENT, (x0, y0, x0 + lon_w * PPD, y0 + lat_h * PPD), Image.BILINEAR)
    a = np.asarray(img).astype(np.float32) * exposure
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).convert("RGBA")


def load_lines(name, keep):
    r = shapefile.Reader(os.path.join(HERE, "geo", name))
    f = [x[0] for x in r.fields[1:]]
    out = []
    for sh, rec in zip(r.shapes(), r.records()):
        d = dict(zip(f, rec))
        if keep(d):
            parts = list(sh.parts) + [len(sh.points)]
            for a, b in zip(parts, parts[1:]):
                out.append(sh.points[a:b])
    return out


RIVERS = None


def rivers(img, cam, alpha):
    global RIVERS
    if RIVERS is None:
        RIVERS = load_lines("ne_50m_rivers_lake_centerlines",
                            lambda d: d.get("name") in ("Tigris", "Euphrates", "Nile", "Indus", "Ganges", "Jordan",
                                                        "Amu Darya", "Syr Darya"))
    lay = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    w = max(1, int(cam.s / 40))
    for line in RIVERS:
        d.line([cam.flat(*p) for p in line], fill=(120, 170, 190, int(200 * alpha)), width=w, joint="curve")
    img.alpha_composite(lay)


LANDMASK = {}


def land_mask(cam):
    """land as a mask in flat coordinates (to keep empire fills off the sea)"""
    global LANDMASK
    if "polys" not in LANDMASK:
        r = shapefile.Reader(os.path.join(HERE, "geo", "ne_50m_land"))
        polys = []
        for sh in r.shapes():
            parts = list(sh.parts) + [len(sh.points)]
            for a, b in zip(parts, parts[1:]):
                if b - a > 3:
                    polys.append(np.array(sh.points[a:b], np.float32))
        LANDMASK["polys"] = polys
    m = Image.new("L", (FW, FH), 0)
    d = ImageDraw.Draw(m)
    for p in LANDMASK["polys"]:
        if p[:, 0].max() < cam.lon - cam.width or p[:, 0].min() > cam.lon + cam.width:
            continue
        d.polygon([cam.flat(x, y) for x, y in p], fill=255)
    return m


# c. 600 CE, approximate: Eastern Roman (Byzantine) and Sasanian Persian empires
ROME = [[(19, 40), (19, 43), (23, 45), (29, 44.5), (30, 41.5), (41.5, 41.5), (43, 40.5), (42.5, 38.5), (40.5, 37),
         (39.5, 36.3), (40.5, 35), (38.5, 33), (36.5, 31.5), (35.2, 29.5), (34.8, 28), (33.2, 26.5), (32.8, 24),
         (31.5, 22), (29.5, 22), (29.5, 25), (29, 29), (25, 31), (25, 33.5), (19, 36)],
        [(8.5, 37.5), (11.5, 37.5), (11.5, 32.5), (9.5, 32.5), (8, 35)]]
PERSIA = [[(40.5, 37), (42.5, 38.5), (43, 40.5), (45, 41.5), (48, 42), (49.5, 41), (53, 38), (56, 38.2), (60, 37.5),
           (62, 37), (65, 36.5), (66.5, 35), (65, 31.5), (63, 27), (61.5, 25.2), (57, 25.5), (56.3, 26.5),
           (54, 26.5), (51.5, 27.5), (50, 29.5), (48, 30), (47.5, 29.5), (46.5, 30.5), (45, 32), (44, 33),
           (42.5, 33.5), (41, 34.5), (40.2, 35.5), (39.5, 36.3)],
          [(42.7, 16.5), (43.5, 12.6), (45, 12.8), (49, 14.3), (52, 15.6), (51, 17.5), (46, 17.5), (43.5, 17.2)]]


def empire(img, cam, polys, col, alpha, land):
    if alpha <= 0:
        return
    m = Image.new("L", img.size, 0)
    d = ImageDraw.Draw(m)
    for p in polys:
        d.polygon([cam.flat(*q) for q in p], fill=255)
    m = m.filter(ImageFilter.GaussianBlur(3))
    fill = (np.asarray(m, np.float32) / 255) * (np.asarray(land, np.float32) / 255)
    edge = np.clip(np.asarray(m.filter(ImageFilter.MaxFilter(5)), np.float32) / 255 - np.asarray(
        m.filter(ImageFilter.MinFilter(5)), np.float32) / 255, 0, 1) * (np.asarray(land, np.float32) / 255)
    a = np.asarray(img).astype(np.float32)
    c = np.array(col, np.float32)
    a[..., :3] = a[..., :3] * (1 - fill[..., None] * 0.30 * alpha) + c * fill[..., None] * 0.30 * alpha
    a[..., :3] += edge[..., None] * c * 0.9 * alpha
    img.paste(Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), "RGBA"))


def label(img, cam, lon, lat, txt, size, alpha, col=CREAM, dot=False):
    if alpha <= 0:
        return
    t = R.plain_text(txt, size, col)
    x, y = cam.flat(lon, lat)
    if dot:
        d = ImageDraw.Draw(img)
        d.ellipse([x - 5, y - 5, x + 5, y + 5], fill=GOLD + (int(255 * alpha),), outline=(20, 14, 8, int(200 * alpha)))
        img.alpha_composite(R.fade(t, alpha), (int(x - t.width / 2), int(y - t.height + 26)))
    else:
        img.alpha_composite(R.fade(t, alpha), (int(x - t.width / 2), int(y - t.height / 2)))


def arcs(pts, n=60, bulge=0.12):
    out = []
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        mx, my = (x0 + x1) / 2, (y0 + y1) / 2
        dx, dy = x1 - x0, y1 - y0
        cx, cy = mx - dy * bulge, my + dx * bulge
        for k in range(n):
            t = k / n
            out.append(((1 - t) ** 2 * x0 + 2 * (1 - t) * t * cx + t * t * x1,
                        (1 - t) ** 2 * y0 + 2 * (1 - t) * t * cy + t * t * y1))
    out.append(pts[-1])
    return out


def route(img, cam, path, frac):
    n = max(2, int(len(path) * frac))
    pts = [cam.flat(*p) for p in path[:n]]
    lay = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    w = max(3, int(cam.s / 18))
    # dashed underlay + solid glowing line
    d.line(pts, fill=(255, 226, 160, 255), width=w, joint="curve")
    g = lay.filter(ImageFilter.GaussianBlur(10))
    img.alpha_composite(g)
    img.alpha_composite(g)
    img.alpha_composite(lay)
    return pts[-1]


def glow(img, x, y, r, a, col=(255, 214, 140)):
    lay = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    d.ellipse([x - r * 5, y - r * 5, x + r * 5, y + r * 5], fill=col + (int(120 * a),))
    lay = lay.filter(ImageFilter.GaussianBlur(r * 2.6))
    d = ImageDraw.Draw(lay)
    d.ellipse([x - r, y - r, x + r, y + r], fill=(255, 248, 230, int(255 * a)))
    img.alpha_composite(lay)


def darkness(img, pts, radius, strength, base):
    """night over the map with warm pools of light around given flat points"""
    a = np.asarray(img).astype(np.float32)
    hh, ww = a.shape[:2]
    yy, xx = np.mgrid[0:hh:4, 0:ww:4].astype(np.float32)
    g = np.zeros_like(xx)
    for (x, y), r, s in zip(pts, radius, strength):
        g = np.maximum(g, s * np.exp(-((xx - x) ** 2 + (yy - y) ** 2) / (2 * r * r)))
    g = np.asarray(Image.fromarray((g * 255).astype(np.uint8)).resize((ww, hh), Image.BILINEAR), np.float32) / 255
    k = base + (1 - base) * g
    a[..., :3] = a[..., :3] * k[..., None] + g[..., None] * np.array([46, 28, 6]) * 0.6
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), "RGBA")


def fireflies(img, cam, path, t, k, seed=5):
    rng = np.random.default_rng(seed)
    lay = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    for i in range(60):
        p = path[int(rng.uniform(0, len(path) - 1))]
        x, y = cam.flat(p[0] + rng.normal(0, 1.2), p[1] + rng.normal(0, 0.9))
        x += 16 * math.sin(t * 0.7 + i)
        y += 12 * math.cos(t * 0.9 + i * 1.3)
        tw = (0.5 + 0.5 * math.sin(t * rng.uniform(2, 4) + i)) * k
        r = rng.uniform(2, 4)
        d.ellipse([x - r * 3, y - r * 3, x + r * 3, y + r * 3], fill=(255, 220, 140, int(70 * tw)))
        d.ellipse([x - r, y - r, x + r, y + r], fill=(255, 248, 220, int(240 * tw)))
    img.alpha_composite(lay.filter(ImageFilter.GaussianBlur(1.2)))

# ---------------------------------------------------------------------------------------------- cards (screen space)

def caps(txt, size, fill, spacing=0.22, path=None):
    f = R.font(path or R.CORMORANT, size)
    gap = int(size * spacing)
    ws = [f.getlength(c) if c != " " else size * 0.35 for c in txt]
    w = int(sum(ws) + gap * (len(txt) - 1)) + 20
    im = Image.new("RGBA", (w, int(size * 1.5)), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    x = 10
    for c, cw in zip(txt, ws):
        d.text((x, 4), c, font=f, fill=fill)
        x += cw + gap
    return im


def title_card(t, dur, bg=None):
    """cinematic opening: Arabic book title, the episode name in gold, English small caps, gold rules.
    `bg`: an optional RGBA frame (e.g. footage) to set the title over."""
    if bg is None:
        cv = Image.new("RGBA", (W, H), (5, 9, 16, 255))
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        k = np.clip(1 - np.sqrt(((xx - W / 2) / W) ** 2 + ((yy - H / 2) / H) ** 2) * 1.6, 0, 1)
        a = np.asarray(cv).astype(np.float32)
        a[..., :3] += k[..., None] * np.array([30, 22, 10])
        cv = Image.fromarray(a.astype(np.uint8), "RGBA")
    else:
        cv = bg.copy()
    rng = np.random.default_rng(1)
    d = ImageDraw.Draw(cv)
    for i in range(140):                                   # drifting gold dust
        x0, y0 = rng.uniform(0, W), rng.uniform(0, H)
        x = (x0 + t * rng.uniform(4, 18)) % W
        y = (y0 - t * rng.uniform(6, 20)) % H
        r = rng.uniform(0.8, 2.2)
        d.ellipse([x - r, y - r, x + r, y + r], fill=(255, 220, 150, int(rng.uniform(40, 160))))
    kin = ease(t / 0.9)
    kout = 1 - ease((t - (dur - 0.6)) / 0.6)
    ar = R.gold_text("ماذا خسر العالم بانحطاط المسلمين", 46, R.AMIRI, grad=((240, 222, 180), (190, 150, 90)))
    ep = R.gold_text("اندھیری دنیا", 150, R.NASTALIQ, grad=((255, 242, 210), (212, 164, 84)))
    kick = caps("EPISODE 1  ·  THE DARK WORLD", 30, (226, 210, 178))
    qn = R.plain_text("قسط ۱", 46, (230, 214, 180))
    cv.alpha_composite(R.fade(ar, kin * kout), ((W - ar.width) // 2, 250))
    cv.alpha_composite(R.fade(qn, kin * kout), ((W - qn.width) // 2, 340))
    cv.alpha_composite(R.fade(R.wipe(ep, ease((t - 0.3) / 1.2)), kout), ((W - ep.width) // 2, 400))
    d = ImageDraw.Draw(cv)
    rk = ease((t - 0.8) / 0.8) * kout
    cx, y = W // 2, 720
    d.line([(cx - 330 * rk, y), (cx - 30, y)], fill=GOLD + (int(230 * rk),), width=2)
    d.line([(cx + 30, y), (cx + 330 * rk, y)], fill=GOLD + (int(230 * rk),), width=2)
    d.polygon([(cx, y - 8), (cx + 8, y), (cx, y + 8), (cx - 8, y)], fill=GOLD + (int(255 * rk),))
    cv.alpha_composite(R.fade(kick, ease((t - 1.0) / 0.7) * kout), ((W - kick.width) // 2, 750))
    return cv


def hud_year(cv, yr, k, lab_k):
    """big year inside corner brackets (documentary HUD)"""
    num = R.gold_text(urdu_num(yr) + "ء", 150, R.NASTALIQ, grad=((255, 244, 214), (226, 182, 104)))
    bw, bh = num.width + 100, num.height - 40
    x0, y0 = (W - bw) // 2, 330
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    d.rectangle([x0, y0, x0 + bw, y0 + bh], fill=(4, 8, 14, 150))
    L = 46
    for (cx, cy, sx, sy) in [(x0, y0, 1, 1), (x0 + bw, y0, -1, 1), (x0, y0 + bh, 1, -1), (x0 + bw, y0 + bh, -1, -1)]:
        d.line([(cx, cy), (cx + sx * L, cy)], fill=GOLD + (255,), width=3)
        d.line([(cx, cy), (cx, cy + sy * L)], fill=GOLD + (255,), width=3)
    lay.alpha_composite(num, ((W - num.width) // 2, y0 - 30))
    cv.alpha_composite(R.fade(lay, k))
    if lab_k > 0:
        lab = caps("COMMON ERA", 26, (220, 204, 172))
        ur = R.plain_text("سن عیسوی", 44, (236, 224, 200))
        cv.alpha_composite(R.fade(ur, lab_k), ((W - ur.width) // 2, y0 + bh + 6))
        cv.alpha_composite(R.fade(lab, lab_k), ((W - lab.width) // 2, y0 + bh + 74))


URDU = "۰۱۲۳۴۵۶۷۸۹"


def urdu_num(n):
    return "".join(URDU[int(c)] for c in str(n))


def name_card(cv, t0, t, dur):
    k = ease((t - t0) / 0.9) * (1 - ease((t - (t0 + dur - 0.7)) / 0.7))
    if k <= 0:
        return
    nm = R.gold_text("حضرت سلمان فارسی", 96, R.NASTALIQ, grad=((255, 242, 210), (214, 166, 86)))
    rd = R.gold_text("رضی اللہ عنہ", 46, R.NASTALIQ, grad=((245, 230, 200), (200, 160, 90)))
    en = caps("SALMAN AL-FARISI", 28, (226, 210, 178))
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    a = np.zeros((H, W), np.float32)
    a[620:] = np.linspace(0, 1, H - 620)[:, None] ** 1.2 * 200
    lay.alpha_composite(Image.fromarray(np.dstack([np.zeros((H, W, 3)), a]).astype(np.uint8), "RGBA"))
    lay.alpha_composite(R.wipe(nm, ease((t - t0) / 1.2)), ((W - nm.width) // 2, 560))
    lay.alpha_composite(rd, ((W - rd.width) // 2, 760))
    d = ImageDraw.Draw(lay)
    d.line([(W / 2 - 240, 912), (W / 2 + 240, 912)], fill=GOLD + (220,), width=2)
    lay.alpha_composite(en, ((W - en.width) // 2, 926))
    cv.alpha_composite(R.fade(lay, k))


def finish(img, t):
    a = np.asarray(img.convert("RGB")).astype(np.float32)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    v = 1 - 0.6 * np.clip(np.sqrt(((xx - W / 2) / (W * 0.6)) ** 2 + ((yy - H / 2) / (H * 0.6)) ** 2) - 0.45, 0, 1)
    a *= v[..., None]
    rng = np.random.default_rng(int(t * FPS))
    a += rng.normal(0, 1.4, (H, W, 1))
    # cinematic letterbox
    a[:54] *= 0.0
    a[-54:] *= 0.0
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))

# ---------------------------------------------------------------------------------------------- the pilot

JOURNEY = [(51.67, 32.65), (36.29, 33.51), (43.13, 36.34), (41.21, 37.07), (31.29, 39.02), (37.9, 26.6), (39.61, 24.47)]
CITY = ["اصفہان", "شام", "موصل", "نصیبین", "عموریہ", "وادی القریٰ", "یثرب"]
TITLE = 4.2                                           # seconds of title card before the voice


def frame(t, path, keys, stops, voice_t):
    if t < TITLE:
        tc = title_card(t, TITLE)
        return finish(tc, t)
    vt = t - TITLE
    cam = cam_at(vt, keys)
    exposure = 0.55 + 0.45 * ease((vt - 20.6) / 5.0)
    img = flat_map(cam, exposure)
    land = land_mask(cam)
    rivers(img, cam, 0.35 + 0.4 * ease((vt - 20.6) / 4.0))
    emp_k = ease((vt - 21.5) / 2.5)
    empire(img, cam, ROME, (150, 36, 48), emp_k, land)
    empire(img, cam, PERSIA, (24, 110, 104), emp_k, land)
    # journey
    if vt < stops[1]:
        frac = 0.0
    elif vt >= stops[-1]:
        frac = 1.0
    else:
        frac = 0.0
        for i in range(1, len(stops) - 1):
            if stops[i] <= vt < stops[i + 1]:
                frac = (i - 1 + ease((vt - stops[i]) / (stops[i + 1] - stops[i]))) / (len(JOURNEY) - 1)
    head = route(img, cam, path, frac) if frac > 0 else cam.flat(*JOURNEY[0])
    lamp = cam.flat(*JOURNEY[0])
    pools, rads, strs = [lamp], [380], [ease((vt - 0.5) / 1.4)]
    if frac > 0:
        pools.append(head); rads.append(320); strs.append(0.7)
    night = 0.18 + 0.82 * ease((vt - 20.4) / 5.0)
    img = darkness(img, pools, rads, strs, night)
    flick = 0.85 + 0.15 * math.sin(vt * 9) * math.sin(vt * 3.7)
    glow(img, *lamp, 7, ease((vt - 0.5) / 1.0) * flick)
    for i, st in enumerate(stops):
        if vt >= max(st, 0.98):
            if i:
                glow(img, *cam.flat(*JOURNEY[i]), 5, ease((vt - st) / 0.5) * (0.75 + 0.25 * math.sin(vt * 5 + i)))
            lab_k = ease((vt - st - 0.2) / 0.6) * (1 - ease((vt - 16.6) / 0.8))
            label(img, cam, *JOURNEY[i], CITY[i], 40, lab_k, dot=False) if False else None
            if lab_k > 0:
                x, y = cam.flat(*JOURNEY[i])
                tl = R.plain_text(CITY[i], 42, CREAM)
                img.alpha_composite(R.fade(tl, lab_k), (int(x - tl.width / 2), int(y - tl.height - 4)))
    if 0 < frac < 1:
        glow(img, *head, 6, 1.0)
    fk = ease((vt - 14.5) / 1.2) * (1 - ease((vt - 21.5) / 2.0))
    if fk > 0:
        fireflies(img, cam, path, vt, fk)
    # region names on the world view
    rk = ease((vt - 23.0) / 1.5)
    if rk > 0:
        for lon, lat, txt in [(31, 38.5, "روم"), (55, 32.5, "فارس"), (46, 21.5, "عرب"), (79, 22, "ہندوستان")]:
            x, y = cam.flat(lon, lat)
            tl = R.gold_text(txt, 64, R.NASTALIQ, grad=((255, 244, 214), (226, 182, 104)))
            img.alpha_composite(R.fade(tl, rk), (int(x - tl.width / 2), int(y - tl.height / 2)))
    scr = warp(img, cam)
    name_card(scr, 17.2, vt, 4.4)
    if vt >= 27.1:
        dk = ease((vt - 27.1) / 0.8) * 0.45
        scr.alpha_composite(Image.new("RGBA", (W, H), (0, 0, 0, int(255 * dk))))
        yr = int(round(2026 - (2026 - 600) * ease((vt - 27.5) / 2.6)))
        hud_year(scr, yr, ease((vt - 27.2) / 0.6), ease((vt - 30.2) / 0.6) if yr == 600 else 0)
    return finish(scr, t)


def build(still=None):
    vo = os.path.join(ROOT, "videos", "raw", "ep1_sample_vo.mp3")
    work = os.path.join(ROOT, "videos", "work", "doc_ep1")
    os.makedirs(work, exist_ok=True)
    path = arcs(JOURNEY, 60)
    keys = [(0.0, 51.67, 32.65, 12.0, 0.55), (5.0, 49.0, 33.0, 20.0, 0.6), (9.5, 41.0, 32.0, 46.0, 0.7),
            (14.6, 41.0, 32.0, 44.0, 0.72), (20.4, 41.0, 32.0, 40.0, 0.75), (26.5, 52.0, 30.0, 110.0, 0.35),
            (33.6, 52.0, 30.0, 116.0, 0.3)]
    stops = [0.98, 5.6, 6.9, 7.6, 9.6, 12.0, 13.2]
    if still:
        for t in still:
            frame(t, path, keys, stops, 0).save(os.path.join(work, f"v2_{t:.1f}.jpg"), quality=88)
        return
    dur = TITLE + 33.6
    vid = os.path.join(work, "video_v2.mp4")
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                            "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "20",
                            "-maxrate", "10M", "-bufsize", "20M", "-pix_fmt", "yuv420p", vid], stdin=subprocess.PIPE)
    n = int(dur * FPS)
    for fi in range(n):
        t = fi / FPS
        fr = frame(t, path, keys, stops, 0)
        if t > dur - 1.0:
            fr = Image.blend(fr, Image.new("RGB", (W, H)), ease((t - (dur - 1.0)) / 1.0))
        enc.stdin.write(fr.tobytes())
        if fi % 150 == 0:
            print(f"  {fi}/{n}", flush=True)
    enc.stdin.close()
    enc.wait()
    amb = os.path.join(work, "wind2.wav")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"anoisesrc=c=brown:r=48000:a=0.5:d={dur}",
                    "-af", f"lowpass=f=420,highpass=f=60,volume=0.10,afade=t=in:d=2,afade=t=out:st={dur - 2}:d=2",
                    "-ac", "2", amb], check=True)
    sfx = os.path.join(HERE, "sfx")
    d_vo = int(TITLE * 1000)
    d_wh = int((TITLE + 20.6) * 1000)
    d_im = int((TITLE + 30.1) * 1000)
    fc = (f"[0:a]highpass=f=70,afftdn=nf=-30,acompressor=threshold=-22dB:ratio=2.5:attack=10:release=200,"
          f"loudnorm=I=-16:TP=-1.5,aresample=48000,aformat=channel_layouts=stereo,adelay={d_vo}|{d_vo},apad[v];"
          f"[1:a]aresample=48000[w];"
          f"[2:a]aresample=48000,aformat=channel_layouts=stereo,volume=0.5,apad[i0];"
          f"[3:a]aresample=48000,aformat=channel_layouts=stereo,adelay={d_wh}|{d_wh},volume=0.35,apad[s];"
          f"[4:a]aresample=48000,aformat=channel_layouts=stereo,adelay={d_im}|{d_im},volume=0.30,apad[i1];"
          f"[v][w][i0][s][i1]amix=inputs=5:normalize=0,atrim=0:{dur},afade=t=out:st={dur - 1.2}:d=1.2[a]")
    out = os.path.join(R.OUT, "doc_ep1_sample_v2.mp4")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", vo, "-i", amb, "-i", os.path.join(sfx, "impact.wav"),
                    "-i", os.path.join(sfx, "whoosh.wav"), "-i", os.path.join(sfx, "impact.wav"), "-i", vid,
                    "-filter_complex", fc, "-map", "5:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
                    "-ar", "48000", "-ac", "2", "-movflags", "+faststart", out], check=True)
    print(out)


if __name__ == "__main__":
    if "--still" in sys.argv:
        build([float(x) for x in sys.argv[sys.argv.index("--still") + 1].split(",")])
    else:
        build()
