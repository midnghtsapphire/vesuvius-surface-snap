# Changelog

All notable changes to this project are recorded here.

## [0.1.0] - 2026-12-28

### Added
- Surface-snapping prototype for tifxyz segment meshes (`snaplib.py`, `proto.py`) and CT rendering along mesh normals (`render.py`).
- Evaluation on PHerc0139 segments w035, w039, w040, w041 and w044 against the published ink labels, including a displacement-and-recovery test (`eval_segments.py`).
- Geometry-only recovery check for w046 and w058, which have no published ink labels (`eval_geom.py`).
- Side-by-side figures of published, snapped, displaced and recovered renders (`make_figures.py`, `figures/`).
- Download script for the exact public data used (`scripts/download_data.py`) and a command-line snapping tool (`scripts/snap_mesh.py`).
- Result files and logs in `results/`.
- README with method, results (including the segments where snapping did not help), data sources and reproduction steps; MIT license; Library; ledger.
