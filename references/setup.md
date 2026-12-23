# Set up a factory

Do the steps in order. Do not start the next one until its check passes.

## 1. Collect

- [ ] Repo path
- [ ] Integration branch, where work lands. Not a protected one, and it exists on the remote
- [ ] Plane project and its key, for example `SHOP`
- [ ] What decides if something is correct: the existing system, the spec, the mock-up
- [ ] The commands that scan, compile and test the project

Look for these before asking the owner.

## 2. Create the factory folder

```bash
bash <this skill>/scripts/factory-init.sh --dir ~/factory/shop --key SHOP --repo ~/code/shop --branch develop
```

- [ ] `~/factory/shop` has `bin/`, `RULES.md`, `BRIEFS.md`, `THREADS.md`, `HANDOVER.md`, `factory.env`
- [ ] `factory.env` is filled in: protected branches and the commands. Nothing merges while `CHECK_CMD` is empty
- [ ] What decides if something is correct is written in `RULES.md`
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

## 4. Plane

Already have a Plane MCP that lists your project? Keep it, and skip to "States".

**Install the one in this skill.** A person runs this once in their own terminal, because it asks for their token:

```bash
python3 <this skill>/scripts/plane.py setup --url https://<your plane> --workspace <workspace>
```

It installs the server, keeps the token in the system's keychain, and lists the projects. The token comes from Plane, **Settings > API tokens**; changes appear under that person's name. A private certificate: add `--ca <file>`.

Then give it to the agents, once per machine:

```bash
bin/plane.py register claude
bin/plane.py register codex
```

Any other agent: add the command `~/.local/share/agent-factory/plane-venv/bin/python ~/.local/share/agent-factory/plane.py serve` to its MCP settings.

**States:**

```bash
bin/plane.py states SHOP
```

- [ ] `bin/plane.py check` lists the project
- [ ] A newly started agent can call `list_projects`
- [ ] The states in `plane.md` exist
- [ ] A test comment appears on a test ticket

## 5. Sprints and tickets

Follow `planning.md`.

- [ ] The owner agreed with the sprints
- [ ] `bin/plane.py plan SHOP plan.json --go` filed them
- [ ] The first ticket is small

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
