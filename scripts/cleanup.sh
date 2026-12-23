#!/bin/bash
# Clear what a factory leaves behind. The merge loop runs this every hour; you can also run it yourself.
#   cleanup.sh             clean up and say what was removed
#   cleanup.sh --dry-run   only say it
# It never removes a checkout from the pool, unmerged work, or anything of another project.
set -uo pipefail
. "$(dirname "$0")/lib.sh"
BUILD_DIRS=${BUILD_DIRS:-}; CLEAN_CMD=${CLEAN_CMD:-}
dry=""; [ "${1:-}" = --dry-run ] && dry=1
do_it() { echo "$1"; shift; [ -n "$dry" ] || "$@"; }
used() { df -P "$FACTORY" | awk 'NR==2 {print $5+0}'; }

# 1. Merged ticket branches. A branch without its own commits yet is not merged but new, so it stays.
g fetch -q --prune "$REMOTE" || die "fetch failed"
line=$(g rev-list --first-parent "$REMOTE/$BRANCH")
merged() { g merge-base --is-ancestor "$1" "$REMOTE/$BRANCH" && ! grep -qx "$(g rev-parse "$1")" <<< "$line"; }
here=" $(g worktree list --porcelain | sed -n 's|^branch refs/heads/||p' | tr '\n' ' ')"
for b in $(g for-each-ref --format='%(refname:short)' refs/heads); do
  is_key "$b" && merged "refs/heads/$b" && [[ "$here" != *" $b "* ]] && do_it "merged branch $b" g branch -q -D "$b"
done
for r in $(g for-each-ref --format='%(refname)' "refs/remotes/$REMOTE"); do
  b=${r#"refs/remotes/$REMOTE/"}; is_key "$b" && merged "$r" && do_it "merged branch $b on $REMOTE" g push -q "$REMOTE" --delete "$b"
done

# 2. Logs of merges older than two weeks.
while read -r d; do do_it "old merge log $d" rm -rf -- "$d"; done < <(find "$FACTORY/merges" -mindepth 1 -maxdepth 1 -type d -mtime +14)

# 3. When the disk is nearly full: the build output (BUILD_DIRS) in checkouts that nobody is using. The checkout stays.
if [ -n "$BUILD_DIRS" ] && [ "$(used)" -ge "${CLEAN_AT:-90}" ] && command -v treehouse >/dev/null; then
  while read -r p; do
    p=${p/#\~/$HOME}
    for t in $BUILD_DIRS; do [ ! -d "$p/$t" ] || do_it "build output $p/$t" rm -rf -- "${p:?}/$t"; done
  done < <(cd "$REPO" && treehouse status 2>/dev/null | awk '$2=="available" {print $3}')
fi

# 4. What this project leaves behind itself, such as test containers.
[ -z "$CLEAN_CMD" ] || do_it "running CLEAN_CMD" bash -eo pipefail -c "$CLEAN_CMD"
[ "$(used)" -lt "${CLEAN_AT:-90}" ] || echo "the disk is still $(used) % full"
