"""Printable parts of the ENC-100 housing, in assembled position (STEP frame, z = -Z)."""

import math

import cadquery as cq

from params import (
    BLADE_TOP_Z, CABLE_ANGLE, CARRIER_Z1, HALL_ELEMENT_T, HUB_BOT_Z, HUB_TOP_Z, PANEL_MID,
    PLATE_T, SHELF_T, TAPS, Params, polar,
)

ARMS = (0.0, 120.0, 240.0)
LATCH_OPEN = -90.0  # tongue points outward; the other way would meet the motor damping
PIN_R = 4.0
LATCH_R_MAX = 69.5  # near the hub's top; a Hall board on BR-100 starts at r72
LATCH_Y = -(25.0 + 0.7 + PIN_R)  # beside an arm, arm-local
TONGUE_TIP_Y = -21.0
HEAD_R = 9.9
SNAP_W = 9.0
BOWL_PAD = (40.0, 50.0, 7.0)  # foam under each hub arm: r from, r to, half width
SPINE_TOP = PLATE_T + 0.4  # deep for stiffness, but clear of the plate so it cannot buzz on it
CABLE_WINDOW = (3.5, 26.5)  # bracket A only: P-clips and cable pass over the spine here
LIP_RISE = 3.0  # how far the bowl's hidden lip stands up inside the drum
SHELF_HALF_W = 7.5
LIP_HALF_W = 4.9
FOOT_R = 102.0
BLOCK_Y = (12.0, 36.0)  # bracket runs full depth between the hooks
HAUNCH = 3.4  # 45 degree corners that shorten the bridge under each hook
SPINE = (90.2, 93.9)
TOOTH = (94.4, 103.3)
LIP = (103.8, 106.0)
PAD_R = (97.2, 102.2)  # tape on the outer shelves: a narrow strip, so a panel can tilt on it without lifting an edge
# Leg: hangs from the middle shelf and pinches a tooth low on the panel between a rigid post
# and a spring arm. Both press at the same height, so worn tape is not levered into slack.
LEG_B = 8.4  # width; the leg is one flat profile, printed lying down so the arm bends in-plane
LEG_SIDE = 0.8  # air between the leg and the webs either side of the tooth
LEG = dict(post_r=90.7, low_r=97.2, block_r=105.0, tooth=(95.8, 98.8), arm=(99.8, 104.4), deep_z=44.0,
           roof=(51.0, 55.0), tooth_z=62.0, peak_z=60.95, nose_z=60.5, tip_z=59.5, barb=40.0, u_z=84.0, end_z=89.0)
LEG_SCREW_R = 97.6
# The arm's nose is a ridge in a V groove (45 degree sides), so it also pulls the panel to the
# middle: without that, friction would leave a panel wherever it was hung, against its neighbour.
VEE = (2.4, 3.9)  # half widths of the ridge's flat and of the groove's mouth
VEE_AIR = 0.3  # the flat stays clear, so only the sloping sides touch
LEG_LEAD = 1.3  # how far the arm's tip leans out to catch the tooth
LEG_KEY = (102.4, 105.0)
MAGNET_R_POS = 98.4
MAGNET_BIAS = 0.7  # panel magnets sit this much farther out, so the pull seats the panel inward


def latch_xy(P):
    """Latch position on arm 0. Moves outward as the damping on the motor gets thicker."""
    return max(58.0, math.sqrt(P.motor_keepout_r**2 - TONGUE_TIP_Y**2) + PIN_R), LATCH_Y


def snap_x(P):
    x0 = max(54.0, math.sqrt(P.motor_keepout_r**2 - (25.4 - P.snap_bite) ** 2))
    return x0, x0 + SNAP_W


# ---------- primitives, all in project Z (down positive) ----------
def box(x0, x1, y0, y1, Z0, Z1):
    return cq.Workplane("XY").box(x1 - x0, y1 - y0, Z1 - Z0, centered=False).translate((x0, y0, -Z1))


def cyl(x, y, r, Z0, Z1):
    return cq.Workplane("XY").circle(r).extrude(Z1 - Z0).translate((x, y, -Z1))


def cone(x, y, r_top, r_bot, Z0, Z1):
    s = cq.Solid.makeCone(r_bot, r_top, Z1 - Z0)
    return cq.Workplane(obj=s).translate((x, y, -Z1))


def sector(r0, r1, a0, a1, Z0, Z1):
    """Annular sector, angles in degrees."""
    am = (a0 + a1) / 2
    w = (
        cq.Workplane("XY").moveTo(*polar(r0, a0)).lineTo(*polar(r1, a0))
        .threePointArc(polar(r1, am), polar(r1, a1)).lineTo(*polar(r0, a1))
        .threePointArc(polar(r0, am), polar(r0, a0)).close()
    )
    return w.extrude(Z1 - Z0).translate((0, 0, -Z1))


def revolve(pts):
    """Full revolve of an (r, Z) polygon."""
    return cq.Workplane("XZ").polyline([(r, -z) for r, z in pts]).close().revolve(360, (0, 0, 0), (0, 1, 0))


def ring(r0, r1, Z0, Z1):
    return cyl(0, 0, r1, Z0, Z1).cut(cyl(0, 0, r0, Z0 - 1, Z1 + 1))


def turn(w, a):
    return w.rotate((0, 0, 0), (0, 0, 1), a)


def ledge_centres(P):
    """(x, y) of the three hooks in panel-local axes: +x is the pull-out direction."""
    s = math.sin(math.radians(P.ledge_angle)) * 100.0
    return (-s, 0.0, s)


def arc_strip(r0, r1, y0, y1, Z0, Z1):
    """Part of a ring between two planes parallel to the pull-out direction."""
    return ring(r0, r1, Z0, Z1).intersect(box(0, 200, y0, y1, Z0 - 1, Z1 + 1))


def magnet_slot(P, x, y, Z0, side, stack=1):
    """Side-loaded magnet slot. The pull is vertical, so solid plastic holds the magnet
    against it; two bumps stop it sliding back out of the slot."""
    r = (P.magnet_d + P.magnet_fit) / 2
    h = stack * P.magnet_t + 0.2
    s = cyl(x, y, r, Z0, Z0 + h)
    y2 = y + side * 30
    s = s.union(box(x - r, x + r, min(y, y2), max(y, y2), Z0, Z0 + h))
    for sx in (-1, 1):
        s = s.cut(cyl(x + sx * (r + 0.35), y + side * 1.9, 0.6, Z0 - 1, Z0 + h + 1))
    return s


# ---------- bracket ----------
def bracket(P: Params, key: str):
    """One of three permanent brackets, modelled in place."""
    mid = PANEL_MID[key]
    z0, z1 = P.shelf_z, P.shelf_z + SHELF_T
    a_end = 48.5
    b = sector(SPINE[0], SPINE[1], -36.5, a_end, SPINE_TOP, z1)
    # Solid between the hooks: this is what stops the bracket twisting and the panel nodding.
    y1, y2 = BLOCK_Y
    for lim in ((-y2, -y1), (y1, y2)):
        b = b.union(arc_strip(SPINE[0] + 1.5, FOOT_R - 0.4, *lim, SPINE_TOP, z1))
    if key == "A":
        b = b.cut(sector(SPINE[0] - 2, FOOT_R + 2, *CABLE_WINDOW, 0, z0 - 1.5))
    for tx, ty in TAPS[key]:
        a = math.degrees(math.atan2(ty, tx)) - mid
        a = (a + 180) % 360 - 180
        b = b.union(sector(SPINE[0], FOOT_R, a - 3.6, a + 3.6, PLATE_T, z1))
    slots = []
    for y in ledge_centres(P):
        lim = (y - SHELF_HALF_W, y + SHELF_HALF_W)
        b = b.union(arc_strip(SPINE[0], LIP[1], *lim, z0, z1))
        b = b.union(arc_strip(LIP[0], LIP[1], y - LIP_HALF_W, y + LIP_HALF_W, z0 - P.lip_h, z0))
        # shelf corners follow the haunches, a pad's thickness away
        flat = SHELF_HALF_W + 0.8 - HAUNCH + P.pad_t * (1 - math.sqrt(2))
        for sg in (-1, 1):
            tri = [(y + sg * flat, -z0), (y + sg * (flat + 8), -z0), (y + sg * (flat + 8), -z0 - 8)]
            b = b.cut(cq.Workplane("YZ").polyline(tri).close().extrude(60).translate((66, 0, 0)).intersect(arc_strip(SPINE[1], 120, y - 9, y + 9, 0, 40)))
        if y == 0:
            continue
        x = math.sqrt(MAGNET_R_POS**2 - y**2)
        slots.append(magnet_slot(P, x, y, z0 + P.magnet_skin, -1 if y > 1 else 1, P.magnet_stack))
    # leg: screw head sunk under the middle tooth, and a key so one screw cannot let it turn
    b = b.cut(cyl(LEG_SCREW_R, 0, 1.7, z0 - 1, z1 + 1)).cut(cyl(LEG_SCREW_R, 0, 3.1, z0 - 1, z0 + 3.4))
    b = b.cut(box(LEG_KEY[0] - 0.15, LEG_KEY[1] + 0.15, -LEG_B / 2 - 0.15, LEG_B / 2 + 0.15, z1 - 2.2, z1 + 1))
    b = turn(b, mid)
    for s in slots:
        b = b.cut(turn(s, mid))
    for tx, ty in TAPS[key]:
        b = b.cut(cyl(tx, ty, 1.7, 0, 40)).cut(cyl(tx, ty, 3.8, PLATE_T + P.bracket_floor, 40))
    # One, two or three dots on the underside tell the brackets apart.
    for i in range("ABC".index(key) + 1):
        b = b.cut(turn(cyl(LIP[1] - 2.2, -6 + 3.0 * i, 0.8, z1 - 0.6, z1 + 1), mid))
    return b


def leg_profile(P: Params):
    """(r, Z) outline of the leg with its arm at rest."""
    L = LEG
    z1 = P.shelf_z + SHELF_T
    s = P.arm_push
    foot = L["tooth"][0] - P.grip_t
    nose = L["tooth"][1] - (L["peak_z"] - L["nose_z"]) * math.tan(math.radians(L["barb"])) - s
    a0, a1 = L["arm"]
    mid, half = (L["low_r"] + a0) / 2, (a0 - L["low_r"]) / 2  # round root, so the plastic is not strained at a corner
    return [
        (L["post_r"], z1), (L["block_r"], z1), (L["block_r"], L["deep_z"] - 4), (L["block_r"] - 4, L["deep_z"]),
        (foot + 2, L["deep_z"]), (foot, L["deep_z"] + 2), (foot, 66.0), (L["low_r"], 69.5),
        *[(mid - half * math.cos(t), L["u_z"] - half + half * math.sin(t)) for t in [math.pi * i / 12 for i in range(13)]],
        (a0 - s * 0.35, 66.0), (a0 - s, 64.6), (nose, L["nose_z"] + 0.2), (nose, L["nose_z"]), (nose + LEG_LEAD, L["tip_z"]), (a1 - s - 0.4, L["tip_z"]),
        (a1, L["u_z"] - 3), (a1, L["end_z"] - 2), (a1 - 2, L["end_z"]), (foot, L["end_z"]), (93.3, L["end_z"] - 1.6), (93.3, 67.6), (L["post_r"], 63.5),
    ]


def slanted(prof, y0, y1, dr):
    """An (r, Z) outline swept from y0 to y1 while it moves out by dr."""
    w = cq.Workplane("XZ", origin=(0, y0, 0)).polyline([(r, -z) for r, z in prof]).close().wire().val()
    return cq.Workplane(obj=cq.Solid.extrudeLinear(w, [], cq.Vector(dr, y1 - y0, 0)))


def leg(P: Params):
    """Spring leg, on +x. Screwed under a bracket's middle shelf once, before the bracket goes up."""
    z1 = P.shelf_z + SHELF_T
    w = cq.Workplane("XZ").polyline([(r, -z) for r, z in leg_profile(P)]).close().extrude(LEG_B / 2, both=True)
    w = w.union(box(LEG_KEY[0], LEG_KEY[1], -LEG_B / 2, LEG_B / 2, z1 - 2.0, z1 + 0.5))
    pts = leg_profile(P)
    i = next(k for k, q in enumerate(pts) if q[1] == 64.6)
    face = [pts[i - 1], *pts[i:i + 4], (pts[i + 3][0], LEG["tip_z"] - 0.5)]
    half, out = 0.9, LEG_B / 2 + 0.3 - VEE[0]
    for d0, d1 in ((0.0, half), (half, out)):  # two steps, so the cutter never reaches back into the post
        side = [(95.7, 66.0), *[(r + d0, z) for r, z in face], (95.7, LEG["tip_z"] - 0.5)]
        for sg in (-1, 1):
            w = w.cut(slanted(side, sg * (VEE[0] + d0), sg * (VEE[0] + d1), d1 - d0))
    w = w.cut(cyl(LEG_SCREW_R, 0, 1.7, z1 - 1, z1 + 9))
    return w.cut(box(LEG_SCREW_R - 2.85, LEG_SCREW_R + 2.85, -LEG_B, LEG_B, z1 + 2.2, z1 + 6.4))  # M3 lock nut, from the side


# ---------- drum ----------
def drum_wall(P: Params):
    """120 degree wall centred on +x, before hooks."""
    H = P.drum_bottom_z - P.drum_top_z
    n = P.flute_count // 3
    step = 120.0 / n
    half = 60.0
    R = P.seam_r
    if P.look == "fluted":
        rv = R - P.flute_depth
        w = cq.Workplane("XY").moveTo(*polar(rv, -half))
        for i in range(n):
            a = -half + i * step
            w = w.threePointArc(polar(R, a + step / 2), polar(rv, a + step))
        w = w.lineTo(*polar(P.drum_ri, half)).threePointArc((P.drum_ri, 0), polar(P.drum_ri, -half)).close()
        d = w.extrude(H).translate((0, 0, -P.drum_bottom_z))
        if P.cuff_h:
            # a band that thins upward, so the reeds rise out of it instead of stopping dead
            zb, zc = P.drum_bottom_z, P.drum_bottom_z - P.cuff_h
            ri = P.drum_ri + 0.5
            band = revolve([(ri, zb), (R, zb), (R, zc), (rv, zc - P.flute_fade), (ri, zc - P.flute_fade)])
            wedge = cq.Workplane("XY").polyline([(0, 0), polar(300, -half), (300, 0), polar(300, half)]).close().extrude(200).translate((0, 0, -200))
            d = d.union(band.intersect(wedge))
    else:
        dr = P.taper if P.look == "taper" else 0.0
        t = P.wall + 0.4
        zt, zb = P.drum_top_z, P.drum_bottom_z
        if P.look == "taper":
            # Outer face sweeps out to the ceiling; inner face follows at constant wall.
            n_s = 14
            prof = [(R + dr * (1 - math.sin(math.pi / 2 * i / n_s)), zt + H * i / n_s) for i in range(n_s + 1)]
            w = cq.Workplane("XZ").moveTo(prof[0][0], -prof[0][1]).spline([(r, -z) for r, z in prof[1:]], includeCurrent=True)
            w = w.lineTo(R - t, -zb).spline([(r - t, -z) for r, z in reversed(prof[:-1])], includeCurrent=True).close()
        else:
            w = (cq.Workplane("XZ").moveTo(R - t, -zt).lineTo(R - 1.0, -zt).lineTo(R, -zt - 1.0)
                 .lineTo(R, -zb).lineTo(R - t, -zb).close())
        d = w.revolve(120, (0, 0, 0), (0, 1, 0)).rotate((0, 0, 0), (0, 0, 1), 60)
        # revolve direction differs by kernel sense; centre it on +x either way
        c = d.val().Center()
        d = turn(d, -math.degrees(math.atan2(c.y, c.x)))
    return d


def panel_inner_r(P, Z):
    if P.look == "plain":
        return P.seam_r - P.wall - 0.4
    if P.look == "taper":
        f = (Z - P.drum_top_z) / (P.drum_bottom_z - P.drum_top_z)
        return P.seam_r - P.wall - 0.4 + P.taper * (1 - math.sin(math.pi / 2 * f))
    return P.drum_ri


def panel_outer_r(P, Z):
    """Radius that is always inside the outer skin at height Z."""
    if P.look == "fluted":
        return P.seam_r - P.flute_depth
    return panel_inner_r(P, Z) + P.wall + 0.4


def leg_hook(P):
    """Lower tooth, pulled inward by the leg's arm. Same print trick as the shelf hooks: a
    10 mm bridge between two webs that grow out of the wall at 45 degrees."""
    L = LEG
    t0, t1 = L["tooth"]
    g = LEG_B / 2 + LEG_SIDE
    full = g + 2.4
    out = max(panel_inner_r(P, z) for z in (50, 78)) + 1.0
    zt = L["tooth_z"]
    h = box(t0, out, -full, full, *L["roof"]).union(box(t0, t1 + VEE[1] - VEE[0], -full, full, L["roof"][0], zt))
    # Barb: a sloping lead-in below its peak, and a slope above that the arm slides up,
    # so the arm pulls the panel down onto its shelves as well as inward.
    pk = L["peak_z"]
    top = pk - 3.0
    far = t1 + 8
    barb = [(t1 - 1.2, zt + 0.01), (far, zt + 0.01), (far, top), (t1 - (pk - top) * math.tan(math.radians(L["barb"])), top), (t1, pk)]
    shift = lambda d: [(r + d if r < far else r, z) for r, z in barb]  # noqa: E731
    y0, y1 = VEE
    h = h.cut(slanted(shift(-VEE_AIR), -(y0 - VEE_AIR), y0 - VEE_AIR, 0))
    for sg in (-1, 1):
        h = h.cut(slanted(shift(-VEE_AIR), sg * (y0 - VEE_AIR), sg * y1, y1 - y0 + VEE_AIR))
        h = h.cut(slanted(shift(y1 - y0), sg * y1, sg * (g + 0.01), 0))
    prof = [(t0, L["roof"][0]), (out, L["roof"][0]), (out, zt + out - t0), (t0, zt)]
    for y0 in (-full, g):
        h = h.union(cq.Workplane("XZ").polyline([(r, -z) for r, z in prof]).close().extrude(-2.4).translate((0, y0, 0)))
    return h


def panel(P: Params, key: str):
    """Drum panel. All three are the same print except that A has the cable notch."""
    d = drum_wall(P)
    # hooks may not grow through the outer skin, whatever its slope
    core = revolve([(0, P.drum_top_z)] + [(panel_outer_r(P, z) - 0.7, z) for z in [P.drum_top_z + k * 4 for k in range(24)]] + [(0, P.drum_top_z + 92)])
    ri = panel_inner_r(P, P.shelf_z)
    reach = ri + 0.8
    tooth_z = P.shelf_z - P.pad_t
    arm_top = tooth_z - 6.2
    lip_top = P.shelf_z - P.lip_h
    web_w = 2.4
    slots = []
    for y in ledge_centres(P):
        w0 = SHELF_HALF_W + 0.8
        full = w0 + web_w
        hook = arc_strip(TOOTH[0], reach + 1.5, y - full, y + full, arm_top, lip_top - 0.6)
        hook = hook.union(arc_strip(TOOTH[0], TOOTH[1], y - full, y + full, arm_top, tooth_z))
        for sg in (-1, 1):
            for r0, r1, zz in ((TOOTH[0], TOOTH[1], tooth_z), (TOOTH[1], reach + 1.5, lip_top - 0.6)):
                ye = y + sg * (w0 + 0.2)
                tri = [(ye, -zz + 0.2), (ye - sg * (HAUNCH + 0.4), -zz + 0.2), (ye, -zz - HAUNCH - 0.2)]
                h = cq.Workplane("YZ").polyline(tri).close().extrude(80).translate((40, 0, 0))
                hook = hook.union(h.intersect(arc_strip(r0, r1, y - full, y + full, 0, 40)))
        # Side webs carry the hook and make it printable: 45 degrees up from the wall.
        for ys in (y - full, y + w0):
            x0 = math.sqrt(TOOTH[0] ** 2 - min(abs(ys), abs(ys + web_w)) ** 2) + 0.05
            x1 = reach + 8
            prof = [(x0, arm_top), (x1, arm_top), (x1, tooth_z + 3 + x1 - x0), (x0, tooth_z + 3)]
            web = cq.Workplane("XZ").polyline([(r, -z) for r, z in prof]).close().extrude(-web_w).translate((0, ys, 0))
            web = web.intersect(cyl(0, 0, reach + 1.0, 0, 90))
            hook = hook.union(web)
        hook = hook.intersect(cyl(0, 0, reach + 0.6, 0, 90))
        d = d.union(hook.intersect(core))
        if y == 0:
            continue
        x = math.sqrt((MAGNET_R_POS + MAGNET_BIAS) ** 2 - y**2)
        slots.append(magnet_slot(P, x, y, tooth_z - P.magnet_skin - P.magnet_t - 0.2, -1 if y > 1 else 1))
    d = d.union(leg_hook(P).intersect(core))
    if P.rib_h > 0:
        zb = P.drum_bottom_z - 6.0
        r1 = panel_inner_r(P, zb)
        rib = revolve([(r1 + 0.6, zb + 0.6), (r1 - P.rib_h, zb - P.rib_h), (r1 - P.rib_h, zb - P.rib_h - 1.8), (r1 + 0.6, zb - P.rib_h - 1.8)])
        wedge = cq.Workplane("XY").polyline([(0, 0), polar(300, -60), polar(300, 0), polar(300, 60)]).close().extrude(200).translate((0, 0, -200))
        d = d.union(rib.intersect(wedge))
    for s in slots:
        d = d.cut(s.intersect(cyl(0, 0, ri - 0.2, 0, 90)))
    # neighbours part sideways; trim half the seam gap from each edge
    for sgn in (-1, 1):
        k = turn(box(0, 200, -20, P.panel_gap / 2, 0, 150), -60) if sgn < 0 else turn(box(0, 200, -P.panel_gap / 2, 20, 0, 150), 60)
        d = d.cut(k)
    if key == "A":
        a = CABLE_ANGLE - PANEL_MID["A"]
        w = P.notch_w / 2
        d = d.cut(turn(box(88, 140, -w, w, -1, PLATE_T + P.notch_h + P.lift), a))
    if P.vents:
        step = 360.0 / P.flute_count
        n = P.flute_count // 3
        for i in range(n + 1):
            a = -60 + i * step
            if min(abs(a - 60), abs(a + 60)) < 3:
                continue
            d = d.cut(turn(box(100, 140, -1.1, 1.1, 44, 62), a))
    return turn(d, PANEL_MID[key])


# ---------- bowl ----------
def bowl_profile(P, off=0.0):
    """Outer sweep, rim to flat: an arc running tangent into a 45 degree cone, the most a
    wall may lean and still print face down without support."""
    R, rho = P.seam_r, P.bowl_curve_r
    z0, z1 = P.bowl_rim_z, P.bowl_bottom_z
    n = 24
    pts = []
    for i in range(n + 1):
        a = math.pi / 4 * i / n
        pts.append((R - rho * (1 - math.cos(a)) - off * math.cos(a), z0 + rho * math.sin(a) - off * math.sin(a)))
    pts[0] = (pts[0][0], z0)
    r, z = pts[-1]
    end = z1 - off * math.sin(math.pi / 4)
    pts.append((r - (end - z), end))
    return pts


def bowl_flat_r(P):
    return bowl_profile(P)[-1][0]


def bowl(P: Params, blade_cutter):
    t = P.bowl_wall
    out = bowl_profile(P)
    zf = P.bowl_bottom_z - t
    inn = bowl_profile(P, t)[:-1]
    r_in = inn[-1][0] - (zf - inn[-1][1])
    body = revolve([(0, zf), (0, P.bowl_bottom_z)] + out[::-1] + inn + [(r_in, zf)])
    # Hidden lip: stands up inside the drum so the seam shows no light or parts.
    rim, lr = P.bowl_rim_z, P.lip_r
    lt = 2.0
    r_wall = P.seam_r - t
    lip_top = P.drum_bottom_z - LIP_RISE
    dz = r_wall + 1.0 - (lr - lt)
    lip = revolve([
        (lr - lt, lip_top), (lr, lip_top), (lr, rim), (r_wall + 1.0, rim),
        (r_wall + 1.0, rim + 2.0 + dz), (lr - lt, rim + 2.0),
    ])
    lip = lip.intersect(revolve([(0, 90), (P.seam_r, 90)] + out + [(0, P.bowl_bottom_z)]))
    body = body.union(lip)
    # floor ribs: static spindle end and cotter live inside r24
    for a in ARMS:
        for da, r0 in ((0, 45), (60, 38), (30, 40), (-30, 40)):
            body = body.union(turn(box(r0, bowl_flat_r(P) - 1, -1, 1, zf - 5, zf + 0.5), a + da))
    inside = revolve([(0, 90), (P.seam_r - 1.2, 90), (P.seam_r - 1.2, P.bowl_rim_z)] + [(r - 1.2, z - 0.6) for r, z in out[1:]] + [(0, P.bowl_bottom_z - 0.6)])
    # centring posts against the machined hub waist, pads under each arm
    for a in ARMS:
        post = sector(37.2 + 0.25, 41.5, 60 - 9, 60 + 9, HUB_TOP_Z + 2.0, zf + 0.5)
        pad = box(BOWL_PAD[0], BOWL_PAD[1], -BOWL_PAD[2], BOWL_PAD[2], HUB_BOT_Z + P.bowl_pad, zf + 0.5)
        body = body.union(turn(post, a)).union(turn(pad, a))
        body = body.union(turn(snap_finger(P, zf), a).intersect(inside))
        # latch boss
        x, y = latch_xy(P)
        boss = cyl(x, y, HEAD_R + 2.2, P.bowl_bottom_z - 13.0, P.bowl_bottom_z)
        body = body.union(turn(boss, a))
    body = body.cut(hub_outline(0.25))
    for a in ARMS:
        body = body.cut(turn(latch_seat(P), a))
    for a in ARMS:
        body = body.cut(turn(blade_cutter, a))
    return body


def hub_outline(clear):
    """RH-100's real edge, grown by clear. Runs on below the hub so the push-up that
    frees a latch cannot drive a post into the hub's underside."""
    from fan import step

    face = step("RH-100").faces("<Z").val().outerWire()
    w = cq.Workplane(obj=face).toPending().offset2D(clear).extrude(HUB_BOT_Z - HUB_TOP_Z + 1.9)
    b = w.val().BoundingBox()
    return w.translate((0, 0, -HUB_BOT_Z - 1.9 - b.zmin))


def snap_finger(P, zf):
    """Clicks over the hub on its own; 45 degree back face lets a firm pull release it."""
    x0, x1 = snap_x(P)
    y0 = 25.0 + 0.4
    y1 = y0 + P.snap_t
    tip = HUB_TOP_Z - 0.3
    b = P.snap_bite
    prof = [
        (y0, zf + 0.5), (y1, zf + 0.5), (y1, tip - 4.6), (y0 + 0.8, tip - 4.6),
        (y0 - b, tip - b - 0.7), (y0 - b, tip - b), (y0, tip),
    ]
    f = cq.Workplane("YZ").polyline([(y, -z) for y, z in prof]).close().extrude(x1 - x0).translate((x0, 0, 0))
    foot = cq.Workplane("YZ").polyline([(y1 - 0.2, -(zf + 0.5)), (y1 + 5, -(zf + 0.5)), (y1 - 0.2, -(zf - 5))]).close()
    return f.union(foot.extrude(x1 - x0).translate((x0, 0, 0)))


def _latch_cone(P, grow=0.0):
    """Head: a 45 degree cone with a short straight rim, flush with the bowl's face."""
    x, y = latch_xy(P)
    zb = P.bowl_bottom_z
    rim = 1.6
    h = HEAD_R - PIN_R
    g = grow
    c = cone(x, y, PIN_R + g, HEAD_R + g, zb - rim - h, zb - rim)
    return c.union(cyl(x, y, HEAD_R + g, zb - rim, zb + (1 if g else 0)))


def latch_seat(P):
    """What the bowl loses for one latch: bore, cone seat, keyhole for the tongue, lock slots."""
    x, y = latch_xy(P)
    zb = P.bowl_bottom_z
    f = P.latch_fit
    s = cyl(x, y, PIN_R + f, 90, zb).union(_latch_cone(P, 0.05))
    reach = TONGUE_TIP_Y - y
    s = s.union(box(x - PIN_R - f, x + PIN_R + f, y - reach - f, y, 90, zb))  # insert with tongue away from arm
    for a in (0, 90, 180):
        s = s.union(_lock_rib(P, 0.25).rotate((x, y, 0), (x, y, 1), a))
    return s


def _lock_rib(P, grow=0.0):
    """One rib across half the cone; drops into a seat slot at open and at locked."""
    x, y = latch_xy(P)
    zb = P.bowl_bottom_z
    w = 1.3 + grow
    raise_ = P.latch_lock + grow
    c = cone(x, y, PIN_R + 0.2, HEAD_R - 0.6, zb - 1.6 - (HEAD_R - PIN_R) - raise_ + 0.4, zb - 1.6 - raise_ + 0.4 - 0.2)
    c = c.union(cyl(x, y, HEAD_R - 0.6, zb - 1.8 - raise_ + 0.4, zb - 1.0))
    return c.intersect(box(x, x + HEAD_R, y - w, y + w, 90, zb))


def latch(P: Params, turned=0.0, drop=0.0):
    """Quarter-turn latch, drawn locked on arm 0. turned: degrees from locked, LATCH_OPEN when
    free. An open latch hangs about 27 mm out of the bowl, so it cannot be overlooked."""
    x, y = latch_xy(P)
    zb = P.bowl_bottom_z
    top = HUB_TOP_Z - 3.2
    body = cyl(x, y, PIN_R, top, zb - 1)
    body = body.union(_latch_cone(P))
    body = body.union(box(x - PIN_R, x + PIN_R, y, TONGUE_TIP_Y, top, HUB_TOP_Z))
    beyond = cyl(0, 0, 90, top - 1, HUB_TOP_Z + 2).cut(cyl(0, 0, LATCH_R_MAX, top - 1, HUB_TOP_Z + 2))
    body = body.cut(beyond)
    for a in (0, 180):
        body = body.union(_lock_rib(P).rotate((x, y, 0), (x, y, 1), a))
    # Coin slot points at the fan's centre when locked, so a loose latch looks wrong.
    slot = box(x - 7, x + 7, y - 1.0, y + 1.0, zb - 1.8, zb + 1)
    body = body.cut(slot.rotate((x, y, 0), (x, y, 1), math.degrees(math.atan2(y, x))))
    if turned:
        body = body.rotate((x, y, 0), (x, y, 1), turned)
    return body.translate((0, 0, -drop)) if drop else body


# ---------- optional Hall mount ----------
HALL_U = 75.3
HALL_ANGLE = 210.0
HALL_POST = (61.1, 66.1)
CLAMP_V = -4.5  # clamp screw sits beside the board shelf, not over it


def hall_mount(P: Params):
    """Foot under MC-100 with a slotted post; drawn on +x, turned to the Hall bisector."""
    z0 = CARRIER_Z1
    u0, u1 = HALL_POST
    m = box(u0, 77.5, -11, 11, z0, z0 + 4)
    zp = HUB_TOP_Z - P.hall_gap_min - HALL_ELEMENT_T - 3.5
    m = m.union(box(u0, u1, -11, 9, z0, zp))
    m = m.cut(box(u1 - 1.2, u1 + 1, CLAMP_V - 3.2, CLAMP_V + 3.2, z0 + 4, zp + 1))  # key groove
    for v in (-6, 6):
        m = m.cut(cyl(71.0, v, 1.75, z0 - 1, z0 + 5))
    zc = clamp_z(P)
    m = m.cut(_ucyl(1.7, u0 - 1, u1 + 1, zc, CLAMP_V))
    nut = cq.Workplane("YZ").polygon(6, 5.75 / math.cos(math.pi / 6)).extrude(2.6).translate((u0 - 0.01, CLAMP_V, -zc))
    m = m.cut(nut)
    return turn(m, HALL_ANGLE)


def clamp_z(P):
    return CARRIER_Z1 + 4 + 14.5


def _ucyl(r, u0, u1, Z, v=0.0):
    return cq.Workplane("YZ").center(v, -Z).circle(r).extrude(u1 - u0).translate((u0, 0, 0))


def hall_board_z(P, gap=None):
    """Rotor-facing face of the Hall board."""
    return HUB_TOP_Z - (P.hall_gap if gap is None else gap) - HALL_ELEMENT_T


def hall_slide(P: Params, gap=None):
    """Carries PCB-02 tangentially: chip at r75.3, connector trailing along the hub."""
    zf = hall_board_z(P, gap) - 1.6  # back face of the board
    u1 = HALL_POST[1]
    g = P.hall_gap if gap is None else gap
    zc = clamp_z(P)
    s = box(u1 + 0.1, u1 + 3.1, -11, 13.5, zf - 14.0, zf)
    s = s.union(box(u1 + 0.1, HALL_U + 4, 1.6, 13.5, zf - 3.2, zf))
    s = s.union(box(u1 - 0.9, u1 + 0.2, CLAMP_V - 2.95, CLAMP_V + 2.95, zf - 14.0, zf))
    lo = zc + (g - P.hall_gap_max)  # slot follows the slide; clamp stays put
    hi = zc + (g - P.hall_gap_min)
    for z in (lo, hi):
        s = s.cut(_ucyl(1.7, u1 - 2, u1 + 5, z, CLAMP_V))
    s = s.cut(box(u1 - 2, u1 + 5, CLAMP_V - 1.7, CLAMP_V + 1.7, min(lo, hi), max(lo, hi)))
    for v in (4.5, 10.5):
        s = s.cut(cyl(HALL_U, v, 1.15, zf - 10, zf + 1))
    return turn(s, HALL_ANGLE)


def part(P: Params, name: str):
    """Build one part by name, in assembled position."""
    kind, _, key = name.partition("_")
    if name == "bowl":
        from fan import blade_cutter

        return bowl(P, blade_cutter(P))
    if kind == "latch":
        return turn(latch(P), ARMS[int(key or 0)])
    if name == "hall_mount":
        return hall_mount(P)
    if name == "hall_slide":
        return hall_slide(P)
    if kind == "leg":
        return turn(leg(P), PANEL_MID[key])
    return {"bracket": bracket, "panel": panel}[kind](P, key)


def print_pose(P: Params, name: str, w):
    """Lay a part on the bed the way it is meant to print. All need no support."""
    if name.startswith("bracket"):
        w = turn(w, -PANEL_MID[name[-1]])  # shelf underside down: already z-lowest
    elif name.startswith("panel"):
        w = turn(w, -PANEL_MID[name[-1]])  # seam edge down
    elif name.startswith("leg"):
        w = turn(w, -PANEL_MID[name[-1]]).rotate((0, 0, 0), (1, 0, 0), 90)  # flat on its side
    elif name.startswith("latch"):
        w = w.rotate((0, 0, 0), (1, 0, 0), 180)  # tongue down, cone up
    elif name == "hall_mount":
        w = turn(w, -HALL_ANGLE).rotate((0, 0, 0), (1, 0, 0), 90)
    elif name == "hall_slide":
        w = turn(w, -HALL_ANGLE).rotate((0, 0, 0), (1, 0, 0), 90)
    b = w.val().BoundingBox()
    return w.translate((-(b.xmin + b.xmax) / 2, -(b.ymin + b.ymax) / 2, -b.zmin))
