#!/usr/bin/env python3
"""The procedural stimuli include three identical objects on a plain surface rendered with a small signed-distance-field ray marcher (uses numpy + Pillow only, so they are fully reproduceable with no randomness).

Every image shares camera, light, surface, size scale, and material. Only the shape changes between images.

    python render_stimuli.py --out images/ [--items A_long_1,A_flat_1] [--scale 2]
"""
import argparse
import math
from pathlib import Path

import numpy as np
from PIL import Image

W, H = 1024, 768
CLAY = np.array([0.52, 0.24, 0.14])      # one matte clay colour for every Test A object
TWINE = np.array([0.62, 0.52, 0.36])
GROUND = np.array([0.70, 0.70, 0.68])


def norm(v):
    return v / np.linalg.norm(v, axis=-1, keepdims=True)


# ================================================================== 
# Primitives (p: (..., 3))
# ==================================================================
def sd_sphere(p, c, r):
    return np.linalg.norm(p - c, axis=-1) - r


def sd_round_box(p, c, b, r):
    q = np.abs(p - c) - (np.asarray(b) - r)
    return (np.linalg.norm(np.maximum(q, 0), axis=-1)
            + np.minimum(np.max(q, axis=-1), 0) - r)


def sd_tapered_capsule(p, a, b, ra, rb):
    pa, ba = p - a, b - a
    h = np.clip((pa @ ba) / (ba @ ba), 0, 1)[..., None]
    r = ra + (rb - ra) * h[..., 0]
    return np.linalg.norm(pa - ba * h, axis=-1) - r


def sd_disc(p, c, r, half_h, round_r):
    q = p - c
    d = np.stack([np.sqrt(q[..., 0] ** 2 + q[..., 2] ** 2) - (r - round_r),
                  np.abs(q[..., 1]) - (half_h - round_r)], -1)
    return (np.linalg.norm(np.maximum(d, 0), axis=-1)
            + np.minimum(np.max(d, axis=-1), 0) - round_r)


def sd_torus_flat(p, c, R, r):
    q = p - c
    return np.sqrt((np.sqrt(q[..., 0] ** 2 + q[..., 2] ** 2) - R) ** 2 + q[..., 1] ** 2) - r


def rot_y(p, c, ang):
    q = p - c
    ca, sa = math.cos(ang), math.sin(ang)
    x = ca * q[..., 0] + sa * q[..., 2]
    z = -sa * q[..., 0] + ca * q[..., 2]
    return np.stack([x, q[..., 1], z], -1)


# ================================================================== 
# Stimuli
# ==================================================================
def scene(item):
    """Return (sdf(p) -> distance, albedo) for one item; objects rest on the plane y = 0."""
    if item == "A_long_1":      # straight rods, parallel, spaced in depth
        objs = [lambda p, z=z: sd_tapered_capsule(p, np.array([-1.1, .13, z]), np.array([1.1, .13, z]), .13, .13)
                for z in (-.65, 0, .65)]
        alb = CLAY
    elif item == "A_long_2":    # tapered rods
        objs = [lambda p, z=z: sd_tapered_capsule(p, np.array([-1.1, .15, z]), np.array([1.1, .07, z]), .15, .07)
                for z in (-.65, 0, .65)]
        alb = CLAY
    elif item == "A_flat_1":    # round discs
        objs = [lambda p, x=x: sd_disc(p, np.array([x, .05, 0]), .42, .05, .02) for x in (-1.0, 0, 1.0)]
        alb = CLAY
    elif item == "A_flat_2":    # square tiles
        objs = [lambda p, x=x: sd_round_box(rot_y(p, np.array([x, .05, 0]), .35), 0, [.36, .05, .36], .02)
                for x in (-1.05, 0, 1.05)]
        alb = CLAY
    elif item == "A_comp_1":    # balls
        objs = [lambda p, x=x: sd_sphere(p, np.array([x, .38, 0]), .38) for x in (-1.05, 0, 1.05)]
        alb = CLAY
    elif item == "A_comp_2":    # cubes
        objs = [lambda p, x=x: sd_round_box(rot_y(p, np.array([x, .28, 0]), .5), 0, [.28, .28, .28], .04)
                for x in (-0.95, 0, 0.95)]
        alb = CLAY
    elif item == "C_string_straight":
        objs = [lambda p, z=z: sd_tapered_capsule(p, np.array([-1.3, .035, z]), np.array([1.3, .035, z]), .035, .035)
                for z in (-.6, 0, .6)]
        alb = TWINE
    elif item == "C_string_coil":   # flat coil: three concentric turns
        objs = [lambda p, x=x: np.minimum.reduce([sd_torus_flat(p, np.array([x, .035, 0]), R, .035)
                                                  for R in (.12, .2, .28, .36)])
                for x in (-1.0, 0, 1.0)]
        alb = TWINE
    else:
        raise KeyError(item)

    def sdf(p):
        d = objs[0](p)
        for f in objs[1:]:
            d = np.minimum(d, f(p))
        return d
    return sdf, alb


def render(item, scale=1):
    obj_sdf, albedo = scene(item)
    w, h = W * scale, H * scale
    eye = np.array([0.0, 2.6, -3.3])
    target = np.array([0.0, 0.15, 0.0])
    fwd = norm(target - eye)
    right = norm(np.cross(np.array([0, 1.0, 0]), fwd))
    up = np.cross(fwd, right)
    fov = math.radians(34)
    xs = (np.arange(w) + .5) / w * 2 - 1
    ys = 1 - (np.arange(h) + .5) / h * 2
    X, Y = np.meshgrid(xs * math.tan(fov / 2) * w / h, ys * math.tan(fov / 2))
    rd = norm(fwd + X[..., None] * right + Y[..., None] * up).reshape(-1, 3)
    ro = np.broadcast_to(eye, rd.shape)

    def full(p):
        return np.minimum(p[..., 1], obj_sdf(p))

    t = np.zeros(len(rd))
    alive = np.ones(len(rd), bool)
    for _ in range(200):
        idx = np.nonzero(alive)[0]
        if not len(idx):
            break
        d = full(ro[idx] + rd[idx] * t[idx, None])
        t[idx] += d * .9
        alive[idx] = (d > 2e-4) & (t[idx] < 30)
    p = ro + rd * t[:, None]
    hit = t < 30
    on_obj = obj_sdf(p) < p[:, 1] + 1e-4

    e = 1e-3
    n = norm(np.stack([full(p + [e, 0, 0]) - full(p - [e, 0, 0]),
                       full(p + [0, e, 0]) - full(p - [0, e, 0]),
                       full(p + [0, 0, e]) - full(p - [0, 0, e])], -1))
    L = norm(np.array([-0.55, 1.0, -0.45]))
    # soft shadow
    sh = np.ones(len(p))
    st = np.full(len(p), .02)
    o = p + n * 2e-3
    for _ in range(64):
        d = obj_sdf(o + L * st[:, None])
        sh = np.minimum(sh, 10 * d / st)
        st += np.clip(d, .01, .2)
    sh = np.clip(sh, 0, 1)
    # ambient occlusion
    ao = np.zeros(len(p))
    for k in range(1, 6):
        hk = .04 * k
        ao += (hk - full(p + n * hk)) / (2 ** k)
    ao = np.clip(1 - 3 * ao, 0, 1)

    alb = np.where(on_obj[:, None], albedo, GROUND)
    diff = np.clip(n @ L, 0, 1) * sh
    sky = .5 + .5 * n[:, 1]
    hv = norm(L - rd)
    spec = np.where(on_obj, .12 * np.clip((n * hv).sum(-1), 0, 1) ** 24 * sh, 0)
    col = alb * (.85 * diff[:, None] + .32 * sky[:, None] * ao[:, None]) + spec[:, None]
    # fade the far floor into a plain backdrop
    fade = np.clip((t - 6) / 10, 0, 1)[:, None]
    bg = np.array([0.80, 0.80, 0.78])
    col = np.where(hit[:, None], col * (1 - fade) + bg * fade, bg)
    img = np.clip(col, 0, 1) ** (1 / 2.2)
    img = (img.reshape(h, w, 3) * 255 + .5).astype(np.uint8)
    im = Image.fromarray(img)
    if scale > 1:
        im = im.resize((W, H), Image.LANCZOS)
    return im


ITEMS = ["A_long_1", "A_long_2", "A_flat_1", "A_flat_2", "A_comp_1", "A_comp_2",
         "C_string_straight", "C_string_coil"]

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="images")
    ap.add_argument("--items", default=",".join(ITEMS))
    ap.add_argument("--scale", type=int, default=2, help="supersampling factor for smooth edges")
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    for it in a.items.split(","):
        render(it, a.scale).save(out / f"{it}.png")
        print("wrote", out / f"{it}.png")
