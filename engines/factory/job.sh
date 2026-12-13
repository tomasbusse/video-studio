#!/usr/bin/env bash
# Unattended film job: start a factory server, hand it a whole film (<film-dir>/<lang>/ch<N>/episode.json), and leave.
# The server buys the presenter clips and scenes, renders every chapter, joins one film per language, uploads all of it
# to the private R2 bucket through signed links, and deletes itself. The Mac can be closed once this script has printed
# the watch links.
#
#   _factory/job.sh <film-dir> [film-name]          run outside the sandbox (Doppler, SSH)
#
# Done on the Mac first (free or pennies): tts + layout for every chapter (build.py <chapter> --only tts,layout).
# This script adds James's clips, copies a Pika scene one language already has to its twin, and refuses to start if
# a chapter is not ready. Env: FACTORY_DEADLINE_HOURS (3), FACTORY_KEEP=1 (keep the server until the deadline, for debugging),
# FACTORY_TYPE (cpx42), FACTORY_LOCATION (nbg1), FACTORY_SNAPSHOT.
# Spend ceiling: the engine buys at most 2 Atmee clips per presenter segment and one Pika scene per chapter pair.
set -euo pipefail

FILM="$(cd "$1" && pwd)"; NAME="${2:-$(basename "$FILM" | sed -E 's/^[0-9]{4}-[0-9]{2}-[0-9]{2}-//')}"
HERE="$(cd "$(dirname "$0")" && pwd)"; ENGINE="$HERE/../_course-test-engine"
SNAPSHOT="${FACTORY_SNAPSHOT:-455325964}"; TYPE="${FACTORY_TYPE:-cpx42}"; LOC="${FACTORY_LOCATION:-nbg1}"
HOURS="${FACTORY_DEADLINE_HOURS:-3}"; KEEP="${FACTORY_KEEP:-0}"
SSH_KEY_ID=132519222; FIREWALL_ID=12035511; KEYFILE="$HOME/.ssh/video_factory_ed25519"
A=https://api.hetzner.cloud/v1; RUN="$(date -u +%Y%m%d-%H%M%S)"; PREFIX="films/$NAME/$RUN"
WORK="$(mktemp -d)"; KNOWN="$WORK/known_hosts"; ID=""; HANDED_OVER=0; T0=$(date +%s)
say() { echo "[$(( $(date +%s) - T0 ))s] $*"; }

# ---- on the Mac: get the chapters ready, plan the order ----
for d in "$FILM"/*/ch*/; do
  if jq -e .james "$d/episode.json" >/dev/null && [ ! -f "$d/assets/james.mp4" ]; then python3 -I "$ENGINE/build.py" "$d" --only james; fi
done
for d in "$FILM"/*/ch*/; do            # a scene one language already bought serves its twin
  ch="$(basename "$d")"
  for other in "$FILM"/*/"$ch"/; do
    if [ -f "$d/assets/pika-scene.mp4" ] && [ -d "$other/assets" ] && [ ! -f "$other/assets/pika-scene.mp4" ]; then
      cp -p "$d/assets/pika-scene.mp4" "$d/assets/pika-job.json" "$other/assets/"; say "scene of $d copied to $other"
    fi
  done
done
python3 -I "$HERE/job_plan.py" order "$FILM" > "$WORK/order.txt"
python3 -I "$HERE/job_plan.py" names "$FILM" "$NAME" > "$WORK/names.txt"
# shellcheck disable=SC2046
python3 -I "$HERE/r2.py" links "$PREFIX" $(cat "$WORK/names.txt") > "$WORK/links-all.tsv"
cut -f1,2 "$WORK/links-all.tsv" > "$WORK/links.tsv"          # the server gets the upload links only
say "plan: $(wc -l < "$WORK/order.txt" | tr -d ' ') chapters, $(wc -l < "$WORK/names.txt" | tr -d ' ') upload links, store prefix $PREFIX"

# ---- the server ----
T="$(doppler secrets get HCLOUD_TOKEN --plain -p englisch-lehrer -c prd)"
ATMEE="$(doppler secrets get ATMEE_API_KEY --plain -p englisch-lehrer -c prd)"
PIKA="$(doppler secrets get PIKA_API_KEY --plain -p englisch-lehrer -c prd)"
# the token reaches curl through a config on a file descriptor (printf is a shell builtin): never on a command line
api() { curl -s -m 60 -K <(printf 'header = "Authorization: Bearer %s"\n' "$T") -H "Content-Type: application/json" "$@"; }
delete_server() {   # delete_server <id>: retried until Hetzner confirms
  local code try
  for try in 1 2 3 4 5; do
    code=$(api -o /dev/null -w '%{http_code}' -X DELETE "$A/servers/$1")
    case "$code" in 2*|404) return 0 ;; esac
    sleep 10
  done
  echo "COULD NOT DELETE server $1 (last HTTP $code): delete it by hand in the Hetzner console"; return 1
}
cleanup() {
  if [ -n "$ID" ] && [ "$HANDED_OVER" = 0 ]; then delete_server "$ID" && say "kickoff failed: server $ID deleted"; fi
  rm -rf "$WORK"
}
trap cleanup EXIT

# reaper: a job server past its deadline (its own timers were lost, e.g. after a reboot) is deleted before a new one starts
NOW=$(date +%s)
for old in $(api "$A/servers?label_selector=role%3Dfactory-job" | jq -r --argjson now "$NOW" '.servers[]? | select((.labels["delete-after"] // "0" | tonumber) < $now) | .id'); do
  delete_server "$old" && say "stale job server $old deleted"
done

DEADLINE=$(( NOW + HOURS * 3600 ))
R=$(api -X POST "$A/servers" -d "$(jq -n --arg n "factory-job-$RUN" --arg t "$TYPE" --arg l "$LOC" --arg dl "$DEADLINE" \
  --argjson img "$SNAPSHOT" --argjson key "$SSH_KEY_ID" --argjson fw "$FIREWALL_ID" \
  '{name:$n, server_type:$t, image:$img, location:$l, ssh_keys:[$key], firewalls:[{firewall:$fw}], labels:{role:"factory-job", owner:"claude", "delete-after":$dl}}')" || true)
ID=$(jq -r '.server.id // empty' <<<"$R" 2>/dev/null || true); IP=$(jq -r '.server.public_net.ipv4.ip // empty' <<<"$R" 2>/dev/null || true)
if [ -z "$ID" ]; then   # the call may have timed out after Hetzner made the server: look it up by name so cleanup deletes it
  ID=$(api "$A/servers?name=factory-job-$RUN" | jq -r '.servers[0].id // empty')
  echo "create failed: $(jq -r '.error.code + " - " + .error.message' <<<"$R" 2>/dev/null || echo "no answer")"; exit 1
fi
say "server $ID ($TYPE, $LOC) created"

SSHO=(-i "$KEYFILE" -o IdentitiesOnly=yes -o StrictHostKeyChecking=accept-new -o UserKnownHostsFile="$KNOWN" -o ConnectTimeout=8
      -o ServerAliveInterval=15 -o ServerAliveCountMax=4 -o LogLevel=ERROR)
tries=0
until ssh "${SSHO[@]}" "root@$IP" true 2>/dev/null; do
  tries=$((tries + 1)); [ "$tries" -lt 60 ] || { echo "server not reachable after 5 minutes"; exit 1; }
  sleep 4
done
say "server reachable"

# FIRST the safety net: secrets into RAM (/run is tmpfs, root-only, sent over stdin), then the deadline timer.
# From here on the server deletes itself at the deadline even if this Mac disappears mid-copy.
ssh "${SSHO[@]}" "root@$IP" "rm -rf /opt/factory/film /opt/factory/job && mkdir -p /opt/factory/film /opt/factory/job && chmod 755 /opt/factory/job"
rsync -a -e "ssh ${SSHO[*]}" "$HERE/selfdelete.sh" "root@$IP:/opt/factory/job/"
{ printf 'ATMEE_API_KEY=%q\nPIKA_API_KEY=%q\nHCLOUD_TOKEN=%q\n' "$ATMEE" "$PIKA" "$T"
  printf 'SERVER_ID=%q\nFILM_NAME=%q\nFACTORY_KEEP=%q\n' "$ID" "$NAME" "$KEEP"
} | ssh "${SSHO[@]}" "root@$IP" "umask 077 && mkdir -p /run/factory && cat > /run/factory/env"
ssh "${SSHO[@]}" "root@$IP" "chmod +x /opt/factory/job/selfdelete.sh && systemd-run --quiet --unit=factory-deadline --on-active=${HOURS}h /opt/factory/job/selfdelete.sh && systemctl is-active factory-deadline.timer >/dev/null"
say "deadline timer set: the server deletes itself at the latest $(date -r "$DEADLINE" '+%H:%M')"

rsync -a -e "ssh ${SSHO[*]}" --exclude .venv-lyria --exclude __pycache__ --exclude .pytest_cache --exclude .claude --exclude tests "$ENGINE/" "root@$IP:/opt/factory/engine/"
rsync -a -e "ssh ${SSHO[*]}" --exclude renders --exclude .hyperframes --exclude node_modules --exclude snapshots --exclude 'factory-run-*' --exclude /factory "$FILM/" "root@$IP:/opt/factory/film/"
rsync -a -e "ssh ${SSHO[*]}" "$HERE/runner.sh" "$HERE/film_join.py" "$WORK/order.txt" "root@$IP:/opt/factory/job/"
ssh "${SSHO[@]}" "root@$IP" "umask 077 && cat > /run/factory/links.tsv" < "$WORK/links.tsv"
say "engine + film + job copied"

ssh "${SSHO[@]}" "root@$IP" "chown -R factory:factory /opt/factory/engine /opt/factory/film && chmod +x /opt/factory/job/*.sh"
HANDED_OVER=1    # the runner may be spending from here on: never delete the server from the Mac after this line (the deadline timer covers a failed start)
ssh "${SSHO[@]}" "root@$IP" "systemd-run --quiet --unit=factory-job /opt/factory/job/runner.sh" || say "WARNING: the start command did not return cleanly"
sleep 3
ssh "${SSHO[@]}" "root@$IP" "systemctl is-active factory-job >/dev/null" && say "runner is running" || say "WARNING: could not confirm the runner (check status.txt); the deadline timer still deletes the server"

# ---- watch links (valid 7 days), kept next to the film ----
OUT="$FILM/factory-run-$RUN.txt"
{ echo "run $RUN  server $ID ($IP)  deadline $(date -r "$DEADLINE" '+%Y-%m-%d %H:%M')  store r2:video-factory-clips/$PREFIX"
  grep -E "^($NAME-[a-z]+\.mp4|status\.txt|job\.log)	" "$WORK/links-all.tsv" | cut -f1,3; } > "$OUT"
say "watch links written to $OUT"
cut -f1 "$OUT" | sed 1d | tr '\n' ' '; echo
