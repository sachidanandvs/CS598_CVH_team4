"""Plan v5, RAVEN: fixed-geometry views of a panel (no model, no pixel reading). Every function only crops, masks with
a fixed shape, enlarges, or draws a fixed reference; none of them depends on what is in the panel.

A "sub-panel" is a 224 x 224 image with one component of the layout in its centre:
  single      the whole panel
  up_down     top / bottom: the square of half the panel side round the centre of the upper / lower half
  left_right  left / right: the same for the left / right half
  in_center   outer: the whole panel with the disc of radius 18 % of the side round the centre erased (the inner shape
              never reaches that far), so that one hollow shape is left
              inner: that same disc (everything outside it erased), cropped to the square of 36 % of the side
A white frame of FRAME x the side is painted over the edge of a sub-panel (grid lines, layout dividers).
Size levels found on development panels with the diagnostic measuring tool (circumradius / sub-panel side), for reference:
  single 0.16 0.235 0.305 0.385 0.46 | up_down, left_right 0.17 0.24 0.32 0.40 0.47 | in_center outer 0.385 0.46, inner 0.15 0.22 0.29 0.36 0.44
"""
from PIL import Image, ImageDraw

SIDE = 224
FRAME = {("single", "shape"): 0.03, ("up_down", "top"): 0.05, ("up_down", "bottom"): 0.05, ("left_right", "left"): 0.05, ("left_right", "right"): 0.05,
         ("in_center", "outer"): 0.03, ("in_center", "inner"): 0.0}
BOX = {("single", "shape"): (0, 0, 1, 1),
       ("up_down", "top"): (0.25, 0.0, 0.75, 0.5), ("up_down", "bottom"): (0.25, 0.5, 0.75, 1.0),
       ("left_right", "left"): (0.0, 0.25, 0.5, 0.75), ("left_right", "right"): (0.5, 0.25, 1.0, 0.75)}
COMPONENTS = {"single": ["shape"], "up_down": ["top", "bottom"], "left_right": ["left", "right"], "in_center": ["outer", "inner"]}
INNER_R = 0.18


def sub_panel(im, layout, comp):
    im = im.convert("RGB"); W, H = im.size
    box = BOX.get((layout, comp), (0, 0, 1, 1))
    if layout == "in_center":
        mask = Image.new("L", (W, H), 0); r = INNER_R * W
        ImageDraw.Draw(mask).ellipse((W / 2 - r, H / 2 - r, W / 2 + r, H / 2 + r), fill=255)
        white = Image.new("RGB", (W, H), "white")
        if comp == "inner":
            im = Image.composite(im, white, mask); box = (0.5 - INNER_R, 0.5 - INNER_R, 0.5 + INNER_R, 0.5 + INNER_R)
        else:
            im = Image.composite(white, im, mask)
    sub = im.crop((round(box[0] * W), round(box[1] * H), round(box[2] * W), round(box[3] * H))).resize((SIDE, SIDE), Image.BICUBIC)
    f = round(FRAME[(layout, comp)] * SIDE)
    if f:
        d = ImageDraw.Draw(sub)
        for b in ((0, 0, SIDE, f), (0, SIDE - f, SIDE, SIDE), (0, 0, f, SIDE), (SIDE - f, 0, SIDE, SIDE)):
            d.rectangle(b, fill=(255, 255, 255))
    return sub


def _big(sub, s):
    return sub.resize((sub.width * s, sub.height * s), Image.BICUBIC)


def ring_erased(sub, r, s, red):
    """Everything inside the ring of radius r (x the sub-panel side) is erased (white, or a solid red disc)."""
    big = _big(sub, s); d = ImageDraw.Draw(big); c, rr = big.width / 2, r * big.width
    d.ellipse((c - rr, c - rr, c + rr, c + rr), fill=(230, 0, 0) if red else (255, 255, 255), outline=(230, 0, 0), width=3)
    return big


def ring_drawn(sub, r, s=3):
    big = _big(sub, s); d = ImageDraw.Draw(big); c, rr = big.width / 2, r * big.width
    d.ellipse((c - rr, c - rr, c + rr, c + rr), outline=(230, 0, 0), width=4)
    return big


def centre_patch(sub, half=0.05):
    w, h = sub.size
    return sub.crop((round((.5 - half) * w), round((.5 - half) * h), round((.5 + half) * w), round((.5 + half) * h))).resize((240, 240), Image.NEAREST)


def beside_grey(patch, g, patch_first=True):
    im = Image.new("RGB", (480, 240)); ref = Image.new("RGB", (240, 240), (g, g, g))
    im.paste(patch if patch_first else ref, (0, 0)); im.paste(ref if patch_first else patch, (240, 0))
    return im


import math as _m
_START = {"triangle": -90, "square": -45, "pentagon": -90, "hexagon": -90}
_N = {"triangle": 3, "square": 4, "pentagon": 5, "hexagon": 6}


def ref_shape(sub, r, typ, s=3):
    """A thin red outline of the SAME shape type (regular polygon with circumradius r x the side, RAVEN's orientation;
    a circle for circles) drawn on top of the sub-panel, round its centre."""
    if typ not in _N:
        return ring_drawn(sub, r, s)
    big = _big(sub, s); d = ImageDraw.Draw(big); c, rr = big.width / 2, r * big.width
    pts = [(c + rr * _m.cos(_m.radians(_START[typ] + 360 * i / _N[typ])), c + rr * _m.sin(_m.radians(_START[typ] + 360 * i / _N[typ]))) for i in range(_N[typ])]
    d.line(pts + [pts[0]], fill=(230, 0, 0), width=4)
    return big
