---
name: agent-factory
description: Set up and run a software factory, where one coordinator agent drives several worker, QA and tracker agents through Plane tickets in parallel, with automatic merges and scheduled reminders. Use it whenever someone wants to start a factory or a multi-agent build on any project, run several coding agents on one repo, coordinate workers and QA, break a project into sprints and tickets, write good Plane tickets, install the Plane MCP, keep Plane in step with agent work, set up a treehouse checkout pool, automate or batch merges, or write the reminders and rules that stop agents from drifting. Also use it when a running factory is slow, stuck, noisy or merging badly, and when resuming one after a compaction or a new login.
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
| Break a project into sprints and tickets, or write a ticket | `references/planning.md` |
| Know my checklist | `references/roles.md` |
| Set or change reminders | `references/reminders.md` |
| Update Plane | `references/plane.md` |
| Merge, or fix a stopped merge | `references/merging.md` |
| See the rules everyone follows | `assets/RULES.md` |
| Fix something slow, stuck or odd | `references/troubleshooting.md` |

Setup copies `RULES.md` into the factory. That copy wins from then on.
