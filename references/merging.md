# Merging

A script does all the merging. When a ticket passes, QA puts it in a queue. That is the approval. The script merges everything in the queue together, tests the result, and pushes it.

## Adding a ticket: `bin/queue.sh add <KEY> <sha>`

The script says no if:

- the branch is not at this exact version, or was deleted
- it is built on another ticket that is not in the queue
- it conflicts with the integration branch or with another ticket in the queue
- it is part of a combined branch that is in the queue, or holds a ticket that is queued on its own

## What the merge script does

1. Merges all queued tickets together in a separate folder. If one conflicts, it stays in the queue for later.
2. Runs the security scan, `SCAN_CMD`, for example Snyk. This is the only place it runs.
3. Builds and tests the result with `COMPILE_CMD` and `CHECK_CMD`. It skips this if `bin/check.sh` already passed on exactly the same code. The first batch of each day runs `FULL_CHECK_CMD`, all tests, instead of `CHECK_CMD` and never skips it. It finds what the choice of tests missed.
4. Checks again that every ticket is still in the queue and no branch has changed.
5. Pushes, and takes the tickets out of the queue.

## Good to know

- After a ticket is queued, do not change its branch. Put small fixes on a new branch, such as `SHOP-12b`.
- If a ticket is built on another one, both need to pass QA. Queue the bottom one first. If you drop the bottom one, those on top are dropped too. When it changes, update them as well.
- A worker may put several finished tickets into one combined branch, so that the full tests run once for all of them. QA then queues either the combined branch or its parts, never both. With both, git merges the same work twice, and text that both added can end up in a file twice without a conflict. Queue the combined branch when it has fixes of its own: `bin/queue.sh add <KEY> <sha> <PART> <PART>`. When it is merged, the tracker closes the tickets in it.
- If two tickets conflict, wait until the first is merged. Then the worker of the second one updates their branch, and QA checks only that update.
- Work that only makes something faster does not need QA if the worker proves it is faster and still gives the same results. The coordinator then puts it in the queue.

## When it prints STOP

A test, a build or the push failed. If it was a test or a build, nothing was pushed.

1. Open the log file it mentions.
2. If one ticket caused it: `bin/queue.sh drop <KEY>`, and tell its worker and QA why.
3. If two tickets do not work together, drop the newer one.
4. Start it again: `bin/merge-loop.sh --start`. If it stopped while pushing, it first checks whether the push went through.

## If a worker cannot push

The worker saves the work as a git bundle. The coordinator checks that it is the same commit the worker reported, and pushes it.

## Before a deploy

Keep a ticket in Plane called "Before a deploy" and add to it as tickets are merged:

- tickets that must be deployed together
- servers that must be updated before others
- software the server needs first
- database changes that block users while they run
