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
5. Make decisions yourself and write the reason on the ticket. When you are not sure, ask the coordinator in a message, with what you found and what you would do, and go on with a part that does not depend on the answer. Discuss it until you both agree. Neither of you accepts the other's idea without checking it against the code or the source. Then write the decision on the ticket. Ask the owner only about deploys, spending, access, and things that cannot be undone. Never use the tool that asks the user a question, such as `AskUserQuestion` in Claude Code: it stops you until someone answers, and everyone who waits for you stops too. If only the owner can solve something, set that ticket to `Needs a person`, write on it what is needed and what waits for it, and continue with other work. The coordinator reminds the owner.
6. Pick the ticket that makes most sense next, not the one with the lowest number.
7. Get your copy of the code with `bin/pool.sh`. Run builds and tests with `bin/heavy.py` or `bin/check.sh`, so they do not overload the machine. Use `bin/heavy.py --short` for a job of a few minutes, such as the tests of one part. It does not wait behind the long ones.
8. Put everything in one message. Several small messages make the other agent stop and start again each time.
9. Stop or delete only what you started yourself. Other agents use the same machine.
10. A missing tool, library, service or test file is not a blocker. Install it in the factory's own folder. If you cannot install it, such as an outside service, build a stand-in that behaves like it. Then run the test. Do not hand over work with "could not test, X is missing". When the test is done, delete what only the test needed. If the project needs it to run, it is a dependency: add it to the project's package file or server image, with a fixed version, and install it there.
11. If something is still not tested after that, say what, what you tried, and who will test it.

## Rules the owner added

_Date, what they said, what it means here._
