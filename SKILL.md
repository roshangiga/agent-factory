---
name: agent-factory
description: Set up and run a software factory, where one coordinator agent drives several worker, QA and tracker agents through Plane tickets in parallel, with automatic merges and scheduled reminders. Use it whenever someone wants to start a factory or a multi-agent build on any project, run several coding agents on one repo, coordinate workers and QA, keep Plane in step with agent work, set up a treehouse checkout pool, automate or batch merges, or write the reminders and rules that stop agents from drifting. Also use it when a running factory is slow, stuck, noisy or merging badly, and when resuming one after a compaction or a new login.
---

# Agent factory

```
Plane ticket -> worker builds in a treehouse slot -> READY -> QA attacks the diff
                     ^                                            |
                     +----- FAIL: straight back, one message -----+
                                                                  v
Plane Done <- merge loop: scan, compile, test, push <- queued on PASS
```

## Who does what

| Role | Does | Never |
| --- | --- | --- |
| Owner | Sets direction, approves deploys | Is a step in the process |
| Coordinator | Hands out tickets, rules on scope, unblocks | Writes code, relays messages |
| Worker | Builds one ticket, proves it, sends READY to QA | Waits for a verdict |
| QA | Attacks the diff, PASS or FAIL | Reruns the worker's checks |
| Tracker | Keeps Plane right, through the Plane MCP | Writes code |
| Scripts | Checkouts, build queue, merges, health | Decide anything |

## Open the file you need

| I want to | Read |
| --- | --- |
| Start a factory | `references/setup.md`, and follow it top to bottom |
| Know my checklist | `references/roles.md` |
| Set or change reminders | `references/reminders.md` |
| Update Plane | `references/plane.md` |
| Merge, or fix a stopped merge | `references/merging.md` |
| Fix something slow, stuck or odd | `references/troubleshooting.md` |

## Ten rules

1. Never push to a protected branch. Deploys need the owner's word.
2. QA checks the diff, not the whole product. Never widen a slow or failed check.
3. Workers and QA talk directly. The coordinator hears a final PASS, a blocker or a scope question.
4. Small fixes take the fast lane: a subagent fixes, QA looks once, it moves on. No new ticket.
5. Company boundaries, permissions, secrets, money, migrations and new routes are never small.
6. Decide, do not ask: existing system or spec, then mock-up, then good open-source code, then a safe default.
7. Take the most logical ticket next, not the lowest number: see "Choose the next ticket" in `roles.md`.
8. One message per round, with everything in it.
9. Stop and delete only what you started, by id.
10. Say what was not checked.
