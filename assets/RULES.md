# {{KEY}} factory rules

Read this at the start of a session, after every compaction, and at every reminder. It wins over any other note.

- Repo: `{{REPO}}`
- Work lands on: `{{BRANCH}}`
- Judge of what is correct: _fill in: the existing system, or the spec_
- Agents: `THREADS.md`. Names are a role and a number: W1, QA1. Never a ticket

## Rules

1. Never push to a protected branch, never force-push. Deploys need the owner's word.
2. QA checks the diff. A slow or failed check is never widened.
3. Workers and QA talk directly. The coordinator hears a final PASS, a blocker or a scope question.
4. Small fixes take the fast lane: a subagent fixes, QA looks once, it moves on. No new ticket.
5. Company boundaries, permissions, secrets, money, migrations and new routes are never small.
6. Decide in this order: the judge, the mock-up, good open-source code, a safe default. Write it on the ticket.
7. The most logical ticket next, not the lowest number ("Choose the next ticket" in `{{SKILL}}/references/roles.md`).
8. Every checkout comes from `bin/pool.sh`. Every build and test goes through `bin/heavy.py`.
9. One message per round, everything in it. No progress notes, no thanks.
10. Stop and delete only what you started, by id.
11. Never print or store a secret in a file, a log or a ticket.
12. Say what was not checked.

## Rules the owner added

_Date, their words, what it means here._
