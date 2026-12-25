# /// script
# requires-python = ">=3.11,<3.14"
# dependencies = ["cadquery>=2.5", "manifold3d>=3", "numpy", "scipy", "scikit-fem>=9"]
# ///
"""Build and check the ENC-100 housing. From the repo root:

    uv run cad/housing/build.py                          # rebuild, check, write out/
    uv run cad/housing/build.py --set damping_layers=1   # try a value without editing params.py
    uv run cad/housing/build.py --matrix                 # all looks x damping 0/1/2
    uv run cad/housing/build.py --bad                    # prove the checks catch bad values

Exits non-zero when anything fails.
"""

import argparse
import hashlib
import json
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, fields, replace
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
for v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "VECLIB_MAXIMUM_THREADS"):
    os.environ.setdefault(v, "1")  # the workers are the parallelism

import cadquery as cq  # noqa: E402
import manifold3d as m3  # noqa: E402
import numpy as np  # noqa: E402

import checks as C  # noqa: E402
import fan as F  # noqa: E402
import model as M  # noqa: E402
import vibration as V  # noqa: E402
from params import ParamError, Params, parse_sets, validate  # noqa: E402

CACHE = HERE / ".cache"
OUT = HERE / "out"
WORKERS = 4
NAMES = ["bowl", "panel_A", "panel_B", "panel_C", "bracket_A", "bracket_B", "bracket_C", "leg_A", "leg_B", "leg_C", "latch_0", "latch_1", "latch_2", "hall_mount", "hall_slide"]
PRINTED = ["panel_A", "panel_B", "bowl", "bracket_A", "bracket_B", "bracket_C", "leg_B", "latch_0", "hall_mount", "hall_slide"]
QTY = {"panel_B": 2, "latch_0": 3, "leg_B": 3}
SOLID_NAMES = {"panel_A": "panel_cable", "panel_B": "panel", "latch_0": "latch", "leg_B": "leg"}


# Read once, so editing a file during a run cannot mix old geometry into the new cache.
SOURCE = b"".join((HERE / f).read_bytes() for f in ("params.py", "model.py", "fan.py"))
SHAKE_SOURCE = SOURCE + (HERE / "vibration.py").read_bytes()
NOT_SHAKEN = ("damping", "hall_", "motor_split", "controller", "bowl_", "latch_", "snap_", "blade_clear", "ceiling_gap", "shrink")


def key(P):
    return hashlib.sha1(SOURCE + json.dumps(asdict(P), sort_keys=True).encode()).hexdigest()[:12]


def mesh_save(path, man):
    me = man.to_mesh64()
    np.savez(path, v=np.asarray(me.vert_properties)[:, :3], t=np.asarray(me.tri_verts))


def mesh_load(path):
    d = np.load(path)
    return m3.Manifold(m3.Mesh64(d["v"], d["t"]))


def build_one(args):
    """Build, validate and mesh one part; cached by parameters and source."""
    P, name = args
    d = CACHE / key(P)
    f, mesh = d / f"{name}.brep", d / f"{name}.npz"
    if not mesh.exists():
        d.mkdir(parents=True, exist_ok=True)
        w = M.part(P, name)
        sol = w.solids().vals()
        if len(sol) != 1 or not sol[0].isValid():
            raise RuntimeError(f"{name}: {len(sol)} solids, valid={[s.isValid() for s in sol]}")
        sol[0].exportBrep(str(f))
        tmp = d / f"{name}.tmp.npz"
        mesh_save(tmp, F.to_manifold(sol[0], 0.05, 0.2))
        tmp.rename(mesh)
    return name, str(f)


def vibration(P, run=map):
    """Panel shaking results, cached; motor damping, Hall and bowl settings do not enter them."""
    keep = {k: v for k, v in asdict(P).items() if not k.startswith(NOT_SHAKEN)}
    f = CACHE / f"shake_{hashlib.sha1(SHAKE_SOURCE + json.dumps(keep, sort_keys=True).encode()).hexdigest()[:12]}.json"
    if not f.exists():
        CACHE.mkdir(exist_ok=True)
        tmp = f.with_suffix(f".{os.getpid()}.tmp")
        tmp.write_text(json.dumps(V.analyse(P, run)))
        tmp.rename(f)
    return json.loads(f.read_text())


def step_mesh(name):
    """Tessellate a released STEP once."""
    f = CACHE / f"{name}.npz"
    if not f.exists():
        CACHE.mkdir(exist_ok=True)
        tmp = CACHE / f"{name}.tmp.npz"
        mesh_save(tmp, F.to_manifold(F.step(name), 0.05, 0.2))
        tmp.rename(f)
    return name


def load(path):
    return cq.Workplane(obj=cq.Shape.importBrep(path))


LOOKS = ("fluted", "plain", "taper")
JOBS = [
    ("sweep", None), ("still_pairs", None), ("rotor_pairs", None), ("panel_path", "A"), ("panel_path", "B"), ("panel_path", "C"),
    ("panel_retention", "A"), ("panel_retention", "B"), ("panel_retention", "C"), ("panel_tilt", None), ("bowl_path", None),
    ("latch_path", None), ("bowl_retention", None), ("hall_range", None), ("handmade_bracket", None), ("magnets", None), ("extents", None),
]


def evaluate(P, ex=None, jobs=JOBS):
    run = ex.map if ex else map
    list(run(step_mesh, F.STEPS))
    files = dict(run(build_one, [(P, n) for n in NAMES]))
    S = scene(P)
    res = {}
    for what, arg in jobs:
        r = getattr(C, what)(S, *([arg] if arg is not None else []))
        res.setdefault(what, []).extend(r if isinstance(r, list) else [r])
    if jobs is JOBS:
        res["will it rattle (worst case, factor over the shaking)"] = V.check(P, vibration(P, run))
    return files, res, S


def combo(P):
    """One row of the matrix, start to finish in one process."""
    _, res, _ = evaluate(P)
    bad = [r for rows in res.values() for r in rows if not r["ok"]]
    return P, bad, min(r["gap"] for r in res["sweep"])


def scene(P):
    d = CACHE / key(P)
    F.STEP_MESH.update({n: mesh_load(CACHE / f"{n}.npz") for n in F.STEPS})
    return C.Scene(P, {n: mesh_load(d / f"{n}.npz") for n in NAMES})


def show(res):
    bad = 0
    for what, rows in res.items():
        print(f"\n{what}")
        for r in rows:
            bad += not r["ok"]
            mark = "ok  " if r["ok"] else "FAIL"
            if "a" in r:
                far = C.NEAR if what == "sweep" else C.FAR
                g = f">{far:.0f}" if r["gap"] >= far else f"{r['gap']:.2f}"
                print(f"  {mark} {r['a']:<22}{r['b']:<24}{g:>7}  need {r['need']:<5}{r.get('note', '')}")
            else:
                extra = {k: v for k, v in r.items() if k not in ("name", "ok", "note", "volume")}
                print(f"  {mark} {r['name']:<52}{' '.join(f'{k}={v}' for k, v in extra.items())}  {r.get('note', '')}")
    return bad


def export(P, files):
    OUT.mkdir(exist_ok=True)
    rows = []
    k = 1 + P.shrink_xy / 100
    for n in PRINTED:
        w = load(files[n])
        name = "ENC-100_" + SOLID_NAMES.get(n, n)
        cq.exporters.export(w, str(OUT / f"{name}.step"))
        pose = M.print_pose(P, n, w)
        man = F.to_manifold(pose, 0.02, 0.1)
        r = C.printability(name, man)
        r["qty"] = QTY.get(n, 1)
        r["grams_solid"] = round(man.volume() / 1000 * P.density)
        rows.append(r)
        shape = pose.val().scale(k) if k != 1 else pose.val()
        shape.exportStl(str(OUT / f"{name}.stl"), 0.02, 0.1)
    # Two cheap pieces of a panel: its top 30 mm with every hook, and a strip that reaches the leg.
    for n, cut in (("panel_slice", M.box(0, 200, -150, 150, 0, 32)), ("leg_strip", M.box(0, 200, -16, 16, 0, 80))):
        fit = fit_piece(files, cut)
        cq.exporters.export(fit, str(OUT / f"ENC-100_fit_test_{n}.stl"), tolerance=0.02, angularTolerance=0.1)
        r = C.printability(f"ENC-100_fit_test_{n}", F.to_manifold(fit, 0.02, 0.1))
        r.update(qty=1, grams_solid=round(fit.val().Volume() / 1000 * P.density))
        rows.append(r)
    return rows


def fit_piece(files, cut):
    w = M.turn(load(files["panel_B"]), -90).intersect(cut)
    b = w.val().BoundingBox()
    return cq.Workplane(obj=w.solids().vals()[0]).translate((-100, 0, -b.zmin))


BAD = [
    ("too much damping", ["damping_layers=2", "damping_layer_t=3"]),
    ("Hall board low enough to hit the hub", ["hall_gap=4", "hall_gap_min=4"]),
    ("long screw", ["screw_len=10"]),
    ("thicker ceiling texture", ["ceiling_gap=1.0"]),
    ("drum pulled in tight", ["drum_ri=106.5", "seam_radial=4"]),
    ("fat magnets", ["magnet_t=3.9"]),
    ("flute count not a multiple of 3", ["flute_count=70"]),
    ("bowl floor on the spindle", ["bowl_bottom_z=146"]),
    ("no preload", ["bowl_pad=3.8", "bowl_pad_free=4.2"]),
    ("tiny seam", ["seam_radial=1"]),
]


def bad_values(ex):
    missed = 0
    for what, sets in BAD:
        try:
            validate(parse_sets(sets))
        except ParamError as e:
            print(f"caught  {what} ({' '.join(sets)})\n{e}")
        else:
            missed += 1
            print(f"MISSED  {what} ({' '.join(sets)})")
    # And one the arithmetic cannot see: real geometry must catch it.
    P = parse_sets(["controller_r=87.5", "controller_z1=60"])
    _, res, _ = evaluate(P, ex, [("still_pairs", None)])
    hit = [r for r in res["still_pairs"] if not r["ok"]]
    print(("caught  " if hit else "MISSED  ") + "a bigger controller, by geometry: " + ", ".join(f"{r['a']} to {r['b']} {r['gap']} (need {r['need']})" for r in hit))
    P = parse_sets(["arm_push=0.8"])
    weak = [r for r in V.check(P, vibration(P, ex.map)) if not r["ok"]]
    print(("caught  " if weak else "MISSED  ") + "a spring arm that barely pushes, by the joint table: " + ", ".join(f"{r['name']} x{r['factor']}" for r in weak))
    return missed + (not hit) + (not weak)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--set", action="append", metavar="NAME=VALUE")
    ap.add_argument("--matrix", action="store_true")
    ap.add_argument("--bad", action="store_true")
    ap.add_argument("--list", action="store_true", help="print every parameter")
    a = ap.parse_args()
    t0 = time.time()
    try:
        P = validate(parse_sets(a.set))
    except ParamError as e:
        sys.exit(f"these values do not work:\n{e}")
    if a.list:
        for f in fields(P):
            m = f.metadata
            print(f"{f.name:<17}{getattr(P, f.name)!s:>8} {m['unit']:<6}{str(m['lo']) + ' .. ' + str(m['hi']):<22}{m['source']:<9}{m['meaning']}")
        return
    with ProcessPoolExecutor(WORKERS) as ex:
        if a.bad:
            sys.exit(bad_values(ex))
        if a.matrix:
            fails = 0
            todo = []
            for look in LOOKS:
                for n, t in ((0, 2.0), (1, 2.0), (2, 2.0), (2, 2.5), (2, 2.75)):
                    if t > 2 and look != P.look:
                        continue  # thickness and look do not interact
                    todo.append(validate(parse_sets([f"look={look}", f"damping_layers={n}", f"damping_layer_t={t}"], P)))
            list(ex.map(step_mesh, F.STEPS))
            for look in LOOKS:
                vibration(replace(P, look=look), ex.map)
            for Q, bad, small in ex.map(combo, todo):
                fails += len(bad)
                print(f"{Q.look:<8}{Q.damping_layers} x {Q.damping_layer_t} mm: {'ok' if not bad else 'FAIL ' + str(bad)}  tightest still-to-turning gap {small:.2f} mm", flush=True)
            sys.exit(fails)
        files, res, S = evaluate(P, ex)
        bad = show(res)
        rows = export(P, files)
        print("\nprinted parts (print pose, mm)")
        for r in rows:
            bad += not r["ok"]
            print(f"  {'ok  ' if r['ok'] else 'FAIL'} {r['qty']}x {r['name']:<32}{'x'.join(map(str, r['bbox'])):<20}{r['cm3']:>7} cm3 {r['grams_solid']:>4} g solid  bridges {r['bridged_mm2']} mm2")
        import estimates

        est = estimates.report(P, S)
        shaken = vibration(P)
        est["panel_modes_Hz"] = shaken["modes"]
        est["what_shakes_it_Hz_at_50_100_170_RPM"] = {t["name"]: t["hz"] for t in V.tones()}
        est["worst_joint_shaking"] = shaken["shake"][V.WORST]
        print("\nestimates (calculated, not measured)")
        for k, v in est.items():
            print(f"  {k}: {v}")
        (OUT / "report.json").write_text(json.dumps(dict(params=asdict(P), checks=res, parts=rows, estimates=est), indent=1, default=float) + "\n")
        print(f"\n{'ALL CHECKS PASS' if not bad else f'{bad} CHECKS FAILED'} in {time.time() - t0:.0f} s; files in {OUT}")
        sys.exit(bool(bad))


if __name__ == "__main__":
    main()
