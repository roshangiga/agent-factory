#!/bin/bash
# Runs every script against a throwaway repo. Touches nothing outside its own temporary folder.
#   run.sh            all groups, side by side
#   run.sh <group>    setup, merge, gaps, loop, heavy, pool or clean
if [ $# -eq 0 ]; then
  d=$(mktemp -d) || exit 1; rc=0; for x in setup merge gaps loop heavy pool clean; do bash "$0" $x > "$d/$x" 2>&1 & eval "p_$x=$!"; done
  for x in setup merge gaps loop heavy pool clean; do eval "wait \$p_$x" || rc=1; echo "== $x"; cat "$d/$x"; done
  rm -rf "$d"; [ $rc -eq 0 ] && echo "ALL PASSED"; exit $rc
fi
G=$1
set -u
S="$(cd "$(dirname "$0")/../scripts" && pwd)"
T=$(mktemp -d) || exit 1; T=$(cd "$T" && pwd -P) || exit 1; L=""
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
set_env HEAVY_MIN_FREE_GB 0; set_env CHECK_CMD true
pass() { "$B/queue.sh" add "$1" "$2" >/dev/null; }
merged() { git fetch -q; git log --first-parent --format=%s origin/develop | grep -c "^Merge $1 into"; }

if [ $G = setup ]; then
no "init refuses a protected branch" "bash $S/factory-init.sh --dir $T/x --key SHOP --repo $T/shop --branch main >/dev/null 2>&1"
ok "init makes the folder" "[ -x $B/heavy.py ] && [ -f $T/fac/RULES.md ] && [ -f $T/fac/BRIEFS.md ]"
ok "templates are filled in" "! grep -rq '{{' $T/fac --include='*.md' --include=factory.env"
echo keep >> "$T/fac/RULES.md"; bash "$S/factory-init.sh" --dir "$T/fac" --key SHOP --repo "$T/shop" --branch develop >/dev/null
ok "running init again keeps edits" "tail -1 $T/fac/RULES.md | grep -c keep"
fi
if [ $G = merge ]; then
# report and queue
s1=$(branch SHOP-1 "sed -i.x s/a/A/ f; rm f.x"); s2=$(branch SHOP-2 "sed -i.x s/e/E/ f; rm f.x"); s3=$(branch SHOP-3 "sed -i.x s/a/Z/ f; rm f.x")
no "queue refuses a short commit" "$B/queue.sh add SHOP-1 abc 2>/dev/null"
ok "queue takes a ticket" "$B/queue.sh add SHOP-1 $s1 >/dev/null"
ok "queue takes a second one" "$B/queue.sh add SHOP-2 $s2 >/dev/null"
no "queue refuses a conflict with a queued ticket" "$B/queue.sh add SHOP-3 $s3 2>/dev/null"
no "a name with a ticket in it is refused" "$B/pool.sh take W1-SHOP-9 2>/dev/null"

# merge
base=$(git rev-parse origin/develop)
set_env CHECK_CMD "'exit 3'"
no "a failed check stops the batch" "$B/merge-loop.sh > $T/m1"
ok "and moves nothing" "[ \$(git ls-remote origin refs/heads/develop | cut -f1) = $base ] && [ \$($B/queue.sh list | wc -l) -eq 2 ]"
set_env CHECK_CMD "'grep -q A f && grep -q E f && test -n \"\$BASE\"'"
ok "the batch merges both" "$B/merge-loop.sh > $T/m2"; git fetch -q
ok "both changes are on the branch" "git show origin/develop:f | tr '\n' ' ' | grep -c 'A b c d E'"
ok "each ticket keeps its own merge commit" "[ \$(git log --merges --oneline origin/develop | wc -l) -eq 2 ]"
ok "the queue is empty, and git shows both tickets" "[ ! -s $T/fac/merges/queue.txt ] && merged SHOP-1 && merged SHOP-2"
ok "an empty queue says so" "$B/merge-loop.sh | grep -c 'BATCH EMPTY'"
no "queue refuses a conflict with the branch" "$B/queue.sh add SHOP-3 $s3 2>/dev/null"
set_env CHECK_CMD "'echo run >> $T/runs'"; s4=$(branch SHOP-4 "echo new > g"); git fetch -q; (cd "$T/shop" && "$B/check.sh" SHOP-4 >/dev/null); pass SHOP-4 "$s4"
ok "content that check.sh passed is not tested twice" "$B/merge-loop.sh | grep -c 'skipped: this exact content' && [ \$(wc -l < $T/runs) -eq 1 ]"; git fetch -q
s5=$(branch SHOP-5 "echo more > h"); pass SHOP-5 "$s5"
ok "being queued does not skip the tests" "$B/merge-loop.sh && [ \$(wc -l < $T/runs) -eq 2 ]"; git fetch -q
set_env FULL_CHECK_CMD "'echo all >> $T/full'"; s7=$(branch SHOP-7 "echo y > j"); git fetch -q; "$B/check.sh" SHOP-7 >/dev/null; pass SHOP-7 "$s7"
ok "the first merge of a day runs all tests, also for checked content" "$B/merge-loop.sh && [ \$(wc -l < $T/full) -eq 1 ]"; git fetch -q
s8=$(branch SHOP-8 "echo z > k"); pass SHOP-8 "$s8"; r=$(wc -l < "$T/runs")
ok "the next one runs only CHECK_CMD" "$B/merge-loop.sh && [ \$(wc -l < $T/full) -eq 1 ] && [ \$(wc -l < $T/runs) -eq $((r+1)) ]"; git fetch -q
s6=$(branch SHOP-6 "echo x > i"); pass SHOP-6 "$s6"
git commit -q --allow-empty -m later; git push -q origin SHOP-6
ok "a branch that moved after QA is not merged" "$B/merge-loop.sh | grep -c 'SKIP SHOP-6: its branch moved'"
"$B/queue.sh" drop SHOP-6 >/dev/null
set_env PROTECTED '"main develop"'
no "a protected branch is refused" "$B/merge-loop.sh >/dev/null 2>&1"; set_env PROTECTED '"main"'
ok "no checkouts are left behind" "[ \$(git worktree list | wc -l) -eq 1 ]"

fi
if [ $G = gaps ]; then   # ways that unapproved or unchecked work once got through
on() { git fetch -q; git show "origin/develop:$1" >/dev/null 2>&1; }
set_env CHECK_CMD '""'; s1=$(branch SHOP-1 "echo 1 > a1"); pass SHOP-1 "$s1"
no "no test command, no merge" "$B/merge-loop.sh 2>/dev/null || on a1"
set_env CHECK_CMD "'false | cat'"; no "a failure inside a pipe counts" "$B/merge-loop.sh || on a1"
set_env CHECK_CMD true; "$B/queue.sh" drop SHOP-1 >/dev/null
no "a dropped ticket is not merged" "$B/merge-loop.sh >/dev/null; on a1"
s3=$(branch SHOP-3 "echo 3 > a3"); pass SHOP-3 "$s3"; set_env CHECK_CMD "'$B/queue.sh drop SHOP-3'"
ok "nor when it is dropped while the tests run" "$B/merge-loop.sh | grep -c 'AGAIN: SHOP-3 was taken out' && ! on a3"; set_env CHECK_CMD true
s4=$(branch SHOP-4 "echo 4 > a4"); s5=$(branch SHOP-5 "echo 5 > a5" SHOP-4); s9=$(branch SHOP-9 "echo 9 > a9" SHOP-4)
no "nothing is queued on top of a ticket that is not" "$B/queue.sh add SHOP-5 $s5 2>/dev/null"
ok "the ticket underneath can be queued, then those on top" "pass SHOP-4 $s4 && pass SHOP-5 $s5 && pass SHOP-9 $s9"
ok "dropping the one underneath drops those on top" "$B/queue.sh drop SHOP-4 2>&1 | grep -c 'too: it is built on SHOP-4' | grep -x 2 && [ ! -s $T/fac/merges/queue.txt ]"
git switch -q SHOP-4; echo more > a4b; git add .; git commit -qm more; git push -q origin SHOP-4; s4=$(git rev-parse HEAD)
ok "a changed ticket is not held up by those built on its old version" "pass SHOP-4 $s4 && $B/merge-loop.sh && on a4b"
ok "after it, the others merge" "pass SHOP-5 $s5 && pass SHOP-9 $s9 && $B/merge-loop.sh && on a5 && on a9"
sa=$(branch SHOP-10 "echo 10 > a10"); sb=$(branch SHOP-11 "echo 11 > a11" SHOP-10); git switch -q SHOP-10; git commit -q --allow-empty -m more; git push -q origin SHOP-10
ok "QA is told when tickets share work that changed" "$B/queue.sh add SHOP-11 $sb 2>&1 | grep -c 'shares unmerged work with SHOP-10'"; "$B/queue.sh" drop SHOP-11 2>/dev/null
p1=$(branch SHOP-20 "echo 20 > a20"); p2=$(branch SHOP-21 "echo 21 > a21"); j=$(branch SHOP-22 "git merge -q --no-edit SHOP-21; echo 22 > a22" SHOP-20)
no "a combined branch is refused without its parts" "$B/queue.sh add SHOP-22 $j 2>/dev/null"
pass SHOP-20 "$p1"; no "and while a part is queued too" "$B/queue.sh add SHOP-22 $j SHOP-20 SHOP-21 2>/dev/null"; "$B/queue.sh" drop SHOP-20 2>/dev/null
no "it cannot name a ticket that is not in it" "$B/queue.sh add SHOP-22 $j SHOP-20 SHOP-21 SHOP-10 2>/dev/null"
ok "with its parts named, it is queued" "$B/queue.sh add SHOP-22 $j SHOP-20 SHOP-21"
no "then a part is refused" "pass SHOP-21 $p2 2>/dev/null"
ok "and the combined branch merges, with everything in it" "$B/merge-loop.sh && on a20 && on a21 && on a22"
s6=$(branch SHOP-6 "echo 6 > a6"); pass SHOP-6 "$s6"; git push -q origin --delete SHOP-6
no "a deleted branch is not merged" "$B/merge-loop.sh >/dev/null; on a6"; "$B/queue.sh" drop SHOP-6 >/dev/null
s7=$(branch SHOP-7 "echo 7 > a7"); pass SHOP-7 "$s7"
c=$(git commit-tree "$s7^{tree}" -p origin/develop -p "$s7" -m "Merge SHOP-7 into develop"); git push -q origin "$c:refs/heads/develop"
ok "a batch cut off after its push is cleared from the queue" "$B/merge-loop.sh 2>&1 | grep -c 'MERGED SHOP-7' && [ ! -s $T/fac/merges/queue.txt ] && [ \$(git ls-remote origin refs/heads/develop | cut -f1) = $c ]"
fi
if [ $G = loop ]; then
s7=$(branch SHOP-7 "echo y > j")
MERGE_WAIT=1 "$B/merge-loop.sh" --loop > "$T/loop" 2>&1 & L=$!
for i in $(seq 60); do grep -q "loop started" "$T/loop" && break; sleep 0.5; done; no "a second loop cannot start" "$B/merge-loop.sh 2>/dev/null"
pass SHOP-7 "$s7"
for i in $(seq 240); do merged SHOP-7 >/dev/null && break; sleep 0.5; done
ok "the loop picks up a new ticket by itself" "merged SHOP-7"
s8=$(branch SHOP-8 "echo w > k"); ok "QA can queue while the loop runs" "pass SHOP-8 $s8"
for i in $(seq 240); do merged SHOP-8 >/dev/null && break; sleep 0.5; done
ok "and that one merges too" "merged SHOP-8"; sleep 1
kill "$L"; wait "$L" 2>/dev/null; L=""; (MERGE_WAIT=1 "$B/merge-loop.sh" --start > "$T/start")
L=$(cat "$T/fac/locks/merge-loop.pid"); ok "--start leaves a loop running on its own" "grep -c 'loop started' $T/start && kill -0 $L && [ \$(ps -o pgid= -p $L) -ne \$(ps -o pgid= -p $$) ]"
no "--start says so when one is running already" "MERGE_WAIT=1 $B/merge-loop.sh --start > $T/again"; ok "and why" "grep -c 'already running' $T/again"
fi
if [ $G = heavy ]; then
set_env HEAVY_SLOTS 1
cd "$T"; touch o; "$B/heavy.py" -- sh -c "sleep 12; echo one >> $T/o" & sleep 2
"$B/heavy.py" -- sh -c "echo two >> $T/o" & sleep 0.5
"$B/heavy.py" --first -- sh -c "echo merge >> $T/o" & sleep 0.5
for i in $(seq 40); do [ "$("$B/heavy.py" --status | grep -c "^waiting")" = 2 ] && break; sleep 0.2; done
ok "status shows one running, two waiting" "[ \"\$($B/heavy.py --status | cut -d' ' -f1 | sort | uniq -c | tr -s ' ' | tr '\n' ';')\" = ' 1 running; 1 slots; 2 waiting;' ]"
for i in $(seq 40); do [ "$(wc -l < "$T/o" 2>/dev/null || echo 0)" -ge 3 ] && break; sleep 0.5; done
ok "one at a time, merge checks first" "[ \"\$(tr '\n' ' ' < $T/o)\" = 'one merge two ' ]"
"$B/heavy.py" -- sh -c 'exit 7'; ok "the exit code comes through" "[ $? -eq 7 ]"
"$B/heavy.py" -- sh -c "sleep 8; echo long >> $T/p" & W=$!; sleep 1; "$B/heavy.py" -- sh -c "echo next >> $T/p" & sleep 0.5
"$B/heavy.py" --short -- sh -c "echo short >> $T/p"; ok "a short job does not wait behind a long one" "[ \"\$(cat $T/p)\" = short ]"
"$B/heavy.py" --short -- sh -c 'exit 7'; ok "its exit code comes through too" "[ $? -eq 7 ]"
set_env HEAVY_SHORT_MIN 0.03; "$B/heavy.py" --short -- sleep 60 2> "$T/late"; ok "it is stopped at its limit, and says so" "[ $? -eq 124 ] && grep -c 'without --short' $T/late"
wait; ok "the long line went on as usual" "[ \"\$(tr '\n' ' ' < $T/p)\" = 'short long next ' ]"
set_env HEAVY_SLOTS ""; set_env HEAVY_GAP 0
python3 - "$B" <<'P'; ok "it starts one more only when there is room" "[ $? -eq 0 ]"
import importlib.util, os, sys, time
p = sys.argv[1] + "/heavy.py"; sys.argv = ["heavy.py", "--status"]
s = importlib.util.spec_from_file_location("h", p); h = importlib.util.module_from_spec(s); s.loader.exec_module(h)
h.running = lambda: [(1, time.time() - 99, "x")]; h.free_gb = lambda: 99; h.min_free = lambda: 5
c = os.cpu_count(); os.getloadavg = lambda: (c * 0.5,) * 3; assert h.room(False)
os.getloadavg = lambda: (c * 0.9,) * 3; assert not h.room(False) and h.room(True)
os.getloadavg = lambda: (0,) * 3; h.free_gb = lambda: 1; assert not h.room(False) and not h.room(True)
h.free_gb = lambda: 99; h.setting = lambda n, d: 30; h.running = lambda: [(1, time.time(), "x")]; assert not h.room(False)
h.running = lambda: []; os.getloadavg = lambda: (c * 9,) * 3; assert h.room(False)
P

fi
if [ $G = pool ]; then s1=$(branch SHOP-1 "echo v > v")
if command -v treehouse >/dev/null; then
  export TREEHOUSE_ROOT="$T/pool"; cd "$T/shop"; git switch -q develop
  p=$("$B/pool.sh" take W1 -b SHOP-9 2>"$T/pe"); ok "pool gives a slot on a new branch" "[ -d '$p' ] && [ \$(git -C '$p' branch --show-current) = SHOP-9 ]"
  ok "cut from the integration branch" "[ \$(git -C '$p' rev-parse HEAD) = \$(git rev-parse origin/develop) ]"
  echo z > "$p/z"; no "pool refuses uncommitted work" "$B/pool.sh give W1 '$p' 2>/dev/null"
  git -C "$p" add z; git -C "$p" commit -qm z; ok "pool takes a finished slot back" "$B/pool.sh give W1 '$p' >/dev/null 2>&1"
  q=$("$B/pool.sh" take QA1 "$s1" 2>/dev/null); ok "QA gets the exact commit, in the same slot" "[ '$q' = '$p' ] && [ \$(git -C '$q' rev-parse HEAD) = $s1 ]"
  no "someone else cannot give it back" "$B/pool.sh give W1 '$q' >/dev/null 2>&1"
  ok "its holder can" "$B/pool.sh give QA1 '$q' >/dev/null 2>&1"
else echo "skip treehouse is not installed"; fi
fi

if [ $G = clean ]; then
has() { git ls-remote origin "refs/heads/$1" | grep -q . || git show-ref -q --verify "refs/heads/$1"; }
s1=$(branch SHOP-1 "echo 1 > b1"); s2=$(branch SHOP-2 "echo 2 > b2"); git branch -q SHOP-3 origin/develop; git push -q origin SHOP-3; git branch -q other "$s1"; git switch -q --detach
pass SHOP-1 "$s1"; "$B/merge-loop.sh" >/dev/null
mkdir "$T/fac/merges/old" "$T/fac/merges/new"; touch -t 202001010000 "$T/fac/merges/old"
ok "--dry-run removes nothing" "$B/cleanup.sh --dry-run | grep -c SHOP-1 && has SHOP-1 && [ -d $T/fac/merges/old ]"
set_env CLEAN_CMD "'touch $T/own'"; "$B/cleanup.sh" > "$T/cl" 2>&1
no "a merged branch is removed" "has SHOP-1"
ok "unmerged, new and other branches stay" "has SHOP-2 && has SHOP-3 && has other"
ok "old merge logs go, recent ones stay" "[ ! -d $T/fac/merges/old ] && [ -d $T/fac/merges/new ]"
ok "CLEAN_CMD runs" "[ -f $T/own ]"
if command -v treehouse >/dev/null; then
  export TREEHOUSE_ROOT="$T/pool"; echo "out/" >> .git/info/exclude
  p=$("$B/pool.sh" take W1 "$s2" 2>/dev/null); q=$("$B/pool.sh" take W2 "$s2" 2>/dev/null); mkdir "$p/out" "$q/out"; "$B/pool.sh" give W1 "$p" >/dev/null 2>&1; mkdir -p "$p/out"
  set_env BUILD_DIRS out
  CLEAN_AT=101 "$B/cleanup.sh" >/dev/null 2>&1; ok "with enough space, build output stays" "[ -d $p/out ]"
  CLEAN_AT=0 "$B/cleanup.sh" >/dev/null 2>&1; ok "on a full disk it goes, only where nobody works" "[ -d $p ] && [ ! -d $p/out ] && [ -d $q/out ]"
fi
fi

echo "$((n-bad)) of $n passed"; [ "$bad" -eq 0 ]
