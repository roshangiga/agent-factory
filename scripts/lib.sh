# Shared by the factory scripts. Source it; do not run it.
FACTORY="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
[ -f "$FACTORY/factory.env" ] || { echo "no factory.env in $FACTORY" >&2; exit 2; }
. "$FACTORY/factory.env"
EVENTS="$FACTORY/events.tsv"; QUEUE="$FACTORY/merges/queue.txt"
mkdir -p "$FACTORY/merges" "$FACTORY/locks" "$FACTORY/proof"; touch "$EVENTS" "$QUEUE"
die() { echo "$*" >&2; exit 1; }
g() { git -C "$REPO" "$@"; }
is_sha() { [[ "$1" =~ ^[0-9a-f]{40}$ ]]; }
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
    "${FACTORY_ROLE:-$(whoami)}" "$(printf '%s' "${4:-}" | tr '\t\n' '  ')" >> "$EVENTS"
}
