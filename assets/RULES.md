# {{KEY}} factory rules

Read this when a session starts, after the conversation is compacted, and at every reminder. If another note says something different, follow this file.

- Repo: `{{REPO}}`
- Finished work is merged into: `{{BRANCH}}`
- Agents are named after their role with a number, for example W1 for a worker and QA1 for QA. The coordinator decides which agents there are. To message one, use its name. If your program asks for an id, search its list of agents for that name
- How we know something is correct: _fill in, for example the old system, the spec or the mock-up_

## Rules

1. Never push to a protected branch. Only the owner can approve a deploy.
2. Workers and QA message each other directly. They message the coordinator only when they are blocked or need a decision.
3. QA tests only what the ticket changed. If a test is slow or fails, fix that problem. Do not add more tests to make up for it.
4. Small fixes take the fast lane (see `roles.md`) and never get their own ticket. Anything about security, permissions, money or changing stored data always gets a full QA check.
5. Make decisions yourself and write the reason on the ticket. Ask the owner only about deploys, spending, access, and things that cannot be undone.
6. Pick the ticket that makes most sense next, not the one with the lowest number.
7. Get your copy of the code with `bin/pool.sh`. Run builds and tests with `bin/heavy.py` or `bin/check.sh`, so they do not overload the machine.
8. Put everything in one message. Several small messages make the other agent stop and start again each time.
9. Stop or delete only what you started yourself. Other agents use the same machine.
10. A missing tool, library, service or test file is not a blocker. Install it in the factory's own folder. If you cannot install it, such as an outside service, build a stand-in that behaves like it. Then run the test. Do not hand over work with "could not test, X is missing".
11. If something is still not tested after that, say what, what you tried, and who will test it.

## Rules the owner added

_Date, what they said, what it means here._
