set -euo pipefail
export PYTHONPATH="$PWD:$RUN/probes:$RUN/libs:$PWD/.upstream/follow-lightnav05/mujoco_demo:$PWD/.upstream/follow-lightnav05/src"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
export OLD=/home/nguyentnt/PDWAIA/ecus/hi/runs/room-signal-UK0cyYhU
