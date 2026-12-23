# Merging

Nobody merges by hand. A PASS goes in the queue, and one loop merges everything queued.

**`bin/queue.sh add <KEY> <sha>`** refuses unless the last verdict for that commit is PASS, the branch is still there, every ticket underneath has passed and is queued, and it conflicts with nothing.

**One batch:**

1. Merge every queued ticket together, in a separate checkout. One that conflicts is skipped and stays queued.
2. `SCAN_CMD`, the security scan (Snyk or another). The only place it runs, and first because it is quick.
3. `COMPILE_CMD`, then `CHECK_CMD`. Skipped only when `bin/check.sh` already passed for exactly this content.
4. Look again: still queued, still PASS, branches not moved. Otherwise start over.
5. Push, read the branch back, record MERGED.

- [ ] A queued branch is frozen. A small fix goes on `<KEY>b`
- [ ] Tickets built on each other: each needs its own PASS, lowest queued first
- [ ] A conflict: the worker who owns the code resolves it after the other has merged. QA checks only that
- [ ] Speed-only work may skip QA if the timing and the same answers are proven. The coordinator records the PASS

## STOP

A failed check pushed nothing.

1. Read the log it names.
2. One ticket at fault: `bin/queue.sh drop <KEY> "<why>"`, and tell its worker. It counts as a FAIL.
3. Two disagree: drop the later one.
4. `bin/merge-loop.sh --start`. After a stop during a push, it first looks at whether the push arrived.

## A worker cannot push

It leaves a git bundle. The coordinator checks that its commit equals the one in READY, pushes it as a new branch or a fast-forward, and reads it back.

## Before a deploy

Keep the list at the top of `HANDOVER.md`, and add to it as tickets merge: tickets only safe together, servers to update first, new software the server needs, migrations that lock a table.
