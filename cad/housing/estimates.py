"""Rough numbers for heat, retention forces and imbalance. Calculated, never measured."""

import math

import checks as C
from params import SHELL_R, Params

TRIP_RPM = 200.0


def heat(P: Params, watts, h_out=5.0, h_in=4.0, amb=25.0):
    """Steady state, closed drum, all wall power as heat inside, still room air.

    h_out and h_in are combined still-air convection and radiation, W/m2K, at the low end.
    Ceiling conduction, the blades' own airflow and the seam are all ignored."""
    A_out = 2 * math.pi * 0.111 * 0.108 + math.pi * 0.111**2 + 2 * math.pi * 0.105 * 0.036
    r_out = 1 / (h_out * A_out)
    r_wall = 0.0028 / (0.2 * A_out) + (P.drum_lining_t / 1000) / (0.2 * A_out)
    r_film = 1 / (h_in * 2 * math.pi * 0.107 * 0.108)
    # motor heat leaves by its sheeted skin and through MC-100, standoffs and MP-100
    A_m = 2 * math.pi * SHELL_R / 1000 * 0.034
    r_skin = P.damping / 1000 / 0.2 / A_m + 1 / (h_in * A_m)
    A_pl = 2 * math.pi * 0.09**2 + math.pi * 0.105**2
    r_metal = 0.008 / (150 * 1.2e-3) + (0.062 / (167 * 3 * 2.01e-4)) / 2 + 0.3 + 1 / (h_in * A_pl)
    r_motor = 1 / (1 / r_skin + 1 / r_metal)
    air = amb + watts * (r_out + r_wall + r_film)
    # worst split for each: all the heat in the motor, or all of it on the board
    board = air + 0.5 * watts / (10.0 * 2 * 0.088 * 0.064)
    return dict(W=watts, air=round(air), motor=round(air + watts * r_motor), board=round(board))


def report(P: Params, S):
    g = P.density / 1000
    w = (2 * math.pi * TRIP_RPM / 60) ** 2
    bowl = S.h["bowl"].volume() * g
    lat = sum(m.volume() for m in S.latches.values()) * g
    pan = S.panels["panel_B"].volume() * g
    from checks import centroid

    c = centroid(S.h["bowl"])
    off = math.hypot(c[0], c[1])
    m = bowl + lat
    skew = 0.25  # mm, centring slack of the posts
    layer = 0.01 * m * 70  # 1 % more plastic on one half, acting at about r70
    out = {
        "bowl_g": round(m), "panel_g": round(pan),
        "bowl_weight_N": round(m * 9.81e-3, 1),
        "bowl_design_offset_gmm": round(off * m, 1),
        "bowl_imbalance_gmm": round(math.hypot(skew * m, layer)),
        "imbalance_force_200rpm_N": round(math.hypot(skew * m, layer) * 1e-6 * w, 3),
        "latch_centrifugal_200rpm_N": round(lat / 3 * 1e-3 * 0.065 * w, 2),
        "bowl_hoop_stress_200rpm_MPa": round(P.density * 1000 * w * 0.111**2 / 1e6, 4),
        "blade_mismatch_allowed_gmm": round(0.005 * 145 * 250),
    }
    E, b = 1700.0, 9.0
    L = 34.0
    d = P.snap_bite - 0.4
    F = E * b * P.snap_t**3 * d / (4 * L**3)
    out["snap_strain_pct"] = round(100 * 1.5 * P.snap_t * d / L**2, 2)
    out["snap_hold_N"] = round(3 * F * (1 + 0.3) / (1 - 0.3), 1)
    out["magnet_pull_per_panel_N"] = round(2 * magnet_pull(P), 1)
    out["panel_weight_N"] = round(pan * 9.81e-3, 1)
    out["heat"] = [heat(P, 1.7), heat(P, 5.0)]
    out["heat_no_damping"] = heat(P, 5.0) if P.damping == 0 else None
    return out


def magnet_pull(P: Params, Br=1.17):
    """One panel disc and the bracket's stack, coaxial across magnet_gap: charged-face model, N."""
    import numpy as np

    n, k = 14, 24
    R, L = P.magnet_d / 2000, P.magnet_t / 1000
    S = L * P.magnet_stack
    r = (np.arange(n) + 0.5) * R / n
    t = np.arange(k) * 2 * np.pi / k
    X, Y = (r[:, None] * np.cos(t)).ravel(), (r[:, None] * np.sin(t)).ravel()
    A = np.repeat(r, k) * (R / n) * (2 * np.pi / k)
    D2 = (X[:, None] - X) ** 2 + (Y[:, None] - Y) ** 2
    mu = 4e-7 * np.pi
    mag = Br / mu

    def f(z):
        return mu * mag**2 / (4 * np.pi) * ((A[:, None] * A) * z / (D2 + z * z) ** 1.5).sum()

    z = P.magnet_gap / 1000
    return float(f(z) + f(z + L + S) - f(z + L) - f(z + S))


if __name__ == "__main__":
    print(C.field(6.0))
