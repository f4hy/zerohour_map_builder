"""Top-down PNG of a map: textures by dominant colour, hillshade, markers."""
import re

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from .analyze import OBJECTS, SUPPLY, TECH, bridges, buildings, passable, water_mask
from .build import KNOWN
from .mapfile import CELL

COLORS = [  # fallback for textures without a learned colour; first match wins
    ("snow|ice", (226, 232, 238)), ("cliff.*snow", (190, 194, 200)), ("cliff", (112, 98, 84)),
    ("grass|moss", (98, 120, 62)), ("sand", (196, 170, 122)), ("dirt|mud", (134, 106, 76)),
    ("asphalt|parking|road", (78, 78, 80)), ("cobble|concrete|tile|brick|sidewalk|cement", (150, 146, 138)),
    ("rock|gravel", (128, 120, 110)), ("wood", (120, 88, 56)), ("", (150, 140, 120))]
TEAM = [(66, 135, 245), (235, 70, 60)]


def tex_color(name):
    known = KNOWN["textures"].get(name, {}).get("color")
    if known:
        return known
    base = next(c for p, c in COLORS if re.search(p, name.lower()))
    j = (sum(map(ord, name)) * 37 % 21) - 10          # tell similar classes apart
    return tuple(int(np.clip(v + j, 0, 255)) for v in base)


def terrain_rgb(m):
    lut = np.zeros((4096, 3))
    for t in m.tex:
        lut[t.first:t.first + t.count] = tex_color(t.name)
    rgb = lut[np.clip(m.tile.astype(int) >> 2, 0, 4095)]
    z = m.height.astype(float)
    gy, gx = np.gradient(z)
    shade = np.clip(1 + (gx - gy) * -0.07, 0.45, 1.45) * (0.82 + 0.36 * z / max(z.max(), 1))
    rgb = rgb * shade[..., None]
    w = water_mask(m)
    rgb[w] = rgb[w] * 0.25 + np.array([40, 84, 120]) * 0.75
    return np.clip(rgb, 0, 255).astype("u1")


def render(m, scale=3, markers=True, teams=None, blocked=False):
    rgb = terrain_rgb(m)
    if blocked:
        rgb[~passable(m)] = rgb[~passable(m)] // 3 + np.array([110, 0, 0], "u1")
    b, (bx, by) = m.border, m.bounds[0]
    rgb = rgb[b:b + by, b:b + bx]
    img = Image.fromarray(rgb[::-1]).resize((rgb.shape[1] * scale, rgb.shape[0] * scale), Image.BICUBIC)
    d = ImageDraw.Draw(img)
    H = img.height
    P = lambda x, y: (x / CELL * scale, H - y / CELL * scale)
    road = None
    for o in m.objects:
        if o.flags & 2: road = o
        elif o.flags & 4 and road:
            d.line([P(road.x, road.y), P(o.x, o.y)], fill=(92, 84, 76), width=2 * scale); road = None
    for a, c in bridges(m):
        d.line([P(a.x, a.y), P(c.x, c.y)], fill=(210, 200, 180), width=4 * scale)
    for o, a, b in buildings(m):
        if o.name in SUPPLY or o.name in TECH:
            continue
        c, s = np.cos(o.angle), np.sin(o.angle)
        d.polygon([P(o.x + u * a * c - v * b * s, o.y + u * a * s + v * b * c) for u, v in ((-1, -1), (1, -1), (1, 1), (-1, 1))],
                  fill=(176, 92, 70) if "garrison" in OBJECTS[o.name] else (120, 124, 132), outline=(30, 26, 24))
    def dot(o, r, col, box=False):
        x, y = P(o.x, o.y)
        (d.rectangle if box else d.ellipse)([x - r, y - r, x + r, y + r], fill=col, outline=(0, 0, 0))
    for o in m.objects:
        if o.name.startswith(("Tree", "ArborVitae")): dot(o, scale * .8, (44, 74, 34))
        elif o.name.startswith(("Rock", "Boulder")): dot(o, scale * .8, (90, 86, 80))
    if not markers:
        return img
    font = ImageFont.load_default(6 * scale)
    for o in m.objects:
        if o.name in SUPPLY: dot(o, scale * (3 if SUPPLY[o.name] >= 11250 else 1.5), (60, 220, 90), True)
        elif o.name in TECH: dot(o, scale * 2.6, (250, 200, 40) if "Oil" in o.name else (200, 110, 240), True)
    for n, (x, y) in m.starts().items():
        x, y = P(x, y)
        t = TEAM[1] if teams and n in teams[1] else TEAM[0]
        r = 5 * scale
        d.ellipse([x - r, y - r, x + r, y + r], fill=t, outline=(255, 255, 255), width=2)
        d.text((x, y), str(n), fill=(255, 255, 255), font=font, anchor="mm")
    return img
