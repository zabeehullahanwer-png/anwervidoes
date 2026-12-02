"""Documentary map engine (16:9, aniconic): a dark cinematic map of the Old World with a moving camera,
glowing journeys, lights that wake and fade, calligraphic names and a rolling year counter.

  python3 brand/doc_map.py sample      -> videos/edited/doc_ep1_sample.mp4  (the 30 s pilot, voice-over driven)

Land shapes: Natural Earth 1:110m (public domain), smoothed; modern borders are never drawn.
Everything on screen is geography, light and lettering: no people, no faces.
"""
import math
import os
import subprocess
import sys

import numpy as np
import shapefile
from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import make_reel as R  # noqa: E402  (fonts, gold text helpers)

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
W, H, FPS = 1920, 1080, 30
COSL = math.cos(math.radians(30))
GOLD = (232, 196, 128)
GOLD_DEEP = (176, 141, 87)

# ---------------------------------------------------------------------------------------------- geometry

def chaikin(pts, it=2):
    for _ in range(it):
        out = []
        for i in range(len(pts)):
            p, q = pts[i], pts[(i + 1) % len(pts)]
            out.append((0.75 * p[0] + 0.25 * q[0], 0.75 * p[1] + 0.25 * q[1]))
            out.append((0.25 * p[0] + 0.75 * q[0], 0.25 * p[1] + 0.75 * q[1]))
        pts = out
    return pts


def load_land():
    r = shapefile.Reader(os.path.join(HERE, "geo", "naturalearth_lowres"))
    polys = []
    for sh in r.shapes():
        parts = list(sh.parts) + [len(sh.points)]
        for a, b in zip(parts, parts[1:]):
            ring = sh.points[a:b]
            if len(ring) > 3:
                polys.append(np.array(ring[:-1], np.float32))   # raw: neighbours share exact edges, so no seams
    return polys


LAND = load_land()


class Cam:
    def __init__(self, lon, lat, width):
        self.lon, self.lat, self.width = lon, lat, width
        self.s = W / (width * COSL)

    def xy(self, lon, lat):
        return ((lon - self.lon) * COSL * self.s + W / 2, -(lat - self.lat) * self.s + H / 2)

    def arr(self, a):
        x = (a[:, 0] - self.lon) * COSL * self.s + W / 2
        y = -(a[:, 1] - self.lat) * self.s + H / 2
        return np.stack([x, y], 1)


def ease(x):
    x = min(max(x, 0.0), 1.0)
    return x * x * x * (x * (6 * x - 15) + 10)


def cam_at(t, keys):
    """keys: [(t, lon, lat, width)]; zoom interpolated in log space"""
    if t <= keys[0][0]:
        return Cam(*keys[0][1:])
    for (t0, *a), (t1, *b) in zip(keys, keys[1:]):
        if t0 <= t <= t1:
            k = ease((t - t0) / (t1 - t0))
            lon = a[0] + (b[0] - a[0]) * k
            lat = a[1] + (b[1] - a[1]) * k
            wd = math.exp(math.log(a[2]) + (math.log(b[2]) - math.log(a[2])) * k)
            return Cam(lon, lat, wd)
    return Cam(*keys[-1][1:])

# ---------------------------------------------------------------------------------------------- layers

_c = {}


def ocean():
    if "ocean" not in _c:
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        k = np.clip(1 - np.sqrt(((xx - W / 2) / W) ** 2 + ((yy - H / 2) / H) ** 2) * 1.3, 0, 1)[..., None]
        rgb = np.array((4, 10, 20), np.float32) * (1 - k) + np.array((10, 26, 46), np.float32) * k
        rng = np.random.default_rng(3)
        n = Image.fromarray((rng.random((H // 6, W // 6)) * 255).astype(np.uint8)).resize((W, H), Image.BICUBIC)
        rgb += (np.asarray(n, np.float32)[..., None] / 255 - 0.5) * 6
        _c["ocean"] = np.clip(rgb, 0, 255)
    return _c["ocean"].copy()


def land_mask(cam):
    m = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(m)
    lo, hi = cam.lon - cam.width, cam.lon + cam.width
    for p in LAND:
        if p[:, 0].max() < lo or p[:, 0].min() > hi:
            continue
        q = cam.arr(p)
        d.polygon([tuple(v) for v in q], fill=255)
    # close the hairline slivers between neighbouring countries so no modern border shows
    m = m.filter(ImageFilter.MaxFilter(3)).filter(ImageFilter.MinFilter(3))
    # soften the 110m coastline: blur and re-threshold gives rounded, natural-looking shores
    a = np.asarray(m.filter(ImageFilter.GaussianBlur(max(1.5, cam.s * 0.12))), np.float32)
    return Image.fromarray((np.clip((a - 96) * 4, 0, 255)).astype(np.uint8))


def graticule(cam, alpha):
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    step = 10 if cam.width < 90 else 20
    for lon in range(-180, 181, step):
        a, b = cam.xy(lon, -80), cam.xy(lon, 80)
        d.line([a, b], fill=GOLD_DEEP + (alpha,), width=1)
    for lat in range(-80, 81, step):
        a, b = cam.xy(-180, lat), cam.xy(180, lat)
        d.line([a, b], fill=GOLD_DEEP + (alpha,), width=1)
    return lay


def base_map(cam, light=0.35):
    """ocean + softly embossed land + gold coastline; `light` 0..1 is the overall exposure"""
    rgb = ocean()
    m = land_mask(cam)
    ma = np.asarray(m, np.float32) / 255
    blur = np.asarray(m.filter(ImageFilter.GaussianBlur(10)), np.float32) / 255
    relief = np.clip(blur - np.asarray(m.filter(ImageFilter.GaussianBlur(28)), np.float32) / 255, -1, 1)
    landc = np.array((46, 40, 33), np.float32) + relief[..., None] * np.array((60, 48, 30), np.float32)
    rgb = rgb * (1 - ma[..., None]) + landc * ma[..., None]
    edge = np.asarray(m.filter(ImageFilter.MaxFilter(3)), np.float32) / 255 - np.asarray(
        m.filter(ImageFilter.MinFilter(3)), np.float32) / 255
    rgb += edge[..., None] * np.array(GOLD, np.float32) * 0.55
    rgb *= (0.35 + 0.65 * light)
    img = Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8)).convert("RGBA")
    img.alpha_composite(graticule(cam, int(22 * light + 6)))
    return img


def light_pool(img, pts, radius, strength):
    """warm light around screen points (the lamp, the journey); everything else stays in darkness"""
    a = np.asarray(img).astype(np.float32)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    g = np.zeros((H, W), np.float32)
    for (x, y), r, s in zip(pts, radius, strength):
        g = np.maximum(g, s * np.exp(-((xx - x) ** 2 + (yy - y) ** 2) / (2 * r * r)))
    a[..., :3] = a[..., :3] * (0.45 + 1.6 * g[..., None]) + g[..., None] * np.array([40, 26, 8])
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), "RGBA")


def glow_dot(img, x, y, r, col=(255, 214, 140), a=1.0):
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    d.ellipse([x - r * 4, y - r * 4, x + r * 4, y + r * 4], fill=col + (int(110 * a),))
    lay = lay.filter(ImageFilter.GaussianBlur(r * 2.2))
    d = ImageDraw.Draw(lay)
    d.ellipse([x - r, y - r, x + r, y + r], fill=(255, 246, 225, int(255 * a)))
    img.alpha_composite(lay)


def catmull(pts, n=40):
    out = []
    P = [pts[0]] + pts + [pts[-1]]
    for i in range(1, len(P) - 2):
        p0, p1, p2, p3 = P[i - 1], P[i], P[i + 1], P[i + 2]
        for k in range(n):
            t = k / n
            t2, t3 = t * t, t * t * t
            out.append(tuple(0.5 * ((2 * p1[j]) + (-p0[j] + p2[j]) * t + (2 * p0[j] - 5 * p1[j] + 4 * p2[j] - p3[j]) * t2
                                    + (-p0[j] + 3 * p1[j] - 3 * p2[j] + p3[j]) * t3) for j in range(2)))
    out.append(pts[-1])
    return out


def arcs(pts, n=60, bulge=0.12):
    """each leg as a soft arc (quadratic Bezier bowed to one side)"""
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


def draw_route(img, cam, path, frac, width=4):
    """path in lon/lat (dense); frac 0..1 of it drawn, with a bright head"""
    n = max(2, int(len(path) * frac))
    pts = [cam.xy(*p) for p in path[:n]]
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    if len(pts) > 1:
        d.line(pts, fill=GOLD + (255,), width=width, joint="curve")
    glow = lay.filter(ImageFilter.GaussianBlur(9))
    img.alpha_composite(glow)
    img.alpha_composite(glow)
    img.alpha_composite(lay)
    return pts[-1]


def fireflies(img, cam, path, t, k, seed=5):
    rng = np.random.default_rng(seed)
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    for i in range(46):
        p = path[int(rng.uniform(0, len(path) - 1))]
        x, y = cam.xy(p[0] + rng.normal(0, 1.4), p[1] + rng.normal(0, 1.0))
        x += 14 * math.sin(t * 0.7 + i)
        y += 10 * math.cos(t * 0.9 + i * 1.3)
        tw = (0.5 + 0.5 * math.sin(t * rng.uniform(2, 4) + i)) * k
        r = rng.uniform(1.5, 3.2)
        d.ellipse([x - r * 3, y - r * 3, x + r * 3, y + r * 3], fill=(255, 220, 140, int(70 * tw)))
        d.ellipse([x - r, y - r, x + r, y + r], fill=(255, 248, 220, int(240 * tw)))
    img.alpha_composite(lay.filter(ImageFilter.GaussianBlur(1.2)))


def fade(im, k):
    a = np.asarray(im).copy()
    a[..., 3] = (a[..., 3] * max(0.0, min(1.0, k))).astype(np.uint8)
    return Image.fromarray(a, "RGBA")


def wipe(im, k, soft=80):
    w = im.width
    x = np.arange(w, dtype=np.float32)
    edge = (1 - k) * (w + soft) - soft
    a = np.clip((x - edge) / soft, 0, 1)
    arr = np.asarray(im).copy()
    arr[..., 3] = (arr[..., 3] * a[None, :]).astype(np.uint8)
    return Image.fromarray(arr, "RGBA")


URDU_DIGITS = "۰۱۲۳۴۵۶۷۸۹"


def urdu_num(n):
    return "".join(URDU_DIGITS[int(c)] for c in str(n))


def finish(img, t):
    """film grain + vignette"""
    a = np.asarray(img.convert("RGB")).astype(np.float32)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    v = 1 - 0.55 * np.clip(np.sqrt(((xx - W / 2) / (W * 0.62)) ** 2 + ((yy - H / 2) / (H * 0.62)) ** 2) - 0.45, 0, 1)
    a *= v[..., None]
    rng = np.random.default_rng(int(t * FPS))
    a += rng.normal(0, 1.4, (H, W, 1))          # light grain: heavy grain bloats the file
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))

# ---------------------------------------------------------------------------------------------- the pilot

# Salman al-Farisi's journey as narrated in Musnad Ahmad: Jayy (Isfahan) -> al-Sham -> Mosul -> Nusaybin
# -> Amuriyah -> Wadi al-Qura -> Yathrib.  Points are approximate (lon, lat).
JOURNEY = [(51.67, 32.65), (36.29, 33.51), (43.13, 36.34), (41.21, 37.07), (31.29, 39.02), (37.9, 26.6),
           (39.61, 24.47)]


def sample():
    vo = os.path.join(ROOT, "videos", "raw", "ep1_sample_vo.mp3")
    work = os.path.join(ROOT, "videos", "work", "doc_ep1")
    os.makedirs(work, exist_ok=True)
    dur = 33.6
    path = arcs(JOURNEY, 60)
    keys = [(0.0, 51.67, 32.65, 9.0), (5.0, 49.0, 33.0, 16.0), (9.5, 41.0, 31.8, 44.0), (14.6, 41.0, 31.8, 42.0),
            (20.4, 41.0, 31.8, 38.0), (26.5, 48.0, 28.0, 150.0), (dur, 48.0, 28.0, 158.0)]
    stops_t = [0.98, 5.6, 6.9, 7.6, 9.6, 12.0, 13.2]               # when the line reaches each stop
    name = R.gold_text("حضرت سلمان فارسی", 120, R.NASTALIQ, grad=((255, 240, 205), (214, 166, 86)))
    radi = R.gold_text("رضی اللہ عنہ", 64, R.NASTALIQ, grad=((245, 230, 200), (200, 160, 90)))
    cap = R.plain_text("سن عیسوی", 54, (232, 220, 196))
    out = os.path.join(R.OUT, "doc_ep1_sample.mp4")
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                            "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-maxrate", "10M", "-bufsize", "20M",
                            "-pix_fmt", "yuv420p", os.path.join(work, "video.mp4")], stdin=subprocess.PIPE)
    n = int(dur * FPS)
    for fi in range(n):
        t = fi / FPS
        cam = cam_at(t, keys)
        exposure = 0.48 + 0.42 * ease((t - 20.6) / 5.5)            # the world brightens as we pull back
        img = base_map(cam, exposure)
        # route progress: piecewise between stop times
        if t < stops_t[1]:
            frac = 0.0
        elif t >= stops_t[-1]:
            frac = 1.0
        else:
            for i in range(1, len(stops_t) - 1):
                if stops_t[i] <= t < stops_t[i + 1]:
                    seg = (t - stops_t[i]) / (stops_t[i + 1] - stops_t[i])
                    frac = (i - 1 + ease(seg)) / (len(JOURNEY) - 1)
        head = draw_route(img, cam, path, frac) if frac > 0 else cam.xy(*JOURNEY[0])
        # light: lamp, head of the line, and each reached stop (a teacher on the way)
        lpts, lr, ls = [cam.xy(*JOURNEY[0])], [380], [0.9 * ease((t - 0.6) / 1.2)]
        if frac > 0:
            lpts.append(head); lr.append(300); ls.append(0.6)
        pool_k = 1 - 0.75 * ease((t - 21.0) / 5.0)                 # pools fade as the world comes up
        img = light_pool(img, lpts, lr, [v * pool_k for v in ls])
        flick = 0.85 + 0.15 * math.sin(t * 9) * math.sin(t * 3.7)
        glow_dot(img, *cam.xy(*JOURNEY[0]), 6, a=ease((t - 0.6) / 1.0) * flick)
        for i, st in enumerate(stops_t[1:], start=1):
            if t >= st:
                glow_dot(img, *cam.xy(*JOURNEY[i]), 4.5, a=ease((t - st) / 0.5) * (0.75 + 0.25 * math.sin(t * 5 + i)))
        if frac > 0 and frac < 1:
            glow_dot(img, *head, 5, a=1.0)
        # fireflies ("جیسے اندھیری رات میں چند جگنو")
        fk = ease((t - 14.5) / 1.2) * (1 - ease((t - 21.5) / 2.0))
        if fk > 0:
            fireflies(img, cam, path, t, fk)
        # the name
        if 17.2 <= t < 21.6:
            k = ease((t - 17.3) / 0.9) * (1 - ease((t - 20.8) / 0.8))
            img.alpha_composite(fade(wipe(name, ease((t - 17.3) / 1.1)), k), ((W - name.width) // 2, 640))
            img.alpha_composite(fade(radi, k * ease((t - 18.9) / 0.6)), ((W - radi.width) // 2, 820))
        # the year: rolls back from today to 600
        if t >= 27.2:
            k = ease((t - 27.3) / 0.6)
            yr = int(round(2026 - (2026 - 600) * ease((t - 27.6) / 2.6)))
            halo = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            ImageDraw.Draw(halo).ellipse([W / 2 - 420, 640, W / 2 + 420, 1000], fill=(0, 0, 0, int(170 * k)))
            img.alpha_composite(halo.filter(ImageFilter.GaussianBlur(60)))
            num = R.bold_word(urdu_num(yr) + "ء", 150, (255, 236, 196))
            img.alpha_composite(fade(num, k), ((W - num.width) // 2, 640))
            if yr == 600:
                img.alpha_composite(fade(cap, ease((t - 30.3) / 0.6)), ((W - cap.width) // 2, 860))
        frame = finish(img, t)
        if t > dur - 1.0:
            frame = Image.blend(frame, Image.new("RGB", (W, H)), ease((t - (dur - 1.0)) / 1.0))
        if t < 0.5:
            frame = Image.blend(Image.new("RGB", (W, H)), frame, ease(t / 0.5))
        enc.stdin.write(frame.tobytes())
        if fi % 150 == 0:
            print(f"  {fi}/{n}", flush=True)
    enc.stdin.close()
    enc.wait()
    # audio: cleaned voice over a faint desert wind (no music)
    amb = os.path.join(work, "wind.wav")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"anoisesrc=c=brown:r=48000:a=0.5:d={dur}",
                    "-af", "lowpass=f=420,highpass=f=60,volume=0.10,afade=t=in:d=2,afade=t=out:st=" + str(dur - 2) + ":d=2",
                    amb], check=True)
    whoosh = os.path.join(HERE, "sfx", "whoosh.wav")
    fc = ("[0:a]highpass=f=70,afftdn=nf=-30,acompressor=threshold=-22dB:ratio=2.5:attack=10:release=200,"
          "loudnorm=I=-16:TP=-1.5,apad[v];"
          "[1:a]volume=1[w];"
          "[2:a]adelay=20600|20600,volume=0.35[s];"
          "[v][w][s]amix=inputs=3:normalize=0,atrim=0:" + str(dur) + ",afade=t=out:st=" + str(dur - 1.2) + ":d=1.2[a]")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", vo, "-i", amb, "-i", whoosh, "-i", os.path.join(work, "video.mp4"),
                    "-filter_complex", fc, "-map", "3:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
                    "-movflags", "+faststart", out], check=True)
    print(out)


if __name__ == "__main__":
    if "--still" in sys.argv:
        ts = [float(x) for x in sys.argv[sys.argv.index("--still") + 1].split(",")]
        for t in ts:
            cam = cam_at(t, [(0.0, 51.67, 32.65, 7.0), (5.0, 50.0, 33.0, 11.0), (9.0, 42.5, 33.0, 30.0),
                             (26.5, 48.0, 28.0, 150.0)])
            img = base_map(cam, 0.25 + 0.55 * ease((t - 20.6) / 5.5))
            finish(img, t).save(os.path.join(ROOT, "videos", "work", "doc_ep1", f"still_{t:.1f}.jpg"), quality=88)
    else:
        sample()
