import numpy as np, json, os, sys, zarr
from scipy.stats import rankdata
from snaplib import *
from render import render_stack

ORIGIN = np.array([330., 380., 290.]); SCALE = 4
m7 = np.load('data/m7_L2_all.npy', mmap_mode='r')
ct = np.load('data/ct_L2_all.npy', mmap_mode='r')

SEGS = {
 'w035': ('data/20260317000000-on-20250728140407-9.362um', 'data/lab_inklabels_L2.npy', 'data/lab_supervision_L2.npy', (5820, 5240)),
}
import glob
for w in ['w039', 'w040', 'w041', 'w044']:
    SEGS[w] = (f'evaldata/{w}/mesh', f'evaldata/{w}/inklabels', f'evaldata/{w}/supervision', None)

def labels(lp, sp):
    if lp.endswith('.npy'):
        return np.load(lp) > 0, np.load(sp) > 0
    return zarr.open_array(lp + '.zarr/2', mode='r')[:] > 0, zarr.open_array(sp + '.zarr/2', mode='r')[:] > 0

def auc_fn(score, L, S):
    s = score[S]; pos = L[S]
    r = rankdata(s); npos = pos.sum(); nneg = (~pos).sum()
    return float((r[pos].sum() - npos * (npos + 1) / 2) / (npos * nneg))

def metrics(st, L, S):
    h, w = st.shape[1:]
    L = L[:h, :w]; S = S[:h, :w]
    per = [auc_fn(st[k].astype(np.float32), L, S) for k in range(st.shape[0])]
    return {
        'center_slice_auc': per[13],
        'mean_11_16_auc': auc_fn(st[11:16].mean(0), L, S),
        'max_11_16_auc': auc_fn(st[11:16].max(0), L, S),
        'best_slice': int(np.argmax(per)), 'best_slice_auc': float(max(per)),
        'supervised_px': int(S.sum()), 'ink_px': int((L & S).sum()),
    }

def canvas_for(meta, P):
    H, W = P.shape[:2]
    return (H * 20, W * 20)

results = {}
sigma = float(sys.argv[1]) if len(sys.argv) > 1 else 8.0
refname = sys.argv[2] if len(sys.argv) > 2 else 'm7'
ref = m7 if refname == 'm7' else ct
for w, (mp, lp, sp, canvas) in SEGS.items():
    P, v, meta = load_tifxyz(mp)
    c = P[v] / SCALE - ORIGIN
    if (c.min(0) < 0).any() or (c.max(0) > np.array(m7.shape) - 1).any():
        print(w, 'outside crop', c.min(0), c.max(0)); continue
    L, S = labels(lp, sp)
    canvas = canvas or canvas_for(meta, P)
    n0 = grid_normals(P, v)
    res = {'canvas': canvas, 'grid': list(P.shape[:2])}
    def render(Q):
        return render_stack(ct, Q, v, ORIGIN, SCALE, canvas, 4)
    res['published'] = metrics(render(P), L, S)
    off, n, diag = estimate_snap_offsets(ref, P, v, ORIGIN, SCALE, spatial_sigma=sigma)
    Q = apply_snap(P, n, off)
    res['snapped'] = metrics(render(Q), L, S)
    res['snap_diag'] = diag
    res['move_vs_published_median'] = float(np.median(np.linalg.norm(Q - P, axis=-1)[v]))
    for d in (3.0, -3.0, 2.0, -2.0):
        Qd = P + d * n0
        res[f'displaced_{d:+.0f}'] = metrics(render(Qd), L, S)
        offd, nd, dd = estimate_snap_offsets(ref, Qd, v, ORIGIN, SCALE, spatial_sigma=sigma)
        Qr = apply_snap(Qd, nd, offd)
        res[f'displaced_{d:+.0f}_snapped'] = metrics(render(Qr), L, S)
        res[f'displaced_{d:+.0f}_geom'] = {
            'err_before_median': float(np.median(np.linalg.norm(Qd - P, axis=-1)[v])),
            'err_after_median': float(np.median(np.linalg.norm(Qr - P, axis=-1)[v])),
            'err_after_p90': float(np.percentile(np.linalg.norm(Qr - P, axis=-1)[v], 90)),
        }
    results[w] = res
    print(w, json.dumps({k: (v_ if not isinstance(v_, dict) else {kk: (round(vv, 4) if isinstance(vv, float) else vv) for kk, vv in v_.items()}) for k, v_ in res.items()}), flush=True)
os.makedirs('results', exist_ok=True)
with open(f'results/eval_{refname}_sigma{sigma:g}.json', 'w') as f:
    json.dump(results, f, indent=2)
