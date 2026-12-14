#!/usr/bin/env bash
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
cd "$here/../../../.."
source deployment/scout/physical-cluster.env
run=${1:?Supply the diagnostic worker directory}
source "$here/reserve.sh"
reserve_diagnostic_worker "$run"
read -r cid _ owner < "$run/identity"
[[ $cid =~ ^[a-f0-9]{64}$ && $owner =~ ^scout-world-[0-9]+-[a-f0-9]{8}$ ]]
[[ ${3:-} =~ ^[1-9][0-9]?$ ]]
target="$GPU_SSH_USER@$GPU_SSH_HOST"
opts=(-o BatchMode=yes -o StrictHostKeyChecking=yes -o ConnectTimeout=7 -p "$GPU_SSH_PORT")
if [[ -n "${GPU_SSH_KEY:-}" ]]; then opts+=(-i "$GPU_SSH_KEY"); fi
mount=$(ssh "${opts[@]}" "$target" "docker inspect -f '{{range .Mounts}}{{if eq .Destination \"/workspace/ARTDECO/results\"}}{{.Source}}{{end}}{{end}}' $cid")
[[ "$mount" == "$GPU_ARTDECO_ROOT/scout-runs/$owner/results" ]] || exit 2
calibration=$(python3 -c 'import sys,json; c=json.load(open(sys.argv[1]))["worker"]["raw_intrinsics"]; print(json.dumps(dict(width=int(c["width"]),height=int(c["height"]),calibration=list(map(float,c["calibration"]))),allow_nan=False))' "$2")
program=$(python3 -c 'import shlex, sys; print(shlex.quote(sys.stdin.read()))' < "$here/reset_profile.py")
{
  if [[ ${4:-} == gazebo_scan ]]; then
    .venv-dev/bin/python - "$calibration" <<'PY'
import base64, json, sys, yaml
from pathlib import Path
root=Path("runs/2026-12-11-artdeco-trial/gazebo_scan")
supplied=json.loads(sys.argv[1])
expected=yaml.safe_load((root/"intr.yaml").read_text())
expected["calibration"] += [0]*5
if supplied!=expected: raise ValueError("Wrong calibration for the recorded sequence")
print(json.dumps([{"filename":p.name,"seconds":float(p.stem),
      "jpeg":base64.b64encode(p.read_bytes()).decode()} for p in sorted((root/"images").glob("*.jpg"))[:15:3]]))
PY
  else
    echo '[]'
  fi
} | ssh "${opts[@]}" "$target" "docker exec -i $cid python -c $program '$calibration' $3"
