"""Measure RAVEN-style panels with classical image processing (no model).

A panel is a 224x224 grayscale image (white background, shapes with black outlines,
filled with one of RAVEN's grey levels). Returns one dict per shape:
    type    : 1 triangle, 2 square, 3 pentagon, 4 hexagon, 5 circle (RAVEN's order)
    corners : corner count found on the outline (diagnostic)
    size    : circumradius / panel side, continuous
    color   : interior grey level index 0 (white) .. 9 (black), RAVEN's 10 levels
    cx, cy  : centroid in panel units (0..1)
"""
from __future__ import annotations

import numpy as np
from PIL import Image
from scipy import ndimage as ndi
from scipy.optimize import minimize
from scipy.signal import find_peaks
from skimage import measure

# RAVEN colour values, index 0 = white ... 9 = black
COLOR_VALUES = np.array([255, 224, 196, 168, 140, 112, 84, 56, 28, 0], dtype=np.float32)
TYPE_NAMES = {1: "triangle", 2: "square", 3: "pentagon", 4: "hexagon", 5: "circle"}


def load_gray(path) -> np.ndarray:
    return np.asarray(Image.open(path).convert("L"), dtype=np.float32)


def _boundary(mask: np.ndarray) -> np.ndarray:
    padded = np.pad(mask, 2).astype(float)
    c = max(measure.find_contours(padded, 0.5), key=len)
    return c - 2                                          # (row, col) points


def _min_enclosing_circle(pts: np.ndarray) -> tuple[np.ndarray, float]:
    """Circumcentre and radius: minimise the max distance (shapes are convex)."""
    f = lambda c: np.sqrt(((pts - c) ** 2).sum(1)).max()
    c0 = (pts.min(0) + pts.max(0)) / 2
    res = minimize(f, c0, method="Nelder-Mead", options={"xatol": 0.05, "fatol": 0.01})
    return res.x, float(res.fun)


def _type_and_radius(mask: np.ndarray) -> tuple[int, float, int]:
    """Corner count from peaks of the radial profile around the circumcentre."""
    pts = _boundary(mask)
    centre, R = _min_enclosing_circle(pts)
    d = pts - centre
    ang = (np.degrees(np.arctan2(d[:, 0], d[:, 1])) + 360) % 360
    dist = np.sqrt((d ** 2).sum(1))
    prof = np.zeros(360)
    np.maximum.at(prof, ang.astype(int) % 360, dist)
    for i in range(360):                                  # fill empty bins
        if prof[i] == 0:
            prof[i] = prof[i - 1]
    k = np.ones(7) / 7
    sm = np.convolve(np.r_[prof[-3:], prof, prof[:3]], k, mode="same")[3:-3]
    ext = np.r_[sm, sm, sm]
    peaks, _ = find_peaks(ext, prominence=0.05 * R, distance=25)
    n = int(((peaks >= 360) & (peaks < 720)).sum())
    rel_var = (sm.max() - sm.min()) / max(R, 1e-6)
    if rel_var < 0.06 or n > 6:
        t = 5
    else:
        t = {3: 1, 4: 2, 5: 3, 6: 4}.get(n, 1)
    return t, R, n


def shapes(path, min_area: int = 30, grid_k: int = 1) -> list[dict]:
    """grid_k > 1: RAVEN grid layout; each slot is segmented on its own so touching
    shapes in neighbouring slots do not merge."""
    g = load_gray(path)
    H, W = g.shape
    ink = g < 245                                        # outline + any non-white fill
    # the masked answer cell leaks a 1-px faint line into its neighbours' outer edge
    ink[0, :] = ink[-1, :] = False
    ink[:, 0] = ink[:, -1] = False
    if grid_k > 1:                                       # cut the ink along slot boundaries
        for j in range(1, grid_k):
            ink[int(j * H / grid_k), :] = False
            ink[:, int(j * W / grid_k)] = False
    filled = ndi.binary_fill_holes(ink)
    lab = measure.label(filled, connectivity=1 if grid_k > 1 else 2)
    out = []
    for rp in measure.regionprops(lab):
        if rp.area < min_area:
            continue
        m = lab == rp.label
        # colour from the shape's core (far from the outline), robust for small shapes
        dist = ndi.distance_transform_edt(m)
        core = dist >= max(2.0, 0.5 * dist.max())
        vals = g[core] if core.sum() >= 3 else g[m]
        level = float(np.median(vals))
        color = int(np.argmin(np.abs(COLOR_VALUES - level)))
        ys, xs = np.nonzero(m)
        t_corner, rad, n_peaks = _type_and_radius(m[rp.slice])
        # type from fill ratio area / (pi R^2): rotation- and scale-invariant
        fill = rp.area / (np.pi * rad * rad)
        if fill > 0.87:
            t = 5
        elif fill < 0.58:
            t = 1
        elif fill < 0.735:
            t = 2
        elif n_peaks in (5, 6):
            t = {5: 3, 6: 4}[n_peaks]
        else:
            t = 3 if fill < 0.795 else 4
        out.append({
            "type": t, "corners": n_peaks,
            "size": float(rad / W),
            "area": float(rp.area / (H * W)),
            "color": color, "gray": level,
            "cx": float(xs.mean() / W), "cy": float(ys.mean() / H),
        })
    out.sort(key=lambda s: (round(s["cy"], 1), s["cx"]))
    return out
