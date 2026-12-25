# /// script
# requires-python = ">=3.11,<3.14"
# dependencies = ["cadquery>=2.5", "manifold3d>=3", "numpy", "scipy", "scikit-fem>=9"]
# ///
"""Assembled meshes for pictures: `view_data.py OUT.npz [--section] [--web DIR] [--set k=v]`.

The .npz feeds render.py. --web also writes light, quantised JSON meshes (whole and cut)
for the interactive preview page.
"""

import argparse
import base64
import json
import sys
from pathlib import Path

import manifold3d as m3
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build as B  # noqa: E402
import fan as F  # noqa: E402
from params import parse_sets, validate  # noqa: E402

WEB = {  # page part -> meshes joined into it
    "ceiling plate": ["ceiling plate"], "standoffs": ["standoffs", "standoff screws"], "motor carrier": ["motor carrier"],
    "motor": ["motor base", "motor shell"], "controller": ["controller"], "Hall board": ["Hall board"], "Hall mount": ["hall_mount", "hall_slide", "Hall screws"],
    "spindle": ["spindle", "catcher and nut"], "hub": ["hub", "blade bolts"], "blades": ["blades"], "brackets": ["bracket_A", "bracket_B", "bracket_C"], "legs": ["leg_A", "leg_B", "leg_C"],
    "panel_A": ["panel_A"], "panel_B": ["panel_B"], "panel_C": ["panel_C"], "bowl": ["bowl"], "latches": ["latch_0", "latch_1", "latch_2"],
}


def assembly(P, blade_end=557.5):
    for n in F.STEPS:
        B.step_mesh(n)
    for n in B.NAMES:
        B.build_one((P, n))
    S = B.scene(P)
    return {**S.h, **S.static, **S.rot, "blades": F.blades(P, blade_end)}


def section(m):
    return m.trim_by_plane((-1, 0, 0), 0.0)


def encode(m, tol):
    me = m.simplify(tol).to_mesh64()
    v, t = np.asarray(me.vert_properties)[:, :3], np.asarray(me.tri_verts)
    lo, hi = v.min(0), v.max(0)
    q = np.round((v - lo) / np.maximum(hi - lo, 1e-9) * 65535).astype("<u2")
    idx = t.astype("<u2" if len(v) < 65536 else "<u4")
    return dict(lo=lo.round(3).tolist(), hi=hi.round(3).tolist(), v=base64.b64encode(q.tobytes()).decode(), i=base64.b64encode(idx.tobytes()).decode(), wide=len(v) >= 65536, n=len(t))


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("out")
    ap.add_argument("--section", action="store_true")
    ap.add_argument("--web")
    ap.add_argument("--set", action="append")
    a = ap.parse_args()
    P = validate(parse_sets(a.set))
    al = assembly(P)
    d = {"g:": np.array([P.ceiling_gap])}
    for k, m in al.items():
        m = section(m) if a.section else m
        if not m.is_empty():
            me = m.to_mesh64()
            d["v:" + k], d["t:" + k] = np.asarray(me.vert_properties)[:, :3], np.asarray(me.tri_verts).astype(int)
    np.savez(a.out, **d)
    if a.web:
        al["blades"] = F.blades(P, 150)
        out = Path(a.web)
        out.mkdir(parents=True, exist_ok=True)
        for tag, f in (("whole", lambda m: m), ("cut", section)):
            js = {}
            for k, ms in WEB.items():
                m = f(sum((al[x] for x in ms), m3.Manifold()))
                if not m.is_empty():
                    js[k] = encode(m, 0.12)
            s = json.dumps(js, separators=(",", ":"))
            (out / f"{tag}.json").write_text(s)
            print(tag, len(s), sum(x["n"] for x in js.values()), {k: x["n"] for k, x in js.items()})


if __name__ == "__main__":
    main()
