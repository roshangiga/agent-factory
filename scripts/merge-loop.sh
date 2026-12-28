#!/bin/bash
# Merge every queued head together, check the result once, push it to the integration branch.
#   merge-loop.sh           one batch
#   merge-loop.sh --loop    a batch whenever something is queued; stops at the first failure
#   merge-loop.sh --start   the same loop, running on its own, so it outlives the session that started it
# A failure prints STOP. Nothing is pushed unless every check passed.
set -uo pipefail
. "$(dirname "$0")/lib.sh"
for p in $PROTECTED; do [ "$BRANCH" != "$p" ] || die "STOP: $BRANCH is a protected branch"; done
[ -n "$CHECK_CMD" ] || die "STOP: CHECK_CMD is empty in factory.env. Put the project's test command there first"
M="$FACTORY/merges"; STOPPED="$M/STOPPED"; SKIPPED="$M/SKIPPED"
stop() { echo "STOP: $*"; echo "$(date '+%F %T') $*" > "$STOPPED"; }
in_branch() { g merge-base --is-ancestor "$1" "$REMOTE/$BRANCH"; }

if [ "${1:-}" = --start ]; then
  touch "$M/loop.log"; before=$(wc -l < "$M/loop.log")
  python3 -c 'import subprocess,sys
subprocess.Popen([sys.argv[1],"--loop"],stdin=subprocess.DEVNULL,stdout=open(sys.argv[2],"a"),stderr=subprocess.STDOUT,start_new_session=True)' "$FACTORY/bin/merge-loop.sh" "$M/loop.log"
  for _ in $(seq 60); do   # it says that it started, or why not
    said=$(tail -n +$((before + 1)) "$M/loop.log" | grep -m1 -E "^loop started|is already running|^STOP"); [ -z "$said" ] || break; sleep 0.5
  done
  echo "${said:-no answer after 30 seconds, see $M/loop.log}"; [[ "$said" == "loop started"* ]]; exit
fi

# Take tickets that are already on the branch out of the queue. Also covers a batch that was cut off after its push.
# Needs the queue lock.
clear_merged() {
  local k h
  while read -r k h; do
    if [ -n "$k" ] && in_branch "$h"; then echo "MERGED $k" >&2; else echo "$k $h"; fi
  done < "$QUEUE" > "$QUEUE.tmp"
  mv "$QUEUE.tmp" "$QUEUE"
}

one_batch() {
  g fetch -q --prune "$REMOTE" || { stop "fetch failed"; return 1; }
  in_branch "$REMOTE/$BRANCH" || { stop "no $REMOTE/$BRANCH"; return 1; }
  local old cur tree k s u D wt h why d
  for d in "$M"/*/; do [ ! -d "${d}checkout" ] || g worktree remove --force "${d}checkout" 2>/dev/null; done   # left by a batch that was cut off
  lock queue; clear_merged; unlock queue
  old=$(g rev-parse "$REMOTE/$BRANCH"); cur=$old
  D="$M/$(date +%Y%m%d-%H%M%S)-$$"; wt="$D/checkout"; mkdir -p "$D"; : > "$D/heads"; : > "$D/skipped"
  while read -r k s; do
    [ -n "${k:-}" ] || continue
    why=""
    if [ "$(g rev-parse -q --verify "refs/remotes/$REMOTE/$k")" != "$s" ]; then why="its branch moved or was deleted after QA"
    else
      u=$(built_on "$k" "$s" "$D/heads" 2>/dev/null); [ -z "$u" ] || why="it is built on $u, which is not in this batch"
    fi
    if [ -z "$why" ] && ! g merge-base --is-ancestor "$s" "$cur"; then
      if tree=$(g merge-tree --write-tree "$cur" "$s"); then
        cur=$(g commit-tree "$tree" -p "$cur" -p "$s" -m "Merge $k into $BRANCH after QA PASS") || { stop "could not make the merge commit"; return 1; }
      else why="it conflicts with this batch"; fi
    fi
    if [ -z "$why" ]; then echo "$k $s" >> "$D/heads"; else echo "$k: $why" >> "$D/skipped"; fi
  done < "$QUEUE"
  # Say it once, not every minute
  cmp -s "$D/skipped" "$SKIPPED" || sed 's/^/SKIP /' "$D/skipped"; mv "$D/skipped" "$SKIPPED"
  if [ ! -s "$D/heads" ]; then rm -f "$D/heads"; rmdir "$D"; [ "${1:-}" = quiet ] || echo "BATCH EMPTY"; return 2; fi
  echo "== $(date +%T) batch on ${old:0:9}: $(cut -d' ' -f1 "$D/heads" | tr '\n' ' ')"
  if [ "$cur" != "$old" ]; then
    g worktree add -q --detach "$wt" "$cur" || { stop "could not make a checkout"; return 1; }
    step scan "$SCAN_CMD" || return 1
    # The first batch of the day runs all tests, to find what the choice in CHECK_CMD missed.
    local full=""; [ -z "${FULL_CHECK_CMD:-}" ] || [ "$(cat "$M/full-checked" 2>/dev/null)" = "$(date +%F)" ] || full=1
    if [ -z "$full" ] && grep -qxF "$(check_id "$(g rev-parse "$cur^{tree}")" "$old")" "$CHECKED" 2>/dev/null; then echo "compile and tests skipped: this exact content already passed them"
    else
      step compile "$COMPILE_CMD" || return 1
      if [ -n "$full" ]; then step full-check "$FULL_CHECK_CMD" || return 1; date +%F > "$M/full-checked"
      else step check "$CHECK_CMD" || return 1; fi
    fi
  fi
  lock queue   # from here to the end the queue cannot change
  while read -r k h; do
    why=""
    if ! grep -qxF "$k $h" "$QUEUE"; then why="was taken out of the queue"
    elif [ "$(live "$k")" != "$h" ]; then why="has a branch that moved"; fi
    [ -z "$why" ] || { unlock queue; clean; echo "AGAIN: $k $why while the batch ran. Nothing was pushed"; return 2; }
  done < "$D/heads"
  if [ "$cur" != "$old" ] && ! g push -q "$REMOTE" "$cur:refs/heads/$BRANCH" 2> "$D/push.log"; then   # never forced: it fails when the branch has moved
    unlock queue; clean; stop "push failed, see $D/push.log. Start it again: it first checks what was already merged"; return 1
  fi
  if ! g fetch -q "$REMOTE" || ! in_branch "$cur"; then unlock queue; clean; stop "pushed, but could not read $BRANCH back. Start it again: it first checks what was already merged"; return 1; fi
  clear_merged; unlock queue; clean; rm -f "$STOPPED"; echo "$BRANCH is $cur"
}
step() {  # step <name> <command>
  [ -n "$2" ] || return 0
  (cd "$wt" && BASE=$old "$FACTORY/bin/heavy.py" --first -- bash -eo pipefail -c "$2") > "$D/$1.log" 2>&1 9>&- && return 0
  clean; stop "$1 failed, see $D/$1.log"; tail -5 "$D/$1.log"; return 1
}
clean() { [ ! -d "$wt" ] || g worktree remove --force "$wt" 2>/dev/null; }

lock merge-loop now || die "a merge loop is already running, process $(cat "$FACTORY/locks/merge-loop.pid" 2>/dev/null)"
echo $$ > "$FACTORY/locks/merge-loop.pid"; rm -f "$SKIPPED"
if [ "${1:-}" = --loop ]; then
  echo "loop started $(date '+%F %T'), pid $$"; rm -f "$STOPPED"
  cleaned=0
  while true; do
    if [ $(($(date +%s) - cleaned)) -ge 3600 ]; then "$FACTORY/bin/cleanup.sh" 9>&- || echo "cleanup failed"; cleaned=$(date +%s); fi
    if [ -s "$QUEUE" ]; then one_batch quiet; [ $? -ne 1 ] || { echo "LOOP STOPPED $(date +%T)"; exit 1; }; fi
    sleep "${MERGE_WAIT:-60}" 9>&-
  done
else one_batch; r=$?; [ $r -ne 1 ]; fi
