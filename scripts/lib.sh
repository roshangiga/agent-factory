# Shared by the factory scripts. Source it; do not run it.
FACTORY="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
[ -f "$FACTORY/factory.env" ] || { echo "no factory.env in $FACTORY" >&2; exit 2; }
. "$FACTORY/factory.env"
QUEUE="$FACTORY/merges/queue.txt"
PARTS="$FACTORY/merges/parts.txt"   # what combined branches hold: "<sha of the combined branch> <KEY> <sha>"
mkdir -p "$FACTORY/merges" "$FACTORY/locks" "$FACTORY/proof"; touch "$QUEUE" "$PARTS"
die() { echo "$*" >&2; exit 1; }
g() { git -C "$REPO" "$@"; }
is_sha() { [[ "$1" =~ ^[0-9a-f]{40}$ ]]; }
# Any role name is fine, as long as there is no ticket in it.
is_role() { [[ "$1" =~ ^[A-Za-z][A-Za-z0-9_-]*$ ]] && [[ "$1" != *"$KEY-"[0-9]* ]]; }
is_key() { [[ "$1" =~ ^[A-Za-z][A-Za-z0-9]*-[0-9]+[a-z]?$ ]]; }

# lock <name> [now] / unlock <name>. The system frees it when the script ends, however it ends.
# "now" gives up at once instead of waiting. The merge loop has its own handle, so it can also hold the queue lock.
lock() {
  local fd=8; [ "$1" = merge-loop ] && fd=9
  eval "exec $fd>\"\$FACTORY/locks/$1.lock\""
  python3 -c 'import fcntl,sys
try: fcntl.flock(int(sys.argv[1]), fcntl.LOCK_EX | (fcntl.LOCK_NB if sys.argv[2:] else 0))
except BlockingIOError: sys.exit(1)' "$fd" ${2:+"$2"}
}
unlock() { if [ "$1" = merge-loop ]; then exec 9>&-; else exec 8>&-; fi; }

# live <KEY>: the commit its branch is at on the remote right now, or nothing
live() { g ls-remote "$REMOTE" "refs/heads/$1" | cut -f1; }

# built_on <KEY> <sha> <file>: the first other ticket whose branch is inside this commit and not merged yet, unless it
# is part of one of the approved heads in <file> ("<KEY> <sha>" lines), or QA named it as a part of this combined commit.
# Nothing when all is well.
# Tickets that share only a part of their unmerged work are named on stderr: only a person or agent can judge those.
built_on() {
  local ref k t mb qk qs ok
  while read -r t ref; do
    k=${ref#"$REMOTE/"}; [ "$k" != "$1" ] && is_key "$k" || continue
    mb=$(g merge-base "$t" "$2") || continue
    [ "$mb" != "$2" ] && ! g merge-base --is-ancestor "$mb" "$REMOTE/$BRANCH" || continue
    [ "$mb" = "$t" ] || { echo "NOTE $1: it shares unmerged work with $k, which has changed since. Check that this is fine" >&2; continue; }
    ok=""; ! grep -qxF "$2 $k $t" "$PARTS" || continue
    while read -r qk qs; do
      [ -n "$qk" ] && [ "$qk" != "$1" ] && g merge-base --is-ancestor "$t" "$qs" && { ok=1; break; }
    done < "$3"
    [ -n "$ok" ] || { echo "$k"; return 0; }
  done < <(g for-each-ref --format='%(objectname) %(refname:short)' "refs/remotes/$REMOTE/")
}

# The checks a commit has really passed: content, the commit it was compared with, and the exact commands.
CHECKED="$FACTORY/checked.tsv"
check_id() { printf '%s\t%s\t%s' "$1" "$2" "$(printf '%s\n%s' "$COMPILE_CMD" "$CHECK_CMD" | git hash-object --stdin)"; }
