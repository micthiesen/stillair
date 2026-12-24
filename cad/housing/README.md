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
| `estimates.py`, `modes.py` | Heat, forces, imbalance and panel vibration. Calculated only |
| `view_data.py`, `render.py` | Pictures (Blender) and mesh data for the preview page |
| `out/` | Generated STEP (assembled position), STL (print position) and `report.json` |

Generated files are committed so the slicer needs no CAD setup. Rebuild before committing a
parameter change. They are unreleased: name a release `ENC-100_revA` when it is printed for real.

## Printing

STLs are already in print position and need no supports: panels stand on their seam edge, the
bowl sits on its flat face, brackets on the shelf side, latches on the tongue. Use a brim on the
panels, latches and bowl. Four walls and 0.2 mm layers make most sections solid.

- **Fit test first:** `ENC-100_bracket_B` plus `ENC-100_fit_test_panel_slice`, the top 30 mm of
  a panel with all three hooks.
- Magnets slide in from the side of each shelf and hook, past two small bumps. Bracket and
  panel magnets must attract; mark one face of every disc before starting.
- Brackets are told apart by one, two or three dots underneath: A at the cable, then B, then C
  at the Hall sensor.
- Stick a thin (0.3 mm) felt or tape strip on one edge of each panel, 0.8 mm felt or silicone
  tape on the shelves and the inner face of the hooks, and 5 mm extra-soft silicone foam on the
  bowl's three pads.
- White tape round the hub's three arm ends hides bare metal in the openings beside the blades.
- printshop's checker flags the panel hooks for support. The flat it sees is a 9.8 mm bridge
  between two webs, inside its own 10 mm rule, measured on a curved outline.
