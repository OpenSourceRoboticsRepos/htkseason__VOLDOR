# Docker variant of slam_py/install/setup_linux_full.py (upstream file untouched).
# Differences: CUDA arch set for Ampere (sm_86) + PTX, OpenCV 4 via pkg-config "opencv4",
# Ceres 2.0 / glog / gflags from Ubuntu 22.04 apt (shared libs resolve SuiteSparse),
# curand linked explicitly, build aborts if nvcc fails, MAX_JOBS-limited nvcc.
# Run from slam_py/install:  python3 setup_linux_full_docker.py build_ext -i
from setuptools import setup, Extension
from Cython.Build import cythonize
from glob import glob
import os, subprocess, sys
import numpy

arch = os.environ.get('VOLDOR_CUDA_ARCH', '-gencode arch=compute_86,code=sm_86 -gencode arch=compute_86,code=compute_86')
gpu_sources_cpp = ' '.join(sorted(glob('../../gpu-kernels/*.cpp')))
gpu_sources_cu = ' '.join(sorted(glob('../../gpu-kernels/*.cu')))
cmd = (f'/usr/local/cuda/bin/nvcc -std=c++14 --compiler-options "-fPIC" -I/usr/include/eigen3 '
       f'$(pkg-config --cflags opencv4) {gpu_sources_cpp} {gpu_sources_cu} -lib -o libgpu-kernels.a -O3 {arch} '
       f'--threads {os.environ.get("MAX_JOBS", "3")}')
print(cmd, flush=True)
if os.system(cmd) != 0:
    sys.exit('nvcc build of gpu-kernels failed')

cv_libs = [x[2:] for x in subprocess.check_output(['pkg-config', '--libs', 'opencv4']).decode().split() if x.startswith('-l')]
cv_inc = [x[2:] for x in subprocess.check_output(['pkg-config', '--cflags', 'opencv4']).decode().split() if x.startswith('-I')]

ext = Extension('pyvoldor_full',
    sources=['pyvoldor_full.pyx'] +
            [x for x in glob('../../voldor/*.cpp') if 'main.cpp' not in x] +
            [x for x in glob('../../frame-alignment/*.cpp') if 'main.cpp' not in x] +
            [x for x in glob('../../pose-graph/*.cpp') if 'main.cpp' not in x],
    language='c++',
    library_dirs=['.', '/usr/local/cuda/lib64'],
    libraries=['gpu-kernels', 'cudart', 'curand', 'ceres', 'glog', 'gflags'] + cv_libs,
    include_dirs=[numpy.get_include(), '/usr/include/eigen3', '/usr/local/cuda/include'] + cv_inc,
    extra_compile_args=['-O3', '-std=c++17', '-w'],
)
setup(name='pyvoldor_full', ext_modules=cythonize([ext], language_level=3))
