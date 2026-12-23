# Set up a factory

Do the steps in order. Do not start the next one until its check passes.

## 1. Collect

- [ ] Repo path
- [ ] Integration branch, where work lands (not a protected one)
- [ ] Plane project and its key, for example `SHOP`
- [ ] The judge: the existing system or the spec that says what is correct
- [ ] The commands that scan, compile and test the project

Look for these before asking the owner.

## 2. Create the factory folder

```bash
bash <this skill>/scripts/factory-init.sh --dir ~/factory/shop --key SHOP --repo ~/code/shop --branch develop
```

- [ ] `~/factory/shop` has `bin/`, `RULES.md`, `BRIEFS.md`, `THREADS.md`, `HANDOVER.md`, `TICKET.md`, `factory.env`
- [ ] `factory.env` is filled in: protected branches and the three commands
- [ ] No key or password is in it

## 3. Treehouse

[Treehouse](https://github.com/kunchenguid/treehouse) (MIT) keeps a pool of ready checkouts, so each agent starts with a warm build. Install it as its README says, then put this in `treehouse.toml` in the repo:

```toml
max_trees = 10            # about two per agent
base_branch = "develop"   # your integration branch
unique_leaf = true        # each slot has its own folder name
```

- [ ] `treehouse --version` answers (these scripts were tested with v3.1.8)
- [ ] `bin/pool.sh take test -b pool-test` prints a path
- [ ] `bin/pool.sh give <that path>` takes it back
- [ ] The pool is not inside a hidden folder: some test runners find nothing there

## 4. Plane MCP

You need a Plane API token from **Settings > API tokens**. The account it belongs to is the one shown on every change.

**Hosted server with sign-in** (nothing to store):

```bash
claude mcp add --transport http plane https://<your plane>/mcp
```

**Local server**, from the folder that holds its `server.py`:

```bash
python3 -m venv .venv && .venv/bin/python -m pip install -r requirements.txt
```

Register a small start script as the command. It reads the token from the keychain and sets:

| Variable | Value |
| --- | --- |
| `PLANE_BASE_URL` | `https://<your plane>` |
| `PLANE_WORKSPACE_SLUG` | your workspace |
| `PLANE_API_KEY` | read from the keychain when it starts, never written in a file |
| `PLANE_MCP_MODE` | `write` for the tracker and coordinator, `read` for everyone else |
| `PLANE_UPLOAD_DIRECTORY` | the factory's `proof/` folder, so screenshots can be attached |

- [ ] `/mcp` shows it connected
- [ ] `list_projects` returns your project
- [ ] `list_issue_statuses` shows every state in `plane.md`
- [ ] A test comment appears on a test ticket

## 5. Tickets

- [ ] Each is written from `TICKET.md`, with a "Done when" a test can prove
- [ ] Each sits in a sprint (a Plane cycle), and says which tickets it waits for
- [ ] The first one is small

## 6. Agents

Start one worker, one QA and a tracker. Add more only when builds are not already waiting.

- [ ] Each got its message from `BRIEFS.md`
- [ ] Each id is in `THREADS.md`
- [ ] Each has set its own reminder and told you the next run time (`reminders.md`)

## 7. Scripts that run by themselves

```bash
cd ~/factory/shop && nohup bin/merge-loop.sh --loop >> merges/loop.log 2>&1 &
```

- [ ] `merges/loop.log` shows it started
- [ ] `bin/health.py` runs every 10 minutes and reaches the coordinator only when it prints something

## 8. Prove it

Send one small ticket through before giving out more.

- [ ] Worker took a slot and sent READY to QA
- [ ] QA answered PASS, and the head was queued
- [ ] The loop merged and pushed it
- [ ] Plane shows Done, with the merge commit
- [ ] Nobody had to ask the owner anything
