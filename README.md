# Vesuvius Surface Snap

A small, training-free prototype that moves a published papyrus segment mesh (tifxyz) along its own normals so that it sits on the ridge of a surface-prediction volume. It is meant as a clean-up step for segment meshes before they are rendered for ink detection.

Entry for the Vesuvius Challenge December 2026 Monthly Progress Prize.

## Summary

- **What it does.** For every grid node of a tifxyz mesh, the tool samples the reference volume along the surface normal (plus or minus 7 voxels, step 0.5), smooths each profile, averages profiles across neighbouring nodes (normalised Gaussian, sigma 8 grid nodes), and moves the node to the peak of that averaged profile. The move is capped at 5 voxels. The output is again a tifxyz mesh with the same grid, so the flattening is kept.
- **Reference volume.** The published m7 surface prediction for PHerc0139 at 9.362 um, pyramid level 2 (about 37 um voxels). The CT scan itself is used only to render and score.
- **What works.** When a mesh is deliberately moved 2 or 3 voxels off the published surface, snapping brings it back. On all seven PHerc0139 segments tested, the median distance to the published mesh drops from 2.0 or 3.0 voxels to between 0.26 and 0.83 voxels.
- **What does not work.** Applied to the published meshes as they are, snapping does **not** reliably improve ink readability. The ink signal in the raw CT (AUC against the published ink labels, centre slice) went up slightly on 1 of 5 labelled segments, stayed the same on 1, and went down on 3. On w039, moving the published mesh 2 or 3 voxels in the negative normal direction gives a *higher* ink AUC than either the published or the snapped mesh, so the surface-prediction ridge is not always the depth where the ink shows best.
- **Status.** Prototype. It is deterministic (no random numbers), runs on CPU, and takes seconds per segment for the snapping itself.

## Method

1. Load the tifxyz grid `P` (z, y, x in level-0 voxels) and its valid mask.
2. Estimate a unit normal at each node from the grid tangents (`grid_normals`). Invalid nodes are filled from the nearest valid node before the gradient is taken.
3. Sample the reference volume at `P + o * n` for offsets `o` from -7 to +7 voxels in steps of 0.5 (`estimate_snap_offsets`).
4. Smooth each profile along the normal (Gaussian, sigma 1.0 sample).
5. Average the profiles across the grid with a normalised Gaussian of sigma 8 nodes, so isolated noise peaks do not pull single nodes away.
6. Take the offset of the maximum of the averaged profile, refined by a parabola through its two neighbours. If the maximum is at the edge of the search range, the node is not moved. Offsets are clipped to plus or minus 5 voxels.
7. Write `Q = P + offset * n` as tifxyz.

Code: [`snaplib.py`](snaplib.py) (loading, normals, snapping), [`render.py`](render.py) (normal-offset CT renders), [`eval_segments.py`](eval_segments.py) (the evaluation below), [`scripts/snap_mesh.py`](scripts/snap_mesh.py) (command-line tool).

## Data

All data are from the public Vesuvius Challenge open-data bucket, scroll **PHerc0139**, 9.362 um scan `20250728140407`. [`scripts/download_data.py`](scripts/download_data.py) downloads exactly these files and rebuilds the crops; its output was checked byte-for-byte against the files used for the results here.

| What | Exact path |
|---|---|
| CT scan, level 2 | `s3://vesuvius-challenge-open-data/PHerc0139/volumes/20250728140407-9.362um-1.2m-113keV-masked.zarr/2/` |
| m7 surface prediction, level 2 | `s3://vesuvius-challenge-open-data/PHerc0139/representations/predictions/surfaces/20250728140407-surface-20260413222639-surface-m7-L0-th0.2.zarr/2/` |
| w035 mesh | `s3://vesuvius-challenge-open-data/PHerc0139/segments/20260317000000-w035_2026031718/mesh/20260317000000-on-20250728140407-9.362um.tifxyz/` |
| w039 mesh | `s3://vesuvius-challenge-open-data/PHerc0139/segments/20260302000000-w039_2026030210/mesh/20260302000000-on-20250728140407-9.362um.tifxyz/` |
| w040 mesh | `s3://vesuvius-challenge-open-data/PHerc0139/segments/20250831000000-w040_2025083102/mesh/20250831000000-on-20250728140407-9.362um.tifxyz/` |
| w041 mesh | `s3://vesuvius-challenge-open-data/PHerc0139/segments/20260108000000-w041_2026010816/mesh/20260108000000-on-20250728140407-9.362um.tifxyz/` |
| w044 mesh | `s3://vesuvius-challenge-open-data/PHerc0139/segments/20260115000000-w044_2026011522/mesh/20260115000000-on-20250728140407-9.362um.tifxyz/` |
| w046 mesh | `s3://vesuvius-challenge-open-data/PHerc0139/segments/20260325000000-w046_20260325/mesh/20260325000000-on-20250728140407-9.362um.tifxyz/` |
| w058 mesh | `s3://vesuvius-challenge-open-data/PHerc0139/segments/20260210000000-w058_2026021020/mesh/20260210000000-on-20250728140407-9.362um.tifxyz/` |
| Ink labels and supervision masks, level 2 | `s3://vesuvius-challenge-open-data/PHerc0139/segments/<segment>/ink-labels/9.362um-volume-20250728140407/20260918/inklabels.zarr/2/` and `.../20260918/supervision.zarr/2/` (published for w035, w039, w040, w041, w044; none published for w046 or w058) |

The level-2 crop used for both volumes starts at index (z, y, x) = (330, 380, 290) and has shape (1810, 940, 1030). In level-0 voxels that is z 1320:8560, y 1520:5280, x 1160:5280. All seven meshes lie inside this crop.

The open data are published by the Vesuvius Challenge under CC BY-NC 4.0 and are not redistributed here.

## Evaluation

For each labelled segment:

1. Render 28 CT slices parallel to the mesh, 1 voxel apart, centred on the mesh (slice 13 is the mesh itself), at level-2 resolution.
2. Score the centre slice by the ROC AUC of its CT brightness against the published ink labels, counting only pixels inside the supervision mask. Higher means ink pixels are brighter than non-ink pixels in that slice. (AUC below 0.5 means the opposite.)
3. Repeat for the snapped mesh.
4. Recovery test: move the published mesh by +3, -3, +2 and -2 voxels along its normals, snap the moved mesh, and measure (a) the ink AUC and (b) the median distance from the result back to the published mesh.

The published mesh is the reference for the geometric error. That measures whether snapping returns to the published surface; it does not prove the published surface is the true sheet centre.

### Ink AUC, centre slice

| Segment | Published mesh | Snapped | Change | Moved +3 | +3 then snapped | Moved -3 | -3 then snapped | Moved +2 | +2 then snapped | Moved -2 | -2 then snapped |
|---|---|---|---|---|---|---|---|---|---|---|---|
| w035 | 0.5540 | 0.5569 | +0.0029 | 0.5054 | 0.5575 | 0.5188 | 0.5503 | 0.5266 | 0.5570 | 0.5388 | 0.5573 |
| w039 | 0.5112 | 0.4932 | -0.0180 | 0.4412 | 0.4932 | 0.5395 | 0.4932 | 0.4637 | 0.4932 | 0.5361 | 0.4932 |
| w040 | 0.4904 | 0.4904 | +0.0000 | 0.4954 | 0.4904 | 0.4777 | 0.4904 | 0.4997 | 0.4904 | 0.4779 | 0.4904 |
| w041 | 0.5592 | 0.5567 | -0.0025 | 0.5411 | 0.5567 | 0.5814 | 0.5567 | 0.5457 | 0.5567 | 0.5788 | 0.5567 |
| w044 | 0.5508 | 0.5445 | -0.0063 | 0.4978 | 0.5445 | 0.5505 | 0.5445 | 0.5193 | 0.5445 | 0.5564 | 0.5445 |

### Geometric recovery (distance to the published mesh, level-0 voxels)

| Segment | Median move of the published mesh by snapping | Moved +3: before -> after (p90 after) | Moved -3 | Moved +2 | Moved -2 |
|---|---|---|---|---|---|
| w035 | 0.64 | 3.0 -> 0.78 (3.39) | 3.0 -> 0.83 (3.00) | 2.0 -> 0.78 (3.00) | 2.0 -> 0.80 (2.21) |
| w039 | 0.60 | 3.0 -> 0.61 (1.44) | 3.0 -> 0.61 (1.42) | 2.0 -> 0.61 (1.43) | 2.0 -> 0.61 (1.42) |
| w040 | 0.26 | 3.0 -> 0.26 (0.76) | 3.0 -> 0.26 (0.76) | 2.0 -> 0.26 (0.75) | 2.0 -> 0.26 (0.76) |
| w041 | 0.37 | 3.0 -> 0.40 (1.59) | 3.0 -> 0.39 (1.49) | 2.0 -> 0.39 (1.48) | 2.0 -> 0.39 (1.46) |
| w044 | 0.29 | 3.0 -> 0.29 (1.09) | 3.0 -> 0.29 (1.10) | 2.0 -> 0.29 (1.09) | 2.0 -> 0.29 (1.10) |
| w046 (no ink labels) | 0.45 | 3.0 -> 0.45 (1.56) | 3.0 -> 0.45 (1.55) | 2.0 -> 0.45 (1.56) | 2.0 -> 0.45 (1.54) |
| w058 (no ink labels) | 0.34 | 3.0 -> 0.36 (1.87) | 3.0 -> 0.35 (1.76) | 2.0 -> 0.36 (1.70) | 2.0 -> 0.35 (1.64) |

### How to read these numbers

- **Recovery is consistent.** Whatever the starting displacement (+3, -3, +2, -2), snapping lands within a median of 0.26 to 0.83 voxels of the published mesh, on every segment. The snapped result is essentially the same surface each time, which is why the "then snapped" AUC columns are identical across displacements for w039, w040, w041 and w044.
- **Ink readability is not reliably improved.** On the published meshes, snapping changed centre-slice ink AUC by +0.003 (w035), -0.018 (w039), 0.000 (w040), -0.003 (w041) and -0.006 (w044).
- **w035** is the one clear win: snapping restores the AUC lost by displacement (for example 0.5054 after +3, back to 0.5575).
- **w039**: the published mesh moved in the negative normal direction scores higher (0.5395 at -3, 0.5361 at -2) than the published mesh (0.5112) or the snapped mesh (0.4932). Snapping undoes that gain. The ridge of the m7 surface prediction is not the best depth for ink on this segment.
- **w040**: the CT brightness barely separates ink from non-ink at this resolution on any of these surfaces (AUC about 0.48 to 0.50), so the AUC says little either way.
- **w041 and w044**: as on w039, the -2 and -3 displaced meshes score slightly higher than the published mesh, and snapping moves back toward the published result, slightly below it.
- The raw CT at level 2 is a weak ink signal in general (AUC 0.49 to 0.56). A stronger test would run a trained ink-detection model on renders of the published and snapped meshes; that has not been done here.

Raw outputs: [`results/`](results/).

## Side-by-side images

Each figure shows the CT rendered at the mesh surface for the published mesh, the snapped mesh, the published mesh moved +3 voxels, and that moved mesh after snapping. The bottom row zooms into the box, with the labelled ink overlaid in red.

![w035 before and after](figures/w035_before_after.png)

![w039 before and after](figures/w039_before_after.png)

![w040 before and after](figures/w040_before_after.png)

![w041 before and after](figures/w041_before_after.png)

![w044 before and after](figures/w044_before_after.png)

## Reproduce

```bash
python -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt

python scripts/download_data.py          # downloads the crops, meshes and labels; writes data/ and evaldata/

python eval_segments.py 8 m7             # all labelled segments: w035, w039, w040, w041, w044
python eval_geom.py w046 w058            # geometry-only check for the segments without ink labels
python make_figures.py                   # writes figures/
```

`eval_segments.py` takes the spatial sigma (8) and the reference volume (`m7`, or `ct` to snap to the CT instead). On a CPU-only machine the full labelled evaluation took about 14 minutes, mostly for rendering. The method has no random component, so reruns give the same numbers.

Snap your own mesh:

```bash
python scripts/snap_mesh.py --mesh evaldata/w039/mesh \
    --reference data/m7_L2_all.npy --origin 330 380 290 --scale 4 \
    --out results/w039_snapped
```

## Limitations and next steps

- Only one scroll (PHerc0139), one resolution (9.362 um, evaluated at level 2) and one reference prediction (m7) were tested.
- The ink score is raw CT brightness, not a trained ink model.
- The search is one-dimensional along the normal, with a 5-voxel cap, so it cannot fix a mesh that jumped to a different sheet.
- Next: score with a trained ink-detection model, test other scrolls and the higher-resolution scans, and try snapping only where the reference ridge is confident.

## License

Code is released under the [MIT License](LICENSE). The Vesuvius Challenge open data used here keep their own license (CC BY-NC 4.0).

See [Library/](Library/README.md) for sources, [CHANGELOG.md](CHANGELOG.md) and [LEDGER.md](LEDGER.md).
