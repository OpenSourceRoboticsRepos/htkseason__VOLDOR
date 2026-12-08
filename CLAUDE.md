# CLAUDE.md

## What this is
VOLDOR-SLAM (Min & Dunn, ICRA 2021): a dense-indirect visual SLAM system whose only required input is a
sequence of dense optical flow fields (optionally a disparity map per frame and RGB images). The VO front end
(VOLDOR+, CVPR 2020) fits a log-logistic residual model of the flow and jointly estimates camera poses, depth and
rigidness maps with CUDA kernels; the back end links keyframes by dense frame alignment (Ceres) and solves a Sim(3)
pose graph (Ceres); loop closure uses DBoW3 (pyDBoW3). System logic is plain Python (`slam_py/voldor_slam.py`).

## Layout
- `gpu-kernels/` CUDA kernels (P3P pose sampling, meanshift, depth optimisation, robust Gaussian fit, frame alignment)
- `voldor/` VO C++ core (`py_export.cpp` = entry used from Python), `config.h` = all VO parameters
- `frame-alignment/`, `pose-graph/` Ceres-based keyframe alignment and Sim(3) PGO
- `lambdatwist/` P3P solver headers
- `slam_py/` Python SLAM logic (`voldor_slam.py`), OpenGL viewer (`voldor_viewer.py`), `.flo` I/O, Cython bindings
  and build scripts in `slam_py/install/` (`setup_linux_full.py` builds `libgpu-kernels` with nvcc + `pyvoldor_full`)
- `demo/demo.py` reference driver (needs the OpenGL viewer), `demo/ORBvoc.bin` vocabulary for loop closure

## Build (upstream)
`cd slam_py/install && python setup_linux_full.py build_ext -i`, copy `libgpu-kernels.so` and `pyvoldor_full*.so`
to `demo/`. Needs CUDA, OpenCV (pkg-config `opencv`), Ceres 2.0 + SuiteSparse, Eigen. pyDBoW3 optional.

## Run (upstream)
`cd demo && python demo.py --mode stereo --flow_dir .. --disp_dir .. --img_dir .. --fx .. --fy .. --cx .. --cy .. --bf ..
--enable_mapping --save_poses poses.txt`. Flow files `.flo` (frame i -> i+1); disparity as `.flo` (left->right flow,
-u used) or 16-bit PNG x256. Demo data are on a Stevens SharePoint that requires login.

## Docker (OSRR replication)
- `Dockerfile`: Ubuntu 22.04 + CUDA 12.1 devel, OpenCV 4.5 / Ceres 2.0 from apt, numpy 1.23.5 (code uses `np.bool`),
  Cython<3, torch 2.4.1 cu121 + sniklaus/pytorch-pwc (pinned, released `default` weights) for flow inference.
  Builds `pyvoldor_full` via `docker/setup_linux_full_docker.py` (opencv4, sm_86, curand).
- `docker/fetch_kitti04.sh <data>`: KITTI odometry seq 04 (raw 2011_09_30_drive_0016, public S3) + GT poses.
- `docker/compute_flows.py`: PWC-Net forward flows and left->right flows (disparity).
- `docker/run_voldor_headless.py`: demo.py without viewer / imshow.
- `docker/eval_kitti.py`: KITTI t_rel / r_rel (100..800 m) and ATE.
- `docker/run_demo.sh` (default CMD): flows -> VOLDOR+ SLAM (stereo, mapping) and VO-only -> metrics -> `[demo] RESULT: PASS|FAIL`.

```
docker build --progress=plain -t osrr/htkseason__voldor:demo .
docker run --rm --cpus=3 -v <data>:/data osrr/htkseason__voldor:demo /voldor/docker/fetch_kitti04.sh /data
docker run --rm --cpus=3 --gpus all -v <data>:/data --name osrr_voldor osrr/htkseason__voldor:demo
```
GPU is mandatory (CUDA kernels in the VO core); there is no CPU-only path.
