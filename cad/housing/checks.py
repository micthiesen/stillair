"""Collision, clearance, removal-path and printability checks on the built housing."""

import math

import manifold3d as m3
import numpy as np

import fan as F
import model as M
from params import DOOR_LIMIT_Z, HUB_TOP_Z, PANEL_MID, PRINT_X, PRINT_Y, PRINT_Z, Params, polar

FAR = 30.0  # clearances beyond this are reported as ">30"
NEAR = 10.0  # same, for the sweeps, which repeat the search many times
TOUCH = 0.02  # mm3 of overlap treated as contact, not collision


def overlap(a, b):
    return (a ^ b).volume()


def gap(a, b, far=FAR):
    """Closest distance between two solids, 0 when they overlap."""
    if overlap(a, b) > TOUCH:
        return 0.0
    return a.min_gap(b, far)


def rot(m, a):
    return m.rotate((0, 0, a))


def move(m, x=0.0, y=0.0, down=0.0):
    return m.translate((x, y, -down))


class Scene:
    def __init__(self, P: Params, housing: dict):
        self.P = P
        self.h = housing
        self.static = {k: F.to_manifold(w, 0.05, 0.2) for k, w in F.static_parts(P).items()}
        self.rot = {k: F.to_manifold(w, 0.05, 0.2) for k, w in F.rotating_parts(P).items()}
        self.rot["blades"] = F.blades(P, 200)
        self.brackets = {k: v for k, v in housing.items() if k.startswith("bracket")}
        self.legs = {k: v for k, v in housing.items() if k.startswith("leg")}
        self.panels = {k: v for k, v in housing.items() if k.startswith("panel")}
        self.latches = {k: v for k, v in housing.items() if k.startswith("latch")}


# ---------- 1. turning parts against everything that stands still ----------
def sweep(S: Scene, step=4):
    P = S.P
    still = {
        "drum": sum(S.panels.values(), m3.Manifold()),
        "brackets": sum(S.brackets.values(), m3.Manifold()),
        "legs": sum(S.legs.values(), m3.Manifold()),
        "Hall mount": S.h["hall_mount"] + S.h["hall_slide"],
        **{k: S.static[k] for k in ("spindle", "catcher and nut", "Hall board", "Hall screws", "cable", "cable clips", "tether", "controller", "motor carrier", "standoff screws")},
        "motor base (damped)": S.static["motor base"],
    }
    turning = {
        "bowl": S.h["bowl"], "latches": sum(S.latches.values(), m3.Manifold()),
        "hub and bolts": S.rot["hub"] + S.rot["blade bolts"],
        "blades": S.rot["blades"], "motor shell (damped)": S.rot["motor shell"],
    }
    skip = {("hub and bolts", k) for k in ("spindle", "catcher and nut", "controller", "motor carrier", "standoff screws", "motor base (damped)", "tether")}
    skip |= {("motor shell (damped)", k) for k in ("spindle", "motor base (damped)", "motor carrier", "controller", "catcher and nut", "standoff screws")}
    skip |= {("blades", k) for k in ("spindle", "motor carrier", "controller", "standoff screws", "tether")}
    rows = {}
    for a in np.arange(0, 120, step):  # rotor and housing repeat every 120 degrees
        for tn, t in turning.items():
            tr = rot(t, a)
            for sn, s in still.items():
                if (tn, sn) in skip:
                    continue
                g = gap(tr, s, NEAR)
                k = (tn, sn)
                if k not in rows or g < rows[k][0]:
                    rows[k] = (g, float(a))
    limits = {("blades", "drum"): P.blade_axial - 0.3, ("bowl", "drum"): min(P.seam_radial, P.seam_gap) - 0.15}
    return [dict(a=t, b=s, gap=round(g, 2), at=a, need=round(limits.get((t, s), 2.0), 2), ok=g >= limits.get((t, s), 2.0) - 0.01) for (t, s), (g, a) in rows.items()]


# ---------- 2. still parts against each other ----------
def still_pairs(S: Scene):
    P = S.P
    drum = sum(S.panels.values(), m3.Manifold())
    br = sum(S.brackets.values(), m3.Manifold())
    hall = S.h["hall_mount"] + S.h["hall_slide"]
    need = {
        "standoffs": 3.0, "standoff screws": 3.0, "motor carrier": 3.0, "controller": 3.0, "motor base": 3.0,
        "cable": 0.5, "cable clips": 0.8, "tether": 3.0, "Hall board": 3.0,
    }
    rows = []
    legs = sum(S.legs.values(), m3.Manifold())
    for n, part in (("drum", drum), ("brackets", br), ("legs", legs)):
        for k, lim in need.items():
            g = gap(part, S.static[k])
            rows.append(dict(a=n, b=k, gap=round(g, 2), need=lim, ok=g >= lim))
    g = gap(drum, S.static["ceiling plate"])
    rows.append(dict(a="drum", b="ceiling plate", gap=round(g, 2), need=1.2, ok=g >= 1.2))
    g = overlap(br, S.static["ceiling plate"])
    rows.append(dict(a="brackets", b="ceiling plate", gap=0.0, need=0.0, ok=g < TOUCH, note="bolted contact"))
    g = gap(hall, S.static["motor base"])
    rows.append(dict(a="Hall mount", b="motor base", gap=round(g, 2), need=2.0, ok=g >= 2.0))
    for k in S.panels:
        g = gap(S.panels[k], S.brackets["bracket_" + k[-1]])
        rows.append(dict(a=k, b="its bracket", gap=round(g, 2), need=0.35, ok=g >= 0.35, note="filled by tape"))
    for k in S.panels:
        leg = S.legs["leg_" + k[-1]]
        g = gap(S.panels[k], rigid_leg(P, leg, k[-1]))
        rows.append(dict(a=k, b="its leg, arm aside", gap=round(g, 2), need=round(P.grip_t - 0.05, 2), ok=g >= P.grip_t - 0.05, note="cloth tape"))
        ov = overlap(leg, S.brackets["bracket_" + k[-1]])
        rows.append(dict(a="leg " + k[-1], b="its bracket", gap=0.0, need=0.0, ok=ov < TOUCH, note="screwed contact"))
    ks = sorted(S.panels)
    g = min(gap(S.panels[a], S.panels[b]) for a, b in zip(ks, ks[1:] + ks[:1]))
    rows.append(dict(a="panel", b="next panel", gap=round(g, 2), need=round(P.panel_gap - 0.1, 2), ok=g >= P.panel_gap - 0.1))
    return rows


def rigid_leg(P, leg, key):
    """The leg without the end of its arm, which is meant to bend out of a tooth's way."""
    end = F.to_manifold(M.turn(M.box(M.LEG["tooth"][0] + 1.0, 106, -6, 6, M.LEG["tip_z"] - 1, 70), PANEL_MID[key]))
    return leg - end


def rotor_pairs(S: Scene):
    """Bowl and latches against the rotor they ride on."""
    rows = []
    lat = sum(S.latches.values(), m3.Manifold())
    for n, part in (("bowl", S.h["bowl"]), ("latches", lat)):
        for k, m in S.rot.items():
            ov = overlap(part, m)
            g = 0.0 if ov > TOUCH else gap(part, m)
            contact = (n, k) == ("latches", "hub")
            need = {"blades": 0.3, "hub": 0.15, "motor shell": 0.0}.get(k, 0.5)
            rows.append(dict(a=n, b=k, gap=round(g, 2), need=0.0 if contact else need, ok=ov < 0.5 if contact else g >= need, note="latch bears here" if contact else ""))
    ov = overlap(lat, S.h["bowl"])
    rows.append(dict(a="latches", b="bowl", gap=0.0, need=0.0, ok=ov < 1.0, note="cone seat"))
    return rows


# ---------- 3. taking things off ----------
def panel_path(S: Scene, key: str):
    """Lift, then pull straight out, with the other panels, bowl and rotor in place."""
    P = S.P
    pan = S.panels[f"panel_{key}"]
    a = PANEL_MID[key]
    others = [v for k, v in S.panels.items() if k[-1] != key]
    obst = sum(others, m3.Manifold()) + sum(S.brackets.values(), m3.Manifold())
    for k in ("ceiling plate", "standoffs", "motor carrier", "controller", "Hall board", "tether", "cable", "cable clips"):
        obst += S.static[k]
    obst += S.h["hall_mount"] + S.h["hall_slide"] + S.h["bowl"] + S.rot["hub"] + S.rot["blades"]
    leg = S.legs[f"leg_{key}"]
    stiff = rigid_leg(P, leg, key)
    obst += sum((v for k, v in S.legs.items() if k[-1] != key), m3.Manifold())
    worst = 0.0
    n = 0
    path = [(0, u) for u in np.linspace(0, P.lift, 5)] + [(d, P.lift) for d in (*np.arange(0.5, 16, 0.5), *np.arange(16, 130, 4))]
    for d, u in path:
        x, y = polar(d, a)
        q = move(pan, x, y, -u)
        worst = max(worst, overlap(q, obst), overlap(q, leg if u >= P.lift - 0.01 else stiff))
        n += 1
    ceiling = P.ceiling_gap + P.drum_top_z - P.lift
    return dict(name=f"panel {key}: lift {P.lift:.1f}, pull out", steps=n, overlap=round(worst, 3), ok=worst < TOUCH, note=f"{ceiling:.1f} mm left to the ceiling")


def panel_retention(S: Scene, key: str):
    """Magnets and leg both missing: which moves are blocked by solid plastic?"""
    P = S.P
    pan, br = S.panels[f"panel_{key}"], S.brackets[f"bracket_{key}"]
    a = PANEL_MID[key]
    out = []
    for n, (d, u) in {
        "drop 1.5 mm": (0, -1.5), "pull out 2 mm": (2, 0), f"lift {P.lip_h - P.pad_t - 0.2:.1f} and pull": (3, P.lip_h - P.pad_t - 0.2),
    }.items():
        hit = overlap(move(pan, *polar(d, a), -u), br)
        out.append(dict(name=f"panel {key} blocked: {n}", overlap=round(hit, 1), ok=hit > 1.0))
    # Turning on its bracket stays inside the hooks
    hit = min(overlap(rot(pan, t), br) for t in (-1.5, 1.5))
    out.append(dict(name=f"panel {key} blocked: twist 1.5 deg", overlap=round(hit, 1), ok=hit > 1.0))
    return out


def panel_tilt(S: Scene, key="B"):
    """Swing the bottom edge outward about the lip: how far before a hook clears?"""
    P = S.P
    pan = rot(S.panels[f"panel_{key}"], -PANEL_MID[key])
    c = pan.volume()
    from params import PLATE_R

    room = P.drum_ri - PLATE_R
    stop = math.degrees(math.asin(min(1, room / (P.shelf_z - P.drum_top_z))))
    need = math.degrees(math.asin(min(1, (P.lip_h + P.pad_t * 0) / (M.TOOTH[1] - M.TOOTH[0]))))
    com = centroid(pan)
    ys = M.ledge_centres(P)
    outer = [math.sqrt(M.TOOTH[0] ** 2 - y * y) for y in ys]
    inside = min(outer) < com[0] < M.TOOTH[1]
    return dict(name="panel hangs stable, cannot swing off", ok=inside and stop < need, volume=c,
                note=f"weight acts at r{com[0]:.1f}, hooks reach r{min(outer):.1f} to r{M.TOOTH[1]:.1f}; swing stops at {stop:.0f} deg, unhooking needs {need:.0f}")


def bowl_path(S: Scene):
    """Bowl straight up from 60 mm below, blades on, latches hanging open."""
    P = S.P
    snaps = m3.Manifold()
    for a in M.ARMS:
        snaps += rot(F.to_manifold(M.box(M.snap_x(P)[0] - 0.5, M.snap_x(P)[1] + 0.5, 22, 25.3, 100, 116)), a)
    rigid = S.h["bowl"] - snaps  # the snap noses are meant to flex; everything else is not
    obst = sum(S.rot.values(), m3.Manifold())
    drum = sum(S.panels.values(), m3.Manifold())
    for k in ("spindle", "catcher and nut", "Hall board", "Hall screws", "motor base"):
        obst += S.static[k]
    obst += drum
    worst, n = 0.0, 0
    up = P.latch_lock + 0.2
    for d in (*np.arange(60, 8, -2.0), *np.arange(8, -up, -0.5), -up):
        worst = max(worst, overlap(move(rigid, down=d), obst))
        n += 1
    g = gap(move(rigid, down=-up), drum)
    return dict(name=f"bowl: straight up, then {up:.1f} mm push", steps=n, overlap=round(worst, 3), ok=worst < TOUCH and g > 0.8, note=f"{g:.1f} mm to the drum at full push; pads down to {P.bowl_pad - up:.1f} mm")


def latch_path(S: Scene):
    """Each latch: up beside the arm with the tongue out, then a quarter turn in."""
    P = S.P
    obst = sum(S.rot.values(), m3.Manifold())
    worst, n = 0.0, 0
    bowl_up = P.latch_lock + 0.2
    open_ = F.to_manifold(M.latch(P, M.LATCH_OPEN))
    bowl = move(S.h["bowl"], down=-bowl_up)
    for d in np.arange(26, -0.21, -1.0):
        worst = max(worst, overlap(move(open_, down=d - 0.2), obst))
        n += 1
    for t in np.linspace(M.LATCH_OPEN, 0, 10):
        q = move(F.to_manifold(M.latch(P, float(t))), down=-0.15)
        worst = max(worst, overlap(q, obst), overlap(q, bowl))
        n += 1
    hang = 26.0
    hall = min(gap(rot(move(open_, down=hang), a), S.static["Hall board"]) for a in range(0, 360, 10))
    ins = overlap(F.to_manifold(M.latch(P, 180.0)).translate((0, 0, -12)), S.h["bowl"])
    return [
        dict(name="latch: rise open, quarter turn", steps=n, overlap=round(worst, 3), ok=worst < 0.3),
        dict(name="latch: goes in through its keyhole", overlap=round(ins, 3), ok=ins < TOUCH),
        dict(name="forgotten open latch misses the Hall board", overlap=0, ok=hall > 2.0, note=f"{hall:.1f} mm or more; hangs about {hang:.0f} mm below the bowl"),
    ]


def bowl_retention(S: Scene):
    out = []
    hub = S.rot["hub"]
    for a, k in zip(M.ARMS, sorted(S.latches)):
        hit = overlap(move(S.latches[k], down=1.0), hub)
        out.append(dict(name=f"{k} alone blocks a 1 mm drop", overlap=round(hit, 1), ok=hit > 5))
    b = S.h["bowl"]
    hit = overlap(move(b, down=2.0), hub)
    out.append(dict(name="snap fingers block a 2 mm drop, all latches gone", overlap=round(hit, 1), ok=hit > 5))
    # a latch cannot turn while its rib is seated
    q = F.to_manifold(M.latch(S.P, -8.0))
    hit = overlap(q, b)
    out.append(dict(name="seated latch cannot turn, either way", overlap=round(min(hit, overlap(F.to_manifold(M.latch(S.P, 8.0)), b)), 1), ok=min(hit, overlap(F.to_manifold(M.latch(S.P, 8.0)), b)) > 1.0))
    return out


# ---------- 4. Hall mount over its whole slot ----------
def hall_range(S: Scene):
    P = S.P
    from dataclasses import replace

    rotor = S.rot["hub"] + S.rot["blade bolts"] + S.rot["motor shell"] + S.h["bowl"] + sum(S.latches.values(), m3.Manifold())
    fixed = sum(S.panels.values(), m3.Manifold()) + sum(S.brackets.values(), m3.Manifold()) + sum(S.legs.values(), m3.Manifold())
    rows = []
    for g in (P.hall_gap_min, P.hall_gap, P.hall_gap_max):
        Q = replace(P, hall_gap=g)
        st = F.static_parts(Q)
        body = F.to_manifold(st["Hall board"])
        slide = F.to_manifold(M.hall_slide(Q))
        c = min(gap(rot(rotor, a), body + slide, 8.0) for a in range(0, 120, 5))
        d = gap(fixed, body + slide)
        screws = F.to_manifold(st["Hall screws"])
        clash = overlap(slide + body, S.h["hall_mount"] + S.static["motor carrier"]) + overlap(slide + body, screws)
        rows.append(dict(name=f"Hall gap {g:.1f} mm", gap=round(c, 2), drum=round(d, 1) if d < FAR else ">30", field_mT=round(field(g), 0), ok=c >= 1.95 and d >= 3 and clash < TOUCH))
    return rows


def handmade_bracket(S: Scene):
    """PCB-02 left on BR-100 at the documented 1.5 to 4.0 mm gap, chip at r76.

    Its real orientation is unrecorded. A radial board cannot sit this low: the blade bolt
    heads at r59.5-68 and r85-93.5 would hit it with or without a housing. So only tangential
    boards are tried: connector trailing either way, chip side down or chip side up."""
    moving = S.h["bowl"] + sum(S.latches.values(), m3.Manifold())
    fixed = sum(S.panels.values(), m3.Manifold()) + sum(S.brackets.values(), m3.Manifold()) + sum(S.legs.values(), m3.Manifold())
    rows = []
    for g in (1.5, 2.5, 4.0):
        near = far = FAR
        for up in (False, True):
            if up:  # chip away from the hub: only trimmed connector pins face it
                f = HUB_TOP_Z - g
                b = M.box(72, 80, -2.5, 21.5, f - 1.6, f).union(M.box(72, 79.6, 13.9, 21.5, f - 6.4, f - 1.6)).union(M.box(73, 79, 14, 21, f, f + 1.8))
            else:
                f = HUB_TOP_Z - g - 1.12
                b = M.box(72, 80, -2.5, 21.5, f - 1.6, f).union(M.box(72, 79.6, 13.9, 21.5, f, f + 4.8)).union(M.box(73, 79, 14, 21, f - 3.4, f - 1.6))
            m = F.to_manifold(b)
            for q in (m, m.mirror((0, 1, 0))):
                q = rot(q, M.HALL_ANGLE)
                near = min(near, *(gap(rot(moving, a), q, 8.0) for a in range(0, 120, 4)))
                far = min(far, gap(fixed, q))
        rows.append(dict(name=f"board on handmade bracket, {g} mm gap", gap=round(near, 2), drum=round(far, 1), ok=near >= 2.0 and far >= 3))
    return rows


def field(z, Br=1.17):
    """On-axis field of a 1/4 x 1/8 inch N35 disc, mT, z from its face."""
    R, t = 3.175, 3.18
    return 1000 * Br / 2 * ((z + t) / math.hypot(R, z + t) - z / math.hypot(R, z))


# ---------- 5. magnets, printability ----------
def magnets(S: Scene):
    P = S.P
    r = min(M.MAGNET_R_POS, M.MAGNET_R_POS + M.MAGNET_BIAS)
    z = P.shelf_z + P.magnet_skin + P.magnet_t * P.magnet_stack
    # nearest drum magnet to the Hall chip, straight line
    hx, hy = polar(M.HALL_U, M.HALL_ANGLE)
    best = 1e9
    for mid in PANEL_MID.values():
        for y in M.ledge_centres(P)[::2]:
            x = math.sqrt(r * r - y * y)
            c, s = math.cos(math.radians(mid)), math.sin(math.radians(mid))
            best = min(best, math.dist((x * c - y * s, x * s + y * c, z), (hx, hy, M.hall_board_z(P))))
    # Vector sum of every drum magnet as a dipole, all pointing the same way (the worst case).
    mom = 1.17 / (4e-7 * math.pi) * math.pi * (P.magnet_d / 2000) ** 2 * P.magnet_t / 1000
    B = np.zeros(3)
    chip = np.array([hx, hy, -M.hall_board_z(P)])
    for mid in PANEL_MID.values():
        c, s = math.cos(math.radians(mid)), math.sin(math.radians(mid))
        for y in M.ledge_centres(P)[::2]:
            x = math.sqrt(r * r - y * y)
            for dz, m in ((0, mom * P.magnet_stack), (-(P.magnet_gap + P.magnet_t * P.magnet_stack), mom)):
                d = (chip - np.array([x * c - y * s, x * s + y * c, -(z + dz)])) / 1000
                n = np.linalg.norm(d)
                B += 1e-7 * (3 * d * (m * d[2]) / n**5 - np.array([0, 0, m]) / n**3)
    b = 1000 * float(np.linalg.norm(B))
    return dict(name="drum magnets to Hall chip", gap=round(best, 1), need=30.0, ok=best >= 30 and b < 0.1, note=f"{b:.3f} mT with all {6 * (1 + P.magnet_stack)} magnets the same way up; the chip switches at 0.5 to 6.8")


def centroid(m):
    me = m.to_mesh()
    v = np.asarray(me.vert_properties)[:, :3].astype(float)
    t = v[np.asarray(me.tri_verts)]
    vol = np.einsum("ij,ij->i", t[:, 0], np.cross(t[:, 1], t[:, 2])) / 6
    return (t.sum(1) / 4 * vol[:, None]).sum(0) / vol.sum()


def printability(name, m):
    """Bed fit, single watertight body, and unsupported area in print pose."""
    x0, y0, z0, x1, y1, z1 = m.bounding_box()
    me = m.to_mesh()
    v = np.asarray(me.vert_properties)[:, :3].astype(float)
    t = v[np.asarray(me.tri_verts)]
    n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
    ar = np.linalg.norm(n, axis=1) / 2
    nz = n[:, 2] / np.maximum(2 * ar, 1e-12)
    zc = t[:, :, 2].mean(1)
    steep = (nz < -math.cos(math.radians(44.0))) & (zc > 0.05) & (ar > 0)
    a = ar[steep].sum()
    dx, dy, dz = x1 - x0, y1 - y0, z1 - z0
    ok = len(m.decompose()) == 1 and dx <= PRINT_X and dy <= PRINT_Y and dz <= PRINT_Z
    return dict(name=name, bbox=[round(dx, 1), round(dy, 1), round(dz, 1)], cm3=round(m.volume() / 1000, 1), bridged_mm2=round(a), bed_mm2=round(ar[(nz < -0.99) & (zc < 0.05)].sum()), ok=ok)


def extents(S: Scene):
    b = S.h["bowl"].bounding_box()
    low = -b[2]
    return dict(name="lowest point of the housing", gap=round(DOOR_LIMIT_Z - low, 1), need=5.0, ok=DOOR_LIMIT_Z - low >= 5, note=f"Z{low:.1f}; blades reach Z149.2, doors allow Z160")
