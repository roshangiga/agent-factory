# From a project to sprints and tickets

Habits that work, not a form. A small job needs three tickets and no sprints. Use what fits the project.

## Sprints

A sprint is something you could show, not a number of days. Name it by what works at the end: "People can sign in and see their orders".

A common order; merge, skip or swap:

1. The smallest thing that runs end to end and deploys
2. Whatever is risky enough to change the plan
3. What the product is for
4. The other features, most useful first
5. Ready for real use

- [ ] Detail only the next one or two. Later ones stay rough
- [ ] The owner agrees with the sprints before anything is filed

## Tickets

Right size: one worker finishes it without waiting, QA checks it in one sitting, and no ticket beside it touches the same files. Too big: a parent with children. A shared foundation is its own ticket, first.

**Title:** what is true when it is done. "Customers can cancel an order", not "Cancel endpoint".

| Section | Tip |
| --- | --- |
| **Why** | One sentence, so the worker can decide small things alone |
| **Done when** | What a test or a screenshot can show: "Cancelling a shipped order is refused, with the reason" |
| **Where the behaviour comes from** | Link the file, screen or spec; do not retell it |

Those three on nearly every ticket. Others only when they help: What it does, Waits for, Not in this ticket, Careful with, How to check it, Open questions, or whatever this project needs.

- [ ] What, not how, unless how matters
- [ ] No invented numbers or limits

## File them

Write `plan.json`, in the shape of `plan.example.json`. Only `id` and `title` are required; any other field becomes a section.

```bash
bin/plane.py plan SHOP plan.json        # shows it, files nothing
bin/plane.py plan SHOP plan.json --go   # files it
```

Running it again adds what is new and leaves existing tickets alone.

When something is learned, change the plan: split, drop, reorder. One line on the ticket says why.
