"""Side-by-side figures: published mesh vs snapped mesh, and a displaced mesh before/after snapping.
Renders the CT at the centre slice of a 28-slice stack (slice 13, offset 0) at pyramid level 2."""
import numpy as np, os, sys, json
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
from snaplib import *
from render import render_stack

ORIGIN = np.array([330., 380., 290.]); SCALE = 4
m7 = np.load('data/m7_L2_all.npy', mmap_mode='r')
ct = np.load('data/ct_L2_all.npy', mmap_mode='r')
SEGS = {
 'w035': ('data/20260317000000-on-20250728140407-9.362um', 'data/lab2/inklabels.zarr/2', 'data/lab2/supervision.zarr/2'),
}
for w in ['w039', 'w040', 'w041', 'w044']:
    SEGS[w] = (f'evaldata/{w}/mesh', f'evaldata/{w}/inklabels.zarr/2', f'evaldata/{w}/supervision.zarr/2')
import zarr
os.makedirs('figures', exist_ok=True)

def center(Q, v, canvas):
    return render_stack(ct, Q, v, ORIGIN, SCALE, canvas, 4)[13]

def pick_crop(S, size=320):
    """Densest supervised window of the given size."""
    h, w = S.shape
    size = min(size, h, w)
    ii = np.cumsum(np.cumsum(S.astype(np.int64), 0), 1)
    ii = np.pad(ii, ((1, 0), (1, 0)))
    best, pos = -1, (0, 0)
    for r in range(0, h - size + 1, 16):
        for c in range(0, w - size + 1, 16):
            s = ii[r + size, c + size] - ii[r, c + size] - ii[r + size, c] + ii[r, c]
            if s > best:
                best, pos = s, (r, c)
    return pos[0], pos[1], size

for w in sys.argv[1:] or list(SEGS):
    mp, lp, sp = SEGS[w]
    P, v, meta = load_tifxyz(mp)
    canvas = (5820, 5240) if w == 'w035' else (P.shape[0] * 20, P.shape[1] * 20)
    L = zarr.open_array(lp, mode='r')[:] > 0
    S = zarr.open_array(sp, mode='r')[:] > 0
    n0 = grid_normals(P, v)
    off, n, _ = estimate_snap_offsets(m7, P, v, ORIGIN, SCALE, spatial_sigma=8.0)
    Q = apply_snap(P, n, off)
    Qd = P + 3.0 * n0
    offd, nd, _ = estimate_snap_offsets(m7, Qd, v, ORIGIN, SCALE, spatial_sigma=8.0)
    Qr = apply_snap(Qd, nd, offd)
    imgs = [center(P, v, canvas), center(Q, v, canvas), center(Qd, v, canvas), center(Qr, v, canvas)]
    titles = ['Published mesh', 'Published mesh, snapped', 'Published mesh moved +3 voxels', 'Moved +3 voxels, then snapped']
    h, ww = imgs[0].shape
    S = S[:h, :ww]; L = L[:h, :ww]
    r0, c0, size = pick_crop(S)
    fig, axes = plt.subplots(2, 4, figsize=(16, 8.6), gridspec_kw={'height_ratios': [h / ww * 1.0, 1.0]})
    for k in range(4):
        axes[0, k].imshow(imgs[k], cmap='gray', vmin=0, vmax=255)
        axes[0, k].add_patch(Rectangle((c0, r0), size, size, fill=False, ec='#ffcc00', lw=1.5))
        axes[0, k].set_title(titles[k], fontsize=11)
        crop = imgs[k][r0:r0 + size, c0:c0 + size]
        axes[1, k].imshow(crop, cmap='gray', vmin=0, vmax=255)
        ink = L[r0:r0 + size, c0:c0 + size]
        ov = np.zeros(crop.shape + (4,))
        ov[ink] = (1.0, 0.1, 0.1, 0.35)
        axes[1, k].imshow(ov)
        axes[1, k].set_title('Zoom (box above); red = labelled ink', fontsize=10)
        for a in (axes[0, k], axes[1, k]):
            a.set_xticks([]); a.set_yticks([])
    fig.suptitle(f'PHerc0139 {w}: CT render at the mesh surface, level 2 (about 37 um/pixel)', fontsize=13)
    fig.tight_layout()
    fig.savefig(f'figures/{w}_before_after.png', dpi=100)
    plt.close(fig)
    print(w, 'crop', r0, c0, size, flush=True)
