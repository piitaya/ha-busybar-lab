"""Build brand/ icons: mdi:flask-empty with red liquid on a dark rounded tile.

Usage: python scripts/build_brand.py
"""

from pathlib import Path
import sys

from PIL import Image, ImageDraw

COMPONENT = Path(__file__).parent.parent / "custom_components" / "busybar_lab"
sys.path.insert(0, str(COMPONENT))
import mdi_render  # noqa: E402

GLASS = (235, 235, 235, 255)
LIQUID = (255, 61, 46, 255)
GLYPH_SCALE = 0.72
LIQUID_FROM = 0.56


def icon(size: int, dark: bool) -> Image.Image:
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    body = (58, 58, 58, 255) if dark else (36, 36, 36, 255)
    ImageDraw.Draw(img).rounded_rectangle(
        [0, 0, size - 1, size - 1], radius=int(size * 0.2), fill=body
    )
    glyph = int(size * GLYPH_SCALE)
    mask = Image.new("L", (glyph, glyph))
    mask.putdata(mdi_render.coverage(mdi_render.icon_path("flask-empty"), glyph))
    fill = Image.new("RGBA", (glyph, glyph), GLASS)
    liquid = int(glyph * LIQUID_FROM)
    fill.paste(LIQUID, (0, liquid, glyph, glyph))
    offset = (size - glyph) // 2
    img.paste(fill, (offset, offset), mask)
    return img


for name, size, dark in (
    ("icon.png", 256, False),
    ("icon@2x.png", 512, False),
    ("dark_icon.png", 256, True),
    ("dark_icon@2x.png", 512, True),
):
    icon(size, dark).save(COMPONENT / "brand" / name, optimize=True)
