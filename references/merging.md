# Merging

A script does all the merging. When QA passes a ticket, it goes into a queue. The script merges everything in the queue together, tests the result, and pushes it.

## Adding a ticket: `bin/queue.sh add <KEY> <sha>`

The script says no if:

- QA has not passed this exact version
- the branch was changed or deleted since
- it is built on another ticket that has not passed or is not in the queue
- it conflicts with the integration branch or with another ticket in the queue

## What the merge script does

1. Merges all queued tickets together in a separate folder. If one conflicts, it stays in the queue for later.
2. Runs the security scan, `SCAN_CMD`, for example Snyk. This is the only place it runs.
3. Builds and tests the result with `COMPILE_CMD` and `CHECK_CMD`. It skips this if `bin/check.sh` already passed on exactly the same code.
4. Checks again that QA has not changed its mind and no branch has changed.
5. Pushes, and marks the tickets as merged.

## Good to know

- After a ticket is queued, do not change its branch. Put small fixes on a new branch, such as `SHOP-12b`.
- If a ticket is built on another one, both need to pass QA. Queue the bottom one first.
- If two tickets conflict, wait until the first is merged. Then the worker of the second one updates their branch, and QA checks only that update.
- Work that only makes something faster does not need QA if the worker proves it is faster and still gives the same results. The coordinator then records the PASS.

## When it prints STOP

A test, a build or the push failed. If it was a test or a build, nothing was pushed.

1. Open the log file it mentions.
2. If one ticket caused it: `bin/queue.sh drop <KEY> "<why>"`, and tell its worker. The ticket now counts as failed.
3. If two tickets do not work together, drop the newer one.
4. Start it again: `bin/merge-loop.sh --start`. If it stopped while pushing, it first checks whether the push went through.

## If a worker cannot push

The worker saves the work as a git bundle. The coordinator checks that it is the same commit the worker reported, and pushes it.

## Before a deploy

Keep a list at the top of `HANDOVER.md` and add to it as tickets are merged:

- tickets that must be deployed together
- servers that must be updated before others
- software the server needs first
- database changes that block users while they run
