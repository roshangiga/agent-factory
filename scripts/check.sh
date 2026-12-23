#!/bin/bash
# Run the project's compile and test commands on the commit in this checkout, and record that they passed.
#   check.sh <KEY>      run it in your slot, with everything committed
# The merge loop skips its own compile and tests only for content recorded here.
set -euo pipefail
. "$(dirname "$0")/lib.sh"
is_key "${1:-}" || die "need a ticket key such as $KEY-12"
[ -n "$CHECK_CMD" ] || die "CHECK_CMD is empty in factory.env"
cd "$(git rev-parse --show-toplevel)"
[ "$(cd "$(git rev-parse --git-common-dir)" && pwd -P)" = "$(cd "$(g rev-parse --absolute-git-dir)" && pwd -P)" ] || die "this is not a checkout of $REPO"
[ -z "$(git status --porcelain)" ] || die "commit everything first, so that what is tested is what gets merged"
g fetch -q "$REMOTE"; h=$(git rev-parse HEAD); b=$(git merge-base HEAD "$REMOTE/$BRANCH")
L="$FACTORY/proof/$1"; mkdir -p "$L"
run() { [ -z "$2" ] || BASE=$b "$FACTORY/bin/heavy.py" -- bash -eo pipefail -c "$2" > "$L/$1.log" 2>&1 || { tail -15 "$L/$1.log"; die "FAILED $1, see $L/$1.log"; }; }
run compile "$COMPILE_CMD"; run check "$CHECK_CMD"
[ "$(git rev-parse HEAD)" = "$h" ] && git diff --quiet HEAD || die "the checkout changed while the checks ran: run them again"
check_id "$(git rev-parse "$h^{tree}")" "$b" >> "$CHECKED"; echo >> "$CHECKED"
echo "PASSED $h. Logs: $L"
