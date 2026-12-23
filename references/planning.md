# Splitting a project into sprints and tickets

This is advice, not a form to fill in. A small job may need three tickets and no sprints. Use what fits.

## Sprints

Each sprint should end with something you can show. Name it after that: "People can sign in and see their orders".

A good order for most projects. Combine, skip or swap steps as needed:

1. The smallest version that works from start to finish and can be deployed
2. The parts most likely to cause trouble
3. The main features
4. The other features, most useful first
5. Getting it ready for real users

- [ ] Plan only the next one or two sprints in detail
- [ ] Show the sprints to the owner before creating anything in Plane

## Tickets

A ticket is a good size when one worker can finish it alone and QA can test it in one go. Two tickets that are worked on at the same time should not change the same files. If a ticket is too big, make it a parent and split it into children.

**Title:** say what will be possible. "Customers can cancel an order", not "Cancel endpoint".

**Sections for almost every ticket:**

| Section | What to write |
| --- | --- |
| Why | One sentence. It helps the worker make small decisions |
| Done when | A list of things you can test or see. Example: "Cancelling a shipped order is refused, and the page says why" |
| Where the behaviour comes from | A link to the screen, the document or the old code |

**Other sections, only if they help:** What it does, Waits for, Not in this ticket, Careful with, How to check it, Open questions, or anything else your project needs.

Say what is needed and let the worker decide how to build it. Do not make up numbers or limits.

## Creating them in Plane

Write the plan in a file called `plan.json`. `plan.example.json` shows how. Each ticket needs only an `id` and a `title`; every other field you add becomes a section.

```bash
bin/plane.py plan SHOP plan.json        # shows the plan, creates nothing
bin/plane.py plan SHOP plan.json --go   # creates the sprints and tickets
```

You can run it again after adding tickets. It creates only the new ones and does not touch the others.

Plans change. When you learn something new, split, remove or reorder tickets, and write why on the ticket.
