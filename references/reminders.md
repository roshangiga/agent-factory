# Reminders

In a long session, agents slowly forget the rules. A scheduled reminder makes them read the rules again.

| Who | How often | Text |
| --- | --- | --- |
| Coordinator | Every hour | [A](#a-coordinator-every-hour) |
| Worker | Every 2 hours | [B](#b-worker-every-2-hours) |
| QA | Every 2 hours | [C](#c-qa-every-2-hours) |
| Tracker | Every 30 minutes | [D](#d-tracker-every-30-minutes) |
| Coordinator | Every evening | [E](#e-coordinator-every-evening) |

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
FACTORY REMINDER. Read <FACTORY>/RULES.md. Then check:
[ ] the merge script is running and has not stopped (see the end of <FACTORY>/merges/loop.log), and the disk is not full
[ ] every agent is running, and nobody is without work
[ ] every worker has the ticket that makes most sense now
[ ] nobody is waiting for me
[ ] no ticket says something is missing or could not be tested. If one does, have it installed or built now
[ ] no ticket has waited more than 30 minutes for QA. If one has, find out why and fix that
Then tell the owner in at most three lines: what was merged, what is blocked, what you did. If nothing changed, say so in one line.
If tickets are in Needs a person, add one line for each: what the owner has to do, and since when it waits. Do not stop work for it.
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
[ ] every ticket I passed is in the queue, and the tracker knows
```

### D. Tracker, every 30 minutes

```
Look in git which tickets were merged, and set them to Done in Plane, as described in <SKILL>/references/plane.md.
Update any ticket an agent told you about that is not up to date yet. Close parent tickets whose children are all done.
If there is nothing to change, stop here. No reply needed.
```

### E. Coordinator, every evening

```
FACTORY REMINDER, end of the day.
[ ] tell the owner what was finished today, what is left, and what needs them
[ ] every agent is still running and has its reminder
[ ] if something went wrong today, add a rule to RULES.md. Remove rules nobody needs
```
