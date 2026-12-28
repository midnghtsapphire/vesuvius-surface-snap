import numpy as np
from scipy.ndimage import map_coordinates
from proto import normals

def render_stack(ct, P, v, origin, scale, canvas_hw, level_factor, n_slices=28, step=1.0, order=1):
    """Render offset slices of a tifxyz mesh from a CT pyramid level.
    canvas_hw: (rows, cols) of the level-0 surface canvas.
    level_factor: downsample factor of the output canvas relative to level 0 (e.g. 4 for pyramid level 2).
    Grid convention: pixel (r, c) of the level-0 canvas corresponds to grid coordinate (r*scale_y, c*scale_x).
    """
    H, W = P.shape[:2]
    n = normals(P, v)
    out_h = int(np.ceil(canvas_hw[0] / level_factor)); out_w = int(np.ceil(canvas_hw[1] / level_factor))
    rr, cc = np.mgrid[0:out_h, 0:out_w]
    # level-0 pixel centers
    pr = (rr + 0.5) * level_factor - 0.5
    pc = (cc + 0.5) * level_factor - 0.5
    gr = pr / 20.0
    gc = pc / 20.0
    coords = np.stack([gr.ravel(), gc.ravel()])
    pos = np.stack([map_coordinates(P[..., k], coords, order=1, mode='nearest') for k in range(3)], -1)
    nrm = np.stack([map_coordinates(n[..., k], coords, order=1, mode='nearest') for k in range(3)], -1)
    nrm /= np.linalg.norm(nrm, axis=-1, keepdims=True) + 1e-9
    # validity: all 4 surrounding nodes valid
    vf = v.astype(np.float32)
    valid = map_coordinates(vf, coords, order=1, mode='nearest') > 0.999
    half = (n_slices - 1) / 2.0
    out = np.zeros((n_slices, out_h, out_w), np.uint8)
    for s in range(n_slices):
        o = (s - half) * step
        q = pos + o * nrm
        vals = map_coordinates(ct, (q / scale - origin).T, order=order, mode='constant', cval=0)
        vals = np.where(valid, vals, 0)
        out[s] = np.clip(np.rint(vals), 0, 255).astype(np.uint8).reshape(out_h, out_w)
    return out
