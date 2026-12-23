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

The times are starting points.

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
FACTORY REMINDER. Read <FACTORY>/RULES.md. Run <FACTORY>/bin/health.py and fix what it prints. Then check:
[ ] no agent stuck, or idle while work waits
[ ] every worker is on the most logical ticket
[ ] nothing is waiting on me: no relaying, no small fix, no question I can answer
[ ] no verdict older than 30 minutes. If one is, remove the cause
To the owner, three lines at most: merged, blocked, what you did. Nothing changed: one line.
```

### B. Worker, every 2 hours

```
FACTORY REMINDER. Read <FACTORY>/RULES.md, then carry on without replying.
[ ] each ticket in its own slot and branch; slots I finished with are given back
[ ] small fixes went to a subagent
[ ] bin/check.sh before READY, and READY goes straight to QA
No ticket: ask the coordinator for one.
```

### C. QA, every 2 hours

```
FACTORY REMINDER. Read <FACTORY>/RULES.md, then carry on without replying.
[ ] the diff only, and the worker's log instead of a rerun
[ ] no verdict of mine older than 30 minutes
[ ] findings went straight to the worker, all in one message
[ ] every PASS is reported and queued
```

### D. Tracker, every 30 minutes

```
Run <FACTORY>/bin/report.sh new. Nothing printed: stop, no reply.
Otherwise copy the events to Plane as in <SKILL>/references/plane.md, then run
<FACTORY>/bin/report.sh copied <last line that is really in Plane>. Close parents whose children are all done.
```

### E. Coordinator, once a day

```
FACTORY REMINDER, daily.
[ ] tell the owner: finished today, left, what needs them
[ ] HANDOVER.md is current, with the "before a deploy" list on top
[ ] THREADS.md and the reminders match the agents that run
[ ] today's lesson is a rule in RULES.md, and a rule nobody needs is gone
```

### F. Coordinator, every 10 minutes

```
Run <FACTORY>/bin/health.py. Nothing printed: stop, no reply. Otherwise deal with each line.
```
