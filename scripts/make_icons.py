"""Generate the TransitHub v0.2 'Sunrise Route' app icons.

Design: deep emerald tile, an amber Limpopo sunrise, and a cream road winding
toward it — the road ahead. Re-run after changing the mark:
    python scripts/make_icons.py
Outputs to frontend/public/icons/ + favicon.png.
"""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "frontend" / "public" / "icons"
OUT.mkdir(parents=True, exist_ok=True)

EMERALD_DARK = (8, 69, 51)
EMERALD_LIGHT = (16, 112, 82)
CREAM = (248, 245, 236)
AMBER = (244, 178, 63)
AMBER_LIGHT = (255, 205, 112)
DASH = (197, 128, 28)


def bezier(p0, p1, p2, p3, n=120):
    pts = []
    for i in range(n + 1):
        t = i / n
        x = (1 - t) ** 3 * p0[0] + 3 * (1 - t) ** 2 * t * p1[0] + 3 * (1 - t) * t ** 2 * p2[0] + t ** 3 * p3[0]
        y = (1 - t) ** 3 * p0[1] + 3 * (1 - t) ** 2 * t * p1[1] + 3 * (1 - t) * t ** 2 * p2[1] + t ** 3 * p3[1]
        pts.append((x, y))
    return pts


def render(size=512, rounded=True, maskable=False, pad_ratio=0.0, scale=1.0):
    ss = 3
    S = size * ss
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    pad = int(S * pad_ratio)

    # Vertical emerald gradient on a rounded (or full-bleed) tile.
    tile = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    td = ImageDraw.Draw(tile)
    for y in range(S):
        f = y / max(1, S - 1)
        c = tuple(int(EMERALD_LIGHT[i] * (1 - f) + EMERALD_DARK[i] * f) for i in range(3))
        td.line([(0, y), (S, y)], fill=c + (255,))
    if rounded and not maskable:
        mask = Image.new("L", (S, S), 0)
        ImageDraw.Draw(mask).rounded_rectangle([pad, pad, S - pad, S - pad], radius=int(S * 0.235), fill=255)
        img.paste(tile, (0, 0), mask)
    else:
        img = tile
    d = ImageDraw.Draw(img)

    def T(x, y):
        x = 32 + (x - 32) * scale
        y = 32 + (y - 32) * scale
        return ((x / 64) * S, (y / 64) * S)

    # Soft sunrise glow.
    glow = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    sx, sy = T(43.5, 20.5)
    for rad, alpha in [(17.0 * scale, 26), (13.0 * scale, 46), (10.0 * scale, 70)]:
        rr = rad / 64 * S
        gd.ellipse([sx - rr, sy - rr, sx + rr, sy + rr], fill=AMBER_LIGHT + (alpha,))
    glow = glow.filter(ImageFilter.GaussianBlur(S * 0.02))
    img = Image.alpha_composite(img, glow)
    d = ImageDraw.Draw(img)

    # The sun.
    sr = (8.6 * scale) / 64 * S
    d.ellipse([sx - sr, sy - sr, sx + sr, sy + sr], fill=AMBER)

    # The road: a cream ribbon, wide in the foreground, narrowing toward the sun.
    pts = bezier(T(13.5, 55.5), T(27.0, 51.0), T(20.0, 39.0), T(31.5, 33.5), 160)
    pts += bezier(T(31.5, 33.5), T(39.0, 30.0), T(43.5, 29.5), T(47.0, 27.0), 120)[1:]
    for i, (x, y) in enumerate(pts):
        t = i / (len(pts) - 1)
        w = (12.5 * (1 - t) + 4.8 * t) * scale / 64 * S
        d.ellipse([x - w / 2, y - w / 2, x + w / 2, y + w / 2], fill=CREAM)

    # Amber dashed centre line on the foreground stretch.
    n = 130
    for i in range(0, n, 2):
        x, y = pts[i]
        x2, y2 = pts[min(i + 1, n - 1)]
        t = i / (len(pts) - 1)
        w = max(1.2, (3.4 * (1 - t) + 1.0 * t)) * scale / 64 * S
        d.line([(x, y), (x2, y2)], fill=DASH, width=max(1, int(w)))

    # The starting stop: a small emerald/amber pin at the bottom-left.
    px, py = T(13.5, 55.5)
    rr = 3.1 * scale / 64 * S
    d.ellipse([px - rr, py - rr, px + rr, py + rr], fill=EMERALD_DARK)
    rr2 = 1.9 * scale / 64 * S
    d.ellipse([px - rr2, py - rr2, px + rr2, py + rr2], fill=AMBER)

    return img.resize((size, size), Image.LANCZOS)


if __name__ == "__main__":
    render(192).save(OUT / "icon-192.png")
    render(512).save(OUT / "icon-512.png")
    # iOS applies its own mask: full-bleed square, no transparency.
    render(180, rounded=False, maskable=True).save(OUT / "apple-touch-icon.png")
    # Maskable: full-bleed background, art scaled into the safe zone.
    render(512, maskable=True, scale=0.82).save(OUT / "maskable-512.png")
    render(64).save(ROOT / "frontend" / "public" / "favicon.png")
    print("icons written to", OUT)
