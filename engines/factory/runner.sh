#!/usr/bin/env bash
# Runs ON the factory server, detached from the Mac (started by job.sh through systemd-run).
# Builds every chapter in /opt/factory/job/order.txt, joins one film per language, uploads everything through the
# signed links in /run/factory/links.tsv, then deletes this server. Secrets live only in /run/factory (RAM, root-only)
# and reach curl on stdin, never on a command line.
# A second, independent timer (factory-deadline, started first by job.sh) deletes the server at the deadline whatever happens here.
set -uo pipefail
J=/opt/factory/job; R=/run/factory; FILM=/opt/factory/film; LOG=$J/job.log
set -a; . "$R/env"; set +a          # ATMEE_API_KEY PIKA_API_KEY HCLOUD_TOKEN SERVER_ID FILM_NAME FACTORY_KEEP
exec >>"$LOG" 2>&1 </dev/null
STEPS=atmee-intro,atmee-outro,pika,music,mix,html,render,master,qc   # tts + layout were done on the Mac: the Atmee cache is keyed on those wav files
CHAPTER_MAX=3600                    # seconds; a hung chapter must not take the others with it
PUT_MAX=900; PUT_RETRY=3

put() {   # put <name in links.tsv> <file>: upload if both exist; a failed upload is logged, never fatal
  local url; url=$(awk -F'\t' -v n="$1" '$1==n{print $2}' "$R/links.tsv")
  [ -n "$url" ] && [ -f "$2" ] || return 0
  local type=application/octet-stream
  case "$2" in *.mp4) type=video/mp4 ;; *.json) type=application/json ;; *.txt|*.log) type="text/plain; charset=utf-8" ;; esac
  printf 'url = "%s"\n' "$url" | curl -sf -m "$PUT_MAX" --retry "$PUT_RETRY" -o /dev/null -H "Content-Type: $type" -T "$2" -K - || echo "UPLOAD FAILED: $1"
}
put_chapter() {   # every file of this chapter that has an upload link and exists (list made by job_plan.py: paid assets, QC, render)
  awk -F'\t' -v p="$1/" 'index($1,p)==1{print $1}' "$R/links.tsv" | while read -r name; do put "$name" "$FILM/$name"; done
}
status() { echo "$(date -u +%H:%M:%S)Z $*" | tee -a "$J/status.txt"; put status.txt "$J/status.txt"; put job.log "$LOG"; }
finish() {
  PUT_MAX=20; PUT_RETRY=0           # the last two uploads must not hold up the delete
  status "runner ended (exit $1)"
  [ "${FACTORY_KEEP:-0}" = 1 ] && { echo "FACTORY_KEEP=1: server stays until the deadline"; return; }
  "$J/selfdelete.sh"
}
trap 'finish $?' EXIT
trap 'exit 143' TERM INT
as_factory() {
  timeout -k 30 "$CHAPTER_MAX" sudo --preserve-env=ATMEE_API_KEY,PIKA_API_KEY -u factory -H bash -lc "$1" </dev/null; local rc=$?
  if [ $rc -eq 124 ] || [ $rc -eq 137 ]; then echo "time limit hit: clearing what is left of that build"; pkill -KILL -u factory || true; fi
  return $rc
}

status "runner started on server $SERVER_ID, $(wc -l < "$J/order.txt") chapters"
FAILED=""
while read -r ch <&3; do
  d="$FILM/$ch"; status "start $ch"
  if as_factory "cd '$d' && LC_ALL=C.UTF-8 python3 -I /opt/factory/engine/build.py . --only $STEPS"; then status "done $ch"
  else status "FAILED $ch"; FAILED="$FAILED $ch"; fi
  put_chapter "$ch"                 # paid work leaves the box as soon as it exists
  case "$ch" in de/*) twin="$FILM/en/${ch#de/}" ;; *) twin="$FILM/de/${ch#en/}" ;; esac
  if [ -f "$d/assets/pika-scene.mp4" ] && [ -d "$twin/assets" ] && [ ! -f "$twin/assets/pika-scene.mp4" ]; then
    as_factory "cp -p '$d/assets/pika-scene.mp4' '$d/assets/pika-job.json' '$twin/assets/'"   # one scene serves both languages
  fi
done 3< "$J/order.txt"

for lang in de en; do
  chapters=$(ls -d "$FILM/$lang"/ch* 2>/dev/null | sort -V | tr '\n' ' ')
  [ -n "$chapters" ] || continue
  out="$FILM/out/$FILM_NAME-$lang"
  if as_factory "mkdir -p '$FILM/out' && python3 -I $J/film_join.py '$out.mp4' $chapters"; then status "film $lang joined, QC clean"
  else status "film $lang FAILED or QC not clean"; fi
  put "$FILM_NAME-$lang.mp4" "$out.mp4"; put "$FILM_NAME-$lang.qc.json" "$out.qc.json"
done
status "ALL DONE. Failed chapters:${FAILED:- none}"
