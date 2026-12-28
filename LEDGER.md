# Ledger

Append-only record of repository milestones, data provenance and verification runs.

## 2026-12-28 - v0.1.0 Initial release

- **Scope:** Created `vesuvius-surface-snap` as an entry for the Vesuvius Challenge December 2026 Monthly Progress Prize (deadline 2026-12-31 23:59 PT, which is 2027-01-01 00:59 MT).
- **Method:** Training-free snapping of published tifxyz meshes along their normals to the ridge of the m7 surface prediction (PHerc0139, 9.362 um, level 2). Search +/-7 voxels, step 0.5, profile smoothing sigma 1.0, spatial smoothing sigma 8 grid nodes, maximum move 5 voxels.
- **Data provenance:** Public bucket `s3://vesuvius-challenge-open-data/`. CT `PHerc0139/volumes/20250728140407-9.362um-1.2m-113keV-masked.zarr/2/`; surface prediction `PHerc0139/representations/predictions/surfaces/20250728140407-surface-20260413222639-surface-m7-L0-th0.2.zarr/2/`; level-2 crop origin (330, 380, 290), shape (1810, 940, 1030). Meshes `PHerc0139/segments/<segment>/mesh/<id>-on-20250728140407-9.362um.tifxyz/` for w035, w039, w040, w041, w044, w046, w058. Ink labels and supervision masks `PHerc0139/segments/<segment>/ink-labels/9.362um-volume-20250728140407/20260918/` for w035, w039, w040, w041, w044. Each local mesh and label file was checked byte-for-byte against its S3 source, and the output of `scripts/download_data.py` was checked byte-for-byte against the files used for the evaluation.
- **Evaluation runs:**
  - w035 and w039 were evaluated first (log `results/log_m7_s8.txt`).
  - w040, w041 and w044 were evaluated afterwards with the same code and settings (log `results/log_m7_s8_w040_w041_w044.txt`); that run also repeated w035 and reproduced it exactly. Combined results: `results/eval_m7_sigma8_all.json`.
  - w046 and w058: geometry only (`results/geom_w046_w058.json`).
- **Centre-slice ink AUC, published -> snapped:** w035 0.5540 -> 0.5569; w039 0.5112 -> 0.4932; w040 0.4904 -> 0.4904; w041 0.5592 -> 0.5567; w044 0.5508 -> 0.5445.
- **Recovery after a +/-2 or +/-3 voxel displacement:** median distance to the published mesh fell from 2.0 or 3.0 voxels to 0.26-0.83 voxels on all seven segments.
- **Honest limits:** Snapping the published meshes as they are improved ink AUC only on w035. On w039, w041 and w044 a mesh moved 2-3 voxels in the negative normal direction scores higher than the snapped mesh. The ink score is raw CT brightness at level 2, not a trained ink model.
