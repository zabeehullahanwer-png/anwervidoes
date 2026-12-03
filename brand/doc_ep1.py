"""Episode 1 pilot, documentary cut: fast shots of real footage (Mixkit, people-free), the cinematic NE2 map,
title / name / location / year cards, and a music-free sound design under the voice-over.

  python3 brand/doc_ep1.py              -> videos/edited/doc_ep1_pilot.mp4
  python3 brand/doc_ep1.py --still 2,8,20

Footage: videos/stock/<mixkit id>.mp4 (https://assets.mixkit.co/videos/<id>/<id>-720.mp4, Mixkit free licence).
Map: Natural Earth II shaded relief 1:50m (public domain) in videos/work/geo/ne2/.
"""
import io
import math
import os
import subprocess
import sys
import wave

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

Image.MAX_IMAGE_PIXELS = None
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import doc_map2 as M  # noqa: E402
import make_reel as R  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
STOCK = os.path.join(ROOT, "videos", "stock")
W, H, FPS = 1920, 1080, 30
TITLE = 4.2
GOLD = (236, 200, 132)

# ---------------------------------------------------------------------------------------------- map texture

def ne2_texture():
    cache = os.path.join(ROOT, "videos", "work", "geo", "graded_ne2.npy")
    if os.path.exists(cache):
        return Image.fromarray(np.load(cache))
    im = Image.open(os.path.join(ROOT, "videos", "work", "geo", "ne2", "NE2_50M_SR_W", "NE2_50M_SR_W.tif")).convert("RGB")
    P = M.PPD
    box = ((M.LON0 + 180) * P, (90 - M.LAT1) * P, (M.LON1 + 180) * P, (90 - M.LAT0) * P)
    a = np.asarray(im.crop(box)).astype(np.float32) / 255
    water = np.clip((a[..., 2] - np.maximum(a[..., 0], a[..., 1]) - 0.02) / 0.10, 0, 1)
    lum = a @ np.array([0.3, 0.59, 0.11], np.float32)
    blur = np.asarray(Image.fromarray((lum * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(18)), np.float32) / 255
    detail = lum - blur
    g = lum[..., None]
    land = g + (a - g) * 1.6
    land = np.clip((land - 0.55) * 1.45 + 0.5, 0, 1) * np.array([1.05, 0.94, 0.80])
    land = (land + detail[..., None] * 1.6) * 0.78
    coast = np.asarray(Image.fromarray(((1 - water) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(25)),
                       np.float32) / 255
    sea = np.stack([0.02 + 0.06 * coast, 0.07 + 0.15 * coast, 0.14 + 0.21 * coast], -1)
    out = (np.clip(land * (1 - water[..., None]) + sea * water[..., None], 0, 1) * 255).astype(np.uint8)
    np.save(cache, out)
    return Image.fromarray(out)


M.TEX = ne2_texture()

# ---------------------------------------------------------------------------------------------- footage

_clips = {}


def clip_frames(cid, start, dur, zoom=(1.0, 1.08)):
    """decode a Mixkit clip segment, cover-fit 1920x1080, with a slow push"""
    key = (cid, start, dur)
    if key not in _clips:
        n = int(round(dur * FPS))
        raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{start}", "-i", os.path.join(STOCK, f"{cid}.mp4"),
                              "-frames:v", str(n), "-vf", f"fps={FPS},scale={W}:{H}:force_original_aspect_ratio=increase,"
                              f"crop={W}:{H}", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True).stdout
        fr = [np.frombuffer(raw[i * W * H * 3:(i + 1) * W * H * 3], np.uint8).reshape(H, W, 3)
              for i in range(len(raw) // (W * H * 3))]
        while len(fr) < n:
            fr.append(fr[-1])
        if len(_clips) >= 3:                                   # keep the last few segments (dissolves need two)
            _clips.pop(next(iter(_clips)))
        _clips[key] = fr
    return _clips[key]


def footage(cid, start, dur, lt, zoom=(1.0, 1.08)):
    fr = clip_frames(cid, start, dur)
    i = min(len(fr) - 1, int(lt * FPS))
    im = Image.fromarray(fr[i])
    z = zoom[0] + (zoom[1] - zoom[0]) * (lt / dur)
    if abs(z - 1) > 1e-3:
        cw, ch = W / z, H / z
        im = im.crop((int((W - cw) / 2), int((H - ch) / 2), int((W + cw) / 2), int((H + ch) / 2))).resize((W, H), Image.BICUBIC)
    return grade(im)


def grade(im, warm=1.0):
    """teal shadows, warm highlights, slightly muted, cinematic contrast"""
    a = np.asarray(im.convert("RGB")).astype(np.float32) / 255
    lum = a @ np.array([0.3, 0.59, 0.11], np.float32)
    g = lum[..., None]
    a = g + (a - g) * 0.88
    a = np.clip((a - 0.5) * 1.12 + 0.5, 0, 1)
    sh = (1 - lum)[..., None] ** 2
    hi = lum[..., None] ** 2
    a = a * (1 - sh * 0.18) + sh * 0.18 * np.array([0.10, 0.20, 0.26])
    a = a * (1 + hi * 0.10 * warm * np.array([0.9, 0.2, -0.6]))
    return Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8)).convert("RGBA")


def screen(base, overlay, k=1.0):
    a = np.asarray(base).astype(np.float32) / 255
    b = np.asarray(overlay.convert("RGBA")).astype(np.float32)[..., :3] / 255 * k
    a[..., :3] = 1 - (1 - a[..., :3]) * (1 - b)
    return Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8), "RGBA")


def location_tag(cv, ur, en, k):
    """documentary location tag, lower left: a gold tick, Urdu name, English small caps"""
    if k <= 0:
        return
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    x, y = 120, 840
    d.line([(x, y), (x, y + 110)], fill=GOLD + (255,), width=3)
    t = R.plain_text(ur, 60, (250, 240, 220))
    lay.alpha_composite(t, (x + 20, y - 30))
    e = M.caps(en, 24, (226, 210, 178))
    lay.alpha_composite(e, (x + 26, y + 78))
    cv.alpha_composite(R.fade(R.wipe(lay, min(1, k * 1.4), rtl=False), k))

# ---------------------------------------------------------------------------------------------- maps

JOURNEY = M.JOURNEY
PATH = M.arcs(JOURNEY, 60)


def map_journey(lt):
    """vt 5.3-9.3: the whole journey drawn in four seconds, names appearing at each stop"""
    keys = [(0.0, 46.0, 33.0, 30.0, 0.55), (4.0, 41.0, 32.0, 42.0, 0.62)]
    cam = M.cam_at(lt, keys)
    img = M.flat_map(cam, 0.95)
    M.rivers(img, cam, 0.5)
    stops = [0.0, 0.5, 1.1, 1.6, 2.3, 3.0, 3.6]
    frac = 0.0
    for i in range(len(stops) - 1):
        if stops[i] <= lt < stops[i + 1]:
            frac = (i + M.ease((lt - stops[i]) / (stops[i + 1] - stops[i]))) / (len(JOURNEY) - 1)
    if lt >= stops[-1]:
        frac = 1.0
    head = M.route(img, cam, PATH, frac) if frac > 0 else cam.flat(*JOURNEY[0])
    img = M.darkness(img, [cam.flat(*JOURNEY[0]), head], [700, 600], [0.7, 0.8], 0.55)
    M.glow(img, *cam.flat(*JOURNEY[0]), 7, 1.0)
    for i, st in enumerate(stops):
        if lt >= st:
            k = M.ease((lt - st) / 0.35)
            if i:
                M.glow(img, *cam.flat(*JOURNEY[i]), 5, k)
            x, y = cam.flat(*JOURNEY[i])
            tl = R.plain_text(M.CITY[i], 46, M.CREAM)
            img.alpha_composite(R.fade(tl, k), (int(x - tl.width / 2), int(y - tl.height - 2)))
    if 0 < frac < 1:
        M.glow(img, *head, 6, 1.0)
    return M.warp(img, cam)


def map_world(lt, dur):
    """vt 22.6-27.3: from Arabia out to the known world of 600 CE: Rome and Persia, Arabia, India"""
    keys = [(0.0, 42.0, 28.0, 36.0, 0.65), (dur, 52.0, 30.0, 112.0, 0.35)]
    cam = M.cam_at(lt, keys)
    img = M.flat_map(cam, 0.95)
    M.rivers(img, cam, 0.6)
    land = M.land_mask(cam)
    ek = M.ease((lt - 0.8) / 1.6)
    M.empire(img, cam, M.ROME, (150, 36, 48), ek, land)
    M.empire(img, cam, M.PERSIA, (24, 110, 104), ek, land)
    M.route(img, cam, PATH, 1.0)
    rk = M.ease((lt - 1.8) / 1.0)
    for lon, lat, txt in [(31, 38.5, "روم"), (55, 32.5, "فارس"), (46, 21.5, "عرب"), (79, 22, "ہندوستان")]:
        x, y = cam.flat(lon, lat)
        t = R.gold_text(txt, 76, R.NASTALIQ, grad=((255, 244, 214), (226, 182, 104)))
        img.alpha_composite(R.fade(t, rk), (int(x - t.width / 2), int(y - t.height / 2)))
    return M.warp(img, cam)

# ---------------------------------------------------------------------------------------------- the cut

# (start, end, kind, args) in voice time (vt); the title runs before vt=0
SHOTS = [
    (0.0, 3.6, "clip", (21612, 0.0, (1.0, 1.10))),
    (3.6, 5.3, "clip", (50199, 2.0, (1.06, 1.0))),
    (5.3, 9.3, "map_j", None),
    (9.3, 12.3, "clip", (52012, 0.5, (1.0, 1.06))),
    (12.3, 14.6, "clip", (4149, 1.0, (1.0, 1.07))),
    (14.6, 17.3, "clip", (46119, 0.5, (1.0, 1.05))),
    (17.3, 20.4, "clip", (3458, 3.0, (1.0, 1.10))),
    (20.4, 22.6, "clip", (4148, 0.5, (1.12, 1.0))),
    (22.6, 27.3, "map_w", None),
    (27.3, 31.6, "clip", (33934, 2.0, (1.0, 1.08))),
    (31.6, 34.0, "clip", (21593, 0.5, (1.0, 1.05))),
]
VO_LEN = 34.0
SPARK = (3463, 0.5)
# alternative narration (VOICE=gen): the same cut retimed to it by a piecewise-linear warp of voice time
GEN = os.environ.get("VOICE") == "gen"
GEN_PAD = 0.9                                   # silence before the generated voice, like the original's lead-in
WARP = [(0.0, 0.0), (0.98, 0.9), (5.28, 5.26), (9.86, 11.30), (15.30, 17.02), (17.82, 19.76), (20.40, 23.58),
        (25.34, 27.94), (27.90, 30.52), (29.38, 32.78), (30.76, 33.62), (34.0, 36.6)]
if GEN:
    VO_LEN = 36.6


def warp_fwd(v):
    """original voice time -> output voice time"""
    if not GEN:
        return v
    xs, ys = zip(*WARP)
    return float(np.interp(v, xs, ys))


def warp_inv(v):
    if not GEN:
        return v
    xs, ys = zip(*WARP)
    return float(np.interp(v, ys, xs))


def shot_frame(sh, vt):
    s, e, kind, args = sh
    lt = vt - s
    if kind == "clip":
        cid, st, zm = args
        return footage(cid, st, e - s, lt, zm)
    if kind == "map_j":
        return map_journey(lt)
    if kind == "map_w":
        return map_world(lt, e - s)


def vo_frame(vt):
    idx = max(i for i, sh in enumerate(SHOTS) if sh[0] <= vt) if vt >= 0 else 0
    sh = SHOTS[idx]
    img = shot_frame(sh, vt)
    # quick dissolve into each shot (0.25 s), except straight cuts on the beat
    if idx > 0 and vt - sh[0] < 0.25:
        prev = shot_frame(SHOTS[idx - 1], sh[0] - 1 / FPS)
        img = Image.blend(prev, img, M.ease((vt - sh[0]) / 0.25))
    # overlays
    if 3.6 <= vt < 5.3:
        location_tag(img, "ایران", "PERSIA", M.ease((vt - 3.8) / 0.5) * (1 - M.ease((vt - 5.0) / 0.3)))
    if 14.6 <= vt < 17.4:                                      # fireflies: drifting sparks over the night sky
        sp = footage(SPARK[0], SPARK[1], 3.0, vt - 14.6, (1.0, 1.0))
        img = screen(img, sp, 0.7 * M.ease((vt - 14.6) / 0.5))
    M.name_card(img, 17.3, vt, 3.2)
    if vt >= 27.4:
        yr = int(round(2026 - (2026 - 600) * M.ease((vt - 27.7) / 2.5)))
        img.alpha_composite(Image.new("RGBA", (W, H), (0, 0, 0, int(90 * M.ease((vt - 27.4) / 0.6)))))
        M.hud_year(img, yr, M.ease((vt - 27.4) / 0.5), M.ease((vt - 30.2) / 0.5) if yr == 600 else 0)
    return img


def frame(t):
    if t < TITLE:
        bg = footage(6925, 12.0, TITLE, t, (1.15, 1.22))
        bg.alpha_composite(Image.new("RGBA", (W, H), (0, 0, 0, 150)))
        img = M.title_card(t, TITLE, bg.filter(ImageFilter.GaussianBlur(3)))
        if t > TITLE - 0.35:                                   # flash into the first shot
            nxt = vo_frame(0.0)
            img = Image.blend(img, nxt, M.ease((t - (TITLE - 0.35)) / 0.35))
        return M.finish(img, t)
    return M.finish(vo_frame(warp_inv(t - TITLE)), t)

# ---------------------------------------------------------------------------------------------- sound

SR = 48000


def tone_bed(dur):
    """music-free bed: wind, a slow low rumble, candle crackle under the candle shots"""
    n = int(dur * SR)
    rng = np.random.default_rng(4)
    wind = np.cumsum(rng.normal(0, 1, n)).astype(np.float32)
    wind -= np.convolve(wind, np.ones(4800) / 4800, mode="same")
    wind /= np.abs(wind).max() + 1e-9
    t = np.arange(n) / SR
    wind *= 0.05 * (0.7 + 0.3 * np.sin(t * 0.37))
    crack = np.zeros(n, np.float32)
    for a, b in [(TITLE, TITLE + 3.6), (TITLE + 17.3, TITLE + 20.4), (0.0, TITLE)]:
        for _ in range(int((b - a) * 9)):
            i = int(rng.uniform(a, b) * SR)
            L = int(rng.uniform(0.002, 0.012) * SR)
            if i + L < n:
                crack[i:i + L] += rng.normal(0, 1, L) * np.exp(-np.arange(L) / (L / 4)) * rng.uniform(0.02, 0.09)
    return wind + crack


def write_wav(path, x):
    x = np.clip(x, -1, 1)
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((x * 32767).astype(np.int16).tobytes())


def read_wav(path):
    with wave.open(path, "rb") as w:
        x = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768
        if w.getnchannels() == 2:
            x = x.reshape(-1, 2).mean(1)
        if w.getframerate() != SR:
            x = np.interp(np.arange(0, len(x), w.getframerate() / SR), np.arange(len(x)), x).astype(np.float32)
    return x


def sound(dur, work):
    bed = tone_bed(dur)
    sfx = os.path.join(HERE, "sfx")

    def put(name, t, g):
        s = read_wav(os.path.join(sfx, name))
        i = int(t * SR)
        j = min(len(bed), i + len(s))
        bed[i:j] += s[:j - i] * g
    put("impact.wav", 0.25, 0.55)
    put("whoosh.wav", TITLE - 0.55, 0.35)
    f = warp_fwd
    for s0 in [3.6, 5.3, 9.3, 14.6, 20.4, 22.6, 27.3, 31.6]:
        put("swoosh.wav" if s0 in (9.3, 31.6) else "whoosh.wav", TITLE + f(s0) - 0.30, 0.22)
    put("impact.wav", TITLE + f(17.3), 0.40)
    put("riser.wav", TITLE + f(27.3) - 1.4, 0.30)
    for k in range(6):                                        # clock ticks as the years roll back
        put("softtick.wav", TITLE + f(27.7 + k * 0.42), 0.35)
    put("impact.wav", TITLE + f(30.2), 0.45)
    path = os.path.join(work, "bed.wav")
    write_wav(path, bed)
    return path

# ---------------------------------------------------------------------------------------------- build

def main():
    work = os.path.join(ROOT, "videos", "work", "doc_ep1")
    os.makedirs(work, exist_ok=True)
    if "--still" in sys.argv:
        for t in [float(x) for x in sys.argv[sys.argv.index("--still") + 1].split(",")]:
            frame(t).save(os.path.join(work, f"p_{t:.1f}.jpg"), quality=88)
        return
    dur = TITLE + VO_LEN
    vid = os.path.join(work, "pilot_video_gen.mp4" if GEN else "pilot_video.mp4")
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                            "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "20",
                            "-maxrate", "12M", "-bufsize", "24M", "-pix_fmt", "yuv420p", vid], stdin=subprocess.PIPE)
    n = int(dur * FPS)
    for fi in range(n):
        t = fi / FPS
        fr = frame(t)
        if t > dur - 1.2:
            fr = Image.blend(fr, Image.new("RGB", (W, H)), M.ease((t - (dur - 1.2)) / 1.2))
        enc.stdin.write(fr.tobytes())
        if fi % 150 == 0:
            print(f"  {fi}/{n}", flush=True)
    enc.stdin.close()
    enc.wait()
    bed = sound(dur, work)
    vo = os.path.join(ROOT, "videos", "raw", "ep1_sample_vo_generated.mp3" if GEN else "ep1_sample_vo.mp3")
    d = int((TITLE + (GEN_PAD if GEN else 0)) * 1000)
    fc = (f"[0:a]highpass=f=70,afftdn=nf=-30,acompressor=threshold=-22dB:ratio=2.5:attack=10:release=200,"
          f"loudnorm=I=-16:TP=-1.5,aresample={SR},adelay={d},apad,asplit[v][vk];"
          f"[1:a]aresample={SR},volume=0.9[b];[b][vk]sidechaincompress=threshold=0.05:ratio=4:attack=20:release=300[bd];"
          f"[v][bd]amix=inputs=2:normalize=0,atrim=0:{dur},afade=t=out:st={dur - 1.2}:d=1.2,"
          f"aformat=channel_layouts=stereo[a]")
    out = os.path.join(R.OUT, "doc_ep1_pilot_voice2.mp4" if GEN else "doc_ep1_pilot.mp4")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", vo, "-i", bed, "-i", vid, "-filter_complex", fc,
                    "-map", "2:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-ar", str(SR),
                    "-movflags", "+faststart", out], check=True)
    print(out)


if __name__ == "__main__":
    main()
