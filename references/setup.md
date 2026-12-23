# Setting up a factory

Follow the steps in order. Finish each checklist before you go on.

## 1. Find out

- [ ] Where the repo is
- [ ] Which branch finished work goes into. It must exist on the remote and must not be `main`
- [ ] The Plane project and its short name, for example `SHOP`
- [ ] How to tell that something is correct: the old system, a spec or a mock-up
- [ ] The commands to scan, build and test the project

Look for these yourself first. Ask the owner only for what you cannot find.

## 2. Create the factory folder

```bash
bash <this skill>/scripts/factory-init.sh --dir ~/factory/shop --key SHOP --repo ~/code/shop --branch develop
```

- [ ] Fill in `factory.env`: the protected branches and the commands. Without a `CHECK_CMD`, nothing will merge
- [ ] `CHECK_CMD` runs before every merge, so it is what catches old features that break. Let it run all tests. If that takes too long, let it test the changed parts and everything that uses them
- [ ] Fill in "How we know something is correct" in `RULES.md`
- [ ] Do not put passwords or keys in these files

## 3. Treehouse

Every agent needs its own copy of the code. [Treehouse](https://github.com/kunchenguid/treehouse) keeps a set of copies ready and reuses them, so builds are fast.

Install it as its README explains. Then add this file to the repo as `treehouse.toml` and commit it:

```toml
max_trees = 10            # raise or lower this to fit your number of agents
base_branch = "develop"   # the branch finished work goes into
worktree_path = "{repo_parent}/{repo}-pool/{repo}-{slot}"
```

- [ ] `treehouse --version` works. These scripts were tested with v3.1.8
- [ ] `bin/pool.sh take COORD <any commit id>` prints a folder
- [ ] `bin/pool.sh give COORD <that folder>` gives it back

## 4. Plane

If your agents can already list your Plane projects, skip to "Create the states".

**Install the Plane server.** The owner runs this once in their own terminal, because it asks for their Plane token:

```bash
python3 <this skill>/scripts/plane.py setup --url https://<your plane> --workspace <workspace>
```

Create the token in Plane under **Settings > API tokens**. It is stored in the computer's keychain. Every change in Plane will show that person's name. If your Plane uses its own certificate, add `--ca <file>`.

**Connect the agents:**

```bash
bin/plane.py register claude
bin/plane.py register codex
```

For another agent, add this command to its MCP settings: `~/.local/share/agent-factory/plane-venv/bin/python ~/.local/share/agent-factory/plane.py serve`

**Create the states:**

```bash
bin/plane.py states SHOP
```

- [ ] `bin/plane.py check` shows your project
- [ ] A new agent session can use `list_projects`

## 5. Sprints and tickets

Follow `planning.md`.

- [ ] The owner agrees with the sprints
- [ ] The tickets are in Plane
- [ ] The first ticket is a small one

## 6. Agents

Decide yourself which agents this project needs, and how many. Look at:

- how many tickets can be worked on at the same time without changing the same files
- how many builds this machine can run at once
- how much testing the tickets need, and what kind

Tell the owner what you recommend and why, in a few lines. Change the team later when the work changes: add an agent when tickets wait for one, and stop one when it has nothing to do.

- [ ] Send each agent its message from `BRIEFS.md`
- [ ] Name each agent after its role with a number, so the others can find it: `W1`, `W2` for workers, `QA1` for QA, and so on. Never after a ticket
- [ ] Each agent has scheduled its reminder (`reminders.md`)
- [ ] You have scheduled yours: texts A, E and F

## 7. Start the merge script

```bash
~/factory/shop/bin/merge-loop.sh --start
```

- [ ] It prints "loop started"
- [ ] `bin/health.py` prints nothing

## 8. Try it with one small ticket

- [ ] The worker built it, `bin/check.sh` passed, and QA was told
- [ ] QA passed it and put it in the queue
- [ ] The script merged and pushed it
- [ ] Plane shows it as Done

Then let two tickets merge together. Look in `merges/loop.log`: the tests should have run, not been skipped. That proves your test command also works on a fresh copy of the code.
