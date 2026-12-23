# Set up a factory

Do the steps in order. Do not start the next one until its check passes.

## 1. Collect

- [ ] Repo path
- [ ] Integration branch, where work lands. Not a protected one, and it exists on the remote
- [ ] Plane project and its key, for example `SHOP`
- [ ] The judge: the existing system or the spec that says what is correct
- [ ] The commands that scan, compile and test the project

Look for these before asking the owner.

## 2. Create the factory folder

```bash
bash <this skill>/scripts/factory-init.sh --dir ~/factory/shop --key SHOP --repo ~/code/shop --branch develop
```

- [ ] `~/factory/shop` has `bin/`, `RULES.md`, `BRIEFS.md`, `THREADS.md`, `HANDOVER.md`, `TICKET.md`, `factory.env`
- [ ] `factory.env` is filled in: protected branches and the commands. Nothing merges while `CHECK_CMD` is empty
- [ ] The judge is written in `RULES.md`
- [ ] No key or password is in it

## 3. Treehouse

[Treehouse](https://github.com/kunchenguid/treehouse) (MIT) keeps a pool of ready checkouts, so each agent starts with a warm build. Install it as its README says, then commit this as `treehouse.toml` in the repo:

```toml
max_trees = 10            # about two per agent
base_branch = "develop"   # your integration branch
worktree_path = "{repo_parent}/{repo}-pool/{repo}-{slot}"
```

- [ ] `treehouse --version` answers (these scripts were tested with v3.1.8)
- [ ] `bin/pool.sh take COORD <a commit of the integration branch>` prints a path beside the repo
- [ ] `bin/pool.sh give COORD <that path>` takes it back

## 4. Plane MCP

You need a Plane API token from **Settings > API tokens**. The account it belongs to is the one shown on every change.

**Hosted server with sign-in** (nothing to store):

```bash
claude mcp add --transport http plane https://<your plane>/mcp   # Claude Code
codex mcp add plane --url https://<your plane>/mcp               # Codex
```

Another agent: add the same address in its MCP settings.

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
| `PLANE_UPLOAD_DIRECTORY` | the factory's `proof/` folder. It turns on `upload_local_issue_attachment` |

- [ ] The agent lists the server as connected (`/mcp` in most of them)
- [ ] `list_projects` returns your project
- [ ] `list_issue_statuses` shows every state in `plane.md`. A new project lacks some: create them with `call_plane_api`, or in Plane under the project's States
- [ ] A test comment appears on a test ticket

## 5. Tickets

- [ ] Each is written from `TICKET.md`, with a "Done when" a test can prove
- [ ] Each sits in a sprint (a Plane cycle), and says which tickets it waits for
- [ ] The first one is small

## 6. Agents

Start W1, QA1 and TRACKER. Add more only when builds are not already waiting.

- [ ] Each got its message from `BRIEFS.md`
- [ ] Each is named by its role and a number: `W1`, `W2`, `QA1`, `PERF`, `TRACKER`, `COORD`. Never a ticket, because agents outlive tickets
- [ ] Each id is in `THREADS.md`
- [ ] Each has set its own reminder and told you the next run time (`reminders.md`)
- [ ] You have set yours: texts A, E and F

## 7. Merge loop

```bash
~/factory/shop/bin/merge-loop.sh --start
```

- [ ] It prints "loop started"
- [ ] `bin/health.py` prints nothing

## 8. Prove it

Send one small ticket through before giving out more.

- [ ] Worker took a slot, `bin/check.sh` passed, and READY went to QA
- [ ] QA answered PASS, and the head was queued
- [ ] The loop merged and pushed it
- [ ] Plane shows Done, with the merge commit
- [ ] Two tickets merged in one batch, and `merges/loop.log` does not say "skipped": your test command works in a fresh checkout too
- [ ] Nobody had to ask the owner anything
