"""Core routines for snapping tifxyz surfaces onto a ridge in a reference volume."""
import numpy as np
from scipy.ndimage import (map_coordinates, gaussian_filter1d, gaussian_filter,
                          distance_transform_edt)


def load_tifxyz(path):
    import tifffile, json, os
    x, y, z = [tifffile.imread(os.path.join(path, f"{c}.tif")).astype(np.float64) for c in "xyz"]
    valid = (x != -1) & (y != -1) & (z != -1) & np.isfinite(x) & np.isfinite(y) & np.isfinite(z)
    meta = {}
    mp = os.path.join(path, "meta.json")
    if os.path.exists(mp):
        with open(mp) as f:
            meta = json.load(f)
    return np.stack([z, y, x], axis=-1), valid, meta


def save_tifxyz(path, P, valid, meta):
    import tifffile, json, os
    os.makedirs(path, exist_ok=True)
    for k, c in ((2, "x"), (1, "y"), (0, "z")):
        a = np.where(valid, P[..., k], -1).astype(np.float32)
        tifffile.imwrite(os.path.join(path, f"{c}.tif"), a)
    with open(os.path.join(path, "meta.json"), "w") as f:
        json.dump(meta, f, indent=4)


def grid_normals(P, valid):
    Q = P
    if not valid.all():
        idx = distance_transform_edt(~valid, return_distances=False, return_indices=True)
        Q = P[tuple(idx)]
    du = np.gradient(Q, axis=1)
    dv = np.gradient(Q, axis=0)
    n = np.cross(du, dv)
    n /= np.linalg.norm(n, axis=-1, keepdims=True) + 1e-12
    return n


def sample_volume(vol, q_zyx, origin, scale):
    return map_coordinates(vol, (q_zyx / scale - origin).T, order=1, mode="constant", cval=0.0)


def estimate_snap_offsets(vol, P, valid, origin, scale, search=7.0, step=0.5,
                         profile_smooth=1.0, spatial_sigma=8.0, max_move=5.0):
    """Estimate, for every grid node, how far to move along the normal to reach the ridge.

    Profiles of the reference volume are sampled along each node's normal, smoothed along
    the normal, then averaged across neighbouring nodes (normalised Gaussian, sigma in grid
    nodes). The offset of the maximum of the averaged profile is refined with a parabola.
    Returns (offset grid, normals, diagnostics).
    """
    n = grid_normals(P, valid)
    idx = np.argwhere(valid)
    offs = np.arange(-search, search + 1e-9, step)
    base = P[idx[:, 0], idx[:, 1]]
    nn = n[idx[:, 0], idx[:, 1]]
    S = np.empty((len(offs), len(idx)), np.float32)
    for i, o in enumerate(offs):
        S[i] = sample_volume(vol, base + o * nn, origin, scale)
    if profile_smooth > 0:
        S = gaussian_filter1d(S, profile_smooth, axis=0)
    G = np.zeros((len(offs),) + valid.shape, np.float32)
    G[:, idx[:, 0], idx[:, 1]] = S
    if spatial_sigma and spatial_sigma > 0:
        w = valid.astype(np.float64)
        den = gaussian_filter(w, spatial_sigma)
        A = np.stack([gaussian_filter(G[i] * w, spatial_sigma) / np.maximum(den, 1e-9) for i in range(len(offs))])
    else:
        A = G.astype(np.float64)
    k = A.argmax(0)
    interior = (k > 0) & (k < len(offs) - 1)
    kk = np.clip(k, 1, len(offs) - 2)
    y0 = np.take_along_axis(A, (kk - 1)[None], 0)[0]
    y1 = np.take_along_axis(A, kk[None], 0)[0]
    y2 = np.take_along_axis(A, (kk + 1)[None], 0)[0]
    den = y0 - 2 * y1 + y2
    dl = np.where(den < 0, 0.5 * (y0 - y2) / np.where(den == 0, 1, den), 0.0)
    peak = offs[kk] + np.clip(dl, -1, 1) * step
    off = np.where(interior & valid, peak, 0.0)
    off = np.clip(off, -max_move, max_move)
    diag = {
        "nodes_valid": int(valid.sum()),
        "nodes_with_interior_peak": int((interior & valid).sum()),
        "offset_median": float(np.median(off[valid])) if valid.any() else 0.0,
        "offset_abs_median": float(np.median(np.abs(off[valid]))) if valid.any() else 0.0,
        "offset_abs_p90": float(np.percentile(np.abs(off[valid]), 90)) if valid.any() else 0.0,
        "offset_min": float(off[valid].min()) if valid.any() else 0.0,
        "offset_max": float(off[valid].max()) if valid.any() else 0.0,
    }
    return off, n, diag


def apply_snap(P, n, off):
    return P + off[..., None] * n
