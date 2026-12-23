#!/bin/bash
# Checkouts from the treehouse pool (https://github.com/kunchenguid/treehouse).
#   pool.sh take <role> -b <new branch>     new branch, cut from the integration branch
#   pool.sh take <role> <branch or sha>     existing branch, or a commit (detached)
#   pool.sh give <role> <path>              refuses when it is not yours, or work would be lost
#   pool.sh status
# take prints the path, and nothing else, on stdout.
set -euo pipefail
. "$(dirname "$0")/lib.sh"
command -v treehouse >/dev/null || die "treehouse is not installed: https://github.com/kunchenguid/treehouse"
cd "$REPO"
case "${1:-}" in
take)
  role=${2:?role}; is_role "$role" || die "use your own name, such as W1, with no ticket in it"; [ $# -ge 3 ] || die "give -b <new branch>, a branch or a commit"
  g fetch -q "$REMOTE"
  if [ "$3" = -b ]; then
    b=${4:?branch name}
    ! g show-ref -q --verify "refs/heads/$b" || die "branch $b exists: pool.sh take $role $b"
    ! g show-ref -q --verify "refs/remotes/$REMOTE/$b" || die "branch $b exists on $REMOTE: pool.sh take $role $b"
    p=$(treehouse get --lease --lease-holder "$role" --base "$BRANCH")
    git -C "$p" switch -q --no-track -c "$b" "$REMOTE/$BRANCH" || { treehouse return "$p" </dev/null >&2; exit 1; }
  else
    ref=$3; p=$(treehouse get --lease --lease-holder "$role" --base "$BRANCH")
    if g show-ref -q --verify "refs/heads/$ref"; then c="switch -q $ref"
    elif g show-ref -q --verify "refs/remotes/$REMOTE/$ref"; then c="switch -q --track $REMOTE/$ref"
    else c="checkout -q --detach $ref"; fi
    git -C "$p" $c || { treehouse return "$p" </dev/null >&2; exit 1; }
  fi
  echo "$p";;
give)
  role=${2:?role}; p=${3:?path}
  [ -z "$(git -C "$p" status --porcelain)" ] || die "$p has uncommitted files: commit them first"
  h=$(git -C "$p" rev-parse HEAD)
  [ -n "$(git -C "$p" for-each-ref --contains "$h" --format='%(refname)' refs/heads refs/remotes)" ] || die "the work in $p is not on a branch yet: run 'git switch -c <name>' there first"
  cd /; treehouse return --if-lease-holder "$role" "$p" </dev/null;;
status) treehouse status;;
*) sed -n 3,7p "$0" >&2; exit 2;;
esac
