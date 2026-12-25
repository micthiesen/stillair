# ENC-100 housing

A still drum (three panels on three ceiling brackets) and a bowl that turns with the hub. What
it has to do, how it holds and what is still assumed: [docs/housing.md](../../docs/housing.md).

```bash
uv run cad/housing/build.py                          # rebuild, check everything, write out/
uv run cad/housing/build.py --set damping_layers=1   # try a value without editing params.py
uv run cad/housing/build.py --list                   # every parameter: value, range, source
uv run cad/housing/build.py --matrix                 # all looks x damping stacks
uv run cad/housing/build.py --bad                    # prove the checks catch bad values
```

Edit defaults only in `params.py`. The build exits non-zero if any clearance, removal path or
print limit fails, and lists the ones that did.

| File | What it is |
|---|---|
| `params.py` | Every tunable, with unit, safe range and where the number came from |
| `model.py` | The printed parts |
| `fan.py` | The fan: released STEPs, v3 blades, and stand-ins for motor, controller and Hall board |
| `checks.py` | 360 degree sweep, removal paths, retention with magnets or latches missing, Hall travel |
| `vibration.py` | Will it rattle: panel shaking and the grip in every joint. Calculated only |
| `estimates.py` | Heat, forces and imbalance. Calculated only |
| `view_data.py`, `render.py` | Pictures (Blender) and mesh data for the preview page |
| `out/` | Generated STEP (assembled position), STL (print position) and `report.json` |

Generated files are committed so the slicer needs no CAD setup. Rebuild before committing a
parameter change. They are unreleased: name a release `ENC-100_revA` when it is printed for real.

## Printing

STLs are already in print position and need no supports: panels stand on their seam edge, the
bowl sits on its flat face, brackets on the shelf side, legs flat on their side, latches on the tongue. Use a brim on the
panels, latches and bowl. Four walls and 0.2 mm layers make most sections solid.

- **Fit test first:** `ENC-100_bracket_B`, `ENC-100_leg`, `ENC-100_fit_test_panel_slice` (the top
  30 mm of a panel) and `ENC-100_fit_test_leg_strip` (a strip that reaches the leg).
- Magnets slide in from the side of the outer shelves (two stacked) and hooks (one), past two small bumps. Bracket and
  panel magnets must attract; mark one face of every disc before starting.
- Brackets are told apart by one, two or three dots underneath: A at the cable, then B, then C
  at the Hall sensor.
- Tape, foam, threadlocker and lining: see "Rattle and hum" in docs/housing.md.
- Screw each leg under its bracket (M3 x 12, nylon lock nut) before the bracket goes up.
- White tape round the hub's three arm ends hides bare metal in the openings beside the blades.
- printshop's checker flags the panel hooks for support. The flat it sees is a 9.8 mm bridge
  between two webs, inside its own 10 mm rule, measured on a curved outline.
