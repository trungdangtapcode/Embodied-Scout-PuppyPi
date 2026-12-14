#!/bin/bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
if [[ ${1:-} == --world-model ]]; then
  shift
  exec "$ROOT_DIR/deployment/scout/world_model/kit.sh" "$@"
fi
CONFIG_FILE="${1:-$ROOT_DIR/deployment/scout/physical-cluster.env}"
DEPLOY=0
if [[ "${1:-}" == "--deploy" ]]; then
  DEPLOY=1
  CONFIG_FILE="${2:-$ROOT_DIR/deployment/scout/physical-cluster.env}"
elif [[ "${2:-}" == "--deploy" ]]; then
  DEPLOY=1
fi

if [[ ! -f "$CONFIG_FILE" ]]; then
  echo "Config file not found: $CONFIG_FILE" >&2
  exit 1
fi

# shellcheck disable=SC1090
source "$CONFIG_FILE"

PI_SSH_OPTS=(-o BatchMode=yes -o ConnectTimeout=5 -p "$PI_SSH_PORT")
if [[ -n "${PI_SSH_KEY:-}" ]]; then
  PI_SSH_OPTS+=(-i "$PI_SSH_KEY")
fi
PI_TARGET="${PI_SSH_USER}@${PI_SSH_HOST}"

GPU_SSH_OPTS=(-o BatchMode=yes -o ConnectTimeout=5 -p "$GPU_SSH_PORT")
if [[ -n "${GPU_SSH_KEY:-}" ]]; then
  GPU_SSH_OPTS+=(-i "$GPU_SSH_KEY")
fi
GPU_TARGET="${GPU_SSH_USER}@${GPU_SSH_HOST}"

echo "[1/4] Checking GPU container ($GPU_CONTAINER_NAME)..."
if ! ssh "${GPU_SSH_OPTS[@]}" "$GPU_TARGET" "docker ps --filter name='^/${GPU_CONTAINER_NAME}$' --format '{{.Names}}' | grep -qx '$GPU_CONTAINER_NAME'"; then
  ssh "${GPU_SSH_OPTS[@]}" "$GPU_TARGET" \
    "docker run -d --rm --gpus all -p 127.0.0.1:${GPU_LIGHTNAV_PORT}:18565 -v ${GPU_CHECKPOINT_DIR}:/model:ro --name ${GPU_CONTAINER_NAME} ${GPU_DOCKER_IMAGE} lightnav-serve --model_path /model --task vlnce --backend hf --host 0.0.0.0 --port 18565"
fi

if [[ "$DEPLOY" -eq 1 ]]; then
  echo "[2/4] Building UI and deploying code to PuppyPi ($PI_DEPLOY_DIR)..."
  STAGE_DIR="$(mktemp -d)"
  trap 'rm -rf "$STAGE_DIR"' EXIT
  mkdir -p "$STAGE_DIR/static-pi"
  npm --prefix "$ROOT_DIR/web" run build -- --outDir "$STAGE_DIR/static-pi"
  tar -C "$ROOT_DIR" --exclude='__pycache__' --exclude='*.pyc' -cf "$STAGE_DIR/teach_and_find.tar" teach_and_find
  tar -C "$STAGE_DIR" -cf "$STAGE_DIR/static-pi.tar" static-pi
  ssh "${PI_SSH_OPTS[@]}" "$PI_TARGET" "mkdir -p ${PI_DEPLOY_DIR}/data"
  scp -P "$PI_SSH_PORT" ${PI_SSH_KEY:+-i "$PI_SSH_KEY"} -o BatchMode=yes \
    "$STAGE_DIR/teach_and_find.tar" "$STAGE_DIR/static-pi.tar" "${PI_TARGET}:${PI_DEPLOY_DIR}/"
  ssh "${PI_SSH_OPTS[@]}" "$PI_TARGET" \
    "cd ${PI_DEPLOY_DIR} && tar -xf teach_and_find.tar && tar -xf static-pi.tar && rm -f teach_and_find.tar static-pi.tar"
else
  echo "[2/4] Skipping deploy (pass --deploy to push local changes to Pi)."
fi

echo "[3/4] Ensuring ROS 1 relay on PuppyPi ($PI_ROS_CONTAINER)..."
RELAY_FLAGS="--host ${PI_RELAY_HOST} --port ${PI_RELAY_PORT} --robot-id ${PI_RELAY_ROBOT_ID}"
[[ "$ALLOW_MOTION" == "1" ]] && RELAY_FLAGS+=" --allow-motion"
[[ "$WONDERPI_NORMAL" == "1" ]] && RELAY_FLAGS+=" --wonderpi-normal"
[[ "$CONTINUOUS_DRIVE" == "1" ]] && RELAY_FLAGS+=" --continuous-drive"

ssh "${PI_SSH_OPTS[@]}" "$PI_TARGET" "if ! ss -tln | grep -q ':${PI_RELAY_PORT} '; then \
  docker exec -d ${PI_ROS_CONTAINER} bash -c 'source /opt/ros/noetic/setup.bash && source /home/ubuntu/puppypi/devel/setup.bash && exec python3 /home/ubuntu/share/src/scout-edge/puppypi_ros1_relay.py ${RELAY_FLAGS} > /tmp/puppypi-relay-live.log 2>&1'; \
  sleep 2; \
fi"

echo "[4/4] Starting Scout on PuppyPi and SSH tunnels..."
SCOUT_FLAGS="--host ${PI_SCOUT_HOST} --port ${PI_SCOUT_PORT} --robot relay --relay-host ${PI_RELAY_HOST} --relay-port ${PI_RELAY_PORT} --relay-robot-id ${PI_RELAY_ROBOT_ID}"
[[ "$ALLOW_MOTION" == "1" ]] && SCOUT_FLAGS+=" --allow-motion"
[[ "$WONDERPI_NORMAL" == "1" ]] && SCOUT_FLAGS+=" --wonderpi-normal"
[[ "$CONTINUOUS_DRIVE" == "1" ]] && SCOUT_FLAGS+=" --continuous-drive"
[[ "$PREPARE_RELAY" == "1" ]] && SCOUT_FLAGS+=" --prepare-relay"
SCOUT_FLAGS+=" --control-window-s ${CONTROL_WINDOW_S} --command-lease-s ${COMMAND_LEASE_S} --frame-max-age-s ${FRAME_MAX_AGE_S}"

ssh "${PI_SSH_OPTS[@]}" "$PI_TARGET" "cd ${PI_DEPLOY_DIR} && \
  if [[ ! -s pairing-code.txt ]]; then python3 -c 'import secrets; print(secrets.token_urlsafe(18))' > pairing-code.txt && chmod 600 pairing-code.txt; fi && \
  cat > pi-web-live.sh << EOF
#!/bin/bash
set -euo pipefail
cd ${PI_DEPLOY_DIR}
export PUPPYPI_OPERATOR_TOKEN=\\\$(cat pairing-code.txt)
export CUDA_VISIBLE_DEVICES=-1
export PUPPYPI_TELEMETRY_ENABLED=${PUPPYPI_TELEMETRY_ENABLED}
export PUPPYPI_MEMORY_ENABLED=${PUPPYPI_MEMORY_ENABLED}
export PUPPYPI_VISION_ENABLED=${PUPPYPI_VISION_ENABLED}
export PUPPYPI_TRACKING_ENABLED=${PUPPYPI_TRACKING_ENABLED}
export PUPPYPI_ENROLLMENT_ENABLED=${PUPPYPI_ENROLLMENT_ENABLED}
export PUPPYPI_SEARCH_ENABLED=${PUPPYPI_SEARCH_ENABLED}
export PUPPYPI_WAYPOINT_ENABLED=${PUPPYPI_WAYPOINT_ENABLED}
export PUPPYPI_WAYPOINT_BACKEND=${PUPPYPI_WAYPOINT_BACKEND}
export PUPPYPI_WAYPOINT_URL=ws://127.0.0.1:${PI_LIGHTNAV_PORT}
export PUPPYPI_APP_STATIC_DIR=${PI_DEPLOY_DIR}/static-pi
exec ${PI_PYTHON} -m teach_and_find.mobile ${SCOUT_FLAGS} --data-dir ${PI_DEPLOY_DIR}/data > console.log 2>&1
EOF
chmod 700 pi-web-live.sh && \
pgrep -f '[t]each_and_find.mobile' | xargs -r kill || true && sleep 1 && \
nohup ./pi-web-live.sh </dev/null >/dev/null 2>&1 & sleep 2 && \
echo 'PAIRING_CODE=' && cat pairing-code.txt"

if ! ss -tln | grep -q ":${HOST_LIGHTNAV_PORT} "; then
  ssh -f -N -L "127.0.0.1:${HOST_LIGHTNAV_PORT}:127.0.0.1:${GPU_LIGHTNAV_PORT}" -o ExitOnForwardFailure=yes -o ServerAliveInterval=15 "${GPU_SSH_OPTS[@]}" "$GPU_TARGET"
fi
if ! ss -tln | grep -q ":${HOST_SCOUT_PORT} "; then
  ssh -f -N -R "127.0.0.1:${PI_LIGHTNAV_PORT}:127.0.0.1:${HOST_LIGHTNAV_PORT}" -L "127.0.0.1:${HOST_SCOUT_PORT}:127.0.0.1:${PI_SCOUT_PORT}" -o ExitOnForwardFailure=yes -o ServerAliveInterval=15 "${PI_SSH_OPTS[@]}" "$PI_TARGET"
fi

echo "Ready at http://127.0.0.1:${HOST_SCOUT_PORT}"
