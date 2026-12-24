"""The fan the housing has to fit: released STEPs plus simple stand-ins, as manifolds.

Everything is in the STEP frame. Rotating parts turn about the Z axis.
"""

import math
from pathlib import Path

import cadquery as cq
import manifold3d as m3
import numpy as np

import model as M
from params import (
    BOLT_HEAD_Z, CABLE_ANGLE, CARRIER_Z1, HALL_CONNECTOR_H, HUB_BOT_Z, HUB_TOP_Z, SHELL_R,
    Params, polar,
)

CAD = Path(__file__).resolve().parent.parent
ARMS = M.ARMS

# ---------- blade v3 (docs/blade-v2.md, cad/bp100_envelope_check.py) ----------
STATIONS = np.array([
    (120, 81, 16.7, 0, 0), (180, 100, 15.0, 0, 0), (250, 118, 13.0, 0, 0), (330, 112, 11.5, 0, 0),
    (420, 94, 10.0, 0, 0), (500, 76, 9.0, 0, -3), (556, 40, 8.5, -6, -6), (557.5, 18, 8.5, -7, -6.4),
], float)
PITCH_Z = 124.2
N = 32


def _foil(c, tw, ys, zr):
    """NACA 6407 as (y, up) points, TE upper -> LE -> TE lower."""
    th = math.radians(tw)
    x = 0.5 * (1 + np.cos(np.linspace(0, math.pi, N)))
    x = np.concatenate([x, x[-2::-1]])
    sg = np.concatenate([np.ones(N), -np.ones(N - 1)])
    m, p, t = 0.06, 0.4, 0.07
    yc = np.where(x < p, m / p**2 * (2 * p * x - x * x), m / (1 - p) ** 2 * ((1 - 2 * p) + 2 * p * x - x * x))
    dy = np.where(x < p, 2 * m / p**2 * (p - x), 2 * m / (1 - p) ** 2 * (p - x))
    yt = t / 0.2 * (0.2969 * np.sqrt(x) - 0.126 * x - 0.3516 * x**2 + 0.2843 * x**3 - 0.1036 * x**4)
    a = np.arctan(dy)
    px = (x - sg * yt * np.sin(a) - 0.30) * c
    py = (yc + sg * yt * np.cos(a) - 0.05625) * c
    y = ys - px * math.cos(th) - py * math.sin(th)
    v = zr - px * math.sin(th) + py * math.cos(th)
    # keep a printable trailing edge
    v[0] += 0.25
    v[-1] -= 0.25
    return np.stack([y, v], 1)


def _rect():
    """Root rectangle with the same point count and corner indices as the guided loft."""
    c = [(-25, 6, 0), (25, 6, N - 3), (25, -6, N + 1), (-25, -6, 2 * N - 2)]
    out = np.zeros((2 * N - 1, 2))
    for (y0, v0, i0), (y1, v1, i1) in zip(c, c[1:]):
        for i in range(i0, i1 + 1):
            f = (i - i0) / (i1 - i0)
            out[i] = (y0 + f * (y1 - y0), v0 + f * (v1 - v0))
    return out


def blade_section(r):
    if r <= 96:
        return _rect()
    if r < 120:
        s = (r - 96) / 24
        h = 3 * s * s - 2 * s**3
        a, b = _rect(), _foil(*STATIONS[0][1:])
        return a + h * (b - a)
    from scipy.interpolate import PchipInterpolator

    return _foil(*PchipInterpolator(STATIONS[:, 0], STATIONS[:, 1:])(min(r, 557.5)))


def blade_manifold(r_end=557.5):
    rs = [r for r in [52, 96, 99, 102, 105, 108, 111, 114, 117, 120, *range(130, 551, 10), 553, 556, 557.5] if r <= r_end]
    k = 2 * N - 1
    v, f = [], []
    for r in rs:
        s = blade_section(r)
        x = np.full(k, float(r))
        if r == 52:  # concave inner end, r52 about the fan axis
            x = np.sqrt(52.0**2 - s[:, 0] ** 2)
        v.append(np.stack([x, s[:, 0], s[:, 1] - PITCH_Z], 1))
    for j in range(len(rs) - 1):
        for i in range(k):
            a, b = j * k + i, j * k + (i + 1) % k
            f += [(a, b, a + k), (b, b + k, a + k)]
    # cap each end as a strip between upper and lower surface
    for base, flip in ((0, False), ((len(rs) - 1) * k, True)):
        tri = []
        for i in range(N - 1):
            u0, u1, l0, l1 = i, i + 1, k - 1 - i, k - 2 - i
            tri += [(u0, l0, u1), (u1, l0, l1)] if u1 != l1 else [(u0, l0, u1)]
        f += [tuple(base + q for q in (t[::-1] if flip else t)) for t in tri]
    man = m3.Manifold(m3.Mesh(np.concatenate(v).astype(np.float32), np.array(f, np.uint32)))
    if man.volume() < 0:
        man = m3.Manifold(m3.Mesh(np.concatenate(v).astype(np.float32), np.array(f, np.uint32)[:, ::-1]))
    assert man.status() == m3.Error.NoError and man.volume() > 0, man.status()
    return man


def blade_cutter(P: Params):
    """The column a blade sweeps as the bowl comes straight up, grown by blade_clear."""
    c = P.blade_clear
    wires = []
    for r in (88, 94, 97, 100, 103, 106, 109, 112, 116):
        s = blade_section(r)
        y, z = s[:, 0], PITCH_Z - s[:, 1]
        # dense lower outline
        yy = np.linspace(y.min(), y.max(), 160)
        low = np.full_like(yy, -1e9)
        for i in range(len(y)):
            j = (i + 1) % len(y)
            lo, hi = sorted((y[i], y[j]))
            k = (yy >= lo - 1e-9) & (yy <= hi + 1e-9)
            if hi - lo < 1e-9:
                low[k] = np.maximum(low[k], max(z[i], z[j]))
            else:
                low[k] = np.maximum(low[k], z[i] + (yy[k] - y[i]) / (y[j] - y[i]) * (z[j] - z[i]))
        ys = np.linspace(y.min() - c, y.max() + c, 22)
        pts = []
        for q in ys:
            d = yy - q
            k = np.abs(d) <= c
            pts.append((q, float((low[k] + np.sqrt(np.maximum(c * c - d[k] ** 2, 0))).max()) if k.any() else float(PITCH_Z)))
        poly = [(ys[0], 90.0)] + pts + [(ys[-1], 90.0)]
        wires.append(cq.Wire.makePolygon([cq.Vector(r, a, -b) for a, b in poly], close=True))
    return cq.Workplane(obj=cq.Solid.makeLoft(wires, True))


# ---------- conversion ----------
def to_manifold(w, tol=0.05, ang=0.15):
    if isinstance(w, m3.Manifold):
        return w
    shape = w.val() if isinstance(w, cq.Workplane) else w
    v, t = shape.tessellate(tol, ang)
    v = np.array([p.toTuple() for p in v])
    key = np.round(v, 5)
    uv, inv = np.unique(key, axis=0, return_inverse=True)
    f = inv.ravel()[np.array(t)]
    f = f[(f[:, 0] != f[:, 1]) & (f[:, 1] != f[:, 2]) & (f[:, 0] != f[:, 2])]
    man = m3.Manifold(m3.Mesh64(uv, f.astype(np.uint64))) if hasattr(m3, "Mesh64") else m3.Manifold(m3.Mesh(uv.astype(np.float32), f.astype(np.uint32)))
    if man.status() != m3.Error.NoError:
        raise RuntimeError(f"not manifold: {man.status()}")
    return man


STEPS = ("MP-100", "ST-100", "MC-100", "SP-100", "RH-100")
STEP_MESH = {}  # filled by build.py from its cache


def step(name):
    return cq.importers.importStep(str(CAD / f"{name}_revA.step"))


# ---------- the fan ----------
def static_parts(P: Params, hall=True):
    s = {}
    s["ceiling plate"] = STEP_MESH.get("MP-100") or step("MP-100")
    s["standoffs"] = STEP_MESH.get("ST-100") or step("ST-100")
    heads = None
    for a in (30, 150, 270):
        h = M.cyl(*polar(75, a), 5.5, CARRIER_Z1, 84.0)
        heads = h if heads is None else heads.union(h)
    s["standoff screws"] = heads
    s["motor carrier"] = STEP_MESH.get("MC-100") or step("MC-100")
    s["spindle"] = STEP_MESH.get("SP-100") or step("SP-100")
    s["catcher and nut"] = M.cyl(0, 0, 22, 120.7, 124.1).union(M.cyl(0, 0, 11, 124.1, 139.1)).union(M.cyl(0, 0, 16, 135, 138.2))
    s["motor base"] = M.ring(20, SHELL_R + P.damping, CARRIER_Z1, P.motor_split_z)
    s["controller"] = M.turn(M.box(10, 74, -44, 44, 12, P.controller_z1), 330)
    k = P.controller_r / 86.1
    if abs(k - 1) > 1e-6:
        s["controller"] = M.turn(M.box(10, math.sqrt(P.controller_r**2 - 44**2), -44, 44, 12, P.controller_z1), 330)
    clips = None
    for x, y in ((81.88, -32.89), (87.03, -13.65)):
        c = M.cyl(x, y, 4.0, 6, 12)
        clips = c if clips is None else clips.union(c)
    s["cable clips"] = clips
    s["cable"] = M.turn(M.box(86, 113, -5, 5, 6, 14), CABLE_ANGLE)  # flexible beyond this
    s["tether"] = M.box(-10, 10, 70, 81, 6, 68)
    if hall:
        g = M.hall_board_z(P)
        b = M.box(M.HALL_U - 4, M.HALL_U + 4, -2.5, 21.5, g - 1.6, g)
        b = b.union(M.box(M.HALL_U - 4, M.HALL_U + 3.6, 13.9, 21.5, g, g + HALL_CONNECTOR_H))
        b = b.union(M.box(M.HALL_U - 1.5, M.HALL_U + 1.5, -1.5, 1.5, g, g + 1.12))
        b = b.union(M.box(M.HALL_U - 3, M.HALL_U + 3, 14, 21, g - 5.0, g - 1.6))
        s["Hall board"] = M.turn(b, M.HALL_ANGLE)
        sc = None
        for v in (-6, 6):
            c = M.cyl(71, v, 2.75, CARRIER_Z1 + 4, CARRIER_Z1 + 7.5)
            sc = c if sc is None else sc.union(c)
        sc = sc.union(M._ucyl(2.75, M.HALL_POST[1] + 3.1, M.HALL_POST[1] + 6.6, M.clamp_z(P), M.CLAMP_V))
        s["Hall screws"] = M.turn(sc, M.HALL_ANGLE)
    return s


def rotating_parts(P: Params):
    r = {}
    r["hub"] = STEP_MESH.get("RH-100") or step("RH-100")
    r["motor shell"] = M.ring(20, SHELL_R + P.damping, P.motor_split_z + 0.3, HUB_TOP_Z)
    heads = tails = None
    for a in ARMS:
        for x in (62, 88):
            for y in (-15, 15):
                h = M.turn(M.cyl(x, y, 4.25, BOLT_HEAD_Z, HUB_TOP_Z), a)
                t = M.turn(M.cyl(x, y, 2.5, HUB_BOT_Z, 132.3), a)
                heads = h if heads is None else heads.union(h)
                tails = t if tails is None else tails.union(t)
    r["blade bolts"] = heads.union(tails)
    return r


def blades(P: Params, r_end=557.5):
    b = blade_manifold(r_end)
    out = m3.Manifold()
    for a in ARMS:
        out += b.rotate((0, 0, a))
    return out
