"""Generate TransitHub PWA icons (PNG) from the brand mark. Run once; outputs to frontend/public/icons."""
from pathlib import Path
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "frontend" / "public" / "icons"
OUT.mkdir(parents=True, exist_ok=True)

GREEN = (14, 107, 79, 255)
CREAM = (244, 241, 233, 255)
AMBER = (244, 178, 63, 255)
INK = (19, 35, 29, 255)


def bezier(p0, p1, p2, p3, n=80):
    pts = []
    for i in range(n + 1):
        t = i / n
        x = (1 - t) ** 3 * p0[0] + 3 * (1 - t) ** 2 * t * p1[0] + 3 * (1 - t) * t ** 2 * p2[0] + t ** 3 * p3[0]
        y = (1 - t) ** 3 * p0[1] + 3 * (1 - t) ** 2 * t * p1[1] + 3 * (1 - t) * t ** 2 * p2[1] + t ** 3 * p3[1]
        pts.append((x, y))
    return pts


def render(size: int, rounded: bool = True, padding_ratio: float = 0.0, bg=GREEN):
    ss = 4  # supersample
    S = size * ss
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    radius = int(S * 0.23) if rounded else 0
    if padding_ratio:
        pad = int(S * padding_ratio)
        d.rounded_rectangle([pad, pad, S - pad, S - pad], radius=int((S - 2 * pad) * 0.23), fill=bg)
    else:
        d.rounded_rectangle([0, 0, S, S], radius=radius, fill=bg)

    # Layout in a 64-unit design space scaled to the tile.
    def T(x, y):
        return (x / 64 * S, y / 64 * S)

    # route curve: three stops connected by a sweeping line
    pts = bezier(T(17, 45), T(29, 46), T(23, 27), T(33, 27), 80) + bezier(T(33, 27), T(43, 27), T(41, 15), T(48, 17), 80)[1:]
    w = max(2, int(S * 0.075))
    d.line(pts, fill=CREAM, width=w, joint="curve")
    for (cx, cy, r, col) in [(17, 45, 4.2, INK), (33, 27, 4.2, CREAM), (48, 17, 5.6, AMBER)]:
        x, y = T(cx, cy)
        rr = r / 64 * S
        if col == INK:
            d.ellipse([x - rr - w * 0.65, y - rr - w * 0.65, x + rr + w * 0.65, y + rr + w * 0.65], fill=CREAM)
            d.ellipse([x - rr, y - rr, x + rr, y + rr], fill=GREEN)
        elif col == CREAM:
            d.ellipse([x - rr, y - rr, x + rr, y + rr], fill=GREEN)
            d.ellipse([x - rr + w * 0.55, y - rr + w * 0.55, x + rr - w * 0.55, y + rr - w * 0.55], fill=CREAM)
        else:
            d.ellipse([x - rr - w * 0.5, y - rr - w * 0.5, x + rr + w * 0.5, y + rr + w * 0.5], fill=INK)
            d.ellipse([x - rr, y - rr, x + rr, y + rr], fill=AMBER)
    return img.resize((size, size), Image.LANCZOS)


for size in (192, 512):
    render(size).save(OUT / f"icon-{size}.png")
render(180, rounded=False).save(OUT / "apple-touch-icon.png")
render(512, rounded=True, padding_ratio=0.08).save(OUT / "maskable-512.png")
# favicon (browser tabs): small rounded tile
render(64).save(ROOT / "frontend" / "public" / "favicon.png")
print("icons written to", OUT)
