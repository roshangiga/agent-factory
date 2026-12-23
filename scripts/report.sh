#!/bin/bash
# The one way to report. Each run adds a line to events.tsv; the tracker copies the lines to Plane.
#   report.sh START|BLOCKED <KEY> ["<note>"]
#   report.sh READY|PASS|FAIL <KEY> <full sha> "<note>"
#   report.sh new                 lines not yet in Plane, numbered
#   report.sh copied <number>     everything up to that line is in Plane
# Put your name in front: FACTORY_ROLE=W1 report.sh ...  Names: W1, W2, QA1, QA2, PERF, TRACKER, COORD.
set -euo pipefail
. "$(dirname "$0")/lib.sh"
C="$FACTORY/plane-copied"
case "${1:-}" in START|BLOCKED|READY|PASS|FAIL) is_role "${FACTORY_ROLE:-}" || die "say who you are: FACTORY_ROLE=W1 $(basename "$0") $1 ... (W1, QA1, PERF, TRACKER or COORD; no ticket in the name)";; esac
case "${1:-}" in
START|BLOCKED)
  is_key "${2:-}" || die "need a ticket key such as $KEY-12"
  [ "$1" = START ] || [ -n "${3:-}" ] || die "say what blocks it"
  event "$1" "$2" - "${3:-}"; echo "$1 $2 recorded";;
READY|PASS|FAIL)
  is_key "${2:-}" || die "need a ticket key such as $KEY-12"
  is_sha "${3:-}" || die "need the full 40-character commit"
  g cat-file -e "$3^{commit}" 2>/dev/null || { g fetch -q "$REMOTE"; g cat-file -e "$3^{commit}" 2>/dev/null; } || die "unknown commit $3: push it first"
  [ -n "${4:-}" ] || die "add a note: what it does, or what you found"
  lock queue   # so a verdict cannot change while a merge is being pushed
  event "$1" "$2" "$3" "$4"; echo "$1 $2 recorded";;
new) n=$(cat "$C" 2>/dev/null || echo 0); awk -v n="$n" 'NR>n {print NR "\t" $0}' "$EVENTS";;
copied)
  [[ "${2:-}" =~ ^[0-9]+$ ]] && [ "$2" -le "$(awk 'END{print NR}' "$EVENTS")" ] || die "need the last line number that is in Plane"
  echo "$2" > "$C";;
*) sed -n 3,7p "$0" >&2; exit 2;;
esac
