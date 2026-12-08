#!/usr/bin/env bash
# Download KITTI odometry sequence 04 (= raw 2011_09_30_drive_0016, frames 0-270) from the public KITTI S3 bucket:
# raw synced+rectified zip (1.13 GB; only image_02/03 are extracted), raw calib (4 KB), odometry GT poses (1.3 MB).
# Usage: fetch_kitti04.sh <data_dir>    (result: <data_dir>/kitti04/{image_2,image_3,calib.txt,04.txt})
set -euo pipefail
OUT=${1:-/data}; mkdir -p "$OUT/dl" "$OUT/kitti04"
S3=https://s3.eu-central-1.amazonaws.com/avg-kitti
cd "$OUT/dl"
for f in raw_data/2011_09_30_drive_0016/2011_09_30_drive_0016_sync.zip raw_data/2011_09_30_calib.zip data_odometry_poses.zip; do
  b=$(basename $f); [ -s "$b" ] || curl -fL --retry 3 -o "$b" "$S3/$f"
done
unzip -oq 2011_09_30_drive_0016_sync.zip '2011_09_30/2011_09_30_drive_0016_sync/image_02/data/*' '2011_09_30/2011_09_30_drive_0016_sync/image_03/data/*'
unzip -oq 2011_09_30_calib.zip; unzip -oq data_odometry_poses.zip 'dataset/poses/04.txt'
R=2011_09_30/2011_09_30_drive_0016_sync
for c in 2 3; do rm -rf "$OUT/kitti04/image_$c"; mkdir -p "$OUT/kitti04/image_$c"
  for i in $(seq 0 270); do cp "$R/image_0$c/data/$(printf %010d $i).png" "$OUT/kitti04/image_$c/$(printf %06d $i).png"; done; done
grep -E '^P_rect_0[23]:' 2011_09_30/calib_cam_to_cam.txt > "$OUT/kitti04/calib.txt"
cp dataset/poses/04.txt "$OUT/kitti04/04.txt"
echo "[fetch] $(ls "$OUT/kitti04/image_2" | wc -l) stereo frames in $OUT/kitti04"
