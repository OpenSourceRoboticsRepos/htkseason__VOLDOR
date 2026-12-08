#!/usr/bin/env python3
"""Compute VOLDOR inputs with PWC-Net (sniklaus/pytorch-pwc, released 'default' weights; inference only).
  flow/  : left[i] -> left[i+1] optical flow (.flo, N-1 files)
  disp/  : left[i] -> right[i] flow (.flo, N files); VOLDOR uses -u as disparity (paper: "X-component of the
           OF estimated from the left to the right camera").
Usage: compute_flows.py --left <dir> --right <dir> --out <dir> [--max_frames N]
"""
import argparse, math, os, sys, time
import numpy as np, PIL.Image, torch
ap = argparse.ArgumentParser()
ap.add_argument('--left', required=True); ap.add_argument('--right'); ap.add_argument('--out', required=True)
ap.add_argument('--max_frames', type=int, default=0); ap.add_argument('--pwc_dir', default='/opt/pytorch-pwc')
a = ap.parse_args()
sys.argv = [sys.argv[0]]  # run.py parses argv at import
sys.path.insert(0, a.pwc_dir)
import run as pwc  # noqa: E402

net = pwc.Network().cuda().eval()

def load(p):
    return torch.FloatTensor(np.ascontiguousarray(np.array(PIL.Image.open(p).convert('RGB'))[:, :, ::-1].transpose(2, 0, 1).astype(np.float32) / 255.0))

@torch.no_grad()
def estimate(t1, t2):
    H, W = t1.shape[1:]
    pw, ph = int(math.ceil(W / 64.0) * 64), int(math.ceil(H / 64.0) * 64)
    i1 = torch.nn.functional.interpolate(t1.cuda()[None], size=(ph, pw), mode='bilinear', align_corners=False)
    i2 = torch.nn.functional.interpolate(t2.cuda()[None], size=(ph, pw), mode='bilinear', align_corners=False)
    f = torch.nn.functional.interpolate(net(i1, i2), size=(H, W), mode='bilinear', align_corners=False)
    f[:, 0] *= W / pw; f[:, 1] *= H / ph
    return f[0].cpu().numpy().transpose(1, 2, 0).astype(np.float32)

def save_flo(p, f):
    with open(p, 'wb') as fh:
        np.array([202021.25], np.float32).tofile(fh); np.array([f.shape[1], f.shape[0]], np.int32).tofile(fh); f.tofile(fh)

L = sorted(os.listdir(a.left))
if a.max_frames: L = L[:a.max_frames]
os.makedirs(os.path.join(a.out, 'flow'), exist_ok=True)
if a.right: os.makedirs(os.path.join(a.out, 'disp'), exist_ok=True)
t0 = time.time(); prev = None
for i, fn in enumerate(L):
    cur = load(os.path.join(a.left, fn))
    if prev is not None:
        save_flo(os.path.join(a.out, 'flow', f'{i-1:06d}.flo'), estimate(prev, cur))
    if a.right:
        save_flo(os.path.join(a.out, 'disp', f'{i:06d}.flo'), estimate(cur, load(os.path.join(a.right, fn))))
    prev = cur
    if i % 50 == 0: print(f'[flow] {i+1}/{len(L)} frames, {time.time()-t0:.1f}s', flush=True)
print(f'[flow] done: {len(L)-1} flows' + (f', {len(L)} disparities' if a.right else '') + f' in {time.time()-t0:.1f}s', flush=True)
