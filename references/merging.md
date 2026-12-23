# Merging

Nobody merges by hand. Passed heads go in a queue, and one loop merges them.

## To be queued: `bin/queue.sh add <KEY> <sha>`

The script refuses unless:

- [ ] the last verdict for that commit is PASS
- [ ] the remote branch is still at that commit
- [ ] every ticket it is built on has passed and is queued before it
- [ ] it merges cleanly with the integration branch and with every queued head

## One batch: `bin/merge-loop.sh`

1. Merge every queued head together, in a separate folder. A conflicting one is skipped and stays queued.
2. `SCAN_CMD`, the security scan. Short, so it fails first.
3. `COMPILE_CMD`. Catches two branches that disagree.
4. `CHECK_CMD`, tests for what changed.
5. Look again, just before pushing: still queued, still PASS, branch not moved. If not, nothing is pushed and the batch starts over.
6. Push, read the branch back, record MERGED for each ticket.

Steps 3 and 4 are skipped only when `bin/check.sh` already passed for exactly this content, against the same integration commit, with the same commands. A PASS alone never skips them. They go to the front of the build queue.

## Rules

- [ ] Never to a protected branch. The script refuses
- [ ] Never force-push, never rebase a pushed branch
- [ ] Bring the integration branch in once before READY, and do not chase it
- [ ] Tickets built on each other: each needs its own PASS. Queue the lowest first. If a lower one fails, what sits on it waits
- [ ] A queued branch is frozen. A small fix goes on `<KEY>b`
- [ ] A conflict goes to the worker who owns the code, after the other head has merged. QA checks only the resolution
- [ ] Speed-only work may skip QA: the agent proves the timing and the same answers, and the coordinator records the PASS

## It printed STOP

A failed check pushed nothing, and the queue is intact.

1. Read the log named in the STOP line.
2. One head at fault: `bin/queue.sh drop <KEY> "<why>"`, and tell its worker. It counts as a FAIL, so it needs a new commit and a new PASS.
3. Two heads disagree: drop the later one. It resyncs after the other merges.
4. Not clear: run the failing command in a slot on each head.
5. A test that fails now and then: fix what it depends on. Do not just rerun it.
6. `bin/merge-loop.sh --start`. If the stop came during a push, it first looks at whether the push arrived.

## A worker cannot push

```bash
git bundle verify <file>
git fetch <file> <KEY>:refs/bundle/<KEY>
git rev-parse refs/bundle/<KEY>                      # must equal the sha in READY
git push origin refs/bundle/<KEY>:refs/heads/<KEY>   # new branch or fast-forward only
git ls-remote origin refs/heads/<KEY>                # read it back
```

## Before a deploy

Keep this list at the top of `HANDOVER.md`, and add to it as tickets merge.

- [ ] Tickets that are only safe together
- [ ] Servers to update before the new page is served
- [ ] New software the server needs
- [ ] Migrations that lock a table
- [ ] The owner said yes
