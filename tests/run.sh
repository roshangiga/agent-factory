#!/bin/bash
# Runs every script against a throwaway repo. Touches nothing outside its own temporary folder.
#   run.sh            all groups, side by side
#   run.sh <group>    setup, merge, loop, heavy or pool
if [ $# -eq 0 ]; then
  d=$(mktemp -d); rc=0; for x in setup merge loop heavy pool; do bash "$0" $x > "$d/$x" 2>&1 & eval "p_$x=$!"; done
  for x in setup merge loop heavy pool; do eval "wait \$p_$x" || rc=1; echo "== $x"; cat "$d/$x"; done
  rm -rf "$d"; [ $rc -eq 0 ] && echo "ALL PASSED"; exit $rc
fi
G=$1
set -u   # no pipefail: health.py answers 1 when it finds something
S="$(cd "$(dirname "$0")/../scripts" && pwd)"
T="$(mktemp -d)"; T="$(cd "$T" && pwd -P)"; L=""
trap '[ -z "$L" ] || kill "$L" 2>/dev/null; rm -rf "$T"' EXIT
export GIT_AUTHOR_NAME=t GIT_AUTHOR_EMAIL=t@t GIT_COMMITTER_NAME=t GIT_COMMITTER_EMAIL=t@t GIT_CONFIG_GLOBAL=/dev/null
n=0 bad=0
ok() { n=$((n+1)); if eval "$2" >/dev/null; then echo "ok   $1"; else echo "FAIL $1"; bad=$((bad+1)); fi; }
no() { ok "$1" "! { $2; }"; }

git init -q --bare "$T/remote.git"; git init -q -b develop "$T/shop"; cd "$T/shop"
printf 'a\nb\nc\nd\ne\n' > f; git add .; git commit -qm base; git remote add origin "$T/remote.git"; git push -q origin develop
branch() { git switch -q -c "$1" "${3:-origin/develop}"; eval "$2"; git add -A; git commit -qm "$1"; git push -q origin "$1"; git rev-parse HEAD; }

bash "$S/factory-init.sh" --dir "$T/fac" --key SHOP --repo "$T/shop" --branch develop >/dev/null
B="$T/fac/bin"; E="$T/fac/factory.env"
set_env() { python3 - "$E" "$1" "$2" <<'P'
import re, sys
p, k, v = sys.argv[1:]; s = open(p).read(); s = re.sub(r"(?m)^%s=.*$" % k, lambda _: "%s=%s" % (k, v), s); open(p, "w").write(s)
P
}
set_env HEAVY_MIN_FREE_GB 0
pass() { "$B/report.sh" PASS "$1" "$2" fine >/dev/null; "$B/queue.sh" add "$1" "$2" >/dev/null; }

if [ $G = setup ]; then
no "init refuses a protected branch" "bash $S/factory-init.sh --dir $T/x --key SHOP --repo $T/shop --branch main >/dev/null 2>&1"
ok "init makes the folder" "[ -x $B/heavy.py ] && [ -f $T/fac/RULES.md ] && [ -f $T/fac/BRIEFS.md ]"
ok "templates are filled in" "! grep -rq '{{' $T/fac --include='*.md' --include=factory.env"
echo keep >> "$T/fac/RULES.md"; bash "$S/factory-init.sh" --dir "$T/fac" --key SHOP --repo "$T/shop" --branch develop >/dev/null
ok "running init again keeps edits" "tail -1 $T/fac/RULES.md | grep -c keep"
# claim
"$B/claim.sh" migration --last 41
for i in 1 2 3 4 5 6 7 8 9; do "$B/claim.sh" migration SHOP-$i > "$T/c$i" & done; wait
ok "nine claims at once give nine numbers" "[ \"\$(sort -n $T/c? | tr '\n' ' ')\" = '42 43 44 45 46 47 48 49 50 ' ]"

fi
if [ $G = merge ]; then
# report and queue
s1=$(branch SHOP-1 "sed -i.x s/a/A/ f; rm f.x"); s2=$(branch SHOP-2 "sed -i.x s/e/E/ f; rm f.x"); s3=$(branch SHOP-3 "sed -i.x s/a/Z/ f; rm f.x")
no "report refuses a short commit" "$B/report.sh READY SHOP-1 abc note 2>/dev/null"
no "queue refuses without a verdict" "$B/queue.sh add SHOP-1 $s1 2>/dev/null"
"$B/report.sh" START SHOP-1 >/dev/null; "$B/report.sh" READY SHOP-1 "$s1" "$(printf 'two\tparts\nhere')" >/dev/null
"$B/report.sh" PASS SHOP-1 "$s1" fine >/dev/null; "$B/report.sh" FAIL SHOP-1 "$s1" "on second look" >/dev/null
no "queue follows the last verdict" "$B/queue.sh add SHOP-1 $s1 2>/dev/null"
for k in "SHOP-1 $s1" "SHOP-2 $s2" "SHOP-3 $s3"; do set -- $k; "$B/report.sh" PASS "$1" "$2" fine >/dev/null; done
ok "health sees a PASS that is not queued" "$B/health.py | grep -c 'SHOP-1: passed QA but is not queued'"
ok "queue takes a passed head" "$B/queue.sh add SHOP-1 $s1 >/dev/null"
ok "queue takes a second one" "$B/queue.sh add SHOP-2 $s2 >/dev/null"
no "queue refuses a conflict with a queued head" "$B/queue.sh add SHOP-3 $s3 2>/dev/null"
ok "every event has six fields" "awk -F'\t' 'NF!=6{b=1} END{exit b}' $T/fac/events.tsv"

# merge
base=$(git rev-parse origin/develop)
set_env CHECK_CMD "'exit 3'"
no "a failed check stops the batch" "$B/merge-loop.sh > $T/m1"
ok "and moves nothing" "[ \$(git ls-remote origin refs/heads/develop | cut -f1) = $base ] && [ \$($B/queue.sh list | wc -l) -eq 2 ]"
ok "health says it stopped" "$B/health.py | grep -c 'merge loop stopped: .*check failed'"
set_env CHECK_CMD "'grep -q A f && grep -q E f && test -n \"\$BASE\"'"
ok "the batch merges both" "$B/merge-loop.sh > $T/m2"; git fetch -q
ok "both changes are on the branch" "git show origin/develop:f | tr '\n' ' ' | grep -c 'A b c d E'"
ok "each ticket keeps its own merge commit" "[ \$(git log --merges --oneline origin/develop | wc -l) -eq 2 ]"
ok "the queue is empty and MERGED is recorded" "[ ! -s $T/fac/merges/queue.txt ] && [ \$(grep -c MERGED $T/fac/events.tsv) -eq 2 ]"
ok "an empty queue says so" "$B/merge-loop.sh | grep -c 'BATCH EMPTY'"
no "queue refuses a conflict with the branch" "$B/queue.sh add SHOP-3 $s3 2>/dev/null"
set_env CHECK_CMD "'exit 3'"; s4=$(branch SHOP-4 "echo new > g")
"$B/report.sh" PASS SHOP-4 "$s4" fine >/dev/null; "$B/queue.sh" add SHOP-4 "$s4" >/dev/null
s5=$(branch SHOP-5 "echo more > h" SHOP-4); "$B/report.sh" PASS SHOP-5 "$s5" fine >/dev/null; "$B/queue.sh" add SHOP-5 "$s5" >/dev/null
ok "a result that was already tested skips the tests, stack included" "$B/merge-loop.sh | grep -c 'skipped: same content as SHOP-5'"
s6=$(branch SHOP-6 "echo x > i"); "$B/report.sh" PASS SHOP-6 "$s6" fine >/dev/null; "$B/queue.sh" add SHOP-6 "$s6" >/dev/null
git commit -q --allow-empty -m later; git push -q origin SHOP-6
ok "a branch that moved after QA is not merged" "$B/merge-loop.sh | grep -c 'SKIP SHOP-6: its branch moved'"; "$B/queue.sh" drop SHOP-6 >/dev/null
set_env PROTECTED '"main develop"'
no "a protected branch is refused" "$B/merge-loop.sh >/dev/null 2>&1"; set_env PROTECTED '"main"'
ok "no checkouts are left behind" "[ \$(git worktree list | wc -l) -eq 1 ]"

fi
if [ $G = loop ]; then
set_env CHECK_CMD '""'; s7=$(branch SHOP-7 "echo y > j")
MERGE_WAIT=1 "$B/merge-loop.sh" --loop > "$T/loop" 2>&1 & L=$!
sleep 1; no "a second loop cannot start" "$B/merge-loop.sh 2>/dev/null"
"$B/report.sh" PASS SHOP-7 "$s7" fine >/dev/null; "$B/queue.sh" add SHOP-7 "$s7" >/dev/null
for i in $(seq 40); do grep -q "MERGED" <(grep SHOP-7 "$T/fac/events.tsv") && break; sleep 0.5; done
ok "the loop picks up a new head by itself" "grep SHOP-7 $T/fac/events.tsv | grep -c MERGED"
s8=$(branch SHOP-8 "echo w > k"); ok "QA can queue while the loop runs" "pass SHOP-8 $s8"
for i in $(seq 40); do grep SHOP-8 "$T/fac/events.tsv" | grep -c MERGED >/dev/null && break; sleep 0.5; done
ok "and that one merges too" "grep SHOP-8 $T/fac/events.tsv | grep -c MERGED"
"$B/report.sh" copied "$(awk 'END{print NR}' "$T/fac/events.tsv")"
ok "nothing left to copy to Plane" "[ -z \"\$($B/report.sh new)\" ]"
ok "health has nothing to say" "[ -z \"\$($B/health.py | grep -v 'disk is')\" ]"
fi
if [ $G = heavy ]; then
set_env HEAVY_SLOTS 1
cd "$T"; touch o; "$B/heavy.py" -- sh -c "sleep 3; echo one >> $T/o" & sleep 0.7
"$B/heavy.py" -- sh -c "echo two >> $T/o" & sleep 0.5
"$B/heavy.py" --first -- sh -c "echo merge >> $T/o" & sleep 0.5
ok "status shows one running, two waiting" "[ \"\$($B/heavy.py --status | cut -d' ' -f1 | sort | uniq -c | tr -s ' ' | tr '\n' ';')\" = ' 1 running; 1 slots; 2 waiting;' ]"
for i in $(seq 40); do [ "$(wc -l < "$T/o" 2>/dev/null || echo 0)" -ge 3 ] && break; sleep 0.5; done
ok "one at a time, merge checks first" "[ \"\$(tr '\n' ' ' < $T/o)\" = 'one merge two ' ]"
"$B/heavy.py" -- sh -c 'exit 7'; ok "the exit code comes through" "[ $? -eq 7 ]"

fi
if [ $G = pool ]; then s1=$(branch SHOP-1 "echo v > v")
if command -v treehouse >/dev/null; then
  export TREEHOUSE_ROOT="$T/pool"; cd "$T/shop"; git switch -q develop
  p=$("$B/pool.sh" take w1 -b SHOP-9 2>"$T/pe"); ok "pool gives a slot on a new branch" "[ -d '$p' ] && [ \$(git -C '$p' branch --show-current) = SHOP-9 ]"
  ok "cut from the integration branch" "[ \$(git -C '$p' rev-parse HEAD) = \$(git rev-parse origin/develop) ]"
  echo z > "$p/z"; no "pool refuses uncommitted work" "$B/pool.sh give '$p' 2>/dev/null"
  git -C "$p" add z; git -C "$p" commit -qm z; ok "pool takes a finished slot back" "$B/pool.sh give '$p' >/dev/null 2>&1"
  q=$("$B/pool.sh" take qa "$s1" 2>/dev/null); ok "QA gets the exact commit, in the same slot" "[ '$q' = '$p' ] && [ \$(git -C '$q' rev-parse HEAD) = $s1 ]"
  "$B/pool.sh" give "$q" >/dev/null 2>&1
else echo "skip treehouse is not installed"; fi
fi

echo "$((n-bad)) of $n passed"; [ "$bad" -eq 0 ]
