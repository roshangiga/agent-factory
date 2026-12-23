# Shared by the factory scripts. Source it; do not run it.
FACTORY="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
[ -f "$FACTORY/factory.env" ] || { echo "no factory.env in $FACTORY" >&2; exit 2; }
. "$FACTORY/factory.env"
EVENTS="$FACTORY/events.tsv"; QUEUE="$FACTORY/merges/queue.txt"
mkdir -p "$FACTORY/merges" "$FACTORY/locks" "$FACTORY/proof"; touch "$EVENTS" "$QUEUE"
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

# event <EVENT> <KEY> <sha or -> <note>
event() {
  printf '%s\t%s\t%s\t%s\t%s\t%s\n' "$(date +%Y-%m-%dT%H:%M:%S%z)" "$2" "$1" "$3" \
    "${FACTORY_ROLE:-?}" "$(printf '%s' "${4:-}" | LC_ALL=C tr '\000-\037\177' ' ')" >> "$EVENTS"
}

# verdict <KEY> <sha>: the last PASS or FAIL for that exact commit, or nothing
verdict() { awk -F'\t' -v k="$1" -v s="$2" '$2==k && $4==s && ($3=="PASS"||$3=="FAIL") {v=$3} END {print v}' "$EVENTS"; }

# live <KEY>: the commit its branch is at on the remote right now, or nothing
live() { g ls-remote "$REMOTE" "refs/heads/$1" | cut -f1; }

# underneath <KEY> <sha>: other tickets whose commits are inside this one and not yet merged, as "<KEY> <sha>".
# For each ticket it is the last commit it reported that is really in there.
underneath() {
  local k s
  awk -F'\t' -v me="$1" '$2!=me && ($3=="READY"||$3=="PASS"||$3=="FAIL") {print $2, $4}' "$EVENTS" | while read -r k s; do
    [ "$s" != "$2" ] && g merge-base --is-ancestor "$s" "$2" 2>/dev/null &&
      ! g merge-base --is-ancestor "$s" "$REMOTE/$BRANCH" && echo "$k $s"
  done | awk '{last[$1]=$2} END {for (k in last) print k, last[k]}'
}

# The checks a commit has really passed: content, the commit it was compared with, and the exact commands.
CHECKED="$FACTORY/checked.tsv"
check_id() { printf '%s\t%s\t%s' "$1" "$2" "$(printf '%s\n%s' "$COMPILE_CMD" "$CHECK_CMD" | git hash-object --stdin)"; }
