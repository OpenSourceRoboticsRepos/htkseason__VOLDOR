#!/usr/bin/env python3
"""Headless version of demo/demo.py: same VOLDOR_SLAM calls, but no OpenGL viewer and cv2.imshow disabled.
Usage (from /voldor/demo): python3 /voldor/docker/run_voldor_headless.py --mode stereo --flow_dir .. --disp_dir .. \
   --img_dir .. --fx .. --fy .. --cx .. --cy .. --bf .. [--enable_mapping] --save_poses out.txt
"""
import argparse, os, sys, threading, time
p = argparse.ArgumentParser()
for k in ['mode', 'flow_dir', 'disp_dir', 'img_dir', 'save_poses', 'enable_loop_closure']: p.add_argument('--' + k)
for k in ['fx', 'fy', 'cx', 'cy']: p.add_argument('--' + k, type=float, required=True)
p.add_argument('--bf', type=float, default=0); p.add_argument('--resize', type=float, default=0.5)
p.add_argument('--abs_resize', type=float); p.add_argument('--enable_mapping', action='store_true')
opt = p.parse_args()
if opt.abs_resize is None: opt.abs_resize = opt.resize
import cv2
cv2.imshow = lambda *a, **k: None          # headless: VO thread shows depth maps via imshow
cv2.waitKey = lambda *a, **k: -1
sys.path.insert(0, '/voldor/demo'); sys.path.insert(0, '/voldor/slam_py')
from voldor_slam import VOLDOR_SLAM
print(opt, flush=True)
slam = VOLDOR_SLAM(mode=opt.mode)
slam.set_cam_params(opt.fx, opt.fy, opt.cx, opt.cy, opt.bf, rescale=opt.resize)
slam.voldor_user_config = f'--abs_resize_factor {opt.abs_resize}'
if opt.enable_loop_closure: slam.enable_loop_closure(opt.enable_loop_closure)
threading.Thread(target=slam.flow_loader, kwargs={'flow_path': opt.flow_dir, 'resize': opt.resize}, daemon=True).start()
slam.flow_loader_sync(0, block_when_uninit=True)
if opt.img_dir:
    threading.Thread(target=slam.image_loader, kwargs={'image_path': opt.img_dir}, daemon=True).start()
    slam.image_loader_sync(0, block_when_uninit=True); slam.use_image_info = True
else:
    slam.use_image_info = False
if opt.disp_dir:
    threading.Thread(target=slam.disp_loader, kwargs={'disp_path': opt.disp_dir}, daemon=True).start()
    slam.disp_loader_sync(0, block_when_uninit=True)
t0 = time.time()
vo = threading.Thread(target=slam.vo_thread); vo.start()
if opt.enable_mapping:
    mp = threading.Thread(target=slam.mapping_thread); mp.start()
vo.join()
if opt.enable_mapping: mp.join()
dt = time.time() - t0
print(f'[voldor] {slam.N_FRAMES} frames, {len(slam.frames)} poses, {len(slam.kf_ids)} keyframes, {len(slam.edges)} edges, '
      f'{dt:.1f}s ({slam.N_FRAMES/dt:.1f} fps)', flush=True)
if opt.save_poses: slam.save_poses(opt.save_poses, format='KITTI')
sys.stdout.flush(); os._exit(0)
