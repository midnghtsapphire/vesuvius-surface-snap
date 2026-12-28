"""Geometry-only check for segments that have no published ink labels (w046, w058).
The published mesh is treated as the reference surface. It is displaced by +/-2 and +/-3
voxels along its normals, snapped back, and the distance to the published mesh is measured."""
import numpy as np, json, sys, time
from snaplib import *

ORIGIN = np.array([330., 380., 290.]); SCALE = 4
m7 = np.load('data/m7_L2_all.npy', mmap_mode='r')
out = {}
for w in sys.argv[1:]:
    t0 = time.time()
    P, v, meta = load_tifxyz(f'evaldata/{w}/mesh')
    n0 = grid_normals(P, v)
    res = {'grid': list(P.shape[:2]), 'ink_labels': 'none published for this segment'}
    off, n, diag = estimate_snap_offsets(m7, P, v, ORIGIN, SCALE, spatial_sigma=8.0)
    Q = apply_snap(P, n, off)
    res['snap_diag'] = diag
    res['move_vs_published_median'] = float(np.median(np.linalg.norm(Q - P, axis=-1)[v]))
    for d in (3.0, -3.0, 2.0, -2.0):
        Qd = P + d * n0
        offd, nd, dd = estimate_snap_offsets(m7, Qd, v, ORIGIN, SCALE, spatial_sigma=8.0)
        Qr = apply_snap(Qd, nd, offd)
        e = np.linalg.norm(Qr - P, axis=-1)[v]
        res[f'displaced_{d:+.0f}_geom'] = {
            'err_before_median': float(np.median(np.linalg.norm(Qd - P, axis=-1)[v])),
            'err_after_median': float(np.median(e)),
            'err_after_p90': float(np.percentile(e, 90)),
        }
    res['seconds'] = round(time.time() - t0, 1)
    out[w] = res
    print(w, json.dumps(res), flush=True)
with open('results/geom_' + '_'.join(sys.argv[1:]) + '.json', 'w') as f:
    json.dump(out, f, indent=2)
