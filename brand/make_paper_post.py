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
    pg = mock(page.convert("RGB"), 440, -7)
    cvr = mock(cover.convert("RGB"), 470, 5)
    cv.alpha_composite(pg, (int(W * 0.48), 92))
    cv.alpha_composite(cvr, (int(W * 0.10), 80))
    # text block
    y = 640
    hd = R.gold_text("الحمد للہ! تحقیقی مقالہ شائع ہو گیا", 50, R.NASTALIQ, grad=((255, 244, 214), (226, 182, 104)))
    y = centre(cv, fit(hd, 1000), y - 30) - 14
    d = ImageDraw.Draw(cv)
    d.line([(W / 2 - 180, y), (W / 2 + 180, y)], fill=GOLD, width=2)
    d.polygon([(W / 2, y - 6), (W / 2 + 6, y), (W / 2, y + 6), (W / 2 - 6, y)], fill=GOLD)
    y += 4
    ur = R.bold_word("ایوفی کے شرعی معیارات میں عرف کی رعایت", 48, IVORY)
    y = centre(cv, fit(ur, 1000), y - 22) - 40
    ur2 = R.plain_text("منتخب معیارات کا تجزیاتی و تطبیقی مطالعہ", 38, (236, 224, 200))
    y = centre(cv, fit(ur2, 980), y - 20) - 22
    f = R.font(R.CORM_IT, 29)
    for line in R.wrap_lines("Consideration of ‘Urf in AAOIFI Shari‘ah Standards: An Analytical and Applied Study of "
                             "Selected Standards", f, 900):
        tw = f.getlength(line)
        ImageDraw.Draw(cv).text(((W - tw) / 2, y), line, font=f, fill=(226, 214, 190))
        y += 36
    y += 8
    fa = R.font(R.CORMORANT, 32)
    au = "Zabeehullah Leghari   ·   Dr. Safia Bibi"
    tw = fa.getlength(au)
    ImageDraw.Draw(cv).text(((W - tw) / 2, y), au, font=fa, fill=GOLD)
    y += 54
    # facts row
    chips = [chip("AL-ĪMĀN Research Journal", R.POPPINS, 22, IVORY + (255,), (255, 255, 255, 24), GOLD_D + (200,)),
             chip("Vol. 3 · Issue 4 · Oct–Dec 2025", R.POPPINS, 22, IVORY + (255,), (255, 255, 255, 24), GOLD_D + (200,))]
    chips2 = [chip("HEC Recognized · Y", R.POPPINS, 22, IVORY + (255,), (255, 255, 255, 24), GOLD_D + (200,)),
              chip("pp. 119–134", R.POPPINS, 22, IVORY + (255,), (255, 255, 255, 24), GOLD_D + (200,)),
              chip("Urdu", R.POPPINS, 22, IVORY + (255,), (255, 255, 255, 24), GOLD_D + (200,))]
    for row in (chips, chips2):
        tw = sum(c.width for c in row) + 14 * (len(row) - 1)
        x = (W - tw) // 2
        for c in row:
            cv.alpha_composite(c, (x, int(y)))
            x += c.width + 14
        y += 62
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
