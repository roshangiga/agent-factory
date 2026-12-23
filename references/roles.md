# Checklists by role

[Coordinator](#coordinator) | [Worker](#worker) | [QA](#qa) | [Tracker](#tracker) | [Fast lane](#fast-lane) | [Messages](#messages)

## Coordinator

**Choose the next ticket.** The first of these that applies:

1. It unblocks other tickets, or a person who is waiting
2. It finishes something almost done, so a whole feature can be used
3. It is risky or unknown, so a surprise comes early
4. It suits the free worker: they know that code, and nobody else is in those files

Two that are equal: the earlier sprint. Say why in one line on the ticket.

**Give out a ticket** (one message):

- [ ] Key, branch to cut from, what "done" means
- [ ] Files another worker is touching, and who goes first
- [ ] Who checks it: QA for screens, or QA for server, data and security

**Every hour:** the reminder in `reminders.md`.

**An agent is stuck** (no start after about 10 minutes, or silent with work waiting):

1. Check its branch and proof folder, so you know what is safe.
2. Cancel its queued messages. This can clear all of them.
3. Send one message that replaces them all: what is finished, what is not its job, the full brief.
4. Still stuck? Give the ticket to an agent that is running, and tell both.

**Back after a compaction or a new login:**

- [ ] Read `RULES.md`, then `HANDOVER.md`
- [ ] `bin/merge-loop.sh --start`. If one is already running it says so. After a crash it records what had already merged
- [ ] `bin/health.py`
- [ ] Missing agents: start them again from `BRIEFS.md`, under the same name, and update `THREADS.md`
- [ ] `bin/pool.sh status`: give back slots held by agents that are gone. Look inside first; unsaved work belongs to the ticket
- [ ] Every reminder is still scheduled

**The owner decides only:** deploys, production, spending, protected branches, missing access, anything that cannot be undone.

## Worker

**Start:**

- [ ] Read the ticket and its "Done when"
- [ ] `bin/pool.sh take <W1> -b <KEY>`, and work only in that path
- [ ] `FACTORY_ROLE=<W1> bin/report.sh START <KEY>`. Your name goes in front every time
- [ ] See how the judge behaves, and how good open-source code does the same job

**Build:**

- [ ] Failing test first, then make it pass
- [ ] Every build and test run goes through `bin/heavy.py -- <command>`
- [ ] Shared numbers, such as migrations, come from `bin/claim.sh`
- [ ] Try the QA attacks on it yourself

**READY:**

- [ ] Integration branch merged in, once
- [ ] `bin/check.sh <KEY>` passed on this exact commit. It saves the logs in `proof/<KEY>/`, and lets the merge skip the same tests
- [ ] Every "Done when" and every earlier finding is listed with its proof
- [ ] Screenshots for anything visible, light and dark
- [ ] What I did not check is written down
- [ ] Pushed, then `bin/report.sh READY <KEY> <sha> "<note>"`, then the READY message to QA
- [ ] Slot returned with `bin/pool.sh give <W1> <path>`. Next ticket.

If the integration branch moves while checks run, send READY anyway. The merge loop tests the combined result.

**A FAIL comes back:** `bin/pool.sh take <W1> <KEY>` gives you the branch again. Fix the returned points, then do READY again.

## QA

**Check:**

- [ ] `bin/pool.sh take <QA1> <sha>`: the exact commit, in my own slot
- [ ] The worker's log for that commit is green. I read it; I do not rerun it
- [ ] Each "Done when" against its proof
- [ ] The attacks below that fit this change
- [ ] A few deliberate breakages in the changed lines: does a test notice?
- [ ] Screens beside the mock-up: light, dark, desktop, phone

**Attacks:**

- [ ] Another company, user or role reads or changes this
- [ ] Secret or private text in a log, an error or a reply
- [ ] Empty, huge, repeated, malformed and slow input
- [ ] Timeout, cancel, lost connection, two servers at once
- [ ] An old server and a new one side by side
- [ ] Work done per row or per request that could be done once

**Verdict,** in about 30 minutes:

- [ ] Written in `proof/<KEY>/qa-verdict.md`, including what did not run
- [ ] PASS: `bin/report.sh PASS <KEY> <sha> "<note>"`, then `bin/queue.sh add <KEY> <sha>`
- [ ] FAIL: `bin/report.sh FAIL <KEY> <sha> "<note>"`, then one message to the worker with every reason and its exact fix. It works on a queued ticket too: it will not merge
- [ ] My test changes undone, slot given back

A returned head is checked on the returned points only. If builds are queued too long, give the verdict on review, say so, and run the rest later.

| Level | Means | Result |
| --- | --- | --- |
| P1 | Data crosses a company or user, a secret leaks, data is lost | FAIL, tell the coordinator at once |
| P2 | Wrong behaviour, "Done when" not met, a claim that is not true | FAIL |
| P3 | Missing test, wording, layout | PASS, fix goes to the fast lane |

## Tracker

- [ ] Copy new events to Plane (`plane.md`)
- [ ] Close parents whose children are all finished, or say which child is missing
- [ ] List open tickets, and what each one blocks or waits for
- [ ] Use agent names as they are: W1, QA1. Never a ticket in a name, for subagents too
- [ ] When asked: compare the code with the judge and report gaps. Never round up

## Fast lane

For a fix that fits in a few lines: a missing test, wording, layout, one wrong value.

1. QA sends it straight to the ticket's worker, with the exact fix.
2. The worker gives it to a subagent and carries on.
3. It goes on `<KEY>b`: `bin/pool.sh take <W1> <passed sha>`, then `git switch -c <KEY>b`. A branch that passed never moves again, or its ticket cannot merge.
4. Test only what it touched.
5. The same QA looks at that diff once.
6. PASS: queue `<KEY>b`. A second failure: leave it out and log it. The ticket ships without it.

Never a new ticket. Never "in your next branch": those get lost.

## Messages

```
READY <KEY> <full sha> - <what it does>. Not checked: <what>. Proof: proof/<KEY>/
PASS <KEY> <full sha> - <one line>. Not run: <what, or nothing>
FAIL <KEY> <full sha> - 1. <fault, place, exact fix> 2. ...
BLOCKED <KEY> - <what stops it, what I tried>
SCOPE <KEY> - <question>. Unless told otherwise I will <do this>
```

No thanks, no progress notes, no "still running".
