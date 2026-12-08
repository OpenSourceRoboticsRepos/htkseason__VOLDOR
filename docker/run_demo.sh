#!/usr/bin/env bash
# VOLDOR+SLAM headless demo on KITTI odometry seq 04 (stereo), expects /data/kitti04 (see fetch_kitti04.sh).
# 1) PWC-Net (released weights) computes forward flows and left->right flows (disparity) on the GPU (cached in /data/kitti04/pwc)
# 2) VOLDOR+ SLAM (stereo, VO + local mapping/pose-graph) and VOLDOR+ VO-only, both on the GPU
# 3) KITTI t_rel/r_rel + ATE vs ground truth; PASS if SLAM t_rel < 5% and every frame got a pose.
# Env: MAX_FRAMES (default 271 = full seq 04), RESIZE (default 0.5, as demo.py)
set -uo pipefail
K=/data/kitti04; N=${MAX_FRAMES:-271}; RS=${RESIZE:-0.5}
[ -d $K/image_2 ] || { echo "[demo] missing $K (run docker/fetch_kitti04.sh /data)"; echo "[demo] RESULT: FAIL"; exit 1; }
W=$K/work_$N; mkdir -p $W/left $W/right
for f in $(ls $K/image_2 | head -n $N); do ln -sf $K/image_2/$f $W/left/$f; ln -sf $K/image_3/$f $W/right/$f; done
if [ ! -f $W/pwc/.done ]; then
  python3 /voldor/docker/compute_flows.py --left $W/left --right $W/right --out $W/pwc || { echo "[demo] RESULT: FAIL"; exit 1; }
  touch $W/pwc/.done
fi
read fx cx cy tx2 <<<$(awk '/P_rect_02/{print $2,$4,$8,$5/$2}' $K/calib.txt)
read tx3 <<<$(awk '/P_rect_03/{print $5/$2}' $K/calib.txt)
bf=$(python3 -c "print(($tx2-($tx3))*$fx)")
echo "[demo] fx=$fx cx=$cx cy=$cy bf=$bf frames=$N resize=$RS"
cd /voldor/demo
COMMON="--mode stereo --flow_dir $W/pwc/flow --disp_dir $W/pwc/disp --img_dir $W/left --fx $fx --fy $fx --cx $cx --cy $cy --bf $bf --resize $RS"
python3 /voldor/docker/run_voldor_headless.py $COMMON --enable_mapping --save_poses $W/poses_slam.txt 2>&1 | grep -v Warning | tee $W/slam.log | grep -E "^\[voldor\]|Error|error|Traceback|keyframes|saved" 
python3 /voldor/docker/run_voldor_headless.py $COMMON --save_poses $W/poses_vo.txt 2>&1 | tee $W/vo.log | grep -E "^\[voldor\]|Error|error|Traceback|saved"
# cam2 is 6 cm to the left of cam0 in the rectified frame: T_02 translation = P_rect_02[0,3]/fx (from raw calib)
for m in slam vo; do
  [ -f $W/poses_$m.txt ] && python3 /voldor/docker/eval_kitti.py --gt $K/04.txt --est $W/poses_$m.txt --cam2_tx $tx2 --label "VOLDOR+$( [ $m = slam ] && echo ' SLAM' || echo ' VO-only') seq04[0:$N]" | tee $W/eval_$m.txt
done
python3 - $W $N <<'PY'
import sys,re,os
W,N=sys.argv[1],int(sys.argv[2]); ok=True
for m in ['slam','vo']:
    p=f'{W}/eval_{m}.txt'
    if not os.path.exists(p): print(f'[demo] {m}: no result'); ok=False; continue
    s=open(p).read(); fr=int(re.search(r'frames=(\d+)',s).group(1)); t=float(re.search(r' t_rel=([\d.na]+)%',s).group(1))
    if t!=t: t=float(re.search(r't_rel_s=([\d.na]+)%',s).group(1))  # sequence < 100 m: use 5-40 m metric
    if fr!=N: ok=False
    if m=='slam' and not (t<5.0): ok=False
print('[demo] reference: CVPR20 VOLDOR (mono, ground-height scale) KITTI seq04 t_rel=1.13% r_rel=0.0049deg/m (100-800 m);')
print('[demo]            ICRA21 Table I (TartanAir hard, 5-40 m): VOLDOR+ stereo avg 0.0207%/0.0797deg/m, VOLDOR+ SLAM 0.0174%/0.0699deg/m')
print('[demo] RESULT:', 'PASS' if ok else 'FAIL')
PY
