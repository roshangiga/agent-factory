# Reminders

In a long session, agents slowly forget the rules. A scheduled reminder makes them read the rules again.

| Who | How often | Text |
| --- | --- | --- |
| Coordinator | Every hour | [A](#a-coordinator-every-hour) |
| Worker | Every 2 hours | [B](#b-worker-every-2-hours) |
| QA | Every 2 hours | [C](#c-qa-every-2-hours) |
| Tracker | Every 30 minutes | [D](#d-tracker-every-30-minutes) |
| Coordinator | Every evening | [E](#e-coordinator-every-evening) |
| Coordinator | Every 10 minutes | [F](#f-coordinator-every-10-minutes) |

Change the times to suit your project.

## Setting them up

Each agent schedules its own reminder when it starts. The reminder arrives in the agent's own conversation.

| Where the agent runs | How |
| --- | --- |
| T3 Code | `schedule_task` with `bindToCurrentThread: true` and `sendMode: "auto"` |
| Claude Code | `CronCreate`, recurring. It is lost when the session closes, and it stops after 30 days |
| Codex or another agent | Its own scheduler, or cron or launchd with a command that sends the text to that conversation. Check that the first one arrives |

- [ ] Replace `<FACTORY>` and `<SKILL>` with the real folders
- [ ] Look at the reminders you already have first, so you do not add the same one twice
- [ ] Tell the coordinator when the next one runs

## The texts

### A. Coordinator, every hour

```
FACTORY REMINDER. Read <FACTORY>/RULES.md. Run <FACTORY>/bin/health.py and fix what it shows. Then check:
[ ] every agent is running, and nobody is without work
[ ] every worker has the ticket that makes most sense now
[ ] nobody is waiting for me
[ ] no ticket has waited more than 30 minutes for QA. If one has, find out why and fix that
Then tell the owner in at most three lines: what was merged, what is blocked, what you did. If nothing changed, say so in one line.
```

### B. Worker, every 2 hours

```
FACTORY REMINDER. Read <FACTORY>/RULES.md, check this list, and continue your work. No reply needed.
[ ] each of my tickets has its own checkout, and I gave back the ones I no longer use
[ ] small fixes from QA went to a subagent
[ ] I run bin/check.sh before I say a ticket is ready, and I tell QA directly
If you have no ticket, ask the coordinator for one.
```

### C. QA, every 2 hours

```
FACTORY REMINDER. Read <FACTORY>/RULES.md, check this list, and continue your work. No reply needed.
[ ] I test only what the ticket changed, and I do not repeat the worker's tests
[ ] no ticket has waited more than 30 minutes for me
[ ] I send problems straight to the worker, all in one message
[ ] every ticket I passed is reported and in the queue
```

### D. Tracker, every 30 minutes

```
Run <FACTORY>/bin/report.sh new. If it prints nothing, stop here. No reply needed.
Otherwise copy the lines to Plane as described in <SKILL>/references/plane.md. Then run
<FACTORY>/bin/report.sh copied <number of the last line you copied>. Close parent tickets whose children are all done.
```

### E. Coordinator, every evening

```
FACTORY REMINDER, end of the day.
[ ] tell the owner what was finished today, what is left, and what needs them
[ ] update HANDOVER.md, including the "Before a deploy" list
[ ] every agent is still running and has its reminder
[ ] if something went wrong today, add a rule to RULES.md. Remove rules nobody needs
```

### F. Coordinator, every 10 minutes

```
Run <FACTORY>/bin/health.py. If it prints nothing, stop here. No reply needed. Otherwise fix each problem it shows.
```
