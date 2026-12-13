#!/usr/bin/env bash
# Factory run: create a Hetzner server from the base snapshot, build ONE course-test episode on it,
# bring back qc.json (and the film with FACTORY_FETCH_FILM=1), then delete the server. Always deletes, also on failure.
#
#   _factory/run.sh <episode-dir> [build.py args, e.g. --only mix,html,render,master,qc]
#
# Run outside the sandbox (Doppler, SSH). Free steps only for now: paid steps (tts, atmee, pika, music) need
# provider keys on the server, which waits for a scoped token. A powered-off Hetzner server is billed in full,
# so "off" = delete; the snapshot is the saved state.
set -euo pipefail

EP="$(cd "$1" && pwd)"; shift
HERE="$(cd "$(dirname "$0")" && pwd)"; ENGINE="$HERE/../_course-test-engine"
SNAPSHOT="${FACTORY_SNAPSHOT:-455325964}"      # factory-base 2026-11-12 (needs a server type with >= 240 GB disk)
# cpx42 = 8 shared cores, EUR 0.11/h: rendered the test clip faster than the dedicated ccx33 at half the price (2026-11-12)
TYPE="${FACTORY_TYPE:-cpx42}"; LOC="${FACTORY_LOCATION:-nbg1}"
SSH_KEY_ID=132519222; FIREWALL_ID=12035511; KEYFILE="$HOME/.ssh/video_factory_ed25519"
A=https://api.hetzner.cloud/v1
T="$(doppler secrets get HCLOUD_TOKEN --plain -p englisch-lehrer -c prd)"
KNOWN="$(mktemp)"; ID=""; T0=$(date +%s)

api() { curl -s -m 60 -H "Authorization: Bearer $T" -H "Content-Type: application/json" "$@"; }
say() { echo "[$(( $(date +%s) - T0 ))s] $*"; }
cleanup() {
  if [ -n "$ID" ]; then api -X DELETE "$A/servers/$ID" >/dev/null && say "server $ID deleted"; fi
  rm -f "$KNOWN"
  say "servers left in project: $(api "$A/servers" | jq '.servers | length')"
}
trap cleanup EXIT

R=$(api -X POST "$A/servers" -d "$(jq -n --arg n "factory-$(date +%m%d-%H%M%S)" --arg t "$TYPE" --arg l "$LOC" \
  --argjson img "$SNAPSHOT" --argjson key "$SSH_KEY_ID" --argjson fw "$FIREWALL_ID" \
  '{name:$n, server_type:$t, image:$img, location:$l, ssh_keys:[$key], firewalls:[{firewall:$fw}], labels:{role:"factory", owner:"claude"}}')")
ID=$(jq -r '.server.id // empty' <<<"$R"); IP=$(jq -r '.server.public_net.ipv4.ip // empty' <<<"$R")
[ -n "$ID" ] || { echo "create failed: $(jq -r '.error.code + " - " + .error.message' <<<"$R")"; exit 1; }
say "server $ID ($TYPE, $LOC) created"

SSHO=(-i "$KEYFILE" -o IdentitiesOnly=yes -o StrictHostKeyChecking=accept-new -o UserKnownHostsFile="$KNOWN" -o ConnectTimeout=8 -o LogLevel=ERROR)
until ssh "${SSHO[@]}" "root@$IP" true 2>/dev/null; do sleep 4; done
say "server reachable"

NAME="$(basename "$EP")"; DEST="/opt/factory/episodes/$NAME"
rsync -a -e "ssh ${SSHO[*]}" --exclude .venv-lyria --exclude __pycache__ --exclude .pytest_cache --exclude .claude "$ENGINE/" "root@$IP:/opt/factory/engine/"
rsync -a --delete -e "ssh ${SSHO[*]}" --exclude renders --exclude .hyperframes --exclude node_modules "$EP/" "root@$IP:$DEST/"
ssh "${SSHO[@]}" "root@$IP" "chown -R factory:factory /opt/factory"
say "engine + episode copied"

ARGS=""; for a in "$@"; do ARGS="$ARGS $(printf '%q' "$a")"; done
set +e
ssh "${SSHO[@]}" "root@$IP" "sudo -u factory -H bash -lc 'cd $DEST && LC_ALL=C.UTF-8 python3 -I /opt/factory/engine/build.py . $ARGS > build.log 2>&1'"
RC=$?
set -e
say "build exit $RC"
[ $RC -eq 0 ] || ssh "${SSHO[@]}" "root@$IP" "tail -20 $DEST/build.log"

OUT="$EP/renders/factory"; mkdir -p "$OUT"
rsync -a -e "ssh ${SSHO[*]}" "root@$IP:$DEST/renders/qc.json" "root@$IP:$DEST/build.log" "$OUT/" 2>/dev/null || true
ssh "${SSHO[@]}" "root@$IP" "cd $DEST/renders && for f in *-final.mp4; do ffprobe -v error -show_entries format=duration,size -of csv=p=0 \$f | sed \"s/^/\$f duration,bytes: /\"; done" || true
if [ "${FACTORY_FETCH_FILM:-0}" = 1 ]; then rsync -a -e "ssh ${SSHO[*]}" "root@$IP:$DEST/renders/*-final.mp4" "$OUT/"; say "film fetched to $OUT"; fi
[ -f "$OUT/qc.json" ] && say "qc failures: $(jq -c .failures "$OUT/qc.json")"
exit $RC
