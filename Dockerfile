# VOLDOR+SLAM (ICRA 2021) - headless GPU replication image (OSRR).
#
# Build:
#   docker build --progress=plain -t osrr/htkseason__voldor:demo .
# Data (KITTI odometry seq 04 = raw 2011_09_30_drive_0016, ~1.1 GB download, public S3):
#   mkdir -p <data> && docker run --rm --cpus=3 -v <data>:/data osrr/htkseason__voldor:demo /voldor/docker/fetch_kitti04.sh /data
# Demo (PWC-Net flows + VOLDOR+ SLAM and VO-only, stereo, KITTI metrics; prints "[demo] RESULT: PASS|FAIL"):
#   docker run --rm --cpus=3 --gpus all -v <data>:/data --name osrr_voldor osrr/htkseason__voldor:demo
#   (env MAX_FRAMES=<n> runs only the first n frames)
#
# Notes: Ubuntu 22.04 + CUDA 12.1 (sm_86 for RTX 30xx; override VOLDOR_CUDA_ARCH build arg for other GPUs),
# OpenCV 4.5 / Ceres 2.0 from apt, numpy<1.24 (code uses np.bool), Cython<3. No OpenGL viewer (headless runner
# docker/run_voldor_headless.py replaces demo/demo.py). Loop closure (pyDBoW3) is not built; KITTI 04 has no loops.
FROM nvidia/cuda:12.1.1-devel-ubuntu22.04
ARG DEBIAN_FRONTEND=noninteractive
ARG VOLDOR_CUDA_ARCH="-gencode arch=compute_86,code=sm_86 -gencode arch=compute_86,code=compute_86"
RUN apt-get update && apt-get install -y --no-install-recommends \
      python3 python3-dev python3-pip pkg-config git curl unzip ca-certificates \
      libopencv-dev python3-opencv libceres-dev libeigen3-dev libgoogle-glog-dev libgflags-dev \
    && rm -rf /var/lib/apt/lists/*
RUN pip3 install --no-cache-dir "numpy==1.23.5" "Cython<3" "scipy==1.10.1" "scikit-learn==1.3.2" "matplotlib==3.7.5" pillow \
 && pip3 install --no-cache-dir torch==2.4.1 --index-url https://download.pytorch.org/whl/cu121 \
 && pip3 install --no-cache-dir "numpy==1.23.5"
# PWC-Net (pytorch-pwc, pinned commit) + released 'default' weights (inference only)
RUN git clone https://github.com/sniklaus/pytorch-pwc.git /opt/pytorch-pwc && cd /opt/pytorch-pwc && git checkout 4a92963 \
 && mkdir -p /root/.cache/torch/hub/checkpoints \
 && curl -fL -o /root/.cache/torch/hub/checkpoints/pwc-default https://content.sniklaus.com/github/pytorch-pwc/network-default.pytorch
COPY . /voldor
RUN cd /voldor/slam_py/install && cp /voldor/docker/setup_linux_full_docker.py . \
 && VOLDOR_CUDA_ARCH="$VOLDOR_CUDA_ARCH" MAX_JOBS=3 python3 setup_linux_full_docker.py build_ext -i \
 && cp pyvoldor_full*.so /voldor/demo/ \
 && cd /voldor/demo && python3 -c "import pyvoldor_full; print('pyvoldor_full OK')"
ENV MPLBACKEND=Agg PYTHONUNBUFFERED=1
WORKDIR /voldor/demo
CMD ["/voldor/docker/run_demo.sh"]
