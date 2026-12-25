"""Every tunable of the ENC-100 housing, in one place.

Change a default here (or pass `--set name=value`) and run `uv run cad/housing/build.py`;
everything downstream is rebuilt and rechecked. Lengths are mm. Z is project Z: 0 at the
ceiling side of MP-100, positive DOWN. Angles are the STEP-model angles (doc angle + 180).

`source` says where a number comes from:
  measured  physically measured, or read from a released STEP that was accepted on receipt
  doc       fixed by docs/
  design    a choice made for this housing
  ASSUMED   not known yet; measure before the final print
"""

import math
from dataclasses import dataclass, field, fields, replace


def p(default, unit, lo, hi, source, meaning):
    return field(
        default=default,
        metadata=dict(unit=unit, lo=lo, hi=hi, source=source, meaning=meaning),
    )


@dataclass(frozen=True)
class Params:
    # ---- the ones that get tweaked ----
    look: str = p("fluted", "", ("fluted", "plain", "taper"), None, "design", "Outer surface of the drum")
    damping_layers: int = p(2, "", 0, 2, "design", "Layers of deadening sheet on the motor")
    damping_layer_t: float = p(2.0, "mm", 0.5, 5.5, "ASSUMED", "Thickness of one layer; layers x thickness may total 5.5 at most")
    drum_lining_t: float = p(2.0, "mm", 0.0, 2.2, "design", "Deadening sheet inside the drum wall (0 = none)")
    hall_gap: float = p(6.0, "mm", 5.7, 9.5, "design", "Hub face to the face of the Hall chip, printed mount")
    hall_gap_min: float = p(5.7, "mm", 5.7, 7.0, "design", "Slot end stop: keeps the connector 2 mm off the hub")
    hall_gap_max: float = p(9.7, "mm", 7.0, 10.0, "design", "Slot top end; the field is still ample here")
    seam_gap: float = p(4.0, "mm", 2.5, 6.0, "ASSUMED", "Open gap between the still drum and the turning bowl")
    seam_radial: float = p(3.0, "mm", 2.0, 4.0, "ASSUMED", "Side gap between the bowl's hidden lip and the drum")
    ceiling_gap: float = p(2.5, "mm", 1.6, 8.0, "ASSUMED", "Top of MP-100 to the real ceiling")
    magnet_d: float = p(6.35, "mm", 4.0, 6.5, "ASSUMED", "Magnet diameter")
    magnet_t: float = p(3.18, "mm", 1.5, 3.3, "ASSUMED", "Magnet thickness")
    vents: bool = p(False, "", None, None, "design", "Cut hidden slots high in the drum")

    # ---- drum ----
    drum_ri: float = p(107.4, "mm", 106.5, 109.0, "design", "Drum inner radius at the seam")
    wall: float = p(2.0, "mm", 1.6, 3.2, "design", "Thinnest drum wall")
    flute_depth: float = p(1.6, "mm", 0.6, 1.8, "design", "Depth of the reeds")
    flute_count: int = p(72, "", 36, 120, "design", "Reeds round the drum, multiple of 3")
    taper: float = p(7.0, "mm", 2.0, 10.0, "design", "Extra radius at the ceiling, look 'taper'")
    drum_top_z: float = p(2.0, "mm", 1.5, 4.0, "design", "Drum rim, below the ceiling face of MP-100")
    blade_axial: float = p(8.0, "mm", 6.0, 12.0, "doc", "Drum edge to the blade tops (housing.md >= 8)")
    cuff_h: float = p(4.0, "mm", 0.0, 12.0, "design", "Smooth band at the foot of the reeds, meets the bowl")
    flute_fade: float = p(15.0, "mm", 0.0, 40.0, "design", "Height over which the reeds rise out of that band")
    panel_gap: float = p(1.1, "mm", 0.6, 1.5, "design", "Open gap between neighbouring panels; they must never touch")
    rib_h: float = p(6.0, "mm", 0.0, 6.5, "design", "Stiffening rib inside the drum near the seam")

    # ---- hooks: drum panel on ceiling bracket ----
    lip_h: float = p(2.0, "mm", 1.5, 2.5, "design", "Raised lip a panel must be lifted over")
    lift_spare: float = p(0.8, "mm", 0.7, 1.0, "design", "Lift beyond the lip needed for free removal")
    pad_t: float = p(0.8, "mm", 0.3, 1.5, "design", "Silicone rubber tape on the two outer shelves; not foam, not felt")
    grip_t: float = p(0.3, "mm", 0.1, 0.5, "design", "Thin cloth tape between leg and tooth; thin so ageing cannot loosen it")
    arm_push: float = p(1.3, "mm", 0.8, 1.4, "design", "How far a seated panel bends its leg's spring arm")
    shelf_z: float = p(16.0, "mm", 15.0, 18.0, "design", "Top of the bracket shelf")
    ledge_angle: float = p(29.0, "deg", 27.0, 30.0, "design", "Outer hooks, either side of the panel middle")
    magnet_stack: int = p(2, "", 1, 2, "design", "Magnets stacked in each bracket shelf (always one in the panel)")
    magnet_skin: float = p(0.6, "mm", 0.6, 1.2, "design", "Plastic between each magnet and the joint")
    magnet_fit: float = p(0.25, "mm", 0.1, 0.4, "design", "Clearance in the magnet slots")

    # ---- screws into MP-100 ----
    screw_len: float = p(8.0, "mm", 6.0, 10.0, "doc", "M3 screw length for the brackets (owned)")
    washer_t: float = p(0.5, "mm", 0.0, 1.0, "doc", "M3 washer")
    bracket_floor: float = p(4.6, "mm", 2.4, 6.5, "design", "Bracket thickness under the screw head")

    # ---- cable ----
    notch_w: float = p(14.0, "mm", 10.0, 18.0, "doc", "Cable notch width")
    notch_h: float = p(8.0, "mm", 6.0, 10.0, "doc", "Cable notch height below MP-100")

    # ---- bowl ----
    bowl_wall: float = p(2.4, "mm", 1.6, 3.2, "design", "Bowl wall and floor")
    bowl_bottom_z: float = p(154.0, "mm", 147.0, 155.0, "design", "Lowest point of the housing")
    bowl_curve_r: float = p(30.0, "mm", 15.0, 42.0, "design", "Radius of the bowl's sweep before its 45 degree cone")
    blade_clear: float = p(2.5, "mm", 1.5, 4.0, "ASSUMED", "Bowl notch around each blade root")
    bowl_pad_free: float = p(5.0, "mm", 3.0, 6.0, "design", "Silicone foam pad, uncompressed")
    bowl_pad: float = p(3.5, "mm", 2.0, 4.0, "design", "Same pad with the latches closed")
    latch_lock: float = p(1.2, "mm", 0.8, 1.5, "design", "Push-up needed to free a latch")
    latch_fit: float = p(0.35, "mm", 0.2, 0.6, "design", "Radial clearance of a latch in its bore")
    snap_t: float = p(3.0, "mm", 2.4, 3.6, "design", "Snap finger thickness")
    snap_bite: float = p(1.6, "mm", 1.2, 2.0, "design", "Snap finger overlap on the hub")

    # ---- fan geometry that is not certain ----
    controller_r: float = p(86.1, "mm", 70.0, 87.5, "ASSUMED", "Farthest controller corner from the axis")
    controller_z1: float = p(35.0, "mm", 25.0, 60.0, "doc", "Lowest controller part")
    motor_split_z: float = p(80.2, "mm", 78.0, 82.0, "ASSUMED", "Where the motor shell starts turning")

    # ---- print ----
    shrink_xy: float = p(0.0, "%", 0.0, 1.0, "ASSUMED", "Scale-up of exported STLs for the final filament")
    density: float = p(1.27, "g/cm3", 1.0, 1.4, "doc", "Filament density (PETG HF 1.28, PETG V0 1.27)")

    # ---------- derived ----------
    @property
    def damping(self):
        return self.damping_layers * self.damping_layer_t

    @property
    def motor_keepout_r(self):
        """Latches and snap fingers stay outside this radius beside the motor."""
        return SHELL_R + self.damping + 0.5

    @property
    def drum_bottom_z(self):
        return BLADE_TOP_Z - self.blade_axial

    @property
    def bowl_rim_z(self):
        return self.drum_bottom_z + self.seam_gap

    @property
    def seam_r(self):
        """Outer radius at the seam; drum and bowl share it."""
        return self.drum_ri + self.wall + self.flute_depth

    @property
    def lift(self):
        return self.lip_h + self.lift_spare

    @property
    def lip_r(self):
        """Outer radius of the bowl's hidden lip."""
        return self.drum_ri - self.seam_radial

    @property
    def screw_engagement(self):
        return self.screw_len - self.washer_t - self.bracket_floor

    @property
    def magnet_gap(self):
        return 2 * self.magnet_skin + self.pad_t


# ---- fixed fan geometry, from the released STEPs and docs ----
PLATE_R, PLATE_T = 105.0, 6.0
SHELF_T = 8.2
HUB_TOP_Z, HUB_BOT_Z, HUB_R = 110.2, 118.2, 100.0
BOLT_HEAD_Z = 105.2
BLADE_TOP_Z = 118.2
BLADE_LOW_Z = 149.2
SPINDLE_END_Z = 142.0
SHELL_R = 53.4
MAX_DAMPING = 5.5  # total on the motor's side; blade bolt heads start 6.1 mm out from the shell
CARRIER_R, CARRIER_Z0, CARRIER_Z1 = 90.0, 68.0, 76.0
STANDOFF_REACH = 83.0
DOOR_LIMIT_Z = 160.0
THREAD_DEPTH = 3.5
HALL_ELEMENT_T = 1.12
HALL_CONNECTOR_H = 4.8
MAGNET_R = 76.0
# MP-100 ENC-100 taps: 0.64 mm off centre as machined.
TAPS = {
    "A": ((67.88, -68.52), (92.73, 24.21)),
    "B": ((24.85, 92.09), (-67.88, 67.24)),
    "C": ((-92.73, -25.49), (-24.85, -93.37)),
}
PANEL_MID = {"A": 330.0, "B": 90.0, "C": 210.0}  # A = cable side, C = Hall side
CABLE_ANGLE = 345.0
PRINT_X, PRINT_Y, PRINT_Z = 235.5, 256.0, 256.0


class ParamError(ValueError):
    pass


def validate(P: Params):
    """Fail loudly when a tweak breaks a clearance that can be computed up front."""
    bad = []

    def need(ok, msg):
        if not ok:
            bad.append(msg)

    for f in fields(P):
        v, m = getattr(P, f.name), f.metadata
        if isinstance(m["lo"], tuple):
            need(v in m["lo"], f"{f.name}={v!r}: pick one of {', '.join(m['lo'])}")
        elif m["lo"] is not None:
            need(m["lo"] <= v <= m["hi"], f"{f.name}={v}: safe range is {m['lo']} to {m['hi']} {m['unit']}")

    e = P.screw_engagement
    need(e <= THREAD_DEPTH - 0.2, f"bracket screw enters {e:.1f} mm and would bottom out in the {THREAD_DEPTH} mm thread")
    need(e >= 2.4, f"bracket screw only enters {e:.1f} mm of thread; needs 2.4 or more")
    room = P.ceiling_gap + P.drum_top_z - P.lift
    need(room >= 0.8, f"lifting a panel {P.lift:.1f} mm leaves {room:.1f} mm to the ceiling; needs 0.8")
    need(P.flute_count % 3 == 0, "flute_count must be a multiple of 3 so the seams fall in valleys")
    need(2 * P.seam_r <= PRINT_X - 6, f"bowl is {2 * P.seam_r:.1f} mm wide; {PRINT_X - 6:.1f} fits with a brim")
    need(P.drum_ri - PLATE_R >= 1.5, "drum is closer than 1.5 mm to the edge of MP-100")
    need(P.lip_r - 2.0 - HUB_R >= 1.0, f"bowl lip is {P.lip_r - 2.0 - HUB_R:.1f} mm from the hub edge; needs 1.0")
    need(P.bowl_bottom_z - P.bowl_wall - SPINDLE_END_Z >= 3.0, "bowl floor is closer than 3 mm to the still spindle end")
    flat = P.seam_r - 0.2929 * P.bowl_curve_r - (P.bowl_bottom_z - P.bowl_rim_z - 0.7071 * P.bowl_curve_r)
    need(flat >= 79.0, f"bowl's flat face is {flat:.0f} mm radius; the latch heads need 79")
    need(P.bowl_bottom_z - P.bowl_rim_z - 0.7071 * P.bowl_curve_r >= 0.5, "bowl is too shallow for bowl_curve_r")
    need(P.bowl_bottom_z <= DOOR_LIMIT_Z - 5, "bowl reaches into the 5 mm door margin")
    conn = P.hall_gap_min + HALL_ELEMENT_T - HALL_CONNECTOR_H
    need(conn >= 2.0, f"Hall connector would be {conn:.1f} mm from the hub at the slot stop; needs 2.0")
    need(P.hall_gap_min <= P.hall_gap <= P.hall_gap_max, "hall_gap is outside its slot")
    need(P.bowl_pad_free - P.bowl_pad >= 0.8, "bowl pads have no preload; the latches could rattle")
    need(P.bowl_pad - P.latch_lock >= 0.8, "bowl pads would crush flat before a latch can be freed")
    need(P.damping <= MAX_DAMPING, f"{P.damping_layers} x {P.damping_layer_t} = {P.damping:.1f} mm of damping; the most that fits is {MAX_DAMPING}")
    skin = min(SHELF_T - P.magnet_stack * P.magnet_t, 6.2 - P.magnet_t) - P.magnet_skin - 0.2
    need(skin >= 0.8, f"only {skin:.1f} mm of shelf left behind the magnet; needs 0.8")
    need(P.lift_spare + P.lip_h >= 2.7, "a lifted panel would not clear its leg's arm")
    need(P.arm_push - P.grip_t >= 0.8, "the spring arm would go slack once the cloth tape wears")
    need(P.drum_lining_t <= P.drum_ri - PLATE_R, "drum lining would touch MP-100 as a panel goes on")
    if bad:
        raise ParamError("\n".join("  - " + b for b in bad))
    return P


def parse_sets(items, base=None):
    P = base or Params()
    kinds = {f.name: type(f.default) for f in fields(P)}
    out = {}
    for it in items or []:
        k, _, v = it.partition("=")
        if k not in kinds:
            raise ParamError(f"  - unknown parameter {k!r}")
        out[k] = v.lower() in ("1", "true", "yes", "on") if kinds[k] is bool else kinds[k](v)
    return replace(P, **out)


def polar(r, a):
    return r * math.cos(math.radians(a)), r * math.sin(math.radians(a))
