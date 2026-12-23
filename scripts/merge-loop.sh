#!/bin/bash
# Merge every queued head together, check the result once, push it to the integration branch.
#   merge-loop.sh           one batch
#   merge-loop.sh --loop    a batch whenever something is queued; stops at the first failure
# A failure prints STOP and moves nothing.
set -uo pipefail
. "$(dirname "$0")/lib.sh"
for p in $PROTECTED; do [ "$BRANCH" != "$p" ] || die "STOP: $BRANCH is a protected branch"; done
STOPPED="$FACTORY/merges/STOPPED"
stop() { echo "STOP: $*"; echo "$(date '+%F %T') $*" > "$STOPPED"; }

one_batch() {
  g fetch -q "$REMOTE" || { stop "fetch failed"; return 1; }
  local old cur tree k s merged="" gone="" tested="" D wt h
  old=$(g rev-parse "$REMOTE/$BRANCH") || { stop "no $REMOTE/$BRANCH"; return 1; }; cur=$old
  while read -r k s; do
    [ -n "${k:-}" ] || continue
    if g merge-base --is-ancestor "$s" "$old"; then gone="$gone$k $s"$'\n'; continue; fi
    if [ "$(g rev-parse -q --verify "refs/remotes/$REMOTE/$k")" != "$s" ]; then echo "SKIP $k: its branch moved after QA"; continue; fi
    if g merge-base --is-ancestor "$s" "$cur"; then merged="$merged$k $s"$'\n'; continue; fi
    if ! tree=$(g merge-tree --write-tree "$cur" "$s"); then echo "SKIP $k: conflicts with this batch"; continue; fi
    cur=$(g commit-tree "$tree" -p "$cur" -p "$s" -m "Merge $k into $BRANCH after QA PASS") || { stop "could not make the merge commit"; return 1; }
    merged="$merged$k $s"$'\n'
  done < "$QUEUE"
  if [ -z "$merged" ]; then [ -z "$gone" ] || forget "$gone"; echo "BATCH EMPTY"; return 2; fi
  D="$FACTORY/merges/$(date +%Y%m%d-%H%M%S)-$$"; wt="$D/checkout"; mkdir -p "$D"; printf '%s' "$merged" > "$D/heads"
  echo "== $(date +%T) batch on ${old:0:9}: $(cut -d' ' -f1 "$D/heads" | tr '\n' ' ')"
  g worktree add -q --detach "$wt" "$cur" || { stop "could not make a checkout"; return 1; }
  while read -r k h; do [ "$(g rev-parse "$h^{tree}")" = "$(g rev-parse "$cur^{tree}")" ] && tested=$k; done < "$D/heads"
  step scan "$SCAN_CMD" || return 1
  if [ -n "$tested" ]; then echo "compile and tests skipped: same content as $tested, already tested"
  else step compile "$COMPILE_CMD" || return 1; step check "$CHECK_CMD" || return 1; fi
  # A plain push: it fails by itself when the branch has moved. Never forced.
  g push -q "$REMOTE" "$cur:refs/heads/$BRANCH" 2> "$D/push.log" || { clean; stop "push refused, see $D/push.log"; return 1; }
  g fetch -q "$REMOTE"; g merge-base --is-ancestor "$cur" "$REMOTE/$BRANCH" || { clean; stop "$BRANCH does not contain $cur after the push"; return 1; }
  while read -r k h; do FACTORY_ROLE=merge-loop event MERGED "$k" "$cur" ""; done < "$D/heads"
  forget "$merged$gone"; clean; rm -f "$STOPPED"; echo "$BRANCH is $cur"
}
step() {  # step <name> <command>
  [ -n "$2" ] || return 0
  (cd "$wt" && BASE=$old "$FACTORY/bin/heavy.py" --first -- bash -c "$2") > "$D/$1.log" 2>&1 9>&- && return 0
  clean; stop "$1 failed, see $D/$1.log"; tail -5 "$D/$1.log"; return 1
}
clean() { g worktree remove --force "$wt" 2>/dev/null; }
forget() {  # drop these exact lines; heads added while the batch ran stay
  lock queue
  printf '%s' "$1" > "$QUEUE.done"; grep -vxF -f "$QUEUE.done" "$QUEUE" > "$QUEUE.tmp"; mv "$QUEUE.tmp" "$QUEUE"; rm -f "$QUEUE.done"
  unlock queue
}

lock merge-loop now || die "a merge loop is already running, process $(cat "$FACTORY/locks/merge-loop.pid" 2>/dev/null)"
echo $$ > "$FACTORY/locks/merge-loop.pid"
if [ "${1:-}" = --loop ]; then
  echo "loop started $(date '+%F %T'), pid $$"; rm -f "$STOPPED"
  while true; do
    if [ -s "$QUEUE" ]; then one_batch; [ $? -ne 1 ] || { echo "LOOP STOPPED $(date +%T)"; exit 1; }; fi
    sleep "${MERGE_WAIT:-60}" 9>&-
  done
else one_batch; r=$?; [ $r -ne 1 ]; fi
