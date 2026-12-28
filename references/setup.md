# Setting up a factory

Follow the steps in order. Finish each checklist before you go on.

## 1. Find out

- [ ] Where the repo is
- [ ] Which branch finished work goes into. It must exist on the remote and must not be `main`
- [ ] Where the tickets are kept: in Plane, or in a local file called `plane.md`. Ask the owner if it is not clear
- [ ] The short name for the tickets, for example `SHOP`. In Plane, it is the project's identifier
- [ ] How to tell that something is correct: the old system, a spec or a mock-up
- [ ] The commands to scan, build and test the project

Look for these yourself first. Ask the owner only for what you cannot find.

## 2. Create the factory folder

```bash
bash <this skill>/scripts/factory-init.sh --dir ~/factory/shop --key SHOP --repo ~/code/shop --branch develop
```

- [ ] Fill in `factory.env`: the protected branches and the commands. Without a `CHECK_CMD`, nothing will merge
- [ ] `CHECK_CMD` runs for every ticket and before every merge. Let it run only the tests that the change since `$BASE` touches: the tests of the changed modules, and those that import or name a changed file (for example `vitest related`). Do not add every package that depends on the changed one. In a layered project that is nearly all of them, so let the compiler or type check cover those
- [ ] `FULL_CHECK_CMD` runs all tests, once a day, in the first merge of the day
- [ ] Try `CHECK_CMD` on a small real change and look at how many tests ran. Thousands for a few files means the choice is too wide
- [ ] Fill in "How we know something is correct" in `RULES.md`
- [ ] `BUILD_DIRS` and `CLEAN_CMD` tell the cleanup what this project leaves behind. Try it with `bin/cleanup.sh --dry-run`, which removes nothing
- [ ] Do not put passwords or keys in these files

## 3. Treehouse

Every agent needs its own copy of the code. [Treehouse](https://github.com/kunchenguid/treehouse) keeps a set of copies ready and reuses them, so builds are fast.

Install it as its README explains. Then add this file to the repo as `treehouse.toml` and commit it:

```toml
max_trees = <number>      # enough for all your agents, and as many as the disk can hold
base_branch = "develop"   # the branch finished work goes into
worktree_path = "{repo_parent}/{repo}-pool/{repo}-{slot}"
```

- [ ] `treehouse --version` works. These scripts were tested with v3.1.8
- [ ] `bin/pool.sh take COORD <any commit id>` prints a folder
- [ ] `bin/pool.sh give COORD <that folder>` gives it back

## 4. Plane

Without Plane, create `plane.md` in the factory folder as shown in `references/plane.md`, and go to step 5.

If your agents can already list your Plane projects, only create the states.

**Install the Plane server** that comes with this skill. It needs Python 3.11 or later:

```bash
python3 -m venv ~/.config/plane/venv
~/.config/plane/venv/bin/pip install -r <this skill>/plane-mcp/requirements.txt
```

**The token.** The owner creates one in Plane under **Settings > API tokens** and runs this in their own terminal, so it never appears in a chat. Every change in Plane will show their name.

```bash
(umask 077; printf 'Plane token: '; read -rs t; printf %s "$t" > ~/.config/plane/token)
```

**Connect the agents.** For Codex, use `codex mcp add plane -- sh -c ...`. For another agent, put the same command in its MCP settings.

```bash
claude mcp add --scope user plane -- sh -c 'PLANE_BASE_URL=https://<your plane> PLANE_WORKSPACE_SLUG=<workspace> PLANE_API_KEY=$(cat ~/.config/plane/token) exec ~/.config/plane/venv/bin/python <this skill>/plane-mcp/server.py'
```

If your Plane uses its own certificate, also set `SSL_CERT_FILE`.

**Create the states** listed in `plane.md` that the project does not have yet, with the Plane tools.

- [ ] A new agent session can use `list_projects`, and it shows your project

## 5. Sprints and tickets

Follow `planning.md`.

- [ ] The owner agrees with the sprints
- [ ] The tickets are in Plane
- [ ] The first ticket is a small one

## 6. Agents

Decide yourself which agents this project needs, and how many. Look at:

- how many tickets can be worked on at the same time without changing the same files
- how many builds this machine can run at once. Check its cores, memory and disk, and how much one build of this project uses. A large machine can run many workers
- how much testing the tickets need, and what kind

Tell the owner what you recommend and why, in a few lines. Change the team later when the work changes: add an agent when tickets wait for one, and stop one when it has nothing to do.

- [ ] Leave the `HEAVY_` settings in `factory.env` empty at first. `bin/heavy.py` measures the machine before each build and starts as many as fit. Change them only when the machine shows that it is needed, for example because other services run on it
- [ ] Send each agent its message from `BRIEFS.md`
- [ ] Name each agent after its role with a number, so the others can find it: `W1`, `W2` for workers, `QA1` for QA, and so on. Never after a ticket
- [ ] Each agent has scheduled its reminder (`reminders.md`)
- [ ] You have scheduled yours: texts A and E

## 7. Start the merge script

```bash
~/factory/shop/bin/merge-loop.sh --start
```

- [ ] It prints "loop started"

## 8. Try it with one small ticket

- [ ] The worker built it, `bin/check.sh` passed, and QA was told
- [ ] QA passed it and put it in the queue
- [ ] The script merged and pushed it
- [ ] Plane shows it as Done

Then let two tickets merge together. Look in `merges/loop.log`: the tests should have run, not been skipped. That proves your test command also works on a fresh copy of the code.
