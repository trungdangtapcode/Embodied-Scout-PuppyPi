set -euo pipefail
id=scout-room-sqjstbg1
code=$(base64 -w 0 "$RUN/probes/paired.py")
ssh -T -o BatchMode=yes -o StrictHostKeyChecking=yes -o ConnectTimeout=7 -o ServerAliveInterval=8 -o ServerAliveCountMax=3 -p 2224 haivt@127.0.0.1 "set -e;test \"\$(docker ps --filter label=org.puppypi.owner=$id --format '{{.Names}}')\" = '$id';docker exec -i $id python -u -c \"\$(echo $code|base64 -d)\"" < "$RUN/paired-requests.json" > "$RUN/paired-results.jsonl"
