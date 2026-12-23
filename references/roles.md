# Checklists

[Coordinator](#coordinator) | [Worker](#worker) | [QA](#qa) | [Tracker](#tracker) | [Fast lane](#fast-lane)

Agents message each other directly. Run the commands from the factory folder. In them, `<KEY>` is the ticket, such as `SHOP-12`, and `<sha>` is the full commit id.

## Coordinator

**Choosing the next ticket.** Take the first one that fits:

1. Other tickets are waiting for it
2. It completes a feature that is almost finished
3. It is risky, so it is better to find problems early
4. The free worker knows that code, and nobody else is changing the same files

**When an agent does not start within about 10 minutes:**

1. Check its branch and its proof folder to see what is already done.
2. Cancel the messages waiting for it.
3. Send one new message with everything it needs to know.
4. If it still does not start, give the ticket to another agent and tell both.

**After a compaction or a new login:**

- [ ] Read `RULES.md`, and look in Plane at what is in progress
- [ ] Start the merge script again: `bin/merge-loop.sh --start`
- [ ] Start any missing agent again with its message from `BRIEFS.md` and the same name
- [ ] Run `bin/pool.sh status`. If an agent is gone, check its checkout for unsaved work, then give it back
- [ ] Check that all reminders are still scheduled

## Worker

- [ ] Get a checkout: `bin/pool.sh take W1 -b <KEY>`. It prints a folder; work there
- [ ] Tell the tracker you started
- [ ] If you need the next number of something shared, such as a migration, ask the coordinator for it
- [ ] If you fix a bug, add a test that fails without your fix, so the bug cannot come back unnoticed
- [ ] When finished: merge the latest integration branch into yours, commit, and run `bin/check.sh <KEY>`
- [ ] Push, then tell QA and the tracker it is ready: the ticket, the `<sha>`, what it does and what you tested. If a tool was missing, install it first (rule 10)
- [ ] Give the checkout back: `bin/pool.sh give W1 <folder>`
- [ ] Start the next ticket. Do not wait for QA

If someone else's work is merged while your tests run, you do not have to start over. The tests run again when your ticket is merged.

If QA returns your ticket: `bin/pool.sh take W1 <KEY>`, fix what QA listed, and send it again.

## QA

- [ ] Get the exact version to test: `bin/pool.sh take QA1 <sha>`
- [ ] Do not run the worker's tests again. Their logs are in `proof/<KEY>/` if you want to see them
- [ ] Try to break what the ticket changed
- [ ] **Regression testing:** find the features that use the changed code, and check that they still work as they did before the change
- [ ] **Mutation testing:** break the new code on purpose, one small change at a time (each one is called a mutant), and run the tests. If they still pass, a test is missing. A few mutants in the most important lines are enough
- [ ] If a check needs a tool that is missing, install it or build a stand-in, and run the check. Do not pass a ticket with a real check left undone because of a missing tool
- [ ] It passes: `bin/queue.sh add <KEY> <sha>`. This is your approval, and the script merges it. Tell the worker and the tracker what you tested
- [ ] It fails: send the worker one message with every problem and how to fix it, and tell the tracker
- [ ] You find a problem after you queued it: `bin/queue.sh drop <KEY>`, then tell the worker
- [ ] Undo your test changes and give the checkout back: `bin/pool.sh give QA1 <folder>`

Aim for about 30 minutes. If your tests are stuck waiting for the machine, decide from reading the code, write down what you could not run, and run it later.

When a ticket comes back to you, check only the problems you reported.

| You found | Result |
| --- | --- |
| It does something wrong, or something in "Done when" is missing | FAIL |
| Only a missing test, a wording mistake or a small layout problem | PASS, and send the fix through the fast lane |
| Private data leaks, or data is lost | FAIL, and tell the coordinator at once |

## Tracker

- [ ] When an agent tells you something about a ticket, update Plane (see `plane.md`)
- [ ] Look regularly which tickets were merged, and set them to Done
- [ ] Close a parent ticket when all its children are done
- [ ] When asked how much is finished, check the code. Closed tickets are not proof

## Fast lane

For fixes of a few lines:

1. QA sends the fix to the worker who built the ticket.
2. The worker lets a subagent make it and continues with their own work.
3. The fix goes on a new branch named after the ticket with a `b`, such as `SHOP-12b`: run `bin/pool.sh take W1 <sha that passed>`, then `git switch -c SHOP-12b`. Do not add it to the original branch: that one was approved as it is, and changing it stops it from merging.
4. The same QA looks at the fix once. If it is good, it is queued like any other ticket. If not, leave it out and write it down.

Do it now. Fixes saved for "the next ticket" get forgotten.
