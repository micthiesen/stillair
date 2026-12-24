# /// script
# requires-python = ">=3.11,<3.14"
# dependencies = ["scikit-fem>=9", "numpy", "scipy"]
# ///
"""Estimated vibration modes of one drum panel, against what the fan can excite.

Smooth wall at the reeds' average thickness, rib included, held rigidly at the three hooks.
Real hooks sit on tape, so real frequencies are lower. An estimate, not a test.
"""

import math
import sys
from pathlib import Path

import numpy as np
import scipy.sparse.linalg as sla
from skfem import Basis, BilinearForm, ElementHex2, ElementVector, MeshHex, asm
from skfem.models.elasticity import lame_parameters, linear_elasticity

sys.path.insert(0, str(Path(__file__).resolve().parent))
from params import Params  # noqa: E402

E, NU, RHO = 1.7e9, 0.38, 1270.0  # Prusament PETG V0 data sheet modulus and density
LINING_RHO = 1700.0


def modes(P, rib=True, lining=True, n=8):
    ri, ro = P.drum_ri, P.seam_r - P.flute_depth / 3
    z0, z1 = P.drum_top_z, P.drum_bottom_z
    zs = np.unique(np.concatenate([np.linspace(z0, z1 - 14, 7), [z1 - 13.8, z1 - 12, z1 - 6, z1]]))
    th = np.linspace(-60, 60, 21)
    m = MeshHex.init_tensor(np.array([0.0, 1.0]), th, zs)
    t, a, z = m.p
    inner = np.full_like(z, ri)
    if rib:
        inner = ri - np.interp(z, [z1 - 13.8, z1 - 12, z1 - 6], [P.rib_h, P.rib_h, 0], left=0) * (z >= z1 - 13.81)
    r = inner + t * (ro - inner)
    p = np.stack([r * np.cos(np.radians(a)), r * np.sin(np.radians(a)), z]) / 1000
    hold = np.zeros(m.p.shape[1], bool)
    for c in (-P.ledge_angle, 0, P.ledge_angle):
        hold |= (np.abs(a - c) < 4.6) & (z < 26) & (z > 8) & (t == 0)
    M2 = MeshHex(p, m.t)
    e = ElementVector(ElementHex2())
    b = Basis(M2, e, intorder=4)
    K = asm(linear_elasticity(*lame_parameters(E, NU)), b)
    extra = (P.drum_lining_t * LINING_RHO / ((ro - ri) * RHO)) if lining else 0.0

    @BilinearForm
    def mm(u, v, w):
        return RHO * (1 + extra) * sum(u[i] * v[i] for i in range(3))

    M = asm(mm, b)
    D = b.nodal_dofs[:, hold].ravel()
    I = np.setdiff1d(np.arange(K.shape[0]), D)
    w = sla.eigsh(K[I][:, I].tocsc(), n, M[I][:, I].tocsc(), sigma=0, which="LM", return_eigenvectors=False)
    return np.sort(np.sqrt(np.abs(w)) / 2 / math.pi)


if __name__ == "__main__":
    P = Params()
    for name, kw in (("bare, no rib", dict(rib=False, lining=False)), ("rib", dict(lining=False)), ("rib + lining", {})):
        print(f"{name:<14}", " ".join(f"{f:.0f}" for f in modes(P, **kw)), "Hz")
    print("excitation     50 to 170 RPM: turning 0.8-2.8, blade pass 2.5-8.5, electrical 17-57, 6th harmonic 100-340 Hz, PWM 25 kHz")
