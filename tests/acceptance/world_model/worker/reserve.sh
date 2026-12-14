# shellcheck shell=bash
# Sourced in the foreground test process. Keep FD 8 open until teardown.
reserve_diagnostic_worker() {
  local worker=$1 tunnel port cid container owner image remote
  read -r tunnel port cid < "$worker/diagnostic-link"
  read -r container image owner < "$worker/identity"
  [[ $container == "$cid" && ${worker##*/} == "$owner" && $port == 18576 && $image == sha256:* ]]
  [[ $tunnel =~ ^[1-9][0-9]*$ && $cid =~ ^[a-f0-9]{64}$ && $owner =~ ^scout-world-[0-9]+-[a-f0-9]{8}$ ]]
  ss -H -ltnp "sport = :$port" | grep -q "pid=$tunnel,"
  remote="$(sed -n 's/^ARTDECO_ROOT=//p' "$worker/.env")/scout-runs/$owner"
  grep -zFqx "cd '$remote' && exec bash worker-session.sh '$owner'" "/proc/$tunnel/cmdline"
  exec 8>"$worker/acceptance.lock"
  flock -n 8 || { echo "This worker is already under test." >&2; exit 1; }
}
