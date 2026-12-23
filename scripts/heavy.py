#!/usr/bin/env python3
"""Run a heavy step (build, type check, tests) when there is room.
  heavy.py [--first] -- <command ...>    --first goes ahead of the line (merge checks)
  heavy.py --short -- <command ...>      for a job of a few minutes: it has its own place, so it does not wait behind
                                         long jobs. One at a time, and stopped after HEAVY_SHORT_MIN minutes
  heavy.py --status                      who is running, who is waiting, how long
First come, first served. The next job starts as soon as the machine has room: enough free memory and free processor
time, measured before every start. Settings come from factory.env and are read again while waiting."""
import fcntl, os, re, signal, subprocess, sys, time

FACTORY = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LOCKS, LINE, SHORT = FACTORY + "/locks", FACTORY + "/locks/line", FACTORY + "/locks/line-short"
for d in (LINE, SHORT): os.makedirs(d, exist_ok=True)

def setting(name, default):
    m = re.search(r'^\s*%s=["\']?([\d.]+)' % name, open(FACTORY + "/factory.env").read(), re.M)
    return float(m[1]) if m else default

def total_gb(): return os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / 2**30
def slots(): return max(1, int(setting("HEAVY_SLOTS", os.cpu_count() or 4)))   # only a ceiling, room() decides
def min_free(): return setting("HEAVY_MIN_FREE_GB", total_gb() / 10)

def alive(pid):
    try: os.kill(pid, 0); return True
    except ProcessLookupError: return False
    except PermissionError: return True

def free_gb():
    """Free memory of the machine, or of this account's own limit when that is tighter."""
    try:
        if sys.platform == "darwin":
            out = subprocess.run(["vm_stat"], capture_output=True, text=True).stdout
            page = int(re.search(r"page size of (\d+)", out)[1])
            return sum(int(re.search(r"Pages %s:\s+(\d+)" % k, out)[1]) for k in ("free", "inactive", "speculative")) * page / 2**30
        free = int(re.search(r"MemAvailable:\s+(\d+)", open("/proc/meminfo").read())[1]) / 2**20
        cg = "/sys/fs/cgroup/user.slice/user-%d.slice/" % os.getuid()
        if os.path.exists(cg + "memory.high"):
            high = open(cg + "memory.high").read().strip()
            anon = int(re.search(r"^anon (\d+)", open(cg + "memory.stat").read(), re.M)[1])
            if high != "max": free = min(free, (int(high) - anon) / 2**30)
        return free
    except (OSError, TypeError, ValueError):
        return float("inf")   # cannot tell: do not block

def running():
    """Jobs that run now, as (process, start time, label)."""
    who = [text(LOCKS + "/" + f).split("\t") for f in sorted(os.listdir(LOCKS)) if re.fullmatch(r"slot\w+\.who", f)]
    return [(int(w[0]), float(w[1]), w[2]) for w in who if len(w) == 3 and alive(int(w[0]))]

def room(easy):
    """Is there room for one more? Merges and short jobs (easy) need only the memory."""
    if free_gb() < min_free(): return False
    now = running()
    if easy or not now: return True
    if time.time() - max(at for _, at, _ in now) < setting("HEAVY_GAP", 30): return False   # let the last one show what it uses
    return os.getloadavg()[0] < (os.cpu_count() or 4) * 0.8

def line(where):
    """Live waiters, front first. Names are <priority>.<time in ns>.<pid>."""
    out = []
    for n in os.listdir(where):
        prio, at, pid = n.split(".")
        if alive(int(pid)): out.append((int(prio), int(at), int(pid), n))
        else:
            try: os.remove(where + "/" + n)
            except FileNotFoundError: pass
    return sorted(out)

def text(path):
    try: return open(path).read().strip()
    except OSError: return ""

def minutes(t): return "%d min" % ((time.time() - t) / 60)

def status():
    for _, at, label in running(): print("running %7s  %s" % (minutes(at), label))
    for where, kind in ((SHORT, "short: "), (LINE, "")):
        for _, at, _, n in line(where): print("waiting %7s  %s%s" % (minutes(at / 1e9), kind, text(where + "/" + n)))
    print("slots %d at most, free memory %.0f GB (needed to start %.0f), load %.0f of %d cores" % (slots(), free_gb(), min_free(), os.getloadavg()[0], os.cpu_count() or 4))

def main():
    a = sys.argv[1:]
    if a == ["--status"]: return status()
    first = a[:1] == ["--first"]
    short = a[:1] == ["--short"]
    if first or short: a = a[1:]
    if a[:1] == ["--"]: a = a[1:]
    if not a: sys.exit(__doc__)
    label = "%s: %s" % (os.path.basename(os.getcwd()), " ".join(a)[:120])
    me = "%d.%d.%d" % (0 if first else 1, time.time_ns(), os.getpid())
    where = SHORT if short else LINE
    open(where + "/" + me, "w").write(label)
    child, slot = None, None
    def stop(sig, _):
        if child and child.poll() is None: os.killpg(child.pid, sig)
        else: sys.exit(128 + sig)
    for s in (signal.SIGTERM, signal.SIGINT): signal.signal(s, stop)
    try:
        while slot is None:
            if line(where)[0][3] == me and room(first or short):
                for n in ["short"] if short else range(1, slots() + 1):
                    f = open("%s/slot%s.lock" % (LOCKS, n), "w")
                    try: fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB); slot = (n, f); break
                    except BlockingIOError: f.close()
            if slot is None: time.sleep(2)
        os.remove(where + "/" + me)
        who = "%s/slot%s.who" % (LOCKS, slot[0])
        open(who, "w").write("%d\t%f\t%s" % (os.getpid(), time.time(), label))
        try:
            child = subprocess.Popen(["nice", "-n", "10"] + a, start_new_session=True)
            try: rc = child.wait(setting("HEAVY_SHORT_MIN", 20) * 60 if short else None)
            except subprocess.TimeoutExpired:
                print("stopped: longer than a short job may take. Run it without --short", file=sys.stderr)
                os.killpg(child.pid, signal.SIGTERM)
                try: child.wait(10)
                except subprocess.TimeoutExpired: os.killpg(child.pid, signal.SIGKILL); child.wait()
                rc = 124
        finally: open(who, "w").close()
        sys.exit(rc if rc >= 0 else 128 - rc)
    finally:
        try: os.remove(where + "/" + me)
        except FileNotFoundError: pass

main()
