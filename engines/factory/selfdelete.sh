#!/usr/bin/env bash
# Deletes the factory server this script runs on (a powered-off Hetzner server is billed in full, so "off" = delete).
# Called by runner.sh when it ends and by the independent factory-deadline timer.
# The token goes to curl on stdin, never on a command line.
set -u
. /run/factory/env
[ -n "${SERVER_ID:-}" ] && [ -n "${HCLOUD_TOKEN:-}" ] || { echo "selfdelete: no server id or token in /run/factory/env"; exit 1; }
for try in 1 2 3 4 5 6 7 8; do
  code=$(printf 'header = "Authorization: Bearer %s"\n' "$HCLOUD_TOKEN" |
         curl -s -m 60 -o /dev/null -w '%{http_code}' -X DELETE -K - "https://api.hetzner.cloud/v1/servers/$SERVER_ID")
  echo "$(date -u +%H:%M:%S)Z selfdelete try $try: HTTP $code"
  case "$code" in 2*|404) exit 0 ;; esac
  sleep 20
done
exit 1
