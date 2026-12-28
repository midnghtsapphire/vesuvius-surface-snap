import tifffile, numpy as np
from scipy.ndimage import map_coordinates, gaussian_filter1d, median_filter, distance_transform_edt
from scipy.stats import rankdata

def load_mesh(d):
    x,y,z=[tifffile.imread(f'{d}/{f}.tif').astype(np.float64) for f in 'xyz']
    v=(x!=-1)&(y!=-1)&(z!=-1)
    return np.stack([z,y,x],-1), v

def normals(P,v):
    Q=P.copy()
    # fill invalid with nearest valid for gradient stability
    if not v.all():
        idx=distance_transform_edt(~v, return_distances=False, return_indices=True)
        Q=Q[tuple(idx)]
    Pu=np.gradient(Q,axis=1); Pv=np.gradient(Q,axis=0)
    n=np.cross(Pu,Pv); n/=np.linalg.norm(n,axis=-1,keepdims=True)+1e-9
    return n

def orient_normals(n, P, v, center_yx):
    # point normals outward (away from scroll axis, axis along z)
    radial=P[...,1:]-center_yx
    s=np.sign((n[...,1:]*radial).sum(-1))
    s[s==0]=1
    return n*s[...,None]

def sample(vol, q_zyx, origin, scale):
    return map_coordinates(vol,(q_zyx/scale-origin).T,order=1,mode='constant',cval=0)

def offset_profiles(vol, P, n, pts, offs, origin, scale):
    S=np.empty((len(offs), len(pts)), np.float32)
    pts=tuple(np.asarray(pts).T) if not isinstance(pts, tuple) else pts; base=P[pts]; nn=n[pts]
    for i,o in enumerate(offs):
        S[i]=sample(vol, base+o*nn, origin, scale)
    return S
