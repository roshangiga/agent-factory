#!/usr/bin/env python3
"""Print only what is wrong. Nothing printed means all is well. Exit code 1 when something is wrong."""
import datetime as dt, os, re, shutil, subprocess, sys, time
F = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LATE_VERDICT, LATE_PLANE, LONG_WAIT, DISK = 30, 60, 60, 90   # minutes, minutes, minutes, percent
bad = []
def read(p):
    try: return open(F + "/" + p).read()
    except OSError: return ""
def alive(pid):
    try: os.kill(int(pid), 0); return True
    except (ValueError, ProcessLookupError): return False
    except PermissionError: return True
now = dt.datetime.now().astimezone()
def age(t): return (now - dt.datetime.strptime(t, "%Y-%m-%dT%H:%M:%S%z")).total_seconds() / 60

ev = [l.split("\t") for l in read("events.tsv").split("\n") if l.count("\t") == 5]
queued = {tuple(l.split()) for l in read("merges/queue.txt").splitlines() if l.strip()}
if read("merges/STOPPED"): bad.append("merge loop stopped: " + read("merges/STOPPED").strip())
elif not alive(read("locks/merge-loop.pid").strip()): bad.append("merge loop is not running" + (", and %d heads are queued" % len(queued) if queued else ""))

for l in read("merges/SKIPPED").splitlines(): bad.append("in the merge queue but cannot be merged: " + l)

last = {}
for t, key, what, sha, who, note in ev:
    if what in ("READY", "PASS", "FAIL", "QUEUED", "MERGED"): last[key] = (t, what, sha)
for key, (t, what, sha) in sorted(last.items()):
    if what == "READY" and age(t) > LATE_VERDICT: bad.append("%s: waiting for QA for %d min" % (key, age(t)))
    if what == "PASS": bad.append("%s: passed QA but is not queued for merging" % key)
    if what == "QUEUED" and (key, sha) not in queued: bad.append("%s: is no longer in the merge queue, but was not merged" % key)

new = ev[int(read("plane-copied").strip() or 0):]
if new and age(new[0][0]) > LATE_PLANE: bad.append("%d events are not in Plane yet, the oldest from %d min ago" % (len(new), age(new[0][0])))

line = F + "/locks/line"
for n in os.listdir(line) if os.path.isdir(line) else []:
    _, at, pid = n.split("."); m = (time.time() - int(at) / 1e9) / 60
    if alive(pid) and m > LONG_WAIT: bad.append("a build has waited %d min: %s" % (m, read("locks/line/" + n)))
u = shutil.disk_usage(F)
if 100 * u.used / u.total >= DISK: bad.append("disk is %d %% full" % (100 * u.used / u.total))
print("\n".join(bad), end="\n" if bad else "")
sys.exit(1 if bad else 0)
