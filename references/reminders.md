# Reminders

Agents drift when a long conversation gets summarised. A scheduled reminder sends them back to the rules.

## Schedule

| To | When | Text |
| --- | --- | --- |
| Coordinator | Every hour | [A](#a-coordinator-every-hour) |
| Worker | Every 2 hours | [B](#b-worker-every-2-hours) |
| QA | Every 2 hours | [C](#c-qa-every-2-hours) |
| Tracker | Every 30 minutes | [D](#d-tracker-every-30-minutes) |
| Coordinator | Once a day, in the evening | [E](#e-coordinator-once-a-day) |
| Coordinator | Every 10 minutes | [F](#f-coordinator-every-10-minutes) |

The times are starting points. Make them longer if agents answer "nothing to do" most of the time.

## Set them up

**Each agent schedules its own,** in its first turn. The text goes to that same conversation, so nobody has to pass it on.

| Where it runs | Tool | Note |
| --- | --- | --- |
| T3 Code | `schedule_task` with `bindToCurrentThread: true`, `sendMode: "auto"` | Reaches an agent in the middle of a long turn |
| Claude Code | `CronCreate`, recurring | Lost when the session closes, and expires after 30 days |
| Codex, or any other | Its own scheduler, or the system's (cron, launchd) running a command that sends the text to that conversation | Test that one arrives before relying on it |

- [ ] Replace `<FACTORY>` and `<SKILL>` with the real paths
- [ ] Give the coordinator the next run time
- [ ] One schedule per text. List them first, and delete duplicates. The coordinator has three: A, E and F
- [ ] After a new login, check they still exist
- [ ] An agent that is stuck gets no reminder. More messages make it worse

When a rule changes, change `RULES.md`. The reminders only point to it, so they stay right.

## The texts

### A. Coordinator, every hour

```
FACTORY REMINDER, coordinator. Read <FACTORY>/RULES.md first. Then run <FACTORY>/bin/health.py and check:
[ ] merge loop running, no STOP
[ ] every PASS is queued
[ ] no verdict older than 30 minutes; if there is one, remove the cause, do not widen the check
[ ] no agent stuck, or idle while work waits
[ ] every worker is on the most logical ticket, not just the next number
[ ] I am not relaying between workers and QA, and no small fix is waiting on me
Fix what you find. Never ask the owner what the rules let you decide. Message only agents that have something to act on.
Reply to the owner in three lines at most: merged, blocked, what you did. Nothing changed: one line.
```

### B. Worker, every 2 hours

```
FACTORY REMINDER, worker. Read <FACTORY>/RULES.md. Then check, and carry on without replying:
[ ] each ticket of mine is in its own treehouse slot, on its own branch
[ ] builds and tests go through bin/heavy.py
[ ] small fixes from QA went to a subagent, and I kept working
[ ] bin/check.sh passed before READY, and READY goes straight to QA, with proof and what I did not check
[ ] I returned the slots I no longer use, and stopped only what I started
Write to the coordinator only for BLOCKED or SCOPE. No ticket in hand: ask for one.
```

### C. QA, every 2 hours

```
FACTORY REMINDER, QA. Read <FACTORY>/RULES.md. Then check, and carry on without replying:
[ ] I check the diff only, and read the worker's log instead of rerunning it
[ ] no verdict of mine is older than 30 minutes; if builds are queued, I give it on review and say what did not run
[ ] findings go straight to the worker, all in one message, each with its exact fix
[ ] a small fix gets one look
[ ] every PASS was reported and queued
Write to the coordinator only for a P1, a blocker or a scope question.
```

### D. Tracker, every 30 minutes

```
FACTORY REMINDER, tracker. Run <FACTORY>/bin/report.sh new. Nothing printed: stop here, no reply.
Otherwise copy the events to Plane with the Plane MCP, as in <SKILL>/references/plane.md:
[ ] the state of the latest event, and one comment with every new note and screenshot
[ ] Done only on MERGED
[ ] parents with every child finished are closed
Then run <FACTORY>/bin/report.sh copied <last line that is really in Plane>. Reply only if something in Plane does not add up.
```

### E. Coordinator, once a day

```
FACTORY REMINDER, daily.
[ ] tell the owner in plain words: what was finished today, what is left in this sprint, what needs them
[ ] update HANDOVER.md, with the "before a deploy" list on top
[ ] THREADS.md matches the agents that are running
[ ] disk under 90 %, no checkouts outside the pool
[ ] every reminder is still scheduled
[ ] today's lesson, if there was one, is a rule in RULES.md
```

### F. Coordinator, every 10 minutes

```
FACTORY HEALTH. Run <FACTORY>/bin/health.py. Nothing printed: stop here, no reply.
Otherwise deal with each line, following <FACTORY>/RULES.md. Tell the owner only what you cannot solve.
```
