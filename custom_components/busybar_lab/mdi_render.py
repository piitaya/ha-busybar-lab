"""Render Material Design Icons to small PNGs for the BUSY Bar.

MDI paths only use the M L H V C S Q T A Z commands on a 24x24 grid. The path
is flattened to polygons, filled with the nonzero rule on a supersampled grid,
then averaged down to the target size. Pillow is only used to encode the PNG.
"""

from collections.abc import Iterator
from functools import cache
import gzip
from io import BytesIO
from itertools import pairwise
import json
import math
from pathlib import Path
import re

from PIL import Image

GRID = 24
SUPERSAMPLE = 8
CURVE_STEPS = 12

_DATA = Path(__file__).with_name("mdi_paths.json.gz")
_TOKEN = re.compile(r"[MmLlHhVvCcSsQqTtAaZz]|[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?")

type Point = tuple[float, float]


@cache
def _catalogue() -> dict[str, str]:
    """Load the icon paths. Blocking: call from an executor."""
    return json.loads(gzip.decompress(_DATA.read_bytes()))["paths"]


def mdi_version() -> str:
    """Return the MDI version the paths come from."""
    return json.loads(gzip.decompress(_DATA.read_bytes()))["version"]


def icon_path(icon: str) -> str:
    """Return the SVG path of `mdi:name` or `name`."""
    name = icon.removeprefix("mdi:")
    try:
        return _catalogue()[name]
    except KeyError:
        raise KeyError(f"Unknown MDI icon {icon!r}") from None


def _tokens(path: str) -> Iterator[str]:
    yield from _TOKEN.findall(path)


def _arc(
    start: Point,
    rx: float,
    ry: float,
    phi_deg: float,
    large: bool,
    sweep: bool,
    end: Point,
) -> list[Point]:
    """Flatten an SVG elliptical arc (endpoint form) to points, start excluded."""
    x1, y1 = start
    x2, y2 = end
    if rx == 0 or ry == 0 or start == end:
        return [end]
    rx, ry = abs(rx), abs(ry)
    phi = math.radians(phi_deg)
    cos_p, sin_p = math.cos(phi), math.sin(phi)
    dx, dy = (x1 - x2) / 2, (y1 - y2) / 2
    x1p = cos_p * dx + sin_p * dy
    y1p = -sin_p * dx + cos_p * dy
    scale = (x1p / rx) ** 2 + (y1p / ry) ** 2
    if scale > 1:
        rx, ry = rx * math.sqrt(scale), ry * math.sqrt(scale)
    num = rx * rx * ry * ry - rx * rx * y1p * y1p - ry * ry * x1p * x1p
    den = rx * rx * y1p * y1p + ry * ry * x1p * x1p
    coef = math.sqrt(max(0.0, num / den)) if den else 0.0
    if large == sweep:
        coef = -coef
    cxp = coef * rx * y1p / ry
    cyp = -coef * ry * x1p / rx
    cx = cos_p * cxp - sin_p * cyp + (x1 + x2) / 2
    cy = sin_p * cxp + cos_p * cyp + (y1 + y2) / 2

    def angle(ux: float, uy: float, vx: float, vy: float) -> float:
        return math.atan2(ux * vy - uy * vx, ux * vx + uy * vy)

    theta = angle(1, 0, (x1p - cxp) / rx, (y1p - cyp) / ry)
    delta = angle(
        (x1p - cxp) / rx, (y1p - cyp) / ry, (-x1p - cxp) / rx, (-y1p - cyp) / ry
    )
    if not sweep and delta > 0:
        delta -= 2 * math.pi
    elif sweep and delta < 0:
        delta += 2 * math.pi
    steps = max(4, int(abs(delta) / (math.pi / 16)))
    points = []
    for i in range(1, steps + 1):
        t = theta + delta * i / steps
        ex, ey = rx * math.cos(t), ry * math.sin(t)
        points.append((cos_p * ex - sin_p * ey + cx, sin_p * ex + cos_p * ey + cy))
    points[-1] = end
    return points


def _cubic(p0: Point, p1: Point, p2: Point, p3: Point) -> list[Point]:
    out = []
    for i in range(1, CURVE_STEPS + 1):
        t = i / CURVE_STEPS
        u = 1 - t
        out.append(
            (
                u**3 * p0[0]
                + 3 * u * u * t * p1[0]
                + 3 * u * t * t * p2[0]
                + t**3 * p3[0],
                u**3 * p0[1]
                + 3 * u * u * t * p1[1]
                + 3 * u * t * t * p2[1]
                + t**3 * p3[1],
            )
        )
    return out


def _quad(p0: Point, p1: Point, p2: Point) -> list[Point]:
    out = []
    for i in range(1, CURVE_STEPS + 1):
        t = i / CURVE_STEPS
        u = 1 - t
        out.append(
            (
                u * u * p0[0] + 2 * u * t * p1[0] + t * t * p2[0],
                u * u * p0[1] + 2 * u * t * p1[1] + t * t * p2[1],
            )
        )
    return out


def flatten(path: str) -> list[list[Point]]:
    """Turn an SVG path into closed polygons."""
    tokens = list(_tokens(path))
    polygons: list[list[Point]] = []
    current: list[Point] = []
    pos: Point = (0.0, 0.0)
    start: Point = (0.0, 0.0)
    last_ctrl: Point | None = None
    last_cmd = ""
    cmd = ""
    i = 0

    def num() -> float:
        nonlocal i
        value = float(tokens[i])
        i += 1
        return value

    def flag() -> bool:
        # A flag is a single 0 or 1 and may be glued to what follows
        # ("a1 1 0 01.5 2" means large=0, sweep=1, x=.5).
        nonlocal i
        token = tokens[i]
        if len(token) > 1:
            tokens[i] = token[1:]
        else:
            i += 1
        return token[0] == "1"

    def close() -> None:
        nonlocal current
        if len(current) > 2:
            polygons.append(current)
        current = []

    while i < len(tokens):
        if tokens[i].isalpha():
            cmd = tokens[i]
            i += 1
            if cmd in "Zz":
                close()
                pos = start
                last_ctrl, last_cmd = None, cmd
                continue
        rel = cmd.islower()
        ox, oy = pos if rel else (0.0, 0.0)
        c = cmd.upper()
        if c == "M":
            close()
            pos = (ox + num(), oy + num())
            start = pos
            current = [pos]
            cmd = "l" if rel else "L"  # Extra pairs after M are line-to.
            last_ctrl = None
        elif c == "L":
            pos = (ox + num(), oy + num())
            current.append(pos)
            last_ctrl = None
        elif c == "H":
            pos = ((pos[0] if rel else 0.0) + num(), pos[1])
            current.append(pos)
            last_ctrl = None
        elif c == "V":
            pos = (pos[0], (pos[1] if rel else 0.0) + num())
            current.append(pos)
            last_ctrl = None
        elif c in "CS":
            if c == "C":
                c1 = (ox + num(), oy + num())
            elif last_ctrl and last_cmd.upper() in "CS":
                c1 = (2 * pos[0] - last_ctrl[0], 2 * pos[1] - last_ctrl[1])
            else:
                c1 = pos
            c2 = (ox + num(), oy + num())
            end = (ox + num(), oy + num())
            current.extend(_cubic(pos, c1, c2, end))
            pos, last_ctrl = end, c2
        elif c in "QT":
            if c == "Q":
                c1 = (ox + num(), oy + num())
            elif last_ctrl and last_cmd.upper() in "QT":
                c1 = (2 * pos[0] - last_ctrl[0], 2 * pos[1] - last_ctrl[1])
            else:
                c1 = pos
            end = (ox + num(), oy + num())
            current.extend(_quad(pos, c1, end))
            pos, last_ctrl = end, c1
        elif c == "A":
            rx, ry, rot = num(), num(), num()
            large, sweep = flag(), flag()
            end = (ox + num(), oy + num())
            current.extend(_arc(pos, rx, ry, rot, large, sweep, end))
            pos, last_ctrl = end, None
        else:
            raise ValueError(f"Unsupported path command {cmd!r}")
        last_cmd = cmd
    close()
    return polygons


def coverage(path: str, size: int) -> list[int]:
    """Return size*size alpha values (0-255), nonzero fill, antialiased."""
    hi = size * SUPERSAMPLE
    scale = hi / GRID
    edges: list[tuple[float, float, float, float, int]] = []
    for poly in flatten(path):
        pts = [(x * scale, y * scale) for x, y in poly]
        for (x0, y0), (x1, y1) in zip(pts, pts[1:] + pts[:1], strict=True):
            if y0 == y1:
                continue
            winding = 1 if y1 > y0 else -1
            if y0 > y1:
                x0, y0, x1, y1 = x1, y1, x0, y0
            edges.append((x0, y0, x1, y1, winding))

    acc = [0] * (size * size)
    for row in range(hi):
        y = row + 0.5
        hits = []
        for x0, y0, x1, y1, winding in edges:
            if y0 <= y < y1:
                hits.append((x0 + (y - y0) * (x1 - x0) / (y1 - y0), winding))
        if not hits:
            continue
        hits.sort()
        total = 0
        out_y = row // SUPERSAMPLE
        for (xa, w), (xb, _) in pairwise(hits):
            total += w
            if total == 0:
                continue
            first = max(0, math.ceil(xa - 0.5))
            last = min(hi - 1, math.ceil(xb - 0.5) - 1)
            for col in range(first, last + 1):
                acc[out_y * size + col // SUPERSAMPLE] += 1
    full = SUPERSAMPLE * SUPERSAMPLE
    return [min(255, round(v * 255 / full)) for v in acc]


def render_png(
    icon: str,
    color: tuple[int, int, int],
    *,
    size: int = 16,
    mode: str = "alpha",
) -> bytes:
    """Render an icon to PNG bytes. Blocking: call from an executor.

    `alpha`: solid color, edges in the alpha channel.
    `blend`: color mixed with black, fully opaque (for firmware that ignores alpha).
    """
    alpha = coverage(icon_path(icon), size)
    r, g, b = color
    if mode == "blend":
        pixels = [(r * a // 255, g * a // 255, b * a // 255, 255) for a in alpha]
    else:
        pixels = [(r, g, b, a) for a in alpha]
    image = Image.new("RGBA", (size, size))
    image.putdata(pixels)
    buffer = BytesIO()
    image.save(buffer, format="PNG", optimize=True)
    return buffer.getvalue()
