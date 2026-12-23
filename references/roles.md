# Who does what

[Coordinator](#coordinator) | [Worker](#worker) | [QA](#qa) | [Tracker](#tracker) | [Fast lane](#fast-lane)

Run commands from the factory folder, with your name in front: `FACTORY_ROLE=W1 bin/report.sh ...`

## Coordinator

**Next ticket:** the first that applies. It unblocks others; it finishes something almost done; it is risky, so we learn early; it suits the free worker and touches files nobody else is in.

**Stuck agent** (not started after about 10 minutes):

1. Look at its branch and proof folder.
2. Cancel its queued messages. This may clear all of them.
3. Send one message that replaces them.
4. Still stuck: give the ticket to an agent that runs, and tell both.

**After a compaction or a new login:**

- [ ] Read `RULES.md`, then `HANDOVER.md`
- [ ] `bin/merge-loop.sh --start`, then `bin/health.py`
- [ ] Restart missing agents from `BRIEFS.md` under the same name
- [ ] `bin/pool.sh status`: free the slots of agents that are gone, after looking inside
- [ ] Reminders still scheduled

## Worker

- [ ] `bin/pool.sh take W1 -b <KEY>`, and work in the path it prints
- [ ] `bin/report.sh START <KEY>`
- [ ] Shared numbers, such as migrations: `bin/claim.sh migration <KEY>`
- [ ] Merge the integration branch in once, commit, then `bin/check.sh <KEY>`
- [ ] Push, `bin/report.sh READY <KEY> <sha> "<what it does; what I did not check>"`, and tell QA
- [ ] `bin/pool.sh give W1 <path>`, then the next ticket. Do not wait for the verdict

The branch moved during your checks? Send READY anyway; the merge tests the result.

FAIL comes back: `bin/pool.sh take W1 <KEY>`, fix the returned points, READY again.

## QA

- [ ] `bin/pool.sh take QA1 <sha>`
- [ ] Read the worker's log in `proof/<KEY>/` instead of running it again
- [ ] Try to break what changed. Then break the new code on purpose: does a test notice?
- [ ] Verdict in `proof/<KEY>/qa-verdict.md` within about 30 minutes. Builds queued too long: judge by reading, say so, run the rest later
- [ ] PASS: `bin/report.sh PASS <KEY> <sha> "<note>"`, then `bin/queue.sh add <KEY> <sha>`
- [ ] FAIL: `bin/report.sh FAIL <KEY> <sha> "<note>"`, then one message to the worker with every reason and its fix. Works on a queued ticket too
- [ ] `bin/pool.sh give QA1 <path>`

A returned ticket: check the returned points only.

FAIL is for wrong behaviour, a "done when" not met, or an untrue claim. A missing test or a wording fix is a PASS plus the fast lane. A leak or lost data: tell the coordinator at once.

## Tracker

- [ ] Copy new events to Plane (`plane.md`)
- [ ] Close parents whose children are all done
- [ ] When asked, compare the code with what was promised. Never count tickets as proof

## Fast lane

For a fix that fits in a few lines.

1. QA sends it to the ticket's worker, with the exact fix.
2. The worker gives it to a subagent and carries on.
3. It goes on `<KEY>b`: `bin/pool.sh take W1 <passed sha>`, then `git switch -c <KEY>b`. A passed branch never moves, or its ticket cannot merge.
4. The same QA looks at that diff once. PASS: queue `<KEY>b`. Fails again: leave it out and log it.

Never "in your next branch". Those get lost.
