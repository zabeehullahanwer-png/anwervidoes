"""Designed publication post (1080x1350): the journal's real issue cover and the paper's first page as a
lit 3D-style mockup, the Urdu and English titles, authors, journal facts, and the author's logo and name.

  python3 brand/make_paper_post.py COVER.png PAGE1.png  -> videos/edited/paper_post_aliman.jpg
(COVER: the issue cover from alimanjournal.com; PAGE1: page 1 of the paper rendered with pdftoppm)
"""
import math
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import make_reel as R  # noqa: E402

W, H = 1080, 1350
GOLD = (232, 200, 140)
GOLD_D = (176, 141, 87)
IVORY = (247, 243, 234)


def background():
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    k = np.clip(1 - np.sqrt(((xx - W * 0.5) / W) ** 2 + ((yy - 430) / H) ** 2) * 1.5, 0, 1)[..., None] ** 1.2
    rgb = np.array((5, 14, 28), np.float32) * (1 - k) + np.array((24, 56, 96), np.float32) * k
    im = Image.fromarray(rgb.astype(np.uint8)).convert("RGBA")
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    step = 96
    for y in range(-step, H + step, step):                    # faint 8-point star lattice
        for x in range(-step, W + step, step):
            cx, cy = x + (y // step % 2) * step / 2, y
            for a0 in (0, 45):
                d.polygon([(cx + 28 * math.cos(math.radians(a0 + i * 90)), cy + 28 * math.sin(math.radians(a0 + i * 90)))
                           for i in range(4)], outline=GOLD_D + (20,))
    im.alpha_composite(ov)
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))            # warm light behind the mockup
    ImageDraw.Draw(glow).ellipse([W * 0.12, 120, W * 0.88, 760], fill=(255, 196, 110, 46))
    im.alpha_composite(glow.filter(ImageFilter.GaussianBlur(90)))
    return im


def mock(img, height, angle, shadow=40):
    """a sheet/book with soft drop shadow, thin edge highlight, rotated"""
    im = img.convert("RGBA")
    im = im.resize((int(im.width * height / im.height), height), Image.LANCZOS)
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, im.width - 1, im.height - 1], outline=(255, 255, 255, 90), width=2)
    # subtle page lighting: brighter top-left, darker bottom-right
    yy, xx = np.mgrid[0:im.height, 0:im.width].astype(np.float32)
    shade = 1.04 - 0.14 * (xx / im.width * 0.5 + yy / im.height * 0.5)
    a = np.asarray(im).astype(np.float32)
    a[..., :3] *= shade[..., None]
    im = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), "RGBA")
    pad = shadow * 2
    can = Image.new("RGBA", (im.width + pad * 2, im.height + pad * 2), (0, 0, 0, 0))
    sh = Image.new("RGBA", can.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).rectangle([pad + 14, pad + 22, pad + im.width + 14, pad + im.height + 22], fill=(0, 0, 0, 170))
    can.alpha_composite(sh.filter(ImageFilter.GaussianBlur(shadow / 2)))
    can.alpha_composite(im, (pad, pad))
    return can.rotate(angle, resample=Image.BICUBIC, expand=True)


def chip(txt, path, size, fg, bg, outline=None):
    f = R.font(path, size)
    if path == R.NASTALIQ:
        t = R.plain_text(txt, size, fg)
        w, h = t.width + 20, 62
        im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        ImageDraw.Draw(im).rounded_rectangle([0, 0, w - 1, h - 1], h // 2, fill=bg, outline=outline, width=2)
        im.alpha_composite(t, ((w - t.width) // 2, (h - t.height) // 2 - 4))
        return im
    tw = f.getlength(txt)
    w, h = int(tw) + 44, 54
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([0, 0, w - 1, h - 1], h // 2, fill=bg, outline=outline, width=2)
    d.text(((w - tw) / 2, (h - size * 1.35) / 2), txt, font=f, fill=fg)
    return im


GULZAR = os.path.join(os.path.dirname(R.NASTALIQ), "Gulzar-Regular.ttf")


def nast3d(txt, size, fill, hl=None, depth=5, stroke=2):
    """bold Nastaliq headline (Gulzar) with a dark 3D extrusion and soft shadow, JTR-style"""
    f = R.font(GULZAR, size)
    l, t, r, b = f.getbbox(txt, direction="rtl", stroke_width=stroke)
    pad = 40
    w, h = r - l + 2 * pad + depth, b - t + 2 * pad + depth
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    sh = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(sh).text((pad - l + depth + 4, pad - t + depth + 8), txt, font=f, fill=(0, 0, 0, 200),
                            direction="rtl", stroke_width=stroke + 2, stroke_fill=(0, 0, 0, 200))
    im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(8)))
    d = ImageDraw.Draw(im)
    for k in range(depth, 0, -1):                       # extrusion
        d.text((pad - l + k, pad - t + k), txt, font=f, fill=(40, 12, 10, 255), direction="rtl",
               stroke_width=stroke, stroke_fill=(40, 12, 10, 255))
    face = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(face).text((pad - l, pad - t), txt, font=f, fill=fill + (255,), direction="rtl",
                              stroke_width=stroke, stroke_fill=fill + (255,))
    if hl:                                              # gold gradient on the lower half for a lit look
        a = np.asarray(face).astype(np.float32)
        ys = np.linspace(0, 1, h)[:, None]
        k = np.clip((ys - 0.45) / 0.4, 0, 1)
        a[..., :3] = a[..., :3] * (1 - k[..., None]) + np.array(hl, np.float32) * k[..., None]
        face = Image.fromarray(a.astype(np.uint8), "RGBA")
    im.alpha_composite(face)
    return im


def centre(cv, im, y):
    cv.alpha_composite(im, ((W - im.width) // 2, int(y)))
    return y + im.height


def fit(im, maxw):
    return im if im.width <= maxw else im.resize((maxw, int(im.height * maxw / im.width)), Image.LANCZOS)


if __name__ == "__main__":
    cover, page = Image.open(sys.argv[1]), Image.open(sys.argv[2])
    cv = background()
    # header: author logo + "published" ribbon
    lg = Image.open(R.LOGO).convert("RGBA")
    lg.thumbnail((92, 92), Image.LANCZOS)
    cv.alpha_composite(lg, (40, 34))
    rib = chip("PUBLISHED  ·  OPEN ACCESS", R.POPPINS, 22, (20, 16, 8, 255), GOLD + (255,))
    cv.alpha_composite(rib, (W - rib.width - 40, 54))
    # mockup: paper page behind, the issue cover in front
    pg = mock(page.convert("RGB"), 395, -7)
    cvr = mock(cover.convert("RGB"), 420, 5)
    cv.alpha_composite(pg, (int(W * 0.49), 84))
    cv.alpha_composite(cvr, (int(W * 0.13), 72))
    # JTR-style headline panel: maroon-to-navy band with a double gold border
    py0, py1 = 592, 1262
    band = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    yy = np.linspace(0, 1, py1 - py0)[:, None, None]
    grad = np.array((92, 18, 30), np.float32) * (1 - yy) + np.array((10, 24, 46), np.float32) * yy
    grad = np.broadcast_to(grad, (py1 - py0, W - 80, 3))
    m = Image.new("L", (W - 80, py1 - py0), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, W - 81, py1 - py0 - 1], 28, fill=236)
    band.paste(Image.fromarray(np.dstack([grad, np.asarray(m)]).astype(np.uint8), "RGBA"), (40, py0))
    sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle([46, py0 + 14, W - 34, py1 + 14], 28, fill=(0, 0, 0, 150))
    cv.alpha_composite(sh.filter(ImageFilter.GaussianBlur(14)))
    cv.alpha_composite(band)
    d = ImageDraw.Draw(cv)
    d.rounded_rectangle([40, py0, W - 41, py1], 28, outline=GOLD + (255,), width=3)
    d.rounded_rectangle([52, py0 + 12, W - 53, py1 - 12], 22, outline=GOLD_D + (170,), width=1)
    for cx in (W // 2,):
        d.polygon([(cx, py0 - 12), (cx + 12, py0), (cx, py0 + 12), (cx - 12, py0)], fill=GOLD + (255,))
    y = py0 + 6
    hd = nast3d("الحمد للہ، تحقیقی مقالہ شائع ہو گیا", 70, (255, 255, 255), hl=GOLD)
    y = centre(cv, fit(hd, 960), y - 4) - 58
    # the Urdu title in a gold-edged ribbon
    t1 = nast3d("ایوفی کے شرعی معیارات میں عرف کی رعایت", 54, (255, 244, 222), depth=3)
    t1 = fit(t1, 900)
    rib = Image.new("RGBA", (t1.width + 60, t1.height - 76), (0, 0, 0, 0))
    ImageDraw.Draw(rib).rounded_rectangle([0, 0, rib.width - 1, rib.height - 1], 22, fill=(150, 30, 44, 235),
                                          outline=GOLD + (255,), width=2)
    ry = y + 6
    cv.alpha_composite(rib, ((W - rib.width) // 2, int(ry)))
    cv.alpha_composite(t1, ((W - t1.width) // 2, int(ry - 30)))
    y = ry + rib.height + 4
    t2 = nast3d("منتخب معیارات کا تجزیاتی و تطبیقی مطالعہ", 42, (240, 226, 196), depth=2)
    y = centre(cv, fit(t2, 900), y - 26) - 46
    f = R.font(R.CORM_IT, 26)
    for line in R.wrap_lines("Consideration of ‘Urf in AAOIFI Shari‘ah Standards: An Analytical and Applied Study of "
                             "Selected Standards", f, 880):
        tw = f.getlength(line)
        ImageDraw.Draw(cv).text(((W - tw) / 2, y), line, font=f, fill=(226, 214, 190))
        y += 31
    y += 4
    fa = R.font(R.CORMORANT, 30)
    au = "Zabeehullah Leghari   ·   Dr. Safia Bibi"
    tw = fa.getlength(au)
    ImageDraw.Draw(cv).text(((W - tw) / 2, y), au, font=fa, fill=GOLD)
    y += 46
    mk = lambda t: chip(t, R.POPPINS, 19, IVORY + (255,), (255, 255, 255, 22), GOLD_D + (210,))
    for row in ([mk("AL-ĪMĀN Research Journal"), mk("Vol. 3 · Issue 4 · Oct–Dec 2025")],
                [mk("HEC Recognized · Y"), mk("pp. 119–134"), mk("Open Access")]):
        tw = sum(c.width for c in row) + 12 * (len(row) - 1)
        x = (W - tw) // 2
        for c in row:
            cv.alpha_composite(c, (x, int(y)))
            x += c.width + 12
        y += 54
    print('panel text ends at', y)
    # outer ornamental frame
    d = ImageDraw.Draw(cv)
    d.rectangle([14, 14, W - 15, H - 15], outline=GOLD + (230,), width=2)
    d.rectangle([22, 22, W - 23, H - 23], outline=GOLD_D + (150,), width=1)
    for (cx, cy) in [(14, 14), (W - 15, 14), (14, H - 15), (W - 15, H - 15)]:
        d.polygon([(cx, cy - 10), (cx + 10, cy), (cx, cy + 10), (cx - 10, cy)], fill=GOLD + (255,))
    # footer
    d = ImageDraw.Draw(cv)
    d.rectangle([0, H - 70, W, H], fill=(4, 10, 20, 235))
    d.line([(0, H - 70), (W, H - 70)], fill=GOLD + (200,), width=2)
    nm = R.name_en(32, 0.14)
    cv.alpha_composite(nm, (W - 30 - nm.width, H - 35 - nm.height // 2))
    fd = R.font(R.POPPINS, 20)
    d.text((30, H - 48), "doi.org/10.63283/IRJ.03.04/65", font=fd, fill=(210, 220, 235))
    out = os.path.join(R.OUT, "paper_post_aliman.jpg")
    cv.convert("RGB").save(out, quality=94)
    print(out, y)
