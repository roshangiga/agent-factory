#!/bin/bash
# The merge queue.
#   queue.sh add <KEY> <full sha>    refuses unless it passed QA, is on the remote and conflicts with nothing
#   queue.sh drop <KEY>
#   queue.sh list
set -euo pipefail
. "$(dirname "$0")/lib.sh"
case "${1:-}" in
add)
  k=${2:-}; s=${3:-}
  is_key "$k" || die "need a ticket key such as $KEY-12"; is_sha "$s" || die "need the full 40-character commit"
  v=$(awk -F'\t' -v k="$k" -v s="$s" '$2==k && $4==s && ($3=="PASS"||$3=="FAIL") {v=$3} END {print v}' "$EVENTS")
  [ "$v" = PASS ] || die "REFUSED $k: the last verdict for this commit is ${v:-missing}, not PASS"
  lock queue
  g fetch -q "$REMOTE"
  r=$(g rev-parse -q --verify "refs/remotes/$REMOTE/$k" || true)
  [ "$r" = "$s" ] || die "REFUSED $k: $REMOTE/$k is at ${r:-nothing}, not at this commit"
  ! g merge-base --is-ancestor "$s" "$REMOTE/$BRANCH" || die "REFUSED $k: already in $BRANCH"
  g merge-tree --write-tree "$REMOTE/$BRANCH" "$s" >/dev/null || die "REFUSED $k: conflicts with $BRANCH"
  while read -r qk qs; do
    [ -n "$qk" ] && [ "$qk" != "$k" ] || continue
    g merge-tree --write-tree "$qs" "$s" >/dev/null || die "REFUSED $k: conflicts with $qk, which is queued. Resync after it merges"
  done < "$QUEUE"
  { awk -v k="$k" '$1!=k' "$QUEUE"; echo "$k $s"; } > "$QUEUE.tmp"; mv "$QUEUE.tmp" "$QUEUE"
  event QUEUED "$k" "$s" ""; echo "QUEUED $k";;
drop)
  is_key "${2:-}" || die "need a ticket key"; lock queue
  awk -v k="$2" '$1!=k' "$QUEUE" > "$QUEUE.tmp"; mv "$QUEUE.tmp" "$QUEUE"; echo "dropped $2";;
list) cat "$QUEUE";;
*) sed -n 3,5p "$0" >&2; exit 2;;
esac
