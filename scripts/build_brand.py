"""Build brand/ icons: a 16x16 LED matrix showing mdi:flask-empty, liquid in red.

Usage: python scripts/build_brand.py
"""

from pathlib import Path
import sys

from PIL import Image, ImageDraw

COMPONENT = Path(__file__).parent.parent / "custom_components" / "busybar_lab"
sys.path.insert(0, str(COMPONENT))
import mdi_render  # noqa: E402

N = 16
LIQUID_FROM = 9
GLYPH = mdi_render.coverage(mdi_render.icon_path("flask-empty"), N)


def icon(size: int, dark: bool) -> Image.Image:
    s = 4 * size
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    body = (58, 58, 58, 255) if dark else (36, 36, 36, 255)
    draw.rounded_rectangle([0, 0, s - 1, s - 1], radius=int(s * 0.2), fill=body)
    pad = s * 0.1
    step = (s - 2 * pad) / N
    radius = step * 0.38
    off = (78, 78, 78) if dark else (64, 64, 64)
    for y in range(N):
        on = (255, 61, 46) if y >= LIQUID_FROM else (225, 225, 225)
        for x in range(N):
            a = GLYPH[y * N + x] / 255
            color = tuple(int(off[i] + (on[i] - off[i]) * a) for i in range(3))
            cx, cy = pad + step * (x + 0.5), pad + step * (y + 0.5)
            draw.ellipse([cx - radius, cy - radius, cx + radius, cy + radius], fill=(*color, 255))
    return img.resize((size, size), Image.LANCZOS)


for name, size, dark in (
    ("icon.png", 256, False),
    ("icon@2x.png", 512, False),
    ("dark_icon.png", 256, True),
    ("dark_icon@2x.png", 512, True),
):
    icon(size, dark).save(COMPONENT / "brand" / name, optimize=True)
