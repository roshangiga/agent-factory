# Plane

## Without Plane

A project can also keep its sprints and tickets in one file, `plane.md`, in the factory folder. Everything else in this skill stays the same: where it says Plane, use that file.

```markdown
## Sprint 1: People can sign in and see their orders

### SHOP-1 Customers can sign in
State: In progress
Why: ...
Done when:
- [ ] ...

Comments:
- 23 Dec, W1: started
```

Only the tracker changes the file, or the coordinator if there is no tracker, so agents do not overwrite each other's changes. The others send them a message.

## States

`Backlog`, `Ready`, `In progress`, `In review`, `Done`, `Needs a person`, `Cancelled`.

Create the ones your project does not have. You can add your own. The coordinator uses `Needs a person` for things only a human can do, such as a deploy.

## How tickets get updated

Agents tell the tracker what happened, and the tracker updates the ticket. If the project has no tracker, each agent updates its own ticket in Plane.

| What happened | State in Plane | Comment |
| --- | --- | --- |
| A worker started | In progress | Started by <who> |
| Ready for QA | In review | What it does, and what was not tested |
| QA found problems | In progress | What is wrong |
| QA passed it | In review | What was tested. Add screenshots if a screen changed |
| Merged | Done | Merged, <short commit id> |
| Blocked | do not change | What it is waiting for |

The merge script cannot send messages, so look in git for what was merged:

```bash
git fetch && git log --first-parent --since="1 day ago" --format="%h %s" origin/<branch>
```

- [ ] A ticket is Done when it is merged, not when it passes QA
- [ ] Read the last comment first, so you do not post the same thing twice
- [ ] `SHOP-12b` is a small fix for `SHOP-12`. Comment on `SHOP-12` and leave its state alone

## Comments and tickets

- [ ] Write one or two sentences that anyone can understand
- [ ] Do not post "still working on it"
- [ ] If a ticket's own work has a bug, comment on that ticket. Do not create a new one
- [ ] Put a child ticket in the same sprint as its parent

To add a picture, upload it with `upload_issue_attachment`, then use the id it returns in `create_comment`. If the Plane server runs on your own machine with an upload folder set, use `upload_local_issue_attachment` instead. When there is no tool for something, use `call_plane_api`. For example, with POST:

| To | Endpoint | Body |
| --- | --- | --- |
| Create a state | `projects/<project id>/states/` | `name`, `color`, and `group`: backlog, unstarted, started, completed or cancelled |
| Create a sprint | `projects/<project id>/cycles/` | `name`, `project_id` (Plane refuses it without) |
| Put tickets in a sprint | `projects/<project id>/cycles/<cycle id>/cycle-issues/` | `issues`: a list of ticket ids |
