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

Every line says what to run or look at, and what to do with the result.

### A. Coordinator, every hour

```
FACTORY REMINDER. Read <FACTORY>/RULES.md again. Then do this:
0. Before you read any message, count the tickets that were set to Done since the last reminder, and those still open. If none closed:
   take the open ticket that is nearest to its end, write down the one thing it waits for, and solve that first. If many branches were
   merged and no ticket closed, read the ticket's "Done when" and check each point: met, missing, or never asked for. Then put what is left of a ticket into one branch.
1. Run these three:
   tail -20 <FACTORY>/merges/loop.log   (what the merge script did last: merged, skipped, or stopped and why)
   <FACTORY>/bin/queue.sh list          (tickets that wait to be merged)
   df -h <FACTORY>                      (how full the disk is)
   If the merge script has stopped, follow "When it prints STOP" in <SKILL>/references/merging.md. If the disk is nearly full, run bin/cleanup.sh.
   Run <FACTORY>/bin/heavy.py --status. If builds wait although processors and memory are free, find out why and change it now.
2. List all agents with your program's own tool. Give a ticket to every one that has no work. For one that does not start,
   follow "When an agent does not start" in <SKILL>/references/roles.md.
3. Open the tickets that are In review in Plane. If one has waited more than 30 minutes, ask QA what holds it up, and solve that.
4. Read the messages agents sent you since the last reminder. Answer every open question. If one says that something is
   missing or could not be tested, have it installed or built now.
   Look at the last test run in merges/: how many tests ran for how many changed files? If a small change ran nearly all of them,
   correct CHECK_CMD now.
5. Tell the owner in at most three lines: "Tickets closed: N (which). Open: M.", the next ticket to close and what it waits for, and
   what you repaired. Do not list merged branches. No apologies and no promises.
   Add one line for each ticket in Needs a person: what the owner has to do, and since when it waits. Do not stop work for it.
```

### B. Worker, every 2 hours

```
FACTORY REMINDER. Read <FACTORY>/RULES.md again. Then do this and continue your work. No reply needed.
1. Run <FACTORY>/bin/pool.sh status. Give back every checkout that has your name and that you no longer work in.
2. Look through the messages from QA. If a small fix is still open, start a subagent for it now.
3. Look at the tests you are running. If they test something your change does not touch, stop them.
   Look at the tickets you finished. If bin/check.sh has not passed on one, run it. If QA does not have it yet, send it.
4. If you have no ticket, or all of them are with QA, ask the coordinator for the next one.
```

### C. QA, every 2 hours

```
FACTORY REMINDER. Read <FACTORY>/RULES.md again. Then do this and continue your work. No reply needed.
1. Look through the messages from workers. Test the ticket that has waited longest first.
2. Look at the test you are running now. If it does not test something the ticket changed, stop it.
3. Run <FACTORY>/bin/queue.sh list. If a ticket you passed is not merged and not in the list, add it.
4. Look at the tickets you returned. If you found a problem that the worker does not know about yet, send it.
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
1. Tell the owner how many tickets closed today, which are left, and what needs them.
2. List the scheduled reminders. If an agent has none, ask it to schedule its own.
3. If something went wrong today, change the script that would have prevented it. Only when no script can, add a rule to RULES.md. Remove rules nobody needs.
```
