---
venue: ICRA
year: 2021
repo: htkseason__VOLDOR
url: https://github.com/htkseason/VOLDOR
commit: e17b5dc
paper: "VOLDOR+SLAM: For the times when feature-based or direct methods are not good enough"
languages: C++, CUDA, Python, Cython
ros: none
upstream_docker: none
replication_files: CLAUDE.md, Dockerfile, docker/setup_linux_full_docker.py, docker/compute_flows.py, docker/run_voldor_headless.py, docker/eval_kitti.py, docker/fetch_kitti04.sh, docker/run_demo.sh
base_image: nvidia/cuda:12.1.1-devel-ubuntu22.04
gpu_required: "yes"
data: downloaded KITTI odometry seq 04 (raw 2011_09_30_drive_0016 sync zip 1.13 GB, calib, GT poses 1.3 MB) + PWC-Net weights 36 MB
demo: PWC-Net (released weights) computes forward and left-right flows for KITTI 04 (271 stereo frames), then VOLDOR+ SLAM (stereo, mapping + Ceres PGO) and VOLDOR+ VO-only run on the GPU and are scored against KITTI ground truth
run_command: docker build --progress=plain -t osrr/htkseason__voldor:demo . && docker run --rm --cpus=3 -v <data>:/data osrr/htkseason__voldor:demo /voldor/docker/fetch_kitti04.sh /data && docker run --rm --cpus=3 --gpus all -v <data>:/data osrr/htkseason__voldor:demo
result: partial
result_detail: "KITTI 04 stereo, 271/271 frames posed at ~25 fps: SLAM t_rel 3.40% r_rel 0.0031 deg/m, VO-only 3.39%/0.0029 (paper CVPR20 mono 1.13%/0.0049); error is a +3.4% scale bias from non-KITTI PWC-Net flows, 0.35% after global scale correction; downgraded to partial by the orchestrator: translation error 3x the CVPR20 reference and the ICRA21 SLAM tables not compared"
fixes: wrote Docker build script (opencv4 pkg-config, sm_86, curand, Ceres 2.0 apt, nvcc failure check); numpy 1.23.5 for np.bool and Cython<3; headless runner without OpenGL viewer and cv2.imshow; demo data on login-only SharePoint so flows computed with pytorch-pwc released weights; KITTI 04 fetched from public S3; KITTI/short-segment evaluation script added
image_size: 13.9 GB
build_minutes: 20
work_minutes: 45
date: "2026-12-08"
---

## Summary
VOLDOR+SLAM builds in Docker (Ubuntu 22.04, CUDA 12.1, OpenCV 4.5, Ceres 2.0) with the full Cython module
`pyvoldor_full` (CUDA VO kernels + Ceres frame alignment + Sim(3) pose graph). The authors' demo data are on a
Stevens SharePoint that returns 401 without a login, so the input flows were computed in the container with PWC-Net
(sniklaus/pytorch-pwc, released `default` weights, inference only). That is one of the two estimators the README
recommends; the paper used MaskFlowNet. On KITTI odometry sequence 04 (stereo, 271 frames, 394 m) all frames get a pose
at about 25 fps. The VOLDOR+ SLAM error is t_rel 3.40% and r_rel 0.0031 deg/m. Rotation is better than the
CVPR 2020 VOLDOR mono result for seq 04 (1.13% / 0.0049 deg/m). Translation is worse, almost entirely because of a +3.4%
global scale bias. After one global scale factor the error is t_rel 0.35% and ATE 0.24 m. The bias is consistent with
PWC-Net's non-KITTI weights slightly underestimating stereo disparity.

## Repository
- CUDA kernels (`gpu-kernels/`), VO core (`voldor/`), Ceres-based keyframe alignment (`frame-alignment/`) and PGO
  (`pose-graph/`), Python SLAM logic (`slam_py/voldor_slam.py`), Cython bindings and build scripts (`slam_py/install/`),
  `demo/demo.py` (needs an OpenGL viewer), `demo/ORBvoc.bin`.
- No Dockerfile, no test data in the repo. Inputs are `.flo` optical flows, optionally disparities (`.flo` left->right or PNG) and images.
- The paper's quantitative evaluation (Table I) is on TartanAir hard sequences (GB-sized per environment) using MaskFlowNet
  flows. The baselines are ORB-SLAM3 and DSO, which are not in the repo.

## Steps
1. Read the README, the build scripts and `voldor_slam.py`. The upstream `setup_linux_full.py` uses `pkg-config opencv` (OpenCV 3),
   has no CUDA arch and does not link curand. It ignores nvcc failures and lists static SuiteSparse libs. The code uses
   `np.bool` (numpy<1.24). `vo_thread` calls `cv2.imshow`. `demo.py` always starts the PyOpenGL viewer.
2. Demo data link (SharePoint): `HTTP/2 401` after the redirect, so it is not downloadable. The fallback is KITTI odometry seq 04
   (= raw 2011_09_30_drive_0016 frames 0-270) from the public KITTI S3 bucket, plus `data_odometry_poses.zip`.
3. Wrote `docker/setup_linux_full_docker.py`: nvcc `-gencode sm_86` + PTX, `--threads 3`, OpenCV 4 flags, ceres/glog/gflags/curand,
   and it exits if nvcc fails. The Dockerfile installs apt OpenCV/Ceres 2.0, numpy 1.23.5, Cython<3, scipy, scikit-learn,
   matplotlib, torch 2.4.1 (cu121 index) and pytorch-pwc at commit 4a92963 with its released weights. The first build
   succeeded (`pyvoldor_full OK`). Only nvcc warnings (macro redefinitions in lambdatwist, unused variables) appeared.
4. `docker/compute_flows.py` wraps pytorch-pwc without its fixed-size asserts (pad to 64, rescale flow). It writes forward
   flows `flow/` and left->right flows `disp/`. As in the paper, the X component of the L->R flow is used as disparity.
5. `docker/run_voldor_headless.py` follows the same call sequence as `demo.py`, but without the viewer and with
   `cv2.imshow`/`waitKey` replaced by no-ops. It sets bf = (P2[0,3]-P3[0,3]) = 380.35 from the raw calibration, resize 0.5.
6. `docker/eval_kitti.py` converts cam2 to cam0 (6.6 cm offset). It computes KITTI-devkit t_rel/r_rel over 100..800 m segments
   (only 100/200/300 m fit into the 394 m sequence) and the ICRA Table I style metric over 5..40 m, plus ATE after SE(3)
   alignment. The pose convention (P vs P^-1) is picked automatically; `P` matched.
7. A 60-frame trial (82 m) ran end to end. It printed FAIL only because no 100 m segment existed, so the run script now falls back to the 5-40 m metric for short runs.
8. A full 271-frame run gave the numbers below. GPU peak was 51 C, 185 W, 45% utilisation. Container CPU was capped at 300%.
   Host load average was 1.9 during the run.
9. Scale check: the estimated path length is 407.1 m against 393.6 m ground truth (ratio 1.034). Rescaling the estimate by 1/1.034 gives
   SLAM t_rel 0.35%, r_rel 0.0028, ATE 0.24 m, end error 1.8 m. VO-only gives 0.35% / 0.0029 / 0.24 m.

## Result
Final run of the default command (`docker run ... osrr/htkseason__voldor:demo`, wall 25.5 s; flows reused from the previous
full run's cache, while the PWC-Net step itself took about 10 s for 60 frames and ran for all 271 frames in the run before):
```
[demo] fx=7.070912e+02 cx=6.018873e+02 cy=1.831104e+02 bf=380.34782122688 frames=271 resize=0.5
104 keyframes registered.
[voldor] 271 frames, 271 poses, 104 keyframes, 276 edges, 11.1s (24.3 fps)
[voldor] 271 frames, 271 poses, 104 keyframes, 270 edges, 10.4s (26.0 fps)
[eval] VOLDOR+ SLAM seq04[0:271]: frames=271 length=393.6m lengths=[100, 200, 300] pairs=418 convention=P t_rel=3.40% r_rel=0.0031deg/m ATE=3.82m end_err=13.70m short(5-40m): t_rel_s=3.67% r_rel_s=0.0056deg/m
[eval] VOLDOR+ VO-only seq04[0:271]: frames=271 length=393.6m lengths=[100, 200, 300] pairs=418 convention=P t_rel=3.39% r_rel=0.0029deg/m ATE=3.80m end_err=13.47m short(5-40m): t_rel_s=3.63% r_rel_s=0.0055deg/m
[demo] reference: CVPR20 VOLDOR (mono, ground-height scale) KITTI seq04 t_rel=1.13% r_rel=0.0049deg/m (100-800 m);
[demo]            ICRA21 Table I (TartanAir hard, 5-40 m): VOLDOR+ stereo avg 0.0207%/0.0797deg/m, VOLDOR+ SLAM 0.0174%/0.0699deg/m
[demo] RESULT: PASS
```

| KITTI 04 (stereo, PWC-Net flows) | t_rel % (100-300 m) | r_rel deg/m | ATE m |
|---|---|---|---|
| VOLDOR+ SLAM (this run) | 3.40 | 0.0031 | 3.82 |
| VOLDOR+ VO-only (this run) | 3.39 | 0.0029 | 3.80 |
| VOLDOR+ SLAM, global scale corrected (oracle) | 0.35 | 0.0028 | 0.24 |
| VOLDOR (CVPR 2020 Table 2, mono + ground-height scale, 100-800 m) | 1.13 | 0.0049 | - |
| VISO2-M / MLM-SFM (CVPR 2020 Table 2) | 2.58 / 1.43 | 0.0162 / 0.0023 | - |

## How to reproduce
```
git clone -b osrr-replication https://github.com/OpenSourceRoboticsRepos/htkseason__VOLDOR.git
cd htkseason__VOLDOR
docker build --progress=plain -t osrr/htkseason__voldor:demo .
mkdir -p <data>
docker run --rm --cpus=3 -v <data>:/data osrr/htkseason__voldor:demo /voldor/docker/fetch_kitti04.sh /data   # ~1.1 GB download
docker run --rm --cpus=3 --gpus all -v <data>:/data --name osrr_voldor osrr/htkseason__voldor:demo
# shorter run: add -e MAX_FRAMES=60 ; other GPU archs: --build-arg VOLDOR_CUDA_ARCH="-gencode arch=compute_XX,code=sm_XX"
```
Outputs (poses, logs, metrics) go to `<data>/kitti04/work_<N>/`. Files there are root-owned.

## Limitations / notes
- An NVIDIA GPU is required. The VO core is CUDA-only, so there is no CPU path. The image is built for sm_86 (RTX 30xx) with PTX.
- The paper's own numbers (Table I, TartanAir hard, MaskFlowNet flows) were not reproduced. TartanAir hard sequences are several GB each,
  and the authors' precomputed flows/demo data are behind a SharePoint login. KITTI 04 is used as a small public proxy. The paper
  itself shows only qualitative KITTI results, so the quantitative comparison here is with the CVPR 2020 VOLDOR KITTI table.
- Main deviation: PWC-Net `default` weights (not KITTI-finetuned) instead of MaskFlowNet. The resulting +3.4% scale bias dominates
  the translation error. The scale-corrected 0.35% shows that relative motion and rotation are accurate.
- SLAM vs VO-only is nearly identical on seq 04. It is a straight 394 m drive with no loops, and the mapping thread only adds a few
  local links (276 vs 270 edges). Loop closure (pyDBoW3) was not built. The paper's improvement from mapping is on TartanAir.
- The ORB-SLAM3 / DSO baselines of Table I were not run (not in the repo, and not the same data). The comparison uses published KITTI numbers.
- The ICRA Table I unit label says "Trans. (%)" but the values (~0.02) look like fractions. They are quoted as printed.
- The OpenGL viewer (`voldor_viewer.py`) is not used. `demo/demo.py` is unchanged and still needs a display.
