#!/bin/bash
# The merge queue. Being in it means QA approved exactly this commit.
#   queue.sh add <KEY> <full sha>    refuses unless it is on the remote and conflicts with nothing
#   queue.sh add <KEY> <full sha> <PART>...    a combined branch, with the tickets in it. Queue it or its parts, never both
#   queue.sh drop <KEY>              takes it out again, with every ticket built on it
#   queue.sh list
set -euo pipefail
. "$(dirname "$0")/lib.sh"
case "${1:-}" in
add)
  k=${2:-}; s=${3:-}; parts=("${@:4}")
  is_key "$k" || die "need a ticket key such as $KEY-12"; is_sha "$s" || die "need the full 40-character commit"
  lock queue
  g fetch -q "$REMOTE"; r=$(live "$k")
  [ "$r" = "$s" ] || die "REFUSED $k: $REMOTE/$k is at ${r:-nothing}, not at this commit"
  ! g merge-base --is-ancestor "$s" "$REMOTE/$BRANCH" || die "REFUSED $k: already in $BRANCH"
  g merge-tree --write-tree "$REMOTE/$BRANCH" "$s" >/dev/null || die "REFUSED $k: conflicts with $BRANCH"
  while read -r qk qs; do
    ! grep -qF "$qs $k " "$PARTS" || die "REFUSED $k: it is a part of $qk, which is queued. Queue one or the other"
  done < "$QUEUE"
  for p in ${parts[@]+"${parts[@]}"}; do
    is_key "$p" && [ "$p" != "$k" ] || die "$p is not a part of $k"
    ! grep -q "^$p " "$QUEUE" || die "REFUSED $k: its part $p is queued on its own. Drop $p first, or queue only the parts"
    ps=$(live "$p"); [ -n "$ps" ] && g merge-base --is-ancestor "$ps" "$s" || die "REFUSED $k: it does not hold $p as its branch is now"
    grep -qxF "$s $p $ps" "$PARTS" || echo "$s $p $ps" >> "$PARTS"
  done
  u=$(built_on "$k" "$s" "$QUEUE")
  [ -z "$u" ] || die "REFUSED $k: it is built on $u, which is not in the queue. $u must pass QA and be queued first. If this is a combined branch, name its parts: queue.sh add $k <sha> $u ..."
  while read -r qk qs; do
    [ -n "$qk" ] && [ "$qk" != "$k" ] || continue
    g merge-tree --write-tree "$qs" "$s" >/dev/null || die "REFUSED $k: conflicts with $qk, which is queued. Update the branch after $qk is merged"
  done < "$QUEUE"
  { awk -v k="$k" '$1!=k' "$QUEUE"; echo "$k $s"; } > "$QUEUE.tmp"; mv "$QUEUE.tmp" "$QUEUE"
  echo "QUEUED $k";;
drop)
  is_key "${2:-}" || die "need a ticket key"; lock queue
  h=$(awk -v k="$2" '$1==k {print $2}' "$QUEUE"); [ -n "$h" ] || die "$2 is not queued"
  while read -r qk qs; do
    if [ "$qk" = "$2" ]; then echo "dropped $qk" >&2
    elif g merge-base --is-ancestor "$h" "$qs"; then echo "dropped $qk too: it is built on $2" >&2
    else echo "$qk $qs"; fi
  done < "$QUEUE" > "$QUEUE.tmp"
  mv "$QUEUE.tmp" "$QUEUE";;
list) cat "$QUEUE";;
*) sed -n 3,6p "$0" >&2; exit 2;;
esac
