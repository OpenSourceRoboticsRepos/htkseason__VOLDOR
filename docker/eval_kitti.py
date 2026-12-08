#!/usr/bin/env python3
"""KITTI odometry metrics (devkit-style): t_rel [%] and r_rel [deg/m] averaged over all sub-sequences of
lengths 100..800 m (step 100, only lengths shorter than the trajectory), the same over 5..40 m
(ICRA 2021 Table I protocol), plus ATE RMSE after SE(3) alignment.
Estimated poses (VOLDOR save_poses, KITTI 3x4 rows, left colour camera cam2) are converted to the cam0
frame used by the ground truth (T_0 = T_02 T_2 T_02^-1). VOLDOR stores per-frame Tcw; the script uses
whichever of P / P^-1 is camera-to-world (picked by the smaller end-point error, reported).
Usage: eval_kitti.py --gt 04.txt --est poses.txt [--first N] [--cam2_tx 0.06] [--label name]
"""
import argparse, numpy as np
ap = argparse.ArgumentParser(); ap.add_argument('--gt', required=True); ap.add_argument('--est', required=True)
ap.add_argument('--first', type=int, default=0); ap.add_argument('--cam2_tx', type=float, default=0.0)
ap.add_argument('--label', default='est'); ap.add_argument('--lengths', default='100,200,300,400,500,600,700,800')
a = ap.parse_args()
def load(p):
    M = np.loadtxt(p).reshape(-1, 3, 4); T = np.tile(np.eye(4), (len(M), 1, 1)); T[:, :3, :] = M; return T
gt = load(a.gt); est = load(a.est)
n = min(len(gt), len(est)) if not a.first else min(a.first, len(est))
gt = gt[:n]; est = est[:n]
gt = np.linalg.inv(gt[0]) @ gt
T02 = np.eye(4); T02[0, 3] = a.cam2_tx
def to_cam0(E):
    E = np.linalg.inv(E[0]) @ E
    return T02 @ E @ np.linalg.inv(T02)
cands = {'P': to_cam0(est), 'inv(P)': to_cam0(np.linalg.inv(est))}
conv = min(cands, key=lambda k: np.linalg.norm(cands[k][-1, :3, 3] - gt[-1, :3, 3]))
est = cands[conv]
d = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(gt[:, :3, 3], axis=0), axis=1))])
def rpe(lengths):
    errs = []
    for L in lengths:
        for i in range(n):
            j = np.searchsorted(d, d[i] + L)
            if j >= n: break
            dg = np.linalg.inv(gt[i]) @ gt[j]; de = np.linalg.inv(est[i]) @ est[j]
            E = np.linalg.inv(de) @ dg
            r = np.arccos(np.clip((np.trace(E[:3, :3]) - 1) / 2, -1, 1))
            errs.append((np.linalg.norm(E[:3, 3]) / L, r / L))
    errs = np.array(errs)
    if not len(errs): return float('nan'), float('nan'), 0
    return 100 * errs[:, 0].mean(), np.degrees(errs[:, 1].mean()), len(errs)
lengths = [float(x) for x in a.lengths.split(',') if float(x) < d[-1]]
t_rel, r_rel, npairs = rpe(lengths)
t_s, r_s, n_s = rpe([5., 10., 15., 20., 25., 30., 35., 40.])
# ATE after SE(3) (Umeyama w/o scale) alignment
X = est[:, :3, 3]; Y = gt[:, :3, 3]; mx, my = X.mean(0), Y.mean(0)
U, S, Vt = np.linalg.svd((Y - my).T @ (X - mx)); D = np.eye(3); D[2, 2] = np.sign(np.linalg.det(U @ Vt))
R = U @ D @ Vt; ate = np.sqrt(np.mean(np.sum((Y - (X - mx) @ R.T - my) ** 2, 1)))
print(f'[eval] {a.label}: frames={n} length={d[-1]:.1f}m lengths={[int(l) for l in lengths]} pairs={npairs} '
      f'convention={conv} t_rel={t_rel:.2f}% r_rel={r_rel:.4f}deg/m ATE={ate:.2f}m end_err={np.linalg.norm(est[-1,:3,3]-gt[-1,:3,3]):.2f}m '
      f'short(5-40m): t_rel_s={t_s:.2f}% r_rel_s={r_s:.4f}deg/m')
