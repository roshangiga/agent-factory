---
name: agent-factory
description: Set up and run a software factory, where one coordinator agent drives several worker, QA and tracker agents through tickets in Plane or in a local plane.md file, in parallel, with automatic merges and scheduled reminders. Use it whenever someone wants to start a factory or a multi-agent build on any project, run several coding agents on one repo, coordinate workers and QA, break a project into sprints and tickets, write good Plane tickets, install the Plane MCP, keep Plane in step with agent work, set up a treehouse checkout pool, automate or batch merges, or write the reminders and rules that stop agents from drifting. Also use it when a running factory is slow, stuck, noisy or merging badly, and when resuming one after a compaction or a new login.
---

# Agent factory

Several agents work on one project at the same time. Each ticket goes through these steps:

1. The coordinator gives a ticket from Plane to a worker.
2. The worker builds it in their own copy of the code and tells QA it is ready.
3. QA tests it. If something is wrong, it goes straight back to the worker.
4. When it passes, a script merges it, tests the result and pushes it.
5. The tracker marks it as Done in Plane.

| Who | What they do | What they do not do |
| --- | --- | --- |
| Owner | Decides the direction, approves deploys | Take part in the daily work |
| Coordinator | Hands out tickets, makes decisions, helps when someone is stuck | Write code or pass messages along |
| Worker | Builds a ticket and shows that it works | Wait for QA before starting the next one |
| QA | Tests what changed | Run the worker's tests again |
| Tracker | Keeps Plane up to date | Write code |

## Where to look

| I want to | Read |
| --- | --- |
| Set up a factory | `references/setup.md`, step by step |
| Split a project into sprints and tickets, or write a ticket | `references/planning.md` |
| See what I have to do in my role | `references/roles.md` |
| Set up reminders | `references/reminders.md` |
| Update Plane, or work without it | `references/plane.md` |
| Merge, or fix a merge that stopped | `references/merging.md` |
| Solve a problem | `references/troubleshooting.md` |

This is a way of working that has proved itself, not a fixed recipe. Decide for each project which agents, how many, how many builds at once and how often to send reminders, based on the work and the machine.

The rules are in `assets/RULES.md`. Setup copies them into each factory, where you can change them.
