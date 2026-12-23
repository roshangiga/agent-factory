#!/bin/bash
# Create a factory folder. Never overwrites a file that is already there.
#   factory-init.sh --dir <folder> --key <PLANE KEY> --repo <repo path> --branch <integration branch>
set -euo pipefail
dir= key= repo= branch=
while [ $# -gt 0 ]; do case "$1" in
  --dir) dir=$2; shift 2;; --key) key=$2; shift 2;; --repo) repo=$2; shift 2;; --branch) branch=$2; shift 2;;
  *) sed -n 2,3p "$0" >&2; exit 2;; esac; done
[ -n "$dir" ] && [ -n "$key" ] && [ -n "$repo" ] && [ -n "$branch" ] || { sed -n 2,3p "$0" >&2; exit 2; }
git -C "$repo" rev-parse --git-dir >/dev/null || { echo "not a git repo: $repo" >&2; exit 1; }
v=$(git --version | awk '{print $3}'); case "$v" in 1.*|2.[0-9].*|2.[12][0-9].*|2.3[0-7].*) echo "git 2.38 or later is needed, this is $v" >&2; exit 1;; esac
case "$branch" in main|master|production) echo "pick an integration branch, not $branch" >&2; exit 1;; esac
here="$(cd "$(dirname "$0")" && pwd)"; repo="$(cd "$repo" && pwd)"
mkdir -p "$dir/bin"; dir="$(cd "$dir" && pwd)"; mkdir -p "$dir/merges" "$dir/locks" "$dir/proof"
for f in "$here"/*; do n=$(basename "$f"); [ "$n" = factory-init.sh ] || [ ! -f "$f" ] || { cp "$f" "$dir/bin/$n"; chmod +x "$dir/bin/$n"; }; done
for f in "$here"/../assets/*; do n=$(basename "$f")
  if [ -e "$dir/$n" ]; then echo "kept $n"; continue; fi
  KEY="$key" REPO="$repo" BRANCH="$branch" FDIR="$dir" SKILL="$(cd "$here/.." && pwd)" python3 - "$f" "$dir/$n" <<'P'
import os, sys
s = open(sys.argv[1]).read()
for k, v in (("KEY", "KEY"), ("REPO", "REPO"), ("BRANCH", "BRANCH"), ("FACTORY", "FDIR"), ("SKILL", "SKILL")): s = s.replace("{{%s}}" % k, os.environ[v])
open(sys.argv[2], "w").write(s)
P
  echo "made $n"
done
echo "factory ready in $dir. Next: fill in $dir/factory.env"
