# {{KEY}} factory rules

Read at the start of a session, after every compaction, and at every reminder. This file wins over any other note.

- Repo `{{REPO}}`, work lands on `{{BRANCH}}`. Agents: `THREADS.md`
- What decides if something is correct: _fill in: the existing system, the spec, the mock-up_

1. Never push to a protected branch. Deploys need the owner's word.
2. Workers and QA talk directly. The coordinator hears only a final PASS, a blocker or a scope question.
3. QA checks the diff. A slow or failed check is never answered by checking more.
4. Small fixes take the fast lane, never a new ticket. Security, permissions, money and data migrations are never small.
5. Decide instead of asking the owner, and write why on the ticket. They decide deploys, spending, access, and what cannot be undone.
6. The most logical ticket next, not the lowest number.
7. Checkouts only from `bin/pool.sh`. Builds and tests only through `bin/heavy.py` or `bin/check.sh`.
8. One message per round, with everything in it. Every message is a turn for someone.
9. Stop and delete only what you started, by id. Others share this machine.
10. Say what was not checked.

## Rules the owner added

_Date, their words, what it means here._
