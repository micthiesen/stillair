# /// script
# requires-python = ">=3.11,<3.14"
# dependencies = ["cadquery>=2.5", "manifold3d>=3", "numpy", "scipy", "scikit-fem>=9"]
# ///
"""Will the drum hum or rattle? One finite-element model of a panel, its bracket, the tape
between them and the lining, shaken through the ceiling plate by what the motor can produce.

The parts are masked out of one cylindrical grid: plain arcs instead of reeds, square-edged
hooks. Tape is solid elements, so a panel can rock on it as well as flex. Calculated only.
"""

import math

import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as sla
from skfem import Basis, BilinearForm, ElementHexS2, ElementQuad2, ElementVector, MeshHex, MeshQuad, asm, condense, solve
from skfem.models.elasticity import lame_parameters, linear_elasticity

import model as M
from params import PANEL_MID, PLATE_T, TAPS, Params

E_PETG, NU, RHO = 1.7e9, 0.38, 1270.0  # Prusament PETG V0 data sheet
LINING_RHO = 1700.0  # butyl with foil; its stiffness is ignored, which keeps modes low
# Stiffness of the two tapes, Pa: (silicone rubber on the shelves, thin cloth on the leg).
# "hard" is aged rubber that cannot bulge sideways; "plastic" is no tape at all, for the modes only.
TAPE_E = {"soft": (0.5e6, 2e6), "usual": (3e6, 10e6), "hard": (10e6, 50e6), "plastic": (1.7e9, 1.7e9)}


class Drum:
    def __init__(self, P: Params, tape="usual", fine=1, lining=True, key="B"):
        self.P = P
        R0 = 99.0  # hooks are laid out in mm along the arc at this radius
        d = lambda mm: math.degrees(mm / R0)  # noqa: E731
        ri, ro = P.drum_ri, P.seam_r - P.flute_depth / 3
        if P.look != "fluted":
            ro = ri + P.wall + 0.4
        zt, zb, zs = P.drum_top_z, P.drum_bottom_z, P.shelf_z
        zp = zs - P.pad_t
        s0, s1 = M.SPINE
        t0, t1 = M.TOOTH
        l0, l1 = M.LIP
        roof = zs - P.lip_h - 0.6
        z1 = zs + M.SHELF_T
        z_ax = [zt, PLATE_T, zp - 6.2, roof, zs - P.lip_h, zs - 1.5, zp, zs, zs + 3, z1, zb - 13.8, zb - 6, zb]
        hooks = (-P.ledge_angle, 0.0, P.ledge_angle)
        w, web = M.SHELF_HALF_W, M.SHELF_HALF_W + 0.8
        full = web + 2.4
        cuts = [-60, 60, -36.5, 48.5]
        for h in hooks:
            cuts += [h + d(x) for x in (-full, -web, -w, 0, w, web, full)]
        taps = [(math.degrees(math.atan2(y, x)) - PANEL_MID[key] + 180) % 360 - 180 for x, y in TAPS[key]]
        for t in taps:
            cuts += [t - 3.6, t + 3.6]
        L = M.LEG
        b, g = M.LEG_B / 2, M.LEG_B / 2 + M.LEG_SIDE
        foot_r = L["tooth"][0] - P.grip_t
        cuts += [d(x) for x in (-g - 2.4, -g, -b, b, g, g + 2.4)]
        cuts += [*M.CABLE_WINDOW, *(d(s * y) for s in (-1, 1) for y in M.BLOCK_Y)]
        # Shelf teeth start 1.4 mm further in than drawn here, to share a grid line with the leg's tooth.
        t0 = L["tooth"][0]
        r_ax = [*M.PAD_R, s0, foot_r, t0, L["low_r"], L["tooth"][1], L["arm"][0], t1, l0, l1, ri, ro]
        z_ax += [M.SPINE_TOP, L["deep_z"], 56.0, L["roof"][0], L["roof"][1], L["tip_z"], L["tip_z"] + 2, 70, L["u_z"], L["end_z"]]

        def fit(v, h, merge):
            """Sorted grid lines no more than h apart; lines closer than merge become one."""
            v = np.unique(np.round(v, 4))
            keep = [v[0]]
            for q in v[1:]:
                if q - keep[-1] > merge:
                    keep.append(q)
            keep[-1] = v[-1]
            return np.unique(np.concatenate([np.linspace(a, c, max(1, math.ceil((c - a) / h - 1e-9)) + 1) for a, c in zip(keep, keep[1:])]))

        m = MeshHex.init_tensor(fit(r_ax, 6.0 / fine, 0.2), fit(cuts, 9.0 / fine, 0.35), fit(z_ax, 18.0 / fine, 0.55))
        r, a, z = m.p[:, m.t].mean(1)
        arc = np.min([np.abs(a - h) for h in hooks], axis=0) / d(1)
        tag = np.zeros(m.t.shape[1], int)
        btw = lambda v, lo, hi: (v > lo) & (v < hi)  # noqa: E731
        # 1 bracket and leg
        top = M.SPINE_TOP
        spine = btw(r, s0, foot_r + 0.1) & btw(a, -36.5, 48.5)
        tag[spine & btw(z, top, z1)] = 1
        if key == "A":
            tag[spine & btw(a, *M.CABLE_WINDOW) & (z < zs - 1.5)] = 0
        feet = np.min([np.abs(a - t) for t in taps], axis=0) < 3.6
        blk = btw(np.abs(a) / d(1), *M.BLOCK_Y)
        if key == "A":
            blk &= ~(btw(a, *M.CABLE_WINDOW) & (z < zs - 1.5))
        tag[blk & btw(r, s0, t1) & btw(z, top, z1)] = 1
        tag[btw(r, s0, l0) & feet & btw(z, PLATE_T, z1)] = 1
        tag[btw(r, s0, l1) & (arc < w) & btw(z, zs, z1)] = 1
        tag[btw(r, l0, l1) & (arc < M.LIP_HALF_W + 1.5) & btw(z, zs - P.lip_h, zs)] = 1
        # 2 panel
        tag[btw(r, ri, ro)] = 2
        tag[btw(z, zb - 13.8, zb - 6) & btw(r, l0, ri)] = 2
        tag[btw(r, t0, ri) & (arc < full) & btw(z, zp - 6.2, roof)] = 2
        tag[btw(r, t0, t1) & (arc < full) & btw(z, zp - 6.2, zp)] = 2
        tag[btw(r, t0, ri) & btw(arc, web, full) & btw(z, zp - 6.2, zs + 3)] = 2
        self.joints = {}
        which = np.argmin([np.abs(a - h) for h in hooks], axis=0)
        held = which != 1  # the middle shelf only catches a falling panel
        tag[btw(r, *M.PAD_R) & (arc < w) & held & btw(z, zp, zs)] = 3
        y = np.abs(a) / d(1)
        leg = y < b
        tag[leg & btw(r, L["post_r"], l0) & btw(z, z1, L["deep_z"])] = 1
        tag[leg & btw(r, L["post_r"], foot_r) & btw(z, L["deep_z"], 70)] = 1
        tag[leg & btw(r, s0, L["low_r"]) & btw(z, 66, L["u_z"])] = 1
        tag[leg & btw(r, s0, l0) & btw(z, L["u_z"], L["end_z"])] = 1
        tag[leg & btw(r, L["arm"][0], l0) & btw(z, L["tip_z"], L["end_z"])] = 1
        tag[(y < g + 2.4) & btw(r, L["tooth"][0], ri) & btw(z, *L["roof"])] = 2
        tag[(y < g + 2.4) & btw(r, *L["tooth"]) & btw(z, L["roof"][0], L["tip_z"] + 2)] = 2
        tag[btw(y, g, g + 2.4) & btw(r, L["tooth"][0], ri) & btw(z, L["roof"][0], 70)] = 2
        tag[leg & btw(r, foot_r, L["tooth"][0]) & btw(z, 56, L["tip_z"] + 2)] = 5
        tag[leg & btw(r, L["tooth"][1], L["arm"][0]) & btw(z, L["tip_z"], L["tip_z"] + 2)] = 6
        keep = tag > 0
        self.tag = tag = tag[keep]
        which, r = which[keep], r[keep]
        both = np.intersect1d(m.t[:, keep][:, tag == 1], m.t[:, keep][:, tag == 2])
        assert not len(both), f"panel and bracket share {len(both)} grid points; they may only meet through tape"
        cells = m.t[:, keep]
        used, inv = np.unique(cells, return_inverse=True)
        p = m.p[:, used]
        xyz = np.stack([p[0] * np.cos(np.radians(p[1])), p[0] * np.sin(np.radians(p[1])), p[2]]) / 1000
        self.mesh = MeshHex(xyz, inv.reshape(cells.shape))
        self.basis = Basis(self.mesh, ElementVector(ElementHexS2()), intorder=3)
        stiff = linear_elasticity(*lame_parameters(E_PETG, NU))
        rubber, cloth = (linear_elasticity(*lame_parameters(e, 0.45)) for e in TAPE_E[tape])
        self.Kbr, self.Kp = self._part(stiff, tag == 1), self._part(stiff, tag == 2)
        self.K = self.Kbr + self.Kp
        for i, side in ((0, "left"), (2, "right")):
            self.joints[f"shelf {side}"] = self._part(rubber, (tag == 3) & (which == i))
        self.joints["post"] = self._part(cloth, tag == 5)
        self.joints["arm"] = self._part(stiff, tag == 6)
        for k in self.joints.values():
            self.K = self.K + k
        extra = P.drum_lining_t * LINING_RHO / ((ro - ri) * RHO) if lining else 0.0
        mass = BilinearForm(lambda u, v, w: RHO * sum(u[i] * v[i] for i in range(3)))
        self.Mpan = self._part(mass, tag == 2) + extra * self._part(mass, (tag == 2) & (r > ri))
        self.Mm = self.Mpan + self._part(mass, tag == 1)
        x = self.basis.doflocs
        rr, aa, zz = np.hypot(x[0], x[1]) * 1000, np.degrees(np.arctan2(x[1], x[0])), x[2] * 1000
        foot = (np.min([np.abs(aa - t) for t in taps], axis=0) < 3.7) & (zz < PLATE_T + 1e-3) & (rr < l0 + 0.1)
        self.panel_dofs = np.unique(self.Kp.nonzero()[0])
        self.free = np.setdiff1d(np.arange(self.basis.N), np.where(foot)[0])
        self.comp = np.zeros(self.basis.N, int)
        for name_dofs in (self.basis.nodal_dofs, self.basis.edge_dofs):
            for i in range(3):
                self.comp[name_dofs[i::3].ravel()] = i
        self.x = x
        self.edge = [self._along(np.where((np.abs(aa - s * 60) < 0.01) & on)[0], s * 60 + 90) for on in [zz > zt - 1] for s in (-1, 1)]
        self.tooth = [np.where((rr < t1 + 0.1) & (zz < zs + 0.1) & (self.comp == i) & np.isin(np.arange(self.basis.N), self.panel_dofs))[0] for i in (0, 1, 2)]
        # Radial motion of the lining beside the ceiling plate's rim.
        top = np.where((np.abs(rr - ri) < 0.05) & (zz < PLATE_T + 0.1) & np.isin(np.arange(self.basis.N), self.panel_dofs))[0]
        nx, ny = top[self.comp[top] == 0], top[self.comp[top] == 1]
        self.rim = sp.csr_matrix((np.r_[np.cos(np.radians(aa[nx])), np.sin(np.radians(aa[ny]))], (np.tile(np.arange(len(nx)), 2), np.r_[nx, ny])), (len(nx), self.basis.N))
        skin = np.where(np.abs(rr - ro) < 0.05)[0]
        skin = skin[np.isin(skin, self.basis.nodal_dofs.ravel())]
        self.skin = [skin[self.comp[skin] == i] for i in (0, 1)]
        self.skin_n = [np.cos(np.radians(aa[self.skin[0]])), np.sin(np.radians(aa[self.skin[1]]))]
        self.skin_w = self._areas(aa[self.skin[0]], zz[self.skin[0]], ro)

    def _along(self, dofs, deg):
        """Rows that pick the motion of these points along one flat direction."""
        x = dofs[self.comp[dofs] == 0]
        y = dofs[self.comp[dofs] == 1]
        return x, y, math.cos(math.radians(deg)), math.sin(math.radians(deg))

    @staticmethod
    def _areas(a, z, ro):
        ua, uz = np.unique(np.round(a, 3)), np.unique(np.round(z, 3))
        wa, wz = np.gradient(ua) * math.pi / 180 * ro / 1000, np.gradient(uz) / 1000
        return wa[np.searchsorted(ua, np.round(a, 3))] * wz[np.searchsorted(uz, np.round(z, 3))]

    def _part(self, form, cells):
        idx = np.where(cells)[0]
        if not len(idx):
            return sp.csr_matrix((self.basis.N,) * 2)
        return asm(form, Basis(self.mesh, ElementVector(ElementHexS2()), intorder=3, elements=idx)).tocsr()

    def shape(self, kind):
        """Rigid motion of the ceiling plate; rotations are scaled to 1 at r = 100 mm."""
        x, y, z = self.x
        v = {"x": (1, 0, 0), "y": (0, 1, 0), "z": (0, 0, 1), "spin": (-y / 0.1, x / 0.1, 0),
             "rock x": (0, -z / 0.1, y / 0.1), "rock y": (z / 0.1, 0, -x / 0.1)}[kind]
        return np.choose(self.comp, [np.broadcast_to(q, x.shape) for q in v]).astype(float)

    def modes(self, n=16):
        f = self.free
        w, v = sla.eigsh(self.K[f][:, f].tocsc(), n, self.Mm[f][:, f].tocsc(), sigma=0, which="LM")
        o = np.argsort(w)
        phi = np.zeros((self.basis.N, n))
        phi[f] = v[:, o]
        self.f, self.phi = np.sqrt(np.abs(w[o])) / 2 / math.pi, phi
        return self.f

    def share(self, k):
        """Share of each mode's stretch energy held in part k."""
        e = lambda a: np.einsum("ij,ij->j", self.phi, a @ self.phi)  # noqa: E731
        return e(k) / e(self.K)

    def joint_forces(self):
        """Per mode, what each joint passes to the panel: force out, across and down (N)."""
        out = {}
        for n, k in self.joints.items():
            dofs = np.intersect1d(np.unique(k.nonzero()[0]), self.panel_dofs)
            f = (k @ self.phi)[dofs]
            c, X = self.comp[dofs], self.x[:, dofs]
            F = np.stack([f[c == i].sum(0) for i in range(3)])
            ctr = X.mean(1)
            u = ctr[:2] / np.hypot(*ctr[:2])
            rad, tan = u[0] * F[0] + u[1] * F[1], -u[1] * F[0] + u[0] * F[1]
            out[n] = np.stack([rad, tan, F[2]])
        return out


# ---------- what shakes it ----------
POLE_PAIRS, SLOTS = 20, 36
TONES = {  # tone: pulses per turn, (likely, worst) torque ripple N m, (likely, worst) side or axial force N
    "motor tone": (20, (0.001, 0.01), (0.03, 0.5)),
    "slot cogging": (36, (0.005, 0.06), (0.03, 0.5)),  # only from uneven magnets; never measured
    "2x motor tone": (40, (0.005, 0.06), (0.05, 0.5)),  # current imbalance, and cogging from uneven slots
    "6x motor tone": (120, (0.005, 0.03), (0.05, 0.5)),
    "cogging": (360, (0.010, 0.06), (0.05, 0.5)),
}
SPEEDS = (5, 170)  # RPM; from 5 because the fan runs up through every speed below 50
# Nothing here is measured. "Worst" is set by what would have been noticed or is usual for the type:
# 0.06 N m is 2% of the motor's 3 N m rating, a high figure for cogging in a 36/40 motor; 0.03 is
# 10% of the 0.28 N m it takes to turn the blades at 170 RPM (5 W); 0.5 N sideways would shake the
# plate at about 0.1 m/s2, ten times what a hand can feel. "Likely" is a tenth or so of that,
# which fits a fan that is almost inaudible at 50 RPM. The 1 A start-up alignment is left out
# because the stored settings raise it at 1 A/s, far too slowly to ring anything.
# What hangs on the anchors. Side and tilt share one body: kg, kg m2 / (0.1 m)^2 about the
# ceiling, and centre of mass 55 mm down. Spin: the rotor is free to turn, so it does not count.
SIDE, ROCK, COUPLE = 4.4, 5.0, 4.4 * 0.055 / 0.1
BASE = {"z": 3.5, "spin": 1.25}
MOTOR_Z = 0.093
# Softest mount tried, Hz. MP-100 clamped at its two 3/8 in anchor washers bends at about 110 Hz
# in tilt and 360 Hz up and down (finite elements); half of the tilt figure allows for the
# spacers and concrete. Sideways and in twist the screws bend over their 2.5 mm spacers: 5 kN/mm
# each is a low figure for 3/8 in, and half of that is the floor here. Everything stiffer is
# tried too, because nobody has measured it.
MOUNT_HZ = {"rock": np.geomspace(55, 1500, 26), "side": np.array([170, 300, 600, 1500.0]), "z": np.geomspace(120, 1500, 40), "spin": np.geomspace(200, 1500, 40)}
TORQUE_ARM = 0.1

# ---- how good or bad the joints are ----
LIKELY, WORST = 0, 1
# Loss factors: each mode's damping is half of these, weighted by where the mode bends.
LOSS_PETG = (0.03, 0.02)
LOSS_TAPE = (0.20, 0.05)  # silicone rubber
LOSS_LINING = (0.02, 0.0)  # what butyl adds to a wall this stiff
ZETA_LOOSE = (0.03, 0.01)  # bowl and other small parts, not modelled mode by mode
ZETA_BASE = (0.04, 0.02)  # plate on two anchors, washers and concrete
PRINT_TOL = 0.2  # mm, each part
TAPE_LEFT = (1.0, 0.5)  # share of thickness or force left after years
PLASTIC_LEFT = (0.8, 0.5)  # share of a bent arm's force left after PETG relaxes
SLIP_SILICONE = (0.7, 0.5)  # friction on PETG, dusty when worst
SLIP_CLOTH = (0.4, 0.3)
SLIP_PLASTIC = (0.3, 0.2)
MAGNET_BR = (1.17, 1.05)  # T; N35, and one that pulls 20% less. N52 would be 1.45


# Threshold of hearing for steady tones, ISO 226: Hz, dB.
HEAR = np.array([(20, 78.5), (25, 68.7), (31.5, 59.5), (40, 51.1), (50, 44.0), (63, 37.5), (80, 31.5), (100, 26.5), (125, 22.1), (160, 17.9), (200, 14.4), (250, 11.4), (315, 8.6), (400, 6.2), (500, 4.4), (630, 3.0), (800, 2.2), (1000, 2.4), (1250, 3.5)])


def respond(D, case, nf=150, distance=2.0):
    """Largest force, motion and tone over every speed, direction and possible mount stiffness.

    The plate is a mass on an unknown spring, not a prescribed shaker: when mount and panel
    resonate together the panel loads the plate, and that limits the build-up. A side force at
    the motor pushes and tilts the plate together."""
    tape = sum(D.share(D.joints[k]) for k in ("shelf left", "shelf right", "post"))
    zeta = (LOSS_PETG[case] * (1 - tape) + LOSS_TAPE[case] * tape + LOSS_LINING[case] * D.share(D.Kp)) / 2
    zb = ZETA_BASE[case]
    kinds = ("x", "y", "z", "spin", "rock x", "rock y")
    w2 = (2 * math.pi * D.f) ** 2
    L = {k: D.shape(k) @ (D.Mm @ D.phi) for k in kinds}
    one = {k: D.shape(k) @ (D.Mm @ D.shape(k)) for k in kinds}
    J = D.joint_forces()
    rows = {}  # name -> matrices whose rows are combined as a vector length
    for side in ("left", "right"):
        j = J["shelf " + side]
        rows["shelf lift " + side] = j[2:3]
        rows["shelf slide " + side] = j[:2]
    rows["pinch open"] = J["post"][:1]
    rows["pinch slide across"] = J["post"][1:2] + J["arm"][1:2]
    rows["pinch slide down"] = J["post"][2:3] + J["arm"][2:3]
    pts = {"edge": np.vstack([(c * D.phi[x] + s * D.phi[y])[::6] for x, y, c, s in D.edge])}
    pts["tooth"] = np.vstack([D.phi[d][::12] for d in D.tooth])
    pts["rim"] = (D.rim @ D.phi)[::6]
    vol = sum((D.phi[d] * (n * D.skin_w)[:, None]).sum(0) for d, n in zip(D.skin, D.skin_n))
    volX = {k: sum((D.shape(k)[d] * n * D.skin_w).sum() for d, n in zip(D.skin, D.skin_n)) for k in kinds}
    best = {}

    def note(name, a, tone, n, fs, dr, mounts):
        i = np.unravel_index(np.argmax(a), a.shape)
        if name not in best or a[i] > best[name]["amp"]:
            best[name] = dict(amp=float(a[i]), tone=tone, rpm=round(float(fs[i[0]]) * 60 / n), hz=round(float(fs[i[0]])), mount=round(float(mounts[i[1]])), dir=dr)

    for tone, (n, tq, fo) in TONES.items():
        lo, hi = n * SPEEDS[0] / 60, n * SPEEDS[1] / 60
        near = [f0 * np.linspace(0.96, 1.04, 17) for f0 in D.f if lo < f0 < hi]
        fs = np.unique(np.concatenate([np.geomspace(max(lo, 12), hi, nf), *near]))
        fs = fs[(fs >= lo) & (fs <= hi)]
        w = 2 * math.pi * fs[:, None]
        Hr = w**2 / (w2 - w**2 + 2j * zeta * np.sqrt(w2) * w)

        def spring(m, hz):
            return m * (2 * math.pi * hz) ** 2 * (1 + 2j * zb)

        shakes = []  # direction, mounts, [(motion of the plate, its pull on each mode, its shape)]
        for dr in ("z", "spin"):
            m = BASE[dr] + 3 * one[dr]
            F = tq[case] / TORQUE_ARM if dr == "spin" else fo[case]
            hz = MOUNT_HZ[dr]
            X = F / (spring(m, hz)[None, :] - w**2 * (m + 3 * (Hr @ L[dr] ** 2)[:, None]))
            shakes.append((dr, hz, [(X, L[dr], {dr: 1.0})]))
        hz = np.tile(MOUNT_HZ["rock"], len(MOUNT_HZ["side"]))
        kx = np.repeat(MOUNT_HZ["side"], len(MOUNT_HZ["rock"]))
        muu = SIDE + 1.5 * (one["x"] + one["y"])
        mrr = ROCK + 1.5 * (one["rock x"] + one["rock y"])
        mur = COUPLE + 1.5 * (D.shape("x") @ (D.Mm @ D.shape("rock y")) - D.shape("y") @ (D.Mm @ D.shape("rock x")))
        a = spring(muu, kx)[None, :] - w**2 * (muu + 1.5 * (Hr @ (L["x"] ** 2 + L["y"] ** 2))[:, None])
        d = spring(mrr, hz)[None, :] - w**2 * (mrr + 1.5 * (Hr @ (L["rock x"] ** 2 + L["rock y"] ** 2))[:, None])
        b = -(w**2) * (mur + 1.5 * (Hr @ (L["x"] * L["rock y"] - L["y"] * L["rock x"]))[:, None])
        F, G = fo[case], fo[case] * MOTOR_Z / 0.1
        det = a * d - b * b
        Xu, Xr = (d * F - b * G) / det, (a * G - b * F) / det
        for t in np.linspace(0, math.pi, 7)[:-1]:
            c, s = math.cos(t), math.sin(t)
            shakes.append(("side", hz, [(Xu, c * L["x"] + s * L["y"], {"x": c, "y": s}), (Xr, c * L["rock y"] - s * L["rock x"], {"rock y": c, "rock x": -s})]))
        for dr, mounts, terms in shakes:
            def amp(R):
                return sum(((Hr * l) @ R.T).T[:, :, None] * X[None] for X, l, _ in terms)

            for name, R in rows.items():
                note(name, np.sqrt((np.abs(amp(R)) ** 2).sum(0)), tone, n, fs, dr, mounts)
            for name, R in pts.items():
                note(name, 1000 * np.abs(amp(R)).max(0), tone, n, fs, dr, mounts)
            # Whole-panel pumping treated as a small source against the ceiling: an upper bound.
            Q = np.abs(sum((((Hr * l) @ vol) + sum(k * volX[q] for q, k in sh.items()))[:, None] * X for X, l, sh in terms)) * w**2
            db = 20 * np.log10(np.maximum(1.2 * Q / (2 * math.pi * distance) / math.sqrt(2) / 2e-5, 1e-9))
            over = db - np.interp(fs, HEAR[:, 0], HEAR[:, 1])[:, None]
            run = fs >= n * 50 / 60
            note("sound", over[run], tone, n, fs[run], dr, mounts)
            sleep = run & (fs <= n * 60 / 60)
            note("sound at 50 to 60 RPM", over[sleep], tone, n, fs[sleep], dr, mounts)
            note("plate " + dr, w**2 * np.abs(terms[-1][0]), tone, n, fs, dr, mounts)
    return best


def arm(P: Params, h=0.35):
    """Stiffness (N/mm) and typical peak strain of the leg's spring arm: flat model of its outline."""
    pts = np.array(M.leg_profile(P))
    m = MeshQuad.init_tensor(np.arange(90, 106.5, h), np.arange(pts[:, 1].min(), 90, h))
    x, z = m.p[:, m.t].mean(1)
    inside = np.zeros(x.shape, bool)
    for (x0, z0), (x1, z1) in zip(pts, np.roll(pts, -1, axis=0)):
        if z0 != z1:
            inside ^= ((z0 > z) != (z1 > z)) & (x < (x1 - x0) * (z - z0) / (z1 - z0) + x0)
    m = m.restrict(np.where(inside)[0])
    b = Basis(m, ElementVector(ElementQuad2()))
    E = E_PETG / 1e6
    K = asm(linear_elasticity(E * NU / (1 - NU**2), E / 2 / (1 + NU)), b) * M.LEG_B
    nose = M.LEG["nose_z"] + 0.1
    X = m.p[:, np.unique(m.t)]
    tip = np.array([X[0][(np.abs(X[1] - nose) < h) & (X[0] > 96.3)].min(), nose])
    post = np.array([M.LEG["tooth"][0] - P.grip_t, nose])
    f = np.zeros(b.N)
    at = []
    ids = np.unique(m.t)
    for q, sign in ((tip, 1), (post, -1)):
        i = ids[np.argmin(((m.p[:, ids].T - q) ** 2).sum(1))]
        at.append(b.nodal_dofs[0, i])
        f[at[-1]] = sign
    u = solve(*condense(K, f, D=np.where(b.doflocs[1] < pts[:, 1].min() + 1e-6)[0]))
    k = 1 / (u[at[0]] - u[at[1]])
    g = b.interpolate(u * k * P.arm_push).grad
    mean, rad = (g[0, 0] + g[1, 1]) / 2, np.hypot((g[0, 0] - g[1, 1]) / 2, (g[0, 1] + g[1, 0]) / 2)
    return float(k), float(np.quantile(np.abs(mean) + rad, 0.995))


def passed_on(mass, base, z1, z2):
    """Most force a small mass can feel through its joint per newton of shaking, however the two
    springs happen to be tuned."""
    mu = mass / base
    w = np.linspace(0.6, 1.5, 400)[:, None]
    t = np.linspace(0.7, 1.4, 60)[None, :]
    H = (t**2 + 2j * z1 * t * w) / (t**2 - w**2 + 2j * z1 * t * w)
    return float(np.abs(mu * w**2 * H / (1 + 2j * z2 * w - w**2 * (1 + mu * H))).max())


def joints(P: Params, shake, legs, case, magnets=1.0, foam=None):
    """Rows of (joint, what keeps it quiet, have, need, factor). N, or mm where two parts must not touch."""
    import estimates

    tol = PRINT_TOL if case else 0.0
    k, _ = legs
    s = shake[case]
    # tape on the post wears and three printed faces stack up
    push = P.arm_push - P.grip_t * (1 - TAPE_LEFT[case]) - tol * math.sqrt(2)
    grip = max(0.0, k * push * PLASTIC_LEFT[case])
    # The hook's slope pulls the panel down, friction on both faces holds it up. Counted against us.
    vee = math.sqrt(2)  # sloping sides press harder than the arm does
    down = grip * (math.tan(math.radians(M.LEG["barb"]) - math.atan(vee * SLIP_PLASTIC[LIKELY])) - SLIP_CLOTH[case])
    weight = s["mass"] * 9.81 * (0.9 if case else 1.0)  # a lighter print than solid
    from dataclasses import replace

    pull = estimates.magnet_pull(replace(P, pad_t=P.pad_t + tol * math.sqrt(2)), MAGNET_BR[case]) * magnets
    seat = weight / 2 + down / 2 + pull
    top = lambda name: max(s[name + side]["amp"] for side in (" left", " right"))  # noqa: E731
    rows = [
        ("panel on its shelves, lifting", "weight, spring arm, magnets", seat, top("shelf lift"), "N"),
        ("panel on its shelves, sliding", "the same, by friction on tape", seat * SLIP_SILICONE[case], top("shelf slide"), "N"),
        ("leg's pinch on the panel, opening", "spring arm", grip, s["pinch open"]["amp"], "N"),
        ("leg's pinch on the panel, sideways", "V-shaped nose in its groove", grip, s["pinch slide across"]["amp"], "N"),
        ("leg's pinch on the panel, up and down", "spring arm, by friction", grip * (SLIP_CLOTH[case] + vee * SLIP_PLASTIC[case]), s["pinch slide down"]["amp"], "N"),
        # width of the panels, plus two neighbours each off centre by one tolerance
        ("panel to panel at the seams", "open gap, panels centred", P.panel_gap - tol * (1 + math.sqrt(2)), 2 * s["edge"]["amp"], "mm"),
        ("spare hook faces and middle shelf", "open gap", 0.5 - tol, s["tooth"]["amp"], "mm"),
    ]
    src = max(max(f[2][case], f[1][case] / TORQUE_ARM) for f in TONES.values())
    # bowl: hangs on three latches; foam pads push it down onto them as well
    mb = 0.225
    # extra-soft silicone foam, about 60 kPa at 30% squash
    r0, r1, hw = M.BOWL_PAD
    pads = 3 * (r1 - r0) * 2 * hw * 1e-6 * 200e3 * (P.bowl_pad_free - P.bowl_pad) / P.bowl_pad_free * (TAPE_LEFT[case] if foam is None else foam)
    zl = ZETA_LOOSE[case]
    fb = src * passed_on(mb, BASE["z"], zl, ZETA_BASE[case])
    rows += [
        ("bowl on its latches, lifting", "bowl's weight, foam pads", (mb * 9.81 + pads) / 3, fb / 3 * (1.5 if case else 1.0), "N"),
        ("bowl on its latches, sliding", "the same, by friction", (mb * 9.81 + pads) * SLIP_PLASTIC[case] + pads * SLIP_SILICONE[case], fb, "N"),
    ]
    # A finger is a cantilever, ringing at its own pitch on a hub that also resonates there. The
    # bowl on its latches is far stiffer than a finger, so it simply follows the hub.
    k_f, m_f = 1700e3 * 9 * P.snap_t**3 / (4 * 34**3), 0.24 * 9 * P.snap_t * 34 * 1.27e-6 + 0.0003
    snap = 1000 * src / BASE["z"] / (2 * ZETA_BASE[case]) / (2 * zl) / (k_f / m_f)
    rows.append(("bowl's snap fingers on the hub", "open gap", 0.4 - tol / 2, snap, "mm"))
    clamp = (400.0, 100.0)[case]  # M3 at 0.3 N m on plastic, new and relaxed
    panel = math.hypot(s["pinch open"]["amp"], 2 * top("shelf lift")) + 2 * top("shelf slide")
    rows += [
        ("bracket screws in the ceiling plate", "two M3, threadlocker", 2 * clamp * SLIP_PLASTIC[case], panel, "N"),
        ("leg on its bracket", "one M3 with lock nut, key", clamp * 5.0, s["pinch open"]["amp"] * (M.LEG["nose_z"] - P.shelf_z - M.SHELF_T) + 1e-9, "N mm"),
        ("Hall mount and slide (optional)", "M3 screws", clamp * SLIP_PLASTIC[case], src * passed_on(0.012, SIDE, zl, ZETA_BASE[case]), "N"),
    ]
    return [dict(name=a, by=b, have=float(h), need=float(n), unit=u, factor=float(h / n)) for a, b, h, n, u in rows]


def check(P: Params, a):
    """Rows for build.py: every joint needs three times what the worst shaking asks of it."""
    rows = []
    likely, worst = (joints(P, a["shake"], a["arm"], c) for c in (LIKELY, WORST))
    for l, w in zip(likely, worst):
        rows.append(dict(name=w["name"], factor=round(w["factor"], 1), need=3.0, usual=round(l["factor"]), have=f"{w['have']:.3g} {w['unit']}", asked=f"{w['need']:.2g} {w['unit']}", ok=w["factor"] >= 3.0, note=w["by"]))
    for r in joints(P, a["shake"], a["arm"], LIKELY, magnets=0, foam=0):
        if r["name"].startswith(("panel on", "bowl on")):
            rows.append(dict(name=r["name"] + ": magnets and foam gone", factor=round(r["factor"], 1), need=3.0, ok=r["factor"] >= 3.0, note="usual shaking"))
    up = lift_force(P, a["arm"], a["shake"][LIKELY]["mass"])
    rows.append(dict(name="panel can be lifted off by hand", force_N=f"{up[0]:.0f} to {up[1]:.0f}", ok=up[1] <= 50))
    rows.append(dict(name="spring arm is not overstrained", strain_pct=round(100 * a["arm"][1], 2), push_N=round(a["arm"][0] * P.arm_push, 1), ok=a["arm"][1] <= 0.006))
    return rows


def lift_force(P: Params, legs, mass):
    """N to pop one panel up by hand: new tape and magnets, (usual, stiffest)."""
    import estimates

    k, _ = legs
    out = []
    for br, mu, tol in ((MAGNET_BR[0], SLIP_PLASTIC[0], 0.0), (1.45, 0.4, 0.28)):
        peak = k * (P.arm_push + tol + (M.LEG["peak_z"] - M.LEG["nose_z"]) * math.tan(math.radians(M.LEG["barb"])))
        out.append(mass * 9.81 + 2 * estimates.magnet_pull(P, br) + peak * (math.tan(math.radians(M.LEG["barb"]) + math.atan(mu)) + mu + 0.2))
    return out


def one_tape(args):
    P, tape, key = args
    D = Drum(P, tape, key=key)
    D.modes()
    z = D.shape("z")
    mass = float(z @ (D.Mpan @ z))
    cases = [respond(D, c) if c == WORST or tape == "usual" else {} for c in (LIKELY, WORST)]
    return f"{tape} {key}", [round(float(f), 1) for f in D.f[:8]], mass, cases


RUNS = (("soft", "B"), ("usual", "B"), ("hard", "B"), ("usual", "A"))


def analyse(P: Params, run=map):
    """Worst of old, usual and hard tape, and of the bracket weakened by the cable window."""
    shake, modes = [{}, {}], {}
    for name, f, mass, cases in run(one_tape, [(P, *r) for r in RUNS]):
        modes[name] = f
        for s, got in zip(shake, cases):
            s["mass"] = mass
            for n, v in got.items():
                if n not in s or v["amp"] > s[n]["amp"]:
                    s[n] = v
    return dict(modes=modes, shake=shake, arm=arm(P))


def tones():
    return [dict(name=n, per_turn=c, hz=[round(c * r / 60, 1) for r in (50, 100, 170)]) for n, c in
            (("once per turn (balance)", 1), ("blades passing", 3), ("motor tone (current)", 20), ("2x motor tone", 40), ("6x motor tone (torque ripple)", 120), ("cogging, 36 slots x 40 poles", 360))]


if __name__ == "__main__":
    import json
    import sys
    from concurrent.futures import ProcessPoolExecutor

    from params import parse_sets, validate

    P = validate(parse_sets(sys.argv[1:]))
    with ProcessPoolExecutor(4) as ex:
        a = analyse(P, ex.map)
    print(json.dumps(a["modes"], indent=1), "\narm", a["arm"], "lift", lift_force(P, a["arm"], a["shake"][0]["mass"]))
    for case in (LIKELY, WORST):
        print(("likely", "worst")[case])
        for n, v in a["shake"][case].items():
            print("  ", n, v)
        for r in joints(P, a["shake"], a["arm"], case):
            print(f"   {r['name']:<38}{r['have']:8.3f} / {r['need']:7.4f} {r['unit']:<5} x{r['factor']:.1f}")
    print("no magnets", [round(r["factor"], 1) for r in joints(P, a["shake"], a["arm"], WORST, magnets=0)[:2]], "no foam", [round(r["factor"], 1) for r in joints(P, a["shake"], a["arm"], WORST, foam=0)[6:8]])
