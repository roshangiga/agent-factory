# Merging

Nobody merges by hand. Passed heads go in a queue, and one loop merges them.

## To be queued: `bin/queue.sh add <KEY> <sha>`

The script refuses unless:

- [ ] the last verdict for that commit is PASS
- [ ] the remote branch is still at that commit
- [ ] it merges cleanly with the integration branch
- [ ] it merges cleanly with every head already queued

## One batch: `bin/merge-loop.sh`

1. Merge every queued head together, in a separate folder. A conflicting one is skipped and stays queued.
2. `SCAN_CMD`, the security scan. Short, so it fails first.
3. `COMPILE_CMD`. Catches two branches that disagree.
4. `CHECK_CMD`, tests for what changed.
5. Push, and read the branch back.
6. Record MERGED for each ticket.

Steps 3 and 4 are skipped when the result is identical to one passed head, because that was already tested. They go to the front of the build queue, since every finished ticket waits on them.

## Rules

- [ ] Never to a protected branch. The script refuses
- [ ] Never force-push, never rebase a pushed branch
- [ ] Bring the integration branch in once before READY, and do not chase it
- [ ] Stacked branches: queue only the top one. If a lower one fails, drop what sits on it
- [ ] A conflict goes to the worker who owns the code, after the other head has merged. QA checks only the resolution
- [ ] Speed-only work may skip QA: the agent proves the timing and the same answers, and the coordinator records the PASS

## It printed STOP

Nothing moved. The queue is intact.

1. Read the log named in the STOP line.
2. One head at fault: `bin/queue.sh drop <KEY>`, tell its worker why.
3. Two heads disagree: drop the later one. It resyncs after the other merges.
4. Not clear: drop half, run, then the other half.
5. A test that fails now and then: fix what it depends on. Do not just rerun it.
6. Start the loop again.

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
