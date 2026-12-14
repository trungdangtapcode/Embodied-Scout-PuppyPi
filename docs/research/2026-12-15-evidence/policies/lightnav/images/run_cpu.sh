#!/bin/bash
set -euo pipefail
work=runs/lightnav05-image-generalization
checkpoint="$(cat "$work/checkpoint-path")"
export CUDA_VISIBLE_DEVICES=""
export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1
export PYTHONPATH="runs/lightnav05-image-generalization/upstream-cpu/src:runs/lightnav05-context-audit"
export OMP_NUM_THREADS=8 MKL_NUM_THREADS=8 OPENBLAS_NUM_THREADS=1 TOKENIZERS_PARALLELISM=false
test -f "$checkpoint/model-00001-of-00001.safetensors"
timeout --kill-after=5s 360s "$work/cpu-env/bin/python" "$work/image_audit.py" "$checkpoint"
