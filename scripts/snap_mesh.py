#!/usr/bin/env python3
"""Snap a tifxyz mesh onto the ridge of a reference volume and save the result as tifxyz.

Example (after running scripts/download_data.py):

  python scripts/snap_mesh.py \
      --mesh evaldata/w039/mesh \
      --reference data/m7_L2_all.npy --origin 330 380 290 --scale 4 \
      --out results/w039_snapped

Coordinates: the mesh is in level-0 voxels of the 9.362 um scan, ordered (z, y, x) internally.
--origin is the crop origin in voxels of the reference pyramid level, and --scale is the
downsample factor of that level relative to level 0 (4 for level 2).
"""
import argparse, os, sys
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from snaplib import load_tifxyz, save_tifxyz, estimate_snap_offsets, apply_snap


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--mesh', required=True, help='input tifxyz directory (x.tif, y.tif, z.tif, meta.json)')
    ap.add_argument('--reference', required=True, help='reference volume as .npy, shape (z, y, x)')
    ap.add_argument('--origin', nargs=3, type=float, default=[0, 0, 0], metavar=('Z', 'Y', 'X'),
                    help='origin of the reference array in voxels of its pyramid level')
    ap.add_argument('--scale', type=float, default=1.0, help='downsample factor of the reference level vs level 0')
    ap.add_argument('--search', type=float, default=7.0, help='half-width of the normal search, level-0 voxels')
    ap.add_argument('--sigma', type=float, default=8.0, help='spatial smoothing of offsets, in grid nodes')
    ap.add_argument('--max-move', type=float, default=5.0, help='largest allowed move, level-0 voxels')
    ap.add_argument('--out', required=True, help='output tifxyz directory')
    a = ap.parse_args()

    P, v, meta = load_tifxyz(a.mesh)
    ref = np.load(a.reference, mmap_mode='r')
    off, n, diag = estimate_snap_offsets(ref, P, v, np.array(a.origin), a.scale, search=a.search,
                                         spatial_sigma=a.sigma, max_move=a.max_move)
    Q = apply_snap(P, n, off)
    meta = dict(meta)
    meta['bbox'] = [np.where(v[..., None], Q, np.inf).min((0, 1))[::-1].tolist(),
                    np.where(v[..., None], Q, -np.inf).max((0, 1))[::-1].tolist()]
    save_tifxyz(a.out, Q, v, meta)
    move = np.linalg.norm(Q - P, axis=-1)[v]
    print('wrote', a.out)
    print('nodes', int(v.sum()), 'median move %.3f' % np.median(move), 'p90 move %.3f' % np.percentile(move, 90))
    print('diagnostics', diag)


if __name__ == '__main__':
    main()
