"""Publication announcement card (1080x1350) for Facebook / Instagram in the brand navy and gold.

  python3 brand/make_paper_card.py  -> videos/edited/paper_urf_aaoifi.jpg
"""
import math
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import make_reel as R  # noqa: E402

W, H = 1080, 1350
GOLD_HI = (232, 200, 140)


def bg():
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    k = np.clip(1 - np.sqrt((xx - W / 2) ** 2 + ((yy - 560) * 0.9) ** 2) / 950, 0, 1)[..., None] ** 1.3
    rgb = np.array((6, 16, 32), np.float32) * (1 - k) + np.array((22, 52, 92), np.float32) * k
    im = Image.fromarray(rgb.astype(np.uint8)).convert("RGBA")
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    step = 120
    for y in range(-step, H + step, step):
        for x in range(-step, W + step, step):
            cx, cy = x + (y // step % 2) * step / 2, y
            for a0 in (0, 45):
                pts = [(cx + 34 * math.cos(math.radians(a0 + i * 90)), cy + 34 * math.sin(math.radians(a0 + i * 90)))
                       for i in range(4)]
                d.polygon(pts, outline=(176, 141, 87, 22))
    im.alpha_composite(ov)
    d = ImageDraw.Draw(im)
    d.rectangle([28, 28, W - 28, H - 28], outline=GOLD_HI + (255,), width=3)
    d.rectangle([40, 40, W - 40, H - 40], outline=(176, 141, 87, 150), width=1)
    return im


def centre(cv, im, y):
    cv.alpha_composite(im, ((W - im.width) // 2, y))
    return y + im.height


def fit(im, maxw):
    if im.width > maxw:
        im = im.resize((maxw, int(im.height * maxw / im.width)), Image.LANCZOS)
    return im


def text_en(txt, path, size, fill, maxw=900, gap=1.25):
    f = R.font(path, size)
    lines = R.wrap_lines(txt, f, maxw)
    lh = int(size * gap)
    w = int(max(f.getlength(l) for l in lines)) + 20
    im = Image.new("RGBA", (w, lh * len(lines) + 20), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    for i, l in enumerate(lines):
        d.text(((w - f.getlength(l)) / 2, 6 + i * lh), l, font=f, fill=fill)
    return im


if __name__ == "__main__":
    cv = bg()
    lg = Image.open(R.LOGO).convert("RGBA")
    lg.thumbnail((120, 120), Image.LANCZOS)
    cv.alpha_composite(lg, ((W - lg.width) // 2, 52))
    y = 175
    y = centre(cv, R.gold_text("الحمد للہ", 80, R.NASTALIQ), y - 40) - 80
    y = centre(cv, R.bold_word("تحقیقی مقالہ شائع ہو گیا", 64, (255, 255, 255)), y) - 10
    d = ImageDraw.Draw(cv)
    d.line([(W / 2 - 200, y), (W / 2 + 200, y)], fill=GOLD_HI, width=2)
    d.polygon([(W / 2, y - 7), (W / 2 + 7, y), (W / 2, y + 7), (W / 2 - 7, y)], fill=GOLD_HI)
    y += 30
    ur1 = fit(R.gold_text("ایوفی کے شرعی معیارات میں عرف کی رعایت", 66, R.NASTALIQ,
                          grad=((255, 244, 214), (226, 182, 104))), 960)
    y = centre(cv, ur1, y - 30) - 60
    ur2 = fit(R.plain_text("منتخب معیارات کا تجزیاتی و اطلاقی مطالعہ", 50, (240, 230, 210)), 940)
    y = centre(cv, ur2, y) + 10
    en = text_en("Consideration of 'Urf in AAOIFI Shari'ah Standards: An Analytical and Applied Study of "
                 "Selected Standards", R.CORM_IT, 40, (232, 222, 200), maxw=880)
    y = centre(cv, en, y) + 20
    # journal panel
    px0, px1, py0 = 110, W - 110, y
    lines = [("AL-IMAN Research Journal", R.CORMORANT, 46, GOLD_HI),
             ("Vol. 3 · Issue 4 · October–December 2025", R.POPPINS, 30, (240, 236, 228)),
             ("HEC Recognized · Y Category · Urdu", R.POPPINS, 30, (240, 236, 228))]
    imgs = [text_en(t, p, s, c, maxw=820, gap=1.1) for t, p, s, c in lines]
    ph = sum(i.height for i in imgs) + 50
    d.rounded_rectangle([px0, py0, px1, py0 + ph], 26, fill=(8, 22, 44, 220), outline=GOLD_HI + (200,), width=2)
    yy = py0 + 22
    for im in imgs:
        yy = centre(cv, im, yy)
    y = py0 + ph + 34
    doi = text_en("DOI: 10.63283/10.63283/IRJ.03.04/65", R.POPPINS, 28, (210, 220, 235), maxw=900)
    y = centre(cv, doi, y) + 24
    nm = R.name_en(46, 0.14)
    centre(cv, nm, max(y, H - 140))
    print("bottom y", y, "name at", max(y, H - 140))
    out = os.path.join(R.OUT, "paper_urf_aaoifi.jpg")
    cv.convert("RGB").save(out, quality=94)
    print(out)
