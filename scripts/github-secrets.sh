#!/usr/bin/env bash
# Copies the studio's keys from the Mac into this repo's GitHub Actions secrets, once (run again to refresh them).
# Tomas runs it himself on the Mac:   bash ~/apps/video-studio/scripts/github-secrets.sh
# No value is ever printed: each one goes from its source straight into `gh secret set` on stdin.
# Prints only the names it set, and the names it could not find.
#
# Based on englisch-music scripts/github-film-secrets.sh, which set the film runner's secrets the same way.
# Sources, first hit wins:
#   Doppler englisch-lehrer/prd, then ~/apps/video-generator/.env.local (with the other names the old tools used)
#   ~/.modal.toml (active profile) for MODAL_TOKEN_ID and MODAL_TOKEN_SECRET
# HCLOUD_TOKEN is left out on purpose: GitHub runners render on their own; add it only when a workflow rents a server.
set -euo pipefail
REPO="${REPO:-tomasbusse/video-studio}"
ENVLOCAL="$HOME/apps/video-generator/.env.local"
set_ok=(); missing=()

put() {   # put NAME < <(source)   (value on stdin; process substitution keeps put in this shell, so the lists add up)
  local name="$1" value
  value="$(cat)"
  if [ -z "$value" ]; then missing+=("$name"); return; fi
  printf '%s' "$value" | gh secret set "$name" -R "$REPO" >/dev/null
  set_ok+=("$name")
}

from_doppler() { doppler secrets get "$1" --plain -p englisch-lehrer -c prd 2>/dev/null || true; }
from_envlocal() {   # first of the given names found in .env.local
  local n v
  for n in "$@"; do
    v="$(grep -E "^${n}=" "$ENVLOCAL" 2>/dev/null | head -1 | cut -d= -f2- | sed -e 's/^["'"'"']//' -e 's/["'"'"']$//' || true)"
    if [ -n "$v" ]; then printf '%s' "$v"; return; fi
  done
}
first_of() {   # first_of NAME [OTHER NAMES IN .env.local...]
  local v
  v="$(from_doppler "$1")"
  [ -n "$v" ] || v="$(from_envlocal "$@")"
  printf '%s' "$v"
}
from_modal() {   # token_id or token_secret of the active profile in ~/.modal.toml
  python3 - "$1" <<'PY' 2>/dev/null || true
import sys, tomllib, pathlib
cfg = tomllib.loads((pathlib.Path.home() / ".modal.toml").read_text())
prof = next((p for p in cfg.values() if isinstance(p, dict) and p.get("active")), None) or next(iter(cfg.values()))
sys.stdout.write(prof.get(sys.argv[1], ""))
PY
}

for n in R2_ACCOUNT_ID R2_ACCESS_KEY_ID R2_SECRET_ACCESS_KEY PIKA_API_KEY ATMEE_API_KEY WAVESPEED_API_KEY FAL_KEY OPENAI_API_KEY; do
  put "$n" < <(first_of "$n")
done
put GEMINI_API_KEY < <(first_of GEMINI_API_KEY GOOGLE_GENERATIVE_AI_API_KEY GOOGLE_API_KEY)
put MODAL_TOKEN_ID < <(from_modal token_id)
put MODAL_TOKEN_SECRET < <(from_modal token_secret)

echo "set in $REPO: ${set_ok[*]:-none}"
[ ${#missing[@]} -eq 0 ] || echo "NOT FOUND (not set): ${missing[*]}"
