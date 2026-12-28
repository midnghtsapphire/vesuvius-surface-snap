#!/usr/bin/env python3
"""Download the public Vesuvius Challenge open data used by this repository.

Everything comes from the public bucket s3://vesuvius-challenge-open-data (no credentials needed).
The script writes the layout expected by eval_segments.py:

  data/m7_L2_all.npy   level-2 crop of the m7 surface prediction, crop origin (330, 380, 290), shape (1810, 940, 1030)
  data/ct_L2_all.npy   level-2 crop of the 9.362 um CT scan, same crop
  data/20260317000000-on-20250728140407-9.362um/   w035 published tifxyz mesh
  data/lab_inklabels_L2.npy, data/lab_supervision_L2.npy   w035 ink labels and supervision mask, level 2
  evaldata/<seg>/mesh, evaldata/<seg>/inklabels.zarr, evaldata/<seg>/supervision.zarr   w039, w040, w041, w044
  evaldata/<seg>/mesh   w046, w058 (no ink labels are published for these two)

Usage:  python scripts/download_data.py
"""
import json, math, os, sys, urllib.request
from concurrent.futures import ThreadPoolExecutor
import numpy as np
from numcodecs import get_codec

B = 'https://vesuvius-challenge-open-data.s3.us-east-1.amazonaws.com'
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

SEGMENTS = {
    'w035': 'PHerc0139/segments/20260317000000-w035_2026031718',
    'w039': 'PHerc0139/segments/20260302000000-w039_2026030210',
    'w040': 'PHerc0139/segments/20250831000000-w040_2025083102',
    'w041': 'PHerc0139/segments/20260108000000-w041_2026010816',
    'w044': 'PHerc0139/segments/20260115000000-w044_2026011522',
    'w046': 'PHerc0139/segments/20260325000000-w046_20260325',
    'w058': 'PHerc0139/segments/20260210000000-w058_2026021020',
}
LABELLED = ['w035', 'w039', 'w040', 'w041', 'w044']
CT = 'PHerc0139/volumes/20250728140407-9.362um-1.2m-113keV-masked.zarr'
M7 = 'PHerc0139/representations/predictions/surfaces/20250728140407-surface-20260413222639-surface-m7-L0-th0.2.zarr'
LEVEL = 2
CROP_LO = (330, 380, 290)
CROP_HI = (2140, 1320, 1320)


def get(url):
    for attempt in range(5):
        try:
            with urllib.request.urlopen(url, timeout=120) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code in (403, 404):
                return None
        except Exception:
            pass
    raise RuntimeError('download failed: ' + url)


def get_file(key, dest):
    if os.path.exists(dest) and os.path.getsize(dest) > 0:
        return
    data = get(f'{B}/{key}')
    if data is None:
        raise RuntimeError('missing on S3: ' + key)
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    with open(dest, 'wb') as f:
        f.write(data)


def load_crop(prefix, level, lo, hi):
    meta = json.loads(get(f'{B}/{prefix}/{level}/.zarray'))
    shape, chunks = meta['shape'], meta['chunks']
    codec = get_codec(meta['compressor']) if meta['compressor'] else None
    out = np.zeros(tuple(h - l for l, h in zip(lo, hi)), np.uint8)
    jobs = []
    for a in range(math.ceil(shape[0] / chunks[0])):
        for b in range(math.ceil(shape[1] / chunks[1])):
            for c in range(math.ceil(shape[2] / chunks[2])):
                idx = (a, b, c)
                if any((i + 1) * ch <= l or i * ch >= h for i, ch, l, h in zip(idx, chunks, lo, hi)):
                    continue
                jobs.append(idx)

    def one(j):
        data = get(f'{B}/{prefix}/{level}/' + '/'.join(map(str, j)))
        if data is None:
            return
        raw = codec.decode(data) if codec else data
        arr = np.frombuffer(raw, np.uint8).reshape(chunks)
        src, dst = [], []
        for i, ch, s, l, h in zip(j, chunks, shape, lo, hi):
            start = i * ch
            a0, a1 = max(start, l), min(start + ch, s, h)
            src.append(slice(a0 - start, a1 - start))
            dst.append(slice(a0 - l, a1 - l))
        out[tuple(dst)] = arr[tuple(src)]

    with ThreadPoolExecutor(24) as ex:
        list(ex.map(one, jobs))
    return out, len(jobs)


def main():
    data = os.path.join(ROOT, 'data')
    ev = os.path.join(ROOT, 'evaldata')
    os.makedirs(data, exist_ok=True)
    for name, prefix, outp in (('m7 surface prediction', M7, 'm7_L2_all.npy'), ('CT scan', CT, 'ct_L2_all.npy')):
        dest = os.path.join(data, outp)
        if os.path.exists(dest):
            print('exists', dest)
            continue
        arr, n = load_crop(prefix, LEVEL, CROP_LO, CROP_HI)
        np.save(dest, arr)
        print(name, dest, arr.shape, 'chunks', n, flush=True)

    for seg, base in SEGMENTS.items():
        sid = base.split('/')[-1].split('-')[0]
        mesh_key = f'{base}/mesh/{sid}-on-20250728140407-9.362um.tifxyz'
        if seg == 'w035':
            mdir = os.path.join(data, '20260317000000-on-20250728140407-9.362um')
        else:
            mdir = os.path.join(ev, seg, 'mesh')
        for f in ('x.tif', 'y.tif', 'z.tif', 'meta.json'):
            get_file(f'{mesh_key}/{f}', os.path.join(mdir, f))
        print('mesh', seg, mdir, flush=True)

    import zarr
    for seg in LABELLED:
        base = SEGMENTS[seg]
        lbase = f'{base}/ink-labels/9.362um-volume-20250728140407/20260918'
        if seg == 'w035':
            pairs = (('inklabels', 'data/lab_inklabels_L2.npy'), ('supervision', 'data/lab_supervision_L2.npy'))
            ldir = os.path.join(data, 'lab2')
        else:
            pairs = None
            ldir = os.path.join(ev, seg)
        for kind in ('inklabels', 'supervision'):
            z = f'{ldir}/{kind}.zarr/2'
            for f in ('zarr.json', 'c/0/0'):
                get_file(f'{lbase}/{kind}.zarr/2/{f}', os.path.join(z, f))
        if pairs:
            for kind, outp in pairs:
                dest = os.path.join(ROOT, outp)
                if not os.path.exists(dest):
                    np.save(dest, zarr.open_array(f'{ldir}/{kind}.zarr/2', mode='r')[:])
        print('labels', seg, flush=True)
    print('done')


if __name__ == '__main__':
    main()
