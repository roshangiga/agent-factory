#!/bin/bash
# The merge queue.
#   queue.sh add <KEY> <full sha>    refuses unless it passed QA, is on the remote and conflicts with nothing
#   queue.sh drop <KEY> "<why>"      takes it out and records a FAIL, so it cannot come back unchanged
#   queue.sh list
set -euo pipefail
. "$(dirname "$0")/lib.sh"
case "${1:-}" in
add)
  k=${2:-}; s=${3:-}
  is_key "$k" || die "need a ticket key such as $KEY-12"; is_sha "$s" || die "need the full 40-character commit"
  lock queue
  v=$(verdict "$k" "$s"); [ "$v" = PASS ] || die "REFUSED $k: the last verdict for this commit is ${v:-missing}, not PASS"
  g fetch -q "$REMOTE"; r=$(live "$k")
  [ "$r" = "$s" ] || die "REFUSED $k: $REMOTE/$k is at ${r:-nothing}, not at this commit"
  ! g merge-base --is-ancestor "$s" "$REMOTE/$BRANCH" || die "REFUSED $k: already in $BRANCH"
  g merge-tree --write-tree "$REMOTE/$BRANCH" "$s" >/dev/null || die "REFUSED $k: conflicts with $BRANCH"
  while read -r uk us; do
    [ -n "$uk" ] || continue
    grep -qxF "$uk $us" "$QUEUE" || die "REFUSED $k: it is built on $uk, which is not queued. Queue $uk first; it needs its own PASS"
  done <<< "$(underneath "$k" "$s")"
  while read -r qk qs; do
    [ -n "$qk" ] && [ "$qk" != "$k" ] || continue
    g merge-tree --write-tree "$qs" "$s" >/dev/null || die "REFUSED $k: conflicts with $qk, which is queued. Resync after it merges"
  done < "$QUEUE"
  { awk -v k="$k" '$1!=k' "$QUEUE"; echo "$k $s"; } > "$QUEUE.tmp"; mv "$QUEUE.tmp" "$QUEUE"
  event QUEUED "$k" "$s" ""; echo "QUEUED $k";;
drop)
  is_key "${2:-}" || die "need a ticket key"; [ -n "${3:-}" ] || die "say why"; lock queue
  s=$(awk -v k="$2" '$1==k {print $2}' "$QUEUE"); [ -n "$s" ] || die "$2 is not queued"
  event FAIL "$2" "$s" "Taken out of the merge queue: $3"
  awk -v k="$2" '$1!=k' "$QUEUE" > "$QUEUE.tmp"; mv "$QUEUE.tmp" "$QUEUE"; echo "dropped $2";;
list) cat "$QUEUE";;
*) sed -n 3,5p "$0" >&2; exit 2;;
esac
