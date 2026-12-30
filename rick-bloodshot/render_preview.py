#!/usr/bin/env python3
"""ONE CANNONBALL TOO MANY — Rick-style 3D short, preview renderer.

Route note (ricksclips-style-shorts skill): this is the FAST PREVIEW route
(Remotion+three.js in the skill). Here the same idea — flat 2D card characters
(bean heads, ink outline, white luminous faces, fixed shine) inside a lit
painted 3D world — is realised with a deterministic software-3D renderer so
the film renders anywhere, frame by frame, with no GPU/Blender download.
The native Bloodshot film (../bloodshot/one_cannonball.blood) carries the
same shot table (SHOT_TABLE.md) into celadon/copper_relay primitives.

Bloodshot law honoured throughout: a film is t_ns -> Frame. Everything below
is a pure function of the frame number: build the world once, evaluate
sample(t) per frame, seek backwards and you get the same pixels.

Numbers come from ricksclips reference/STYLE_NUMBERS.md: 1080x1920 @30fps,
3.5 head-heights, walk bob 5%, reactions +6-9f, anticipation 4-6f, one
1-frame +2.2% zoom accent at IMPACT, bell camera moves, violet shadows,
warm key, fog only by distance, fixed shine on every head in every frame.
"""
import argparse, math, os, random, shutil, subprocess, sys, wave
import numpy as np
from PIL import Image, ImageDraw, ImageFont

FPS = 30
NF = 300                      # 10.0 s
DECK_Y = 3.0
FIRE_F = 180                  # beat 12 @120BPM (15f/beat)
LAND_F = 238
INK_PLUM = (36, 23, 38)
FACE_CREAM = (255, 248, 238)
VIOLET = (96, 88, 140)
HORIZON = (255, 205, 140)
TO_SUN = norm = None  # set below after helpers

# ---------------------------------------------------------------- vec helpers
def V(x, y, z): return np.array([x, y, z], dtype=float)
def nrm(v):
    d = np.linalg.norm(v);  return v / d if d > 1e-9 else v
TO_SUN = nrm(V(-0.48, 0.78, 0.42))          # warm key, low left-back (golden preset)

def rotY(v, a):
    c, s = math.cos(a), math.sin(a)
    return V(c * v[0] + s * v[2], v[1], -s * v[0] + c * v[2])
def rotZ(v, a):
    c, s = math.cos(a), math.sin(a)
    return V(c * v[0] - s * v[1], s * v[0] + c * v[1], v[2])
def clamp01(x): return 0.0 if x < 0 else 1.0 if x > 1 else x
def smooth(a, b, x):
    t = clamp01((x - a) / (b - a)) if b > a else (1.0 if x >= b else 0.0)
    return t * t * (3 - 2 * t)
def lerp(a, b, t): return a + (b - a) * t
def lerp3(a, b, t): return a + (b - a) * t

# ---------------------------------------------------------------- camera
class Cam:
    def __init__(self, eye, look, W, H, fov_deg=48.0):
        self.eye, self.W, self.H = eye, W, H
        self.fwd = nrm(look - eye)
        self.right = nrm(np.cross(self.fwd, V(0, 1, 0)))
        self.up = np.cross(self.right, self.fwd)
        self.focal = (H / 2) / math.tan(math.radians(fov_deg / 2))
    def project(self, p):
        d = p - self.eye
        zc = float(np.dot(d, self.fwd))
        if zc < 0.15: return None
        x = self.W / 2 + float(np.dot(d, self.right)) / zc * self.focal
        y = self.H / 2 - float(np.dot(d, self.up)) / zc * self.focal
        return (x, y, zc, self.focal / zc)   # screen x, y, depth, px per metre

def camera_at(f, W, H):
    """Bell moves: keys + smootherstep between. +2.2% accent zoom for 1f at FIRE."""
    keys = [  # (frame, eye, look)
        (0,   V(-1.9, 4.35, 7.4),  V(-2.3, 3.75, 0.8)),
        (95,  V(-0.1, 4.30, 6.8),  V(-0.2, 3.80, 1.0)),
        (150, V( 1.1, 4.40, 7.4),  V( 1.1, 3.85, 1.3)),
        (185, V( 1.7, 4.60, 9.2),  V( 1.55, 3.80, 2.0)),
        (220, V( 1.3, 5.60, 10.0), V( 2.2, 2.90, 3.6)),
        (265, V( 0.6, 6.40, 10.8), V( 1.8, 2.35, 3.1)),
        (299, V( 0.6, 6.40, 10.8), V( 1.8, 2.35, 3.1)),
    ]
    eye, look = keys[-1][1].copy(), keys[-1][2].copy()
    for i in range(len(keys) - 1):
        f0, e0, l0 = keys[i]; f1, e1, l1 = keys[i + 1]
        if f0 <= f <= f1:
            t = clamp01((f - f0) / max(1, (f1 - f0)))
            t = t * t * t * (t * (t * 6 - 15) + 10)      # smootherstep bell
            eye, look = lerp3(e0, e1, t), lerp3(l0, l1, t)
            break
    eye = eye + V(0.0016 * f, 0.0006 * f, -0.0012 * f)   # creep: never a dead camera
    if f == FIRE_F:
        eye = look + (eye - look) * 0.978                 # 1-frame accent (+2.2%)
    return Cam(eye, look, W, H)

# ---------------------------------------------------------------- 3D builders
# poly = (verts[[V,...]], base_rgb, ink_flag)
def shade(base, verts, depth):
    if len(verts) >= 3:
        n = nrm(np.cross(verts[1] - verts[0], verts[2] - verts[0]))
    else:
        n = TO_SUN
    d = float(np.dot(n, TO_SUN))
    if d >= 0:
        k = 0.68 + 0.52 * d
        col = tuple(min(255, base[i] * k * (1.10 if i == 0 else 1.0)) for i in range(3))
    else:
        col = tuple(base[i] * 0.60 * 0.62 + VIOLET[i] * 0.38 for i in range(3))  # violet shade
    fog = clamp01((depth - 20) / 55) * 0.55              # fog only by distance
    col = tuple(col[i] * (1 - fog) + HORIZON[i] * fog for i in range(3))
    return tuple(int(max(0, min(255, c))) for c in col)

def box(out, c, s, color, yaw=0.0, roll=0.0, ink=0):
    hx, hy, hz = s[0] / 2, s[1] / 2, s[2] / 2
    pts = [V(x, y, z) for x in (-hx, hx) for y in (-hy, hy) for z in (-hz, hz)]
    pts = [c + rotY(rotZ(p, roll), yaw) for p in pts]
    faces = [(0,1,3,2),(4,6,7,5),(0,4,5,1),(2,3,7,6),(0,2,6,4),(1,5,7,3)]
    for fa in faces:
        out.append(([pts[i] for i in fa], color, ink))

def tube(out, p0, p1, r0, r1, color, seg=10, ink=0, cap=True):
    axis = nrm(p1 - p0)
    a = V(0, 1, 0) if abs(axis[1]) < 0.9 else V(1, 0, 0)
    u = nrm(np.cross(axis, a)); v = np.cross(axis, u)
    rings = []
    for (p, r) in ((p0, r0), (p1, r1)):
        rings.append([p + (u * math.cos(t) + v * math.sin(t)) * r for t in [2 * math.pi * i / seg for i in range(seg)]])
    for i in range(seg):
        j = (i + 1) % seg
        out.append(([rings[0][i], rings[0][j], rings[1][j], rings[1][i]], color, ink))
    if cap:
        out.append((rings[0][::-1], color, ink)); out.append((rings[1], color, ink))

def lathe_axis(out, origin, direction, profile, color, seg=14, ink=1, band=None):
    """Celadon-style lathe along an axis. profile = [(along, radius), ...]."""
    d = nrm(direction)
    a = V(0, 1, 0) if abs(d[1]) < 0.9 else V(1, 0, 0)
    u = nrm(np.cross(d, a)); v = np.cross(d, u)
    rings = []
    for (along, r) in profile:
        c = origin + d * along
        rings.append([c + (u * math.cos(t) + v * math.sin(t)) * r for t in [2 * math.pi * i / seg for i in range(seg)]])
    for k in range(len(rings) - 1):
        col = band[k % len(band)] if band else color
        for i in range(seg):
            j = (i + 1) % seg
            out.append(([rings[k][i], rings[k][j], rings[k + 1][j], rings[k + 1][i]], col, ink))

def sphere(out, c, r, color, seg=10, rings=7, scale=(1, 1, 1), ink=0):
    pts = []
    for j in range(rings + 1):
        phi = math.pi * j / rings
        row = []
        for i in range(seg):
            th = 2 * math.pi * i / seg
            p = V(c[0] + r * scale[0] * math.sin(phi) * math.cos(th),
                  c[1] + r * scale[1] * math.cos(phi),
                  c[2] + r * scale[2] * math.sin(phi) * math.sin(th))
            row.append(p)
        pts.append(row)
    for j in range(rings):
        for i in range(seg):
            k = (i + 1) % seg
            out.append(([pts[j][i], pts[j][k], pts[j + 1][k], pts[j + 1][i]], color, ink))

def barrel(out, base, color=(150, 105, 62), h=0.95, r=0.42, seg=11):
    prof = [(0, r * 0.78), (h * 0.25, r * 0.96), (h * 0.5, r), (h * 0.75, r * 0.96), (h, r * 0.78)]
    lathe_axis(out, base, V(0, 1, 0), prof, color, seg=seg, ink=0,
               band=[color, tuple(min(255, c * 1.12) for c in color)])
    for hh in (0.18, 0.5, 0.82):
        rr = r * (0.84 + 0.16 * math.sin(math.pi * hh))
        tube(out, base + V(0, h * hh, 0), base + V(0, h * (hh + 0.045), 0), rr, rr, (52, 46, 54), seg=seg, ink=0)

# ---------------------------------------------------------------- world (once)
WOOD = [(168, 118, 70), (184, 132, 80), (154, 106, 62), (176, 124, 74)]
def build_static():
    out = []
    # under-deck dark (reads through plank gaps) + hull side facing camera
    box(out, V(0, DECK_Y - 0.16, 0), (15, 0.22, 5.6), (66, 48, 38))
    for i in range(10):                                    # deck planks along X
        z = -2.5 + i * 0.56
        box(out, V(0, DECK_Y - 0.045, z), (15, 0.09, 0.50), WOOD[i % 4])
    for r_i, yy in enumerate((2.55, 2.05, 1.55)):          # hull fascia rows
        box(out, V(0, yy, 2.72), (15, 0.44, 0.16), WOOD[(r_i + 1) % 4])
    box(out, V(0, 1.12, 2.45), (15, 0.5, 0.5), (96, 70, 52), roll=0.0)   # hull taper
    # far bulwark + rail, front bulwark with OPEN gunwale gap x∈[1.0,4.2] (cannon aims through)
    box(out, V(0, DECK_Y + 0.28, -2.62), (15, 0.56, 0.14), (140, 100, 64), ink=1)
    box(out, V(-4.0, DECK_Y + 0.30, 2.62), (6.0, 0.44, 0.14), (140, 100, 64), ink=1)
    box(out, V(5.6, DECK_Y + 0.30, 2.62), (2.8, 0.44, 0.14), (140, 100, 64), ink=1)
    for x in range(-7, 8, 2):                              # rail posts (far)
        box(out, V(x, DECK_Y + 0.68, -2.62), (0.14, 0.8, 0.14), (96, 70, 50))
    box(out, V(0, DECK_Y + 1.06, -2.62), (15, 0.12, 0.18), (120, 86, 56), ink=1)  # far top rail
    # mast + yard (sail added per-frame)
    tube(out, V(-4.3, DECK_Y, -1.3), V(-4.3, DECK_Y + 7.6, -1.3), 0.17, 0.11, (110, 78, 52), seg=9, ink=1)
    tube(out, V(-6.1, DECK_Y + 5.9, -1.3), V(-2.5, DECK_Y + 5.9, -1.3), 0.07, 0.07, (110, 78, 52), seg=7, ink=1)
    # props: rum barrels, crates, ball pyramid, rope coil, lantern post
    barrel(out, V(-3.5, DECK_Y, 1.55))
    barrel(out, V(4.6, DECK_Y, -1.7))
    barrel(out, V(4.6, DECK_Y, -1.7) + V(0, 0.95, 0))
    box(out, V(-5.6, DECK_Y + 0.45, -0.6), (0.9, 0.9, 0.9), (166, 120, 74), yaw=0.3, ink=1)
    box(out, V(-5.5, DECK_Y + 1.32, -0.55), (0.72, 0.72, 0.72), (150, 108, 66), yaw=-0.15, ink=1)
    box(out, V(2.9, DECK_Y + 0.4, -2.0), (0.8, 0.8, 0.8), (172, 126, 78), yaw=0.5, ink=1)
    for (bx, bz) in [(0.55, -1.55), (1.15, -1.55), (0.85, -1.55)]:
        sphere(out, V(bx, DECK_Y + 0.30, bz), 0.30, (44, 42, 52), seg=10, rings=7, ink=0)
    sphere(out, V(0.85, DECK_Y + 0.80, -1.55), 0.30, (52, 50, 62), seg=10, rings=7, ink=0)
    tube(out, V(-0.7, DECK_Y + 0.01, 2.0), V(-0.7, DECK_Y + 0.10, 2.0), 0.50, 0.50, (196, 168, 116), seg=14)
    tube(out, V(-0.7, DECK_Y + 0.10, 2.0), V(-0.7, DECK_Y + 0.18, 2.0), 0.38, 0.38, (182, 154, 102), seg=14)
    tube(out, V(-0.7, DECK_Y + 0.18, 2.0), V(-0.7, DECK_Y + 0.25, 2.0), 0.26, 0.26, (168, 142, 92), seg=12)
    tube(out, V(-1.9, DECK_Y, -2.1), V(-1.9, DECK_Y + 2.3, -2.1), 0.06, 0.06, (60, 54, 62), seg=7, ink=1)
    tube(out, V(-1.9, DECK_Y + 2.58, -2.1), V(-1.9, DECK_Y + 2.66, -2.1), 0.24, 0.20, (60, 54, 62), seg=8, ink=1)
    sphere(out, V(-1.9, DECK_Y + 2.40, -2.1), 0.17, (255, 196, 110), seg=8, rings=6)
    tube(out, V(-1.9, DECK_Y + 2.20, -2.1), V(-1.9, DECK_Y + 2.26, -2.1), 0.20, 0.22, (60, 54, 62), seg=8, ink=1)
    return out

CANNON_POS = V(1.9, DECK_Y, 0.9)
CANNON_YAW = math.radians(60)                       # +X rotated toward +Z (camera/right)
def cannon_dir():
    d = rotY(V(1, 0, 0), -CANNON_YAW); return nrm(d)
def muzzle_world(recoil=0.0):
    return CANNON_POS - cannon_dir() * recoil + cannon_dir() * 1.72 + V(0, 1.14, 0)

def build_cannon(recoil):
    out = []
    d = cannon_dir(); side = nrm(np.cross(V(0, 1, 0), d))
    base = CANNON_POS - d * recoil
    def xf(local):  # local: x along barrel, y up, z across
        return base + d * local[0] + V(0, local[1], 0) + side * local[2]
    # carriage cheeks + trail (recoil slides the whole group: contact at wheels preserved)
    for sgn in (-1, 1):
        c = xf((0.15, 0.72, sgn * 0.30))
        box(out, c, (1.5, 0.34, 0.12), (122, 88, 56), yaw=-CANNON_YAW + (0 if sgn > 0 else 0), ink=1)
    box(out, xf((-0.85, 0.48, 0)), (1.1, 0.22, 0.34), (110, 80, 52), yaw=-CANNON_YAW, ink=1)
    for sgn in (-1, 1):  # wheels: tubes across + hub
        w = xf((0.35, 0.42, sgn * 0.46))
        tube(out, w - side * 0.09, w + side * 0.09, 0.42, 0.42, (96, 70, 48), seg=12, ink=1)
        tube(out, w - side * 0.13, w + side * 0.13, 0.13, 0.13, (60, 54, 62), seg=8, ink=1)
    # barrel: celadon lathe along the axis, iron with muzzle flare + cascabel knob
    org = xf((-0.55, 1.14, 0))
    prof = [(0.0, 0.001), (0.02, 0.20), (0.18, 0.30), (0.75, 0.27), (1.55, 0.24), (1.95, 0.27), (2.22, 0.34), (2.27, 0.30), (2.27, 0.001)]
    lathe_axis(out, org, d, prof, (58, 56, 68), seg=14, ink=0, band=[(58, 56, 68), (70, 68, 82), (64, 62, 76)])
    sphere(out, xf((-0.72, 1.14, 0)), 0.17, (52, 50, 62), seg=9, rings=6, ink=0)
    return out

def boat_bucket_world(f):
    bob = 0.10 * math.sin(f * 0.11) + 0.05 * math.sin(f * 0.23 + 1.7)
    return V(2.6, 0.95 + bob, 5.6), bob

def build_boat(f):
    _, bob = boat_bucket_world(f)
    rock = 0.05 * math.sin(f * 0.13) + (0.20 * math.exp(-(f - LAND_F) / 22) * math.sin((f - LAND_F) * 0.45) if f >= LAND_F else 0)
    out = []
    base = V(2.6, 0.45 + bob, 5.85)
    def xf(p): return base + rotZ(rotY(p + V(0, 0, 0), math.radians(-24)), rock)
    # hull: bottom + raised bow/stern + sides, built in local metres, yawed -24deg
    box(out, xf(V(0, 0.12, 0)), (2.5, 0.22, 1.0), (150, 106, 62), yaw=math.radians(-24))
    box(out, xf(V(-1.15, 0.42, 0)), (0.7, 0.75, 0.95), (160, 114, 68), yaw=math.radians(-24))
    box(out, xf(V(1.15, 0.42, 0)), (0.7, 0.75, 0.95), (160, 114, 68), yaw=math.radians(-24))
    for sgn in (-1, 1):
        sp = xf(V(0, 0.48, sgn * 0.52))
        box(out, sp, (2.4, 0.55, 0.10), (168, 122, 74), yaw=math.radians(-24), ink=1)
    box(out, xf(V(-0.3, 0.42, 0)), (0.28, 0.08, 0.9), (186, 140, 90), yaw=math.radians(-24))  # bench
    # bucket (the bullseye target) — lathe rings, near bow
    bc = boat_bucket_world(f)[0]
    barrel(out, bc - V(0, 0.55, 0), color=(128, 92, 58), h=0.58, r=0.34, seg=10)
    tube(out, bc - V(0, 0.02, 0), bc + V(0, 0.05, 0), 0.30, 0.30, (84, 78, 92), seg=12)  # dark water top disc-ish
    return out

def build_sea(f):
    out = []
    ph = f * 0.14
    xs = [ -26 + i * 3.4 for i in range(17)]; zs = [ -16 + j * 3.2 for j in range(16)]
    def h(x, z): return 0.09 * math.sin(x * 0.45 + ph) + 0.07 * math.sin(z * 0.6 - ph * 1.3)
    for j in range(len(zs) - 1):
        for i in range(len(xs) - 1):
            x0, x1, z0, z1 = xs[i], xs[i + 1], zs[j], zs[j + 1]
            quad = [V(x0, h(x0, z0), z0), V(x1, h(x1, z0), z0), V(x1, h(x1, z1), z1), V(x0, h(x0, z1), z1)]
            tone = 0.9 + 0.16 * math.sin(x0 * 1.7 + z0 * 2.3 + ph * 2 + ((i * 7 + j * 13) % 5))
            base = tuple(int(c * tone) for c in (52, 122, 128))
            out.append((quad, base, 0))
    return out

def build_sail(f):
    out = []
    sway = 0.16 * math.sin(f * 0.07)
    top, bot = DECK_Y + 5.85, DECK_Y + 2.1
    cols, rows = 5, 4
    grid = []
    for j in range(rows + 1):
        row = []
        for i in range(cols + 1):
            x = -6.0 + i * (3.4 / cols); y = bot + (top - bot) * j / rows
            bulge = sway * math.sin(math.pi * i / cols) * math.sin(math.pi * j / rows)
            row.append(V(x, y, -1.3 + bulge))
        grid.append(row)
    for j in range(rows):
        for i in range(cols):
            col = (196, 160, 118) if (i == 3 and j == 1) else ((238, 222, 190) if (i + j) % 2 == 0 else (228, 210, 176))  # seams + patch
            out.append(([grid[j][i], grid[j][i + 1], grid[j + 1][i + 1], grid[j + 1][i]], col, 1 if i in (0, cols - 1) else 0))
    return out

def build_clouds(f):
    out = []
    for k, (cx, cy, cz, s) in enumerate([(-13, 11.5, -32, 2.4), (5, 12.5, -36, 3.0), (17, 11.0, -30, 2.0)]):
        drift = (f * 0.012 * (k + 1)) % 9 - 4.5
        for (dx, r) in [(-1.4, 0.75), (0, 1.0), (1.5, 0.8)]:
            sphere(out, V(cx + drift + dx * s, cy + 0.2 * math.sin(f * 0.05 + k), cz), r * s, (250, 238, 224), seg=8, rings=5, scale=(1, 0.45, 0.7))
    return out

# ---------------------------------------------------------------- direction
def heave_progress(f):
    """Monotonic haul with pauses: smootherstep warped by heave pulses every 17f."""
    u = clamp01(f / 115)
    base = u * u * u * (u * (u * 6 - 15) + 10)
    return base

def ball_pos(f):
    r = 0.37
    if f < 115:
        p = heave_progress(f)
        x = lerp(-2.2, 0.95, p); z = lerp(1.55, 1.55, p)
        phase = (f % 17) / 17
        lift = 0.10 * (smooth(0.25, 0.5, phase) - smooth(0.75, 1.0, phase)) if f > 3 else 0
        return V(x, DECK_Y + r + lift, z)
    if f < 140:
        u = smooth(115, 140, f)
        start = V(0.95, DECK_Y + r, 1.55); end = muzzle_world(0) + cannon_dir() * 0.20
        mid = (start + end) / 2 + V(0, 0.55, 0)
        a = lerp3(start, mid, u); b = lerp3(mid, end, u)
        return lerp3(a, b, u)
    if f < FIRE_F:
        return muzzle_world(0) + cannon_dir() * 0.20
    if f < LAND_F:
        u = (f - FIRE_F) / (LAND_F - FIRE_F)
        start = muzzle_world(0) + cannon_dir() * 0.20
        end = boat_bucket_world(f)[0] + V(0, 0.18, 0)
        p = lerp3(start, end, u)
        p[1] += 7.2 * u * (1 - u)  # parabola peak +1.8m
        return p
    return boat_bucket_world(f)[0] + V(0, 0.18, 0)

def recoil_at(f):
    if f < FIRE_F: return 0.0
    t = (f - FIRE_F) / FPS
    return 0.30 * math.exp(-t * 4.5) * (1 - math.exp(-t * 30)) + 0.02 * math.exp(-t * 6) * math.sin(t * 40)

def walk_phase(dist): return dist / 0.6 * math.pi

CAPTAIN_STYLE = dict(coat=(196, 44, 38), trim=(247, 197, 49), hat="tricorn", beard=True, trousers=(52, 48, 66))
SAILOR_STYLE = dict(coat=(240, 232, 214), trim=(44, 96, 168), hat="bandana", beard=False, trousers=(90, 74, 60), stripes=True)

def captain_pose(f):
    """Returns ground world pos, foot phase dist, hand specs, head params, expression."""
    ball = ball_pos(f)
    pose = dict(expr="strain", head_drop=0.0, head_tilt=0.0, lean=0.10, hands=None, foot_dist=dist_haul(f))
    if f < 115:
        gx = ball[0] - 1.02; gz = ball[2] - 0.12
        pose["ground"] = V(gx, DECK_Y, gz)
        pose["hands"] = [("world", ball + V(-0.22, 0.20, 0.26)), ("world", ball + V(0.16, 0.28, 0.30))]
        if f < 38 and (f // 8) % 2 == 0: pose["expr"] = "chew"
        pose["lean"] += 0.06 * math.sin(f * 0.37)
        return pose
    if f < 140:  # load lift
        pose["ground"] = V(ball[0] - 1.05, DECK_Y, ball[2] - 0.15)
        pose["hands"] = [("world", ball + V(-0.25, 0.05, 0.28)), ("world", ball + V(0.05, 0.30, 0.30))]
        pose["expr"] = "strain" if f < 132 else "smug"; pose["head_drop"] = 0.10
        return pose
    # step back to standby, then act the rest from there
    u = smooth(140, 164, f)
    gx = lerp(ball_pos(140)[0] - 1.05, 0.45, u); gz = lerp(1.45, 1.6, u)
    pose["ground"] = V(gx, DECK_Y, gz)
    pose["foot_dist"] = dist_haul(115) + u * 2.2 + (0 if f < 164 else 0)
    if f < 164:
        pose["hands"] = [("angle", -0.3, 0.4), ("angle", 0.3, -0.4)]; pose["expr"] = "smug"; pose["lean"] = -0.03
        return pose
    if f < 180:  # ears + peek
        pose["expr"] = "shock"; pose["head_drop"] = 0.22; pose["lean"] = -0.06
        pose["hands"] = [("card", (-0.66, 3.05)), ("card", (0.66, 3.05))]
        return pose
    if f < 212:  # peek through fingers, track the ball
        pose["expr"] = "peek"; pose["head_drop"] = 0.08; pose["head_tilt"] = -0.10
        pose["hands"] = [("card", (-0.66, 3.05)), ("angle", 2.6, -0.5)]
        return pose
    if f < 246:
        pose["expr"] = "grin"; pose["head_tilt"] = 0.08
        pose["hands"] = [("angle", 25), ("angle", 35)]
        return pose
    pose["expr"] = "smug"; pose["head_tilt"] = 0.05; pose["lean"] = 0.02; pose["bob"] = 0.05 * abs(math.sin((f - 246) * 0.28))
    pose["hands"] = [("card", (-0.62, 1.55)), ("card", (0.98, 2.95))]  # akimbo + thumbs-up to lens
    return pose

def dist_haul(f):
    p = heave_progress(min(f, 115))
    return p * 3.2

_bpos = None
def sailor_pose(f):
    pose = dict(expr="calm", head_drop=0.0, head_tilt=0.0, lean=0.0, hands=None, foot_dist=0.0, knot_pop=0.0)
    if f < 118:  # background: winding the match, near mast
        pose["ground"] = V(-0.9, DECK_Y, -1.7)
        t = f * 0.35
        pose["hands"] = [("card", (-0.55 + 0.10 * math.cos(t), 1.9)), ("card", (0.15 + 0.10 * math.sin(t), 2.15 + 0.08 * math.sin(t)))]
        pose["expr"] = "calm"; pose["head_tilt"] = 0.06 * math.sin(f * 0.2)
        return pose
    if f < 166:  # walk to the breech with lit match held up
        u = smooth(118, 166, f)
        pose["ground"] = V(lerp(-0.9, 0.95, u), DECK_Y, lerp(-1.7, 0.05, u))
        pose["foot_dist"] = u * 2.6
        pose["hands"] = [("angle", -0.2, 0.5), ("card", (0.72, 3.1))]
        pose["expr"] = "focus"; pose["lean"] = 0.05
        return pose
    breech = CANNON_POS - cannon_dir() * 1.05 + V(0, 0.85, 0) + V(-0.35, 0, -0.55)
    pose["ground"] = V(0.95, DECK_Y, 0.05)
    pose["foot_dist"] = 4.4
    if f < FIRE_F:
        pose["expr"] = "focus" if f < 174 else "strain"; pose["lean"] = -0.12 * smooth(174, 180, f)
        pose["hands"] = [("angle", -0.7, 0.9), ("world", breech)]
        return pose
    if f < 212:
        pose["expr"] = "shock"; pose["lean"] = -0.16; pose["head_drop"] = -0.06
        pose["hands"] = [("angle", 2.9, 0.6), ("angle", -2.9, -0.6)]
        pose["knot_pop"] = max(0.0, 1 - (f - FIRE_F) / 18) * (0.35 if f >= FIRE_F + 6 else 0)
        return pose
    pose["expr"] = "grin" if f < 246 else "cheer"; pose["lean"] = 0.04
    bounce = abs(math.sin((f - 246) * 0.28)) * 0.16 if pose["expr"] == "cheer" else 0
    pose["bob"] = bounce
    pose["hands"] = [("angle", 2.9, 0.4), ("angle", -2.9, -0.4)]
    pose["knot_pop"] = max(0.0, 1 - (f - FIRE_F) / 18) * 0.35 if f >= FIRE_F + 6 else 0
    return pose

CAPTIONS = [(0, 94, "HEAVY…"), (100, 150, "LOADED."), (152, 178, "READY…"), (180, 206, "FIRE!"), (238, 300, "BULLSEYE.")]
def caption_at(f):
    for (a, b, txt) in CAPTIONS:
        if a <= f < b:
            u = clamp01((f - a) / 6)
            scale = 1 + 0.35 * (1 - u) * math.exp(-u * 5) * math.cos(u * 9) if u < 1 else 1.0
            return txt, min(1.0, 0.6 + u * 2), scale
    return None

# ---------------------------------------------------------------- card puppet
def draw_card(drw, overlay, cam, pose, style, f, is_captain):
    ground = pose["ground"]; height_m = 1.68 if is_captain else 1.60
    pg = cam.project(ground); pt = cam.project(ground + V(0, height_m, 0))
    if not pg or not pt: return
    gx, gy = pg[0], pg[1]; px_h = max(10.0, gy - pt[1]); depth = pg[2]
    u = px_h / 3.5
    bob = pose.get("bob", 0.0) * u
    walking = is_captain and 140 >= 0 and f < 300 and (f < 115 or (140 <= f < 164)) or (not is_captain and 118 <= f < 166)
    # walk bob 5% while travelling
    dist = pose.get("foot_dist", 0.0)
    if walking:
        bob += 0.045 * px_h * abs(math.sin(walk_phase(dist)))
    lean = pose.get("lean", 0.0); tilt = pose.get("head_tilt", 0.0)
    def C(lx, ly):
        # card coords: x right (u), y up from ground (u). Lean shears the top.
        xr = lx + ly * math.sin(lean); yr = ly * math.cos(lean)
        return (gx + xr * u, gy - yr * u - (bob if ly > 0.2 else bob * 0.3))
    def W2C(p3):
        pr = cam.project(p3)
        if not pr: return (0, 0)
        return ((pr[0] - gx) / u, (gy - pr[1]) / u)
    # contact shadow blob + violet sun tail (on overlay)
    od = overlay
    sh = (70, 58, 96, 110)
    od.ellipse([gx - 0.62 * u, gy - 0.10 * u, gx + 0.62 * u, gy + 0.16 * u], fill=sh)
    od.ellipse([gx + 0.2 * u, gy + 0.02 * u, gx + 1.7 * u, gy + 0.30 * u], fill=(70, 58, 96, 70))
    # legs (planted feet, walk phase = distance/0.6m)
    ph = walk_phase(dist)
    if walking:
        stepL = 0.40 * math.sin(ph); stepR = 0.40 * math.sin(ph + math.pi)
        liftL = 0.20 * max(0, math.sin(ph + 0.6)); liftR = 0.20 * max(0, math.sin(ph + math.pi + 0.6))
    else:
        stepL, stepR, liftL, liftR = -0.30, 0.34, 0, 0
    hip_y = 1.38
    for (hx, fx, lift) in [(-0.34, -0.34 + stepL, liftL), (0.34, 0.34 + stepR, liftR)]:
        hip = C(hx, hip_y); foot = C(fx, lift)
        knee = ((hip[0] + foot[0]) / 2 + 0.10 * u, (hip[1] + foot[1]) / 2)
        drw.line([hip, knee, foot], fill=style["trousers"], width=max(2, int(0.17 * u)), joint="curve")
        # boot: horizontal toe
        drw.line([foot, (foot[0] + 0.30 * u, foot[1] + 0.02 * u)], fill=(34, 28, 30), width=max(2, int(0.20 * u)))
        drw.ellipse([foot[0] - 0.13 * u, foot[1] - 0.08 * u, foot[0] + 0.13 * u, foot[1] + 0.18 * u], fill=(34, 28, 30))
    # torso (keeps its outline; stripes slide = pattern shift by lean)
    torso = [C(-0.58, 2.52), C(0.58, 2.52), C(0.46, 1.36), C(-0.46, 1.36)]
    drw.polygon(torso, fill=style["coat"], outline=INK_PLUM, width=max(2, int(0.07 * u)))
    if style.get("stripes"):
        shift = 0.18 * math.sin(lean * 6)
        for k in range(5):
            yy = 1.55 + k * 0.22 + shift * 0.2
            hw = lerp(0.47, 0.57, (yy - 1.36) / 1.16)
            drw.line([C(-hw, yy), C(hw, yy)], fill=style["trim"], width=max(2, int(0.10 * u)))
    if is_captain:  # shirt V + gold buttons
        drw.polygon([C(-0.20, 2.52), C(0.20, 2.52), C(0, 1.80)], fill=(246, 240, 226))
        for yy in (2.30, 2.02, 1.74):
            b = C(0.16, yy); drw.ellipse([b[0] - 0.05 * u, b[1] - 0.05 * u, b[0] + 0.05 * u, b[1] + 0.05 * u], fill=style["trim"])
    # arms: sleeve upper, skin forearm, ink-dot hand exactly on target
    hands = pose.get("hands") or [("angle", -0.3, 0.5), ("angle", 0.3, -0.5)]
    for idx, spec in enumerate(hands):
        side = -1 if idx == 0 else 1
        sx, sy = side * 0.56, 2.38
        S = C(sx, sy)
        if spec[0] == "world":
            T = W2C(spec[1])
        elif spec[0] == "card":
            T = spec[1]
        else:  # angle: radians-ish direction in card space (x right, y up)
            ang = spec[1]  # 0 = down-ish convention from starter armR/armL tuned visually
            # convert: angle measured from straight-down, positive toward outside-up
            dx = math.sin(ang) * side if idx == 1 else math.sin(ang)
            dy = -math.cos(ang)
            if idx == 0: dx = -math.sin(ang) * -1
            T = (sx + (dx if idx == 1 else -dx) * 1.15, sy + dy * 1.15) if False else (sx + math.sin(ang) * (1 if idx else -1) * 1.12, sy - math.cos(ang) * 1.12)
            # simpler explicit mapping used by poses above via trial angles:
            T = (sx + math.sin(spec[1]) * 1.12 * (1 if idx == 1 else -1) * -1 * -1, sy - math.cos(spec[1]) * 1.12)
            if idx == 0: T = (sx - math.sin(spec[1]) * 1.12, sy - math.cos(spec[1]) * 1.12)
            else: T = (sx + math.sin(spec[1]) * 1.12, sy - math.cos(spec[1]) * 1.12)
        Tx, Ty = T
        # two-bone elbow, bend downward/outward
        m = ((sx + Tx) / 2, (sy + Ty) / 2)
        d = math.hypot(Tx - sx, Ty - sy); L = 0.62
        h = math.sqrt(max(0.02, L * L - (d / 2) ** 2)) if d < 2 * L else 0.05
        vx, vy = (Tx - sx) / (d + 1e-6), (Ty - sy) / (d + 1e-6)
        bend = -1 if idx == 0 else 1
        E = (m[0] - vy * h * bend * -1, m[1] + vx * h * bend * -1)
        # elbow should bow DOWN mostly: force ey lower
        E = (m[0] + (0.18 if idx else -0.18), m[1] - h * 0.9 - 0.05)
        Sp, Ep, Tp = C(sx, sy), C(E[0], E[1]), C(Tx, Ty)
        drw.line([Sp, Ep], fill=style["coat"] if not style.get("stripes") else (240, 232, 214), width=max(2, int(0.24 * u)), joint="curve")
        drw.line([Ep, Tp], fill=(250, 226, 198), width=max(2, int(0.15 * u)), joint="curve")
        drw.ellipse([Tp[0] - 0.15 * u, Tp[1] - 0.15 * u, Tp[0] + 0.15 * u, Tp[1] + 0.15 * u], fill=INK_PLUM)
        if is_captain and spec[0] == "card" and idx == 1 and f >= 246:  # thumbs up
            drw.line([Tp, (Tp[0], Tp[1] - 0.34 * u)], fill=INK_PLUM, width=max(2, int(0.13 * u)))
    # ---- head: bean, always faces camera, fixed shine, 1f face swaps
    drop = pose.get("head_drop", 0.0)
    hcx, hcy = (0.0 + tilt * 0.4), (3.02 - drop)
    hw_, hh_ = 0.56 * 1.12, 0.52 * 1.12   # half width/height in u (bean h/w ~0.94, readable size)
    def bean(scale=1.0, tiltang=0.0):
        pts = []
        for i in range(28):
            th = 2 * math.pi * i / 28
            taper = 1 - 0.24 * (max(0.0, -math.sin(th)) ** 1.6)      # narrower chin
            x = math.cos(th) * hw_ * taper * scale
            y = math.sin(th) * hh_ * (1 + 0.10 * max(0.0, math.sin(th))) * scale  # pointier crown
            xr = x + y * math.sin(tiltang); yr = y * math.cos(tiltang)
            pts.append(C(hcx + xr, hcy + yr))
        return pts
    drw.polygon(bean(1.09), fill=INK_PLUM)
    face_pts = bean(1.0)
    drw.polygon(face_pts, fill=FACE_CREAM)
    # face shadow side follows the lamp (right side = away from sun-left)
    lamp_shade = 0.38
    sh_pts = []
    # right half of bean outline (top centre -> right -> bottom centre)
    raw = []
    for i in range(28):
        th = 2 * math.pi * i / 28
        if math.cos(th) >= -0.02:
            taper = 1 - 0.24 * (max(0.0, -math.sin(th)) ** 1.6)
            raw.append((hcx + math.cos(th) * hw_ * taper * 0.99, hcy + math.sin(th) * hh_ * (1 + 0.10 * max(0.0, math.sin(th)))))
    raw.sort(key=lambda p: -p[1])
    shade_col = tuple(int(FACE_CREAM[i] * (1 - lamp_shade) + (168, 152, 196)[i] * lamp_shade) for i in range(3))
    poly = [C(hcx, hcy + hh_ * 1.10)] + [C(x, y) for (x, y) in raw] + [C(hcx, hcy - hh_ * 0.98)]
    drw.polygon(poly, fill=shade_col)
    # beard for captain (grey chin)
    if style.get("beard"):
        bd = []
        for i in range(13):
            th = math.pi + math.pi * i / 12
            taper = 1 - 0.24 * (max(0.0, -math.sin(th)) ** 1.6)
            bd.append(C(hcx + math.cos(th) * hw_ * taper * 0.98, hcy + math.sin(th) * hh_ * 0.98))
        bd.append(C(hcx, hcy - hh_ * 0.55))
        drw.polygon(bd, fill=(214, 210, 202))
    # fixed shine (every head, every frame)
    sh_c = C(hcx - 0.30, hcy + 0.34)
    drw.ellipse([sh_c[0] - 0.20 * u, sh_c[1] - 0.11 * u, sh_c[0] + 0.20 * u, sh_c[1] + 0.11 * u], fill=(255, 255, 255))
    # hat
    if style["hat"] == "tricorn":
        crown = []
        for i in range(13):
            th = math.pi * i / 12
            crown.append(C(hcx + math.cos(th) * hw_ * 0.92, hcy + 0.34 + math.sin(th) * hh_ * 0.62))
        crown += [C(hcx + hw_ * 0.92, hcy + 0.36), C(hcx - hw_ * 0.92, hcy + 0.36)]
        drw.polygon(crown, fill=(28, 24, 32), outline=INK_PLUM)
        brim = [C(hcx - 0.92, hcy + 0.34), C(hcx - 0.70, hcy + 0.44), C(hcx + 0.70, hcy + 0.44), C(hcx + 0.92, hcy + 0.34),
                C(hcx + 0.58, hcy + 0.28), C(hcx - 0.58, hcy + 0.28)]
        drw.polygon(brim, fill=(28, 24, 32), outline=INK_PLUM)
        drw.line([C(hcx - 0.78, hcy + 0.36), C(hcx + 0.78, hcy + 0.36)], fill=style["trim"], width=max(2, int(0.06 * u)))
        cock = C(hcx + (0.40 if f < FIRE_F else 0.40 + 0.1 * math.exp(-(f - FIRE_F) / 14) * math.sin((f - FIRE_F) * 0.6)), hcy + 0.72)
        drw.ellipse([cock[0] - 0.09 * u, cock[1] - 0.09 * u, cock[0] + 0.09 * u, cock[1] + 0.09 * u], fill=(170, 40, 46))
    else:  # bandana + knot tails (pop on the boom)
        band = []
        for i in range(13):
            th = math.pi * i / 12
            band.append(C(hcx + math.cos(th) * hw_ * 1.02, hcy + 0.18 + math.sin(th) * hh_ * 0.92))
        band += [C(hcx + hw_, hcy + 0.16), C(hcx - hw_, hcy + 0.16)]
        drw.polygon(band, fill=style["trim"], outline=INK_PLUM)
        kp = pose.get("knot_pop", 0.0)
        kt = C(hcx + hw_ * 1.0, hcy + 0.22 + kp * 0.5 + 0.05 * math.sin(f * 0.5))
        drw.polygon([kt, (kt[0] + 0.30 * u, kt[1] + 0.16 * u), (kt[0] + 0.10 * u, kt[1] + 0.34 * u)], fill=style["trim"], outline=INK_PLUM)
    # face features (expressions swap in 1 frame and hold)
    expr = pose.get("expr", "calm")
    ey = hcy + 0.10; edx = 0.16
    def eye(cx, kind):
        e = C(cx, ey)
        r = 0.062 * u
        if kind == "dot":
            drw.ellipse([e[0] - r, e[1] - r, e[0] + r, e[1] + r], fill=INK_PLUM)
        elif kind == "wide":
            rw = 0.115 * u
            drw.ellipse([e[0] - rw, e[1] - rw * 1.25, e[0] + rw, e[1] + rw * 1.25], fill=(255, 255, 255), outline=INK_PLUM, width=max(1, int(0.035 * u)))
            drw.ellipse([e[0] - r * 0.55, e[1] - r * 0.55, e[0] + r * 0.55, e[1] + r * 0.55], fill=INK_PLUM)
        elif kind == "squeeze":
            drw.line([(e[0] - 0.10 * u, e[1]), (e[0], e[1] - 0.07 * u), (e[0] + 0.10 * u, e[1])], fill=INK_PLUM, width=max(2, int(0.05 * u)))
        elif kind == "wink":
            drw.line([(e[0] - 0.10 * u, e[1]), (e[0] + 0.10 * u, e[1])], fill=INK_PLUM, width=max(2, int(0.05 * u)))
    def brow(cx, ang):
        b = C(cx, ey + 0.24)
        drw.line([(b[0] - 0.13 * u, b[1] - ang * 0.05 * u), (b[0] + 0.13 * u, b[1] + ang * 0.05 * u)], fill=INK_PLUM, width=max(2, int(0.055 * u)))
    mouth_y = hcy - 0.30
    M = C(hcx, mouth_y)
    if expr == "chew":
        off = 0.10 * u if (f // 8) % 2 == 0 else -0.10 * u
        drw.ellipse([M[0] - 0.13 * u + off, M[1] - 0.07 * u, M[0] + 0.13 * u + off, M[1] + 0.07 * u], fill=INK_PLUM)
        eye(hcx - edx, "dot"); eye(hcx + edx, "dot"); brow(hcx - edx, 0.3); brow(hcx + edx, -0.3)
    elif expr == "strain":
        eye(hcx - edx, "squeeze"); eye(hcx + edx, "squeeze"); brow(hcx - edx, -1); brow(hcx + edx, 1)
        drw.rectangle([M[0] - 0.20 * u, M[1] - 0.09 * u, M[0] + 0.20 * u, M[1] + 0.09 * u], fill=(255, 255, 255), outline=INK_PLUM, width=max(1, int(0.04 * u)))
        for k in range(1, 4):
            xx = M[0] - 0.20 * u + k * 0.10 * u
            drw.line([(xx, M[1] - 0.09 * u), (xx, M[1] + 0.09 * u)], fill=INK_PLUM, width=max(1, int(0.03 * u)))
    elif expr == "shock":
        eye(hcx - edx, "wide"); eye(hcx + edx, "wide"); brow(hcx - edx, 1.2); brow(hcx + edx, -1.2)
        drw.ellipse([M[0] - 0.11 * u, M[1] - 0.16 * u, M[0] + 0.11 * u, M[1] + 0.16 * u], fill=INK_PLUM)
    elif expr == "peek":
        eye(hcx - edx, "wide"); eye(hcx + edx, "wink"); brow(hcx - edx, 1); brow(hcx + edx, -0.4)
        drw.line([(M[0] - 0.10 * u, M[1]), (M[0] + 0.12 * u, M[1] + 0.03 * u)], fill=INK_PLUM, width=max(2, int(0.05 * u)))
    elif expr in ("smug", "grin", "cheer"):
        eye(hcx - edx, "dot"); eye(hcx + edx, "dot"); brow(hcx - edx, 0.25); brow(hcx + edx, -0.25)
        if expr == "smug":
            drw.line([(M[0] - 0.16 * u, M[1] + 0.02 * u), (M[0] + 0.08 * u, M[1] + 0.02 * u), (M[0] + 0.20 * u, M[1] - 0.05 * u)], fill=INK_PLUM, width=max(2, int(0.05 * u)))
        else:
            drw.pieslice([M[0] - 0.24 * u, M[1] - 0.22 * u, M[0] + 0.24 * u, M[1] + 0.22 * u], start=15, end=165, fill=(255, 255, 255), outline=INK_PLUM, width=max(1, int(0.04 * u)))
            for k in range(1, 4):
                xx = M[0] - 0.12 * u + k * 0.08 * u
                drw.line([(xx, M[1] + 0.02 * u), (xx, M[1] - 0.12 * u)], fill=INK_PLUM, width=max(1, int(0.025 * u)))
    else:  # calm / focus
        eye(hcx - edx, "dot"); eye(hcx + edx, "dot"); brow(hcx - edx, 0.2); brow(hcx + edx, -0.2)
        drw.line([(M[0] - 0.12 * u, M[1]), (M[0] + 0.12 * u, M[1])], fill=INK_PLUM, width=max(2, int(0.045 * u)))

# ---------------------------------------------------------------- frame render
def sky_image(W, H):
    img = Image.new("RGB", (W, H))
    top = (96, 140, 205); mid = (196, 168, 168); hor = HORIZON
    px = img.load()
    arr = np.zeros((H, W, 3), dtype=np.uint8)
    for y in range(H):
        t = y / max(1, H - 1)
        if t < 0.55:
            k = t / 0.55; col = tuple(top[i] * (1 - k) + mid[i] * k for i in range(3))
        else:
            k = (t - 0.55) / 0.45; col = tuple(mid[i] * (1 - k) + hor[i] * k for i in range(3))
        arr[y, :, :] = col
    return Image.fromarray(arr)

def draw_polys(img, drw, polys, cam, S):
    items = []
    for (verts, base, ink) in polys:
        proj = [cam.project(v) for v in verts]
        if any(p is None for p in proj): continue
        if min(p[2] for p in proj) < 1.6: continue
        xs = [p[0] for p in proj]; ys = [p[1] for p in proj]
        if max(xs) - min(xs) > 9 * cam.W or max(ys) - min(ys) > 9 * cam.H: continue
        depth = sum(p[2] for p in proj) / len(proj)
        items.append((depth, proj, shade(base, verts, depth), ink))
    items.sort(key=lambda x: -x[0])
    for (depth, proj, col, ink) in items:
        pts = [(p[0], p[1]) for p in proj]
        drw.polygon(pts, fill=col)
        if ink:
            wdt = max(1, int(round((2.8 * S) * min(1.8, max(0.45, 9.0 / max(depth, 1))))))
            drw.line(pts + [pts[0]], fill=INK_PLUM, width=wdt, joint="curve")
    return items

def screen_pt(cam, p):
    pr = cam.project(p)
    return None if pr is None else (pr[0], pr[1], pr[2], pr[3])

def render_frame(f, W, H, sky, static, fonts):
    S = W / 1080.0
    img = sky.copy()
    cam = camera_at(f, W, H)
    overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)
    # sun glow (world dir) + disc
    sp = screen_pt(cam, cam.eye + TO_SUN * 60)
    if sp:
        for rr, al in [(150, 40), (95, 70), (52, 120)]:
            r = rr * S * (1900 / max(sp[2], 1)) * 0.4 + rr * S * 0.5
            od.ellipse([sp[0] - r, sp[1] - r, sp[0] + r, sp[1] + r], fill=(255, 205, 130, al))
        r = 26 * S
        od.ellipse([sp[0] - r, sp[1] - r, sp[0] + r, sp[1] + r], fill=(255, 236, 190, 255))
    drw = ImageDraw.Draw(img)
    polys = []
    polys += build_sea(f)
    polys += static
    polys += build_clouds(f)
    polys += build_sail(f)
    polys += build_cannon(recoil_at(f))
    polys += build_boat(f)
    # hero ball (haul / load / flight / bucketed)
    bp = ball_pos(f)
    sphere(polys, bp, 0.37, (50, 48, 60), seg=12, rings=8, ink=0)
    draw_polys(img, drw, polys, cam, S)
    # rigging lines (screen space, after world)
    rig = [(V(-4.3, DECK_Y + 7.4, -1.3), V(-7.2, DECK_Y + 0.4, -1.0)),
           (V(-4.3, DECK_Y + 7.4, -1.3), V(-1.2, DECK_Y + 0.3, -2.4)),
           (V(-4.3, DECK_Y + 7.4, -1.3), V(-4.3, DECK_Y + 0.3, 2.4))]
    for (a, b) in rig:
        pa, pb = screen_pt(cam, a), screen_pt(cam, b)
        if pa and pb:
            drw.line([(pa[0], pa[1]), (pb[0], pb[1])], fill=(58, 50, 58), width=max(1, int(2 * S)))
    # lantern warm pool on deck (screen blob at lantern base)
    lp = screen_pt(cam, V(-1.9, DECK_Y + 0.05, -2.1))
    if lp:
        r = 1.5 * lp[3]
        od.ellipse([lp[0] - r, lp[1] - r * 0.32, lp[0] + r, lp[1] + r * 0.32], fill=(255, 190, 105, 55))
    # characters (cards always face camera)
    draw_card(drw, od, cam, sailor_pose(f), SAILOR_STYLE, f, False)
    draw_card(drw, od, cam, captain_pose(f), CAPTAIN_STYLE, f, True)
    # ball fixed shine
    bpp = screen_pt(cam, bp)
    if bpp:
        rr = 0.37 * bpp[3]
        drw.ellipse([bpp[0] - rr * 0.42, bpp[1] - rr * 0.62, bpp[0] - rr * 0.14, bpp[1] - rr * 0.38], fill=(235, 240, 248))
        drw.ellipse([bpp[0] - rr, bpp[1] - rr, bpp[0] + rr, bpp[1] + rr], outline=INK_PLUM, width=max(2, int(3.5 * S)))
    for bc3 in [V(0.55, DECK_Y + 0.30, -1.55), V(1.15, DECK_Y + 0.30, -1.55), V(0.85, DECK_Y + 0.30, -1.55), V(0.85, DECK_Y + 0.80, -1.55)]:
        pp2 = screen_pt(cam, bc3)
        if pp2:
            rr2 = 0.30 * pp2[3]
            drw.ellipse([pp2[0] - rr2, pp2[1] - rr2, pp2[0] + rr2, pp2[1] + rr2], outline=INK_PLUM, width=max(1, int(2.5 * S)))
    # muzzle flash: starburst frame 180 only, small tongue 181
    if f in (FIRE_F, FIRE_F + 1):
        mp = screen_pt(cam, muzzle_world(recoil_at(f)))
        if mp:
            rng = random.Random(7)
            scale = (0.55 if f == FIRE_F else 0.28) * mp[3]
            star = []
            for i in range(16):
                ang = 2 * math.pi * i / 16
                rad = scale * (0.85 if i % 2 == 0 else 0.32) * (0.8 + rng.random() * 0.4)
                star.append((mp[0] + math.cos(ang) * rad * 1.5, mp[1] + math.sin(ang) * rad))
            od.polygon(star, fill=(255, 214, 110, 255 if f == FIRE_F else 200))
            od.ellipse([mp[0] - 0.4 * scale, mp[1] - 0.4 * scale, mp[0] + 0.4 * scale, mp[1] + 0.4 * scale], fill=(255, 246, 220, 255))
    # smoke puffs drifting from muzzle f180..215
    if f >= FIRE_F:
        rng = random.Random(99)
        d = cannon_dir()
        for i in range(9):
            age = (f - FIRE_F) / FPS - i * 0.06
            if age < 0 or age > 1.1: continue
            pos = muzzle_world(0) + d * (0.4 + age * 2.2) + V(rng.uniform(-.2, .2), age * 1.1 + rng.uniform(-.1, .3), rng.uniform(-.2, .2))
            pp = screen_pt(cam, pos)
            if not pp: continue
            r = (0.20 + age * 0.55) * pp[3]
            al = int(105 * max(0, 1 - age / 1.1))
            od.ellipse([pp[0] - r, pp[1] - r * 0.75, pp[0] + r, pp[1] + r * 0.75], fill=(238, 232, 228, al))
    # splash droplets + sea rings at landing
    if f >= LAND_F:
        age = (f - LAND_F) / FPS
        bc = boat_bucket_world(f)[0]
        rng = random.Random(5)
        for i in range(16):
            a = rng.uniform(0, 2 * math.pi); sp = rng.uniform(0.5, 1.6)
            tt = age + rng.uniform(0, 0.05)
            pos = bc + V(math.cos(a) * sp * tt * 1.6, 1.8 * tt - 3.4 * tt * tt, math.sin(a) * sp * tt * 1.6)
            if pos[1] < 0.2: continue
            pp = screen_pt(cam, pos)
            if not pp: continue
            r = max(2, int(0.05 * pp[3]))
            od.ellipse([pp[0] - r, pp[1] - r, pp[0] + r, pp[1] + r], fill=(210, 240, 250, 230))
        if age < 1.2:
            pp = screen_pt(cam, V(bc[0], 0.12, bc[2]))
            if pp:
                for k in range(3):
                    r = (0.5 + age * 2.2 + k * 0.55) * pp[3]
                    od.ellipse([pp[0] - r, pp[1] - r * 0.30, pp[0] + r, pp[1] + r * 0.30], outline=(230, 248, 252, int(200 * (1 - age / 1.2))), width=max(2, int(4 * S)))
    img = Image.alpha_composite(img.convert("RGBA"), overlay).convert("RGB")
    drw = ImageDraw.Draw(img)
    # caption (word card, pop-settle, band clear of faces, ~72% height)
    cap = caption_at(f)
    if cap:
        txt, alpha_k, sc = cap
        font = fonts["caption"]
        tw = drw.textlength(txt, font=font)
        cx, cy = W / 2, H * 0.74
        size_scale = sc
        # cheap pop: draw at scaled font if needed (pre-sized fonts dict by integer scale steps)
        fnt = fonts["caption_big"] if sc > 1.12 else font
        tw = drw.textlength(txt, font=fnt)
        x, y = cx - tw / 2, cy
        for (dx, dy) in [(4 * S, 4 * S), (-3 * S, 3 * S), (0, 5 * S)]:
            drw.text((x + dx, y + dy), txt, font=fnt, fill=INK_PLUM)
        drw.text((x, y), txt, font=fnt, fill=(255, 250, 240))
    # gentle vignette (painted finish, not a grey wash)
    return img

# ---------------------------------------------------------------- audio
def make_audio(path):
    sr = 48000; dur = NF / FPS; n = int(sr * dur)
    t = np.arange(n) / sr
    mix = np.zeros(n)
    rng = np.random.default_rng(42)
    def note(f0, start, length, gain, decay=4.0):
        i0 = int(start * sr); L = int(length * sr)
        tt = np.arange(L) / sr
        env = np.exp(-decay * tt) * (1 - np.exp(-tt * 300))
        sig = (np.sin(2 * np.pi * f0 * tt) + 0.4 * np.sin(4 * np.pi * f0 * tt) + 0.15 * np.sin(6 * np.pi * f0 * tt)) * env * gain
        mix[i0:i0 + L] += sig[:max(0, n - i0)]
    # pirate pluck riff on the 120 BPM grid: Am Am F G, bass each beat, melody 8ths-ish
    chords = [(110, 220, 261.6), (110, 220, 261.6), (87.3, 174.6, 220), (98, 196, 246.9)]
    mel = [440, 523.3, 659.3, 523.3, 440, 392, 440, 523.3, 440, 523.3, 659.3, 783.99, 659.3, 523.3, 440, 392]
    for beat in range(20):
        ch = chords[(beat // 2) % 4]
        note(ch[0] / 2, beat * 0.5, 0.45, 0.16, 3.0)
        if beat % 2 == 0:
            note(ch[1], beat * 0.5, 0.4, 0.07, 5.0); note(ch[2], beat * 0.5, 0.25, 0.05, 6.0)
        note(mel[beat % 16], beat * 0.5 + 0.0, 0.3, 0.05, 7.0)
        if beat % 2 == 1: note(mel[(beat + 5) % 16], beat * 0.5 + 0.25, 0.25, 0.035, 7.0)
    # heave thuds f0..115 every 17f
    for hf in range(4, 115, 17):
        note(72, hf / FPS, 0.18, 0.18, 18.0)
    # pat ticks at load (f~136,144)
    for pf in (136, 144):
        note(660, pf / FPS, 0.12, 0.12, 22.0)
    # FIRE boom at beat 12 (6.0 s): noise burst + falling sine, shared clock with flash/recoil
    i0 = int(6.0 * sr); L = int(0.9 * sr); tt = np.arange(L) / sr
    boom = (rng.standard_normal(L) * 0.6 + np.sin(2 * np.pi * (110 * np.exp(-tt * 3) + 38) * tt) * 1.2) * np.exp(-tt * 4.5)
    mix[i0:i0 + L] += boom * 0.7
    # riser before fire
    L2 = int(0.5 * sr); tt2 = np.arange(L2) / sr
    mix[int(5.5 * sr):int(5.5 * sr) + L2] += np.sin(2 * np.pi * (220 + 660 * tt2) * tt2) * np.exp(-(0.5 - tt2) * 6) * 0.05
    # splash at landing f238
    i0 = int(LAND_F / FPS * sr); L = int(0.55 * sr); tt = np.arange(L) / sr
    noise = rng.standard_normal(L)
    smooth_n = np.convolve(noise, np.ones(120) / 120, mode="same")
    mix[i0:i0 + L] += smooth_n * np.exp(-tt * 7) * 0.9 + noise * np.exp(-tt * 16) * 0.25
    # cheer pop at f246
    note(880, 246 / FPS, 0.15, 0.10, 14.0); note(1174, 252 / FPS, 0.2, 0.09, 12.0)
    mix = np.tanh(mix * 1.15)
    peak = np.max(np.abs(mix)) or 1
    mix = mix / peak * 0.89
    pcm = (mix * 32767).astype(np.int16)
    with wave.open(path, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr); w.writeframes(pcm.tobytes())
    return peak

# ---------------------------------------------------------------- main
def load_fonts(W):
    base = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
    big = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
    return {"caption": ImageFont.truetype(base, max(14, int(W * 0.082))),
            "caption_big": ImageFont.truetype(big, max(16, int(W * 0.100)))}

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--size", default="1080x1920")
    ap.add_argument("--ss", type=int, default=1)
    ap.add_argument("--frames", default="all", help="all | a-b | comma list")
    ap.add_argument("--stills", default="", help="dir to write stills (implies frame list)")
    ap.add_argument("--out", default="rick-bloodshot/out/rick_bloodshot_short.mp4")
    ap.add_argument("--skip-audio", action="store_true")
    args = ap.parse_args()
    W0, H0 = [int(x) for x in args.size.split("x")]
    W, H = W0 * args.ss, H0 * args.ss
    if args.frames == "all":
        flist = list(range(NF))
    elif "-" in args.frames and "," not in args.frames:
        a, b = args.frames.split("-"); flist = list(range(int(a), int(b) + 1))
    else:
        flist = [int(x) for x in args.frames.split(",")]
    if args.stills: os.makedirs(args.stills, exist_ok=True)
    sky = sky_image(W, H); static = build_static(); fonts = load_fonts(W)
    prev_small = None; diffs = []; qa_lines = []
    ffmpeg = shutil.which("ffmpeg") or None
    if not ffmpeg:
        try:
            import imageio_ffmpeg; ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
        except Exception:
            ffmpeg = None
    proc = None; tmp_video = None
    if not args.stills and ffmpeg:
        tmp_video = args.out + ".video.mp4"
        proc = subprocess.Popen([ffmpeg, "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W0}x{H0}",
                                 "-r", str(FPS), "-i", "-", "-an", "-c:v", "libx264", "-crf", "17",
                                 "-preset", "medium", "-pix_fmt", "yuv420p", tmp_video],
                                stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for f in flist:
        img = render_frame(f, W, H, sky, static, fonts)
        if args.ss > 1: img = img.resize((W0, H0), Image.LANCZOS)
        # QA: motion meter (still_frame spirit) — mean abs diff vs previous frame
        small = np.asarray(img.resize((135, 240)), dtype=float)
        if prev_small is not None:
            d = float(np.mean(np.abs(small - prev_small)))
            diffs.append((f, d))
        else:
            diffs.append((f, 0.0))
        prev_small = small
        mean_lum = float(small.mean())
        if not args.stills:
            if proc: proc.stdin.write(np.asarray(img, dtype=np.uint8).tobytes())
        else:
            img.save(os.path.join(args.stills, f"f{f:03d}.png"))
        if f % 30 == 0 or f == flist[-1]:
            print(f"frame {f}/{NF} lum={mean_lum:.1f}", flush=True)
    if proc:
        proc.stdin.close(); proc.wait()
    # audio + mux
    if not args.stills and not args.skip_audio and ffmpeg and tmp_video and os.path.exists(tmp_video):
        wavp = args.out + ".wav"
        make_audio(wavp)
        subprocess.run([ffmpeg, "-y", "-i", tmp_video, "-i", wavp, "-map", "0:v:0", "-map", "1:a:0",
                        "-c:v", "copy", "-c:a", "aac", "-b:a", "160k", "-shortest", args.out],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
        os.remove(tmp_video)
        print("audio muxed:", args.out)
    elif tmp_video and os.path.exists(tmp_video):
        shutil.move(tmp_video, args.out)
    # QA report
    if diffs and flist == list(range(NF)):
        vals = [d for (_, d) in diffs[1:]]
        win = []
        for s in range(0, NF - 15, 15):
            seg = [d for (f, d) in diffs if s <= f < s + 15]
            win.append(sum(seg) / max(1, len(seg)))
        qa = ["# QA — ONE CANNONBALL TOO MANY (preview renderer)",
              f"frames rendered: {len(flist)} @ {W0}x{H0} {FPS}fps",
              f"mean frame-diff (135x240 meter): {np.mean(vals):.2f}  min-window(0.5s): {min(win):.2f}  max: {max(win):.2f}",
              f"windows below 0.8 (frozen-risk): {sum(1 for w in win if w < 0.8)}/{len(win)}",
              f"f180 diff (fire accent): {[d for (f,d) in diffs if f==180]}",
              "checks: frame0 hook / hands-on-ball f0,f90 / ball-on-muzzle f150 / fire f180 / bucket f240 — see stills sheet"]
        qpath = os.path.join(os.path.dirname(args.out) or ".", "qa.txt")
        open(qpath, "w").write("\n".join(qa) + "\n")
        print("\n".join(qa))

if __name__ == "__main__":
    main()
main()

