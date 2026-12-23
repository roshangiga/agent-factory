#!/usr/bin/env python3
"""Set up Plane for a factory. Everything here can be run again safely.
  plane.py setup --url https://plane.example.com --workspace shop [--ca FILE] [--token-file FILE]
                               installs the bundled MCP server and stores the token. A person runs it once:
                               it asks for the token without showing it
  plane.py register claude|codex    adds the server to that agent
  plane.py check                    shows the account and its projects
  plane.py states <KEY>             creates the states the factory uses, if they are missing
  plane.py plan <KEY> <plan.json> [--go]    shows the plan; with --go, files its sprints and tickets
  plane.py serve                    runs the MCP server (the agents start this themselves)"""
import getpass, html, json, os, re, shutil, ssl, subprocess, sys, time, urllib.error, urllib.parse, urllib.request

HOME = os.environ.get("AGENT_FACTORY_HOME", os.path.expanduser("~/.local/share/agent-factory"))
CONF, SERVER, VENV = HOME + "/plane.json", HOME + "/plane-mcp", HOME + "/plane-venv"
PY = VENV + "/bin/python"
STATES = [("Backlog", "backlog", "#8b8d98"), ("Ready", "unstarted", "#3a7bd5"), ("In progress", "started", "#d99a00"),
          ("In review", "started", "#8e5bd0"), ("Needs a person", "started", "#d6455d"), ("Done", "completed", "#2f9e63"), ("Cancelled", "cancelled", "#8b8d98")]
SOURCE = "agent-factory"

def die(msg): sys.exit(msg)

def conf():
    try: return json.load(open(CONF))
    except OSError: die("Plane is not set up on this machine. In a terminal, run:\n  python3 %s setup --url https://<your plane> --workspace <workspace>" % os.path.abspath(__file__))

# ---- the token: the system's keychain when there is one, otherwise a file only this user can read
def account(c): return "%s@%s" % (c["workspace"], urllib.parse.urlsplit(c["url"]).netloc)
def save_token(c, token):
    if sys.platform == "darwin":   # through stdin, so it never shows in the process list
        r = subprocess.run(["security", "-i"], input='add-generic-password -U -s agent-factory-plane -a "%s" -w "%s"\n' % (account(c), token), text=True, capture_output=True)
        if r.returncode == 0 and token_for(c) == token: return "the macOS keychain"
        die("the keychain refused the token")
    if shutil.which("secret-tool"):
        r = subprocess.run(["secret-tool", "store", "--label=agent-factory Plane", "service", "agent-factory-plane", "account", account(c)], input=token, text=True, capture_output=True)
        if r.returncode == 0: return "the system keyring"
    fd = os.open(HOME + "/plane.token", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600); os.fchmod(fd, 0o600)
    with os.fdopen(fd, "w") as f: f.write(token)
    return HOME + "/plane.token, readable only by you"
def token_for(c):
    if os.environ.get("PLANE_API_KEY"): return os.environ["PLANE_API_KEY"].strip()
    cmds = [["security", "find-generic-password", "-s", "agent-factory-plane", "-a", account(c), "-w"]] if sys.platform == "darwin" else \
           [["secret-tool", "lookup", "service", "agent-factory-plane", "account", account(c)]] if shutil.which("secret-tool") else []
    for cmd in cmds:
        out = subprocess.run(cmd, capture_output=True, text=True).stdout.strip()
        if out: return out
    try: return open(HOME + "/plane.token").read().strip()
    except OSError: return ""

# ---- Plane's API
class Refused(Exception):
    def __init__(self, code, text): super().__init__("Plane answered %d: %s" % (code, text)); self.code = code
def api(method, path, body=None, workspace=True):
    c = conf(); token = token_for(c) or die("no Plane token stored: run setup again")
    url = c["url"] + "/api/v1/" + ("workspaces/%s/" % c["workspace"] if workspace else "") + path
    ctx = ssl.create_default_context(cafile=c.get("ca")) if c["url"].startswith("https") else None
    for wait in (5, 15, 30, 60, None):
        req = urllib.request.Request(url, method=method, data=json.dumps(body).encode() if body is not None else None,
                                     headers={"X-API-Key": token, "Content-Type": "application/json", "User-Agent": "agent-factory"})
        try:
            with urllib.request.urlopen(req, timeout=60, context=ctx) as r: raw = r.read()
            return json.loads(raw) if raw else None
        except urllib.error.HTTPError as e:
            if e.code == 429 and wait: print("  Plane asks to slow down, waiting %d s" % wait, flush=True); time.sleep(wait); continue
            raise Refused(e.code, e.read().decode(errors="replace")[:300])
        except urllib.error.URLError as e: die("cannot reach %s: %s" % (c["url"], e.reason))
def rows(path):
    out, cursor = [], ""
    while True:
        r = api("GET", path + ("&" if "?" in path else "?") + "per_page=100" + cursor)
        if isinstance(r, list): return r
        out += r["results"]
        if not r.get("next_page_results"): return out
        cursor = "&cursor=" + urllib.parse.quote(r["next_cursor"])
def project(key):
    ps = rows("projects/")
    return next((p for p in ps if p["identifier"].upper() == key.upper()), None) or \
        die("no project %s that this account can see. It sees: %s" % (key, ", ".join(p["identifier"] for p in ps) or "none"))

# ---- commands
def options(args, *names):
    out = {}
    while args:
        if args[0].lstrip("-") not in names or len(args) < 2: die(__doc__)
        out[args[0].lstrip("-")] = args[1]; args = args[2:]
    return out
def setup(args):
    o = options(args, "url", "workspace", "ca", "token-file")
    if not o.get("url") or not o.get("workspace"): die(__doc__)
    u = urllib.parse.urlsplit(o["url"])
    if u.scheme != "https" and u.hostname not in ("localhost", "127.0.0.1"): die("use the https address of your Plane")
    c = {"url": "%s://%s%s" % (u.scheme, u.netloc, u.path.rstrip("/")), "workspace": o["workspace"]}
    if o.get("ca"): c["ca"] = os.path.abspath(os.path.expanduser(o["ca"])); open(c["ca"]).close()
    os.makedirs(HOME, exist_ok=True); json.dump(c, open(CONF, "w"), indent=1)
    if o.get("token-file"): token = open(os.path.expanduser(o["token-file"])).read().strip()
    elif token_for(c): token = ""; print("keeping the token already stored for %s" % account(c))
    elif sys.stdin.isatty(): print("In Plane: Settings > API tokens > add one, and paste it here. It is not shown."); token = getpass.getpass("Plane API token: ").strip()
    else: die("This step needs a person. Ask them to run this in their own terminal, so the token never passes through a chat:\n  python3 %s setup --url %s --workspace %s" % (os.path.abspath(__file__), c["url"], c["workspace"]))
    if token:
        if not re.fullmatch(r"[\w.\-]{16,}", token): die("that does not look like a Plane token")
        print("token stored in " + save_token(c, token))
    install(); check([])
def install():
    src = os.path.join(os.path.dirname(os.path.dirname(os.path.realpath(__file__))), "plane-mcp")
    if not os.path.isdir(src): return print("run setup from the skill's own scripts folder to install the MCP server")
    py = next((p for p in ("python3.13", "python3.12", "python3.11", "python3.14", "python3") if shutil.which(p) and
               subprocess.run([p, "-c", "import sys; sys.exit(sys.version_info < (3, 11))"]).returncode == 0), None) or die("the MCP server needs Python 3.11 or later")
    shutil.copytree(src, SERVER, dirs_exist_ok=True); shutil.copy2(os.path.realpath(__file__), HOME + "/plane.py")
    if not os.path.exists(PY): subprocess.run([py, "-m", "venv", VENV], check=True)
    subprocess.run([PY, "-m", "pip", "install", "-q", "--disable-pip-version-check", "-r", SERVER + "/requirements.txt"], check=True)
    print("MCP server installed in " + SERVER)
def register(args):
    if args not in (["claude"], ["codex"]): die(__doc__)
    if not os.path.exists(PY): die("run setup first")
    cmd = ["claude", "mcp", "add", "--scope", "user", "plane", "--"] if args == ["claude"] else ["codex", "mcp", "add", "plane", "--"]
    if not shutil.which(cmd[0]): die("%s is not installed here" % cmd[0])
    if subprocess.run([cmd[0], "mcp", "get", "plane"], capture_output=True).returncode == 0: return print("%s already has a server called plane; left as it is" % cmd[0])
    sys.exit(subprocess.run(cmd + [PY, HOME + "/plane.py", "serve"]).returncode)
def serve(_):
    c = conf(); env = dict(os.environ, PLANE_BASE_URL=c["url"], PLANE_WORKSPACE_SLUG=c["workspace"], PLANE_API_KEY=token_for(c))
    if c.get("ca"): env["SSL_CERT_FILE"] = c["ca"]
    os.execve(PY, [PY, SERVER + "/server.py"], env)
def check(_):
    me = api("GET", "users/me/", workspace=False)
    print("connected to %s as %s" % (conf()["url"], me.get("display_name") or me.get("email")))
    for p in rows("projects/"): print("  %-8s %s" % (p["identifier"], p["name"]))
def states(args):
    if len(args) != 1: die(__doc__)
    path = "projects/%s/states/" % project(args[0])["id"]; have = {s["name"].lower(): s["name"] for s in rows(path)}
    for name, group, color in STATES:
        if name.lower() in have: print("have  " + have[name.lower()])
        else: api("POST", path, {"name": name, "group": group, "color": color}); print("made  " + name)

def read_plan(path):
    """Returns (sprints, warnings). Stops only on what cannot be filed at all."""
    try: plan = json.load(open(path))
    except (OSError, ValueError) as e: die("cannot read %s: %s" % (path, e))
    bad, warn, seen, names = [], [], {}, set()
    for i, s in enumerate(plan.get("sprints", [])):
        if not s.get("name"): bad.append("sprint %d has no name" % (i + 1))
        elif s["name"].lower() in names: bad.append("two sprints are called %s" % s["name"])
        names.add(s.get("name", "").lower())
        for t in s.get("tickets", []):
            tid = str(t.get("id", ""))
            if not tid or not t.get("title"): bad.append("%s: every ticket needs an id and a title" % s.get("name")); continue
            if tid in seen: bad.append("two tickets have the id " + tid)
            if len(t["title"]) > 255: bad.append(tid + ": the title is longer than Plane allows (255)")
            if not t.get("done_when"): warn.append(tid + ": no \"done when\", so nobody can prove it is finished")
            seen[tid] = (i, t)
    if not seen: bad.append("the plan has no tickets")
    for tid, (i, t) in seen.items():
        for n in t.get("needs", []) + ([t["parent"]] if t.get("parent") else []):
            if n not in seen: bad.append("%s refers to %s, which is not in the plan" % (tid, n))
            elif seen[n][0] > i: warn.append("%s waits for %s, which is in a later sprint" % (tid, n))
    order, state = [], {}
    def visit(tid, trail):
        if state.get(tid) == 2 or tid not in seen: return
        if state.get(tid) == 1: bad.append("these wait for each other: " + " > ".join(trail[trail.index(tid):] + [tid])); return
        state[tid] = 1
        for n in ([seen[tid][1]["parent"]] if seen[tid][1].get("parent") else []) + seen[tid][1].get("needs", []): visit(n, trail + [tid])
        state[tid] = 2; order.append(tid)
    for tid in seen: visit(tid, [])
    if bad: die("The plan cannot be filed:\n- " + "\n- ".join(dict.fromkeys(bad)))
    return plan["sprints"], seen, order, warn

HEADS = [("why", "Why"), ("what", "What it does"), ("source", "Where the behaviour comes from"), ("done_when", "Done when"), ("needs", "Waits for"),
         ("not_included", "Not in this ticket"), ("careful", "Careful with"), ("how_to_check", "How to check it"), ("notes", "Notes")]
def body(t, keys):
    out = ""
    for field, head in HEADS + [(f, f.replace("_", " ").capitalize()) for f in t if f not in dict(HEADS) and f not in ("id", "title", "parent", "priority")]:
        v = t.get(field)
        if not v: continue
        if field == "needs": v = [keys.get(n, n) for n in v]
        out += "<h3>%s</h3>" % html.escape(head)
        if field == "done_when":
            out += '<ul data-type="taskList">' + "".join('<li data-type="taskItem" data-checked="false"><p>%s</p></li>' % html.escape(str(x)) for x in ([v] if isinstance(v, str) else v)) + "</ul>"
        elif isinstance(v, list): out += "<ul>" + "".join("<li><p>%s</p></li>" % html.escape(str(x)) for x in v) + "</ul>"
        else: out += "<p>%s</p>" % html.escape(str(v))
    return out or "<p></p>"
def plan(args):
    go = "--go" in args; args = [a for a in args if a != "--go"]
    if len(args) != 2: die(__doc__)
    key = args[0].upper(); sprints, seen, order, warn = read_plan(args[1])
    for s in sprints:
        print("\n%s%s" % (s["name"], ": " + s["goal"] if s.get("goal") else ""))
        for t in s.get("tickets", []): print("  %-14s %s%s" % (t["id"], t["title"], "   (waits for %s)" % ", ".join(t["needs"]) if t.get("needs") else ""))
    first = [t for t in order if not seen[t][1].get("needs")]
    print("\n%d tickets in %d sprints. Can start at once: %s" % (len(seen), len(sprints), ", ".join(first)))
    for x in warn: print("look at  " + x)
    if not go: return print("\nNothing filed yet. When the owner agrees with it, run this again with --go")
    p = project(key); base = "projects/%s/" % p["id"]
    if not p.get("cycle_view", True): api("PATCH", base, {"cycle_view": True}); print("turned on sprints (cycles) for " + key)
    backlog = next((s["id"] for s in rows(base + "states/") if s["name"].lower() == "backlog"), None)
    cycles = {c["name"].lower(): c["id"] for c in rows(base + "cycles/")}
    for s in sprints:
        if s["name"].lower() not in cycles:
            cycles[s["name"].lower()] = api("POST", base + "cycles/", {"name": s["name"], "description": s.get("goal", ""), "project_id": p["id"]})["id"]; print("made  sprint " + s["name"])
    ids, keys, linked = {}, {}, True
    for tid in order:
        i, t = seen[tid]; q = urllib.parse.urlencode({"external_source": SOURCE, "external_id": tid})
        try: item = api("GET", base + "work-items/?" + q); made = False
        except Refused as e:
            if e.code != 404: raise
            d = {"name": t["title"], "description_html": body(t, keys), "external_source": SOURCE, "external_id": tid}
            if backlog: d["state"] = backlog
            if t.get("parent"): d["parent"] = ids[t["parent"]]
            if t.get("priority"): d["priority"] = t["priority"]
            item = api("POST", base + "work-items/", d); made = True
        ids[tid], keys[tid] = item["id"], "%s-%s" % (key, item["sequence_id"])
        if made:
            api("POST", base + "cycles/%s/cycle-issues/" % cycles[sprints[i]["name"].lower()], {"issues": [item["id"]]})
            if t.get("needs") and linked:
                try: api("POST", base + "work-items/%s/relations/" % item["id"], {"relation_type": "blocked_by", "issues": [ids[n] for n in t["needs"]]})
                except Refused as e:
                    if e.code not in (404, 405): raise
                    linked = False; print("this Plane has no links between tickets; \"Waits for\" is in the text instead")
        print("%s  %-10s %s" % ("made" if made else "kept", keys[tid], t["title"]), flush=True)

COMMANDS = {"setup": setup, "register": register, "check": check, "states": states, "plan": plan, "serve": serve}
if len(sys.argv) < 2 or sys.argv[1] not in COMMANDS: die(__doc__)
try: COMMANDS[sys.argv[1]](sys.argv[2:])
except Refused as e: die(str(e))
