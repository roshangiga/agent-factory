# Plane

Plane is what the owner reads. Use the Plane MCP for everything here.

## States

`Backlog > Ready > In progress > In review > Done`, plus `Needs a person` and `Cancelled`.

- [ ] Create the missing ones once, during setup. Plane's own set is smaller
- [ ] `Needs a person` is set by the coordinator: a deploy, access or spending

## How it updates

1. Agents run `bin/report.sh`. Each run adds one line to `events.tsv`.
2. The tracker's reminder fires. It runs `bin/report.sh new`, which prints the lines not yet in Plane.
3. For each ticket it sets the state of the latest event, and puts all the new notes in one comment.
4. It runs `bin/report.sh copied <last line number>`.

| Event | State | Comment |
| --- | --- | --- |
| START | In progress | Started by <who> |
| READY | In review | Ready for QA at <short sha>: <note> |
| FAIL | In progress | Returned by QA: <note> |
| PASS | In review | Passed QA at <short sha>: <note> |
| QUEUED | In review | none |
| MERGED | Done | Merged at <short sha> |
| BLOCKED | unchanged | Blocked: <note> |

- [ ] The latest event decides the state. No note is dropped: a PASS often arrives together with QUEUED and MERGED, and its note and screenshots still go in
- [ ] `copied` goes up only to the last line that is really in Plane
- [ ] A key ending in `b` (`SHOP-12b`) is a follow-up: comment on `SHOP-12`, and do not reopen it
- [ ] Done only on MERGED, never on PASS
- [ ] Before commenting, look at the last comment, so nothing is posted twice

## MCP tools

| To | Use |
| --- | --- |
| Find the project, states, sprints | `list_projects`, `list_issue_statuses`, `list_cycles` |
| Read a ticket with its comments | `get_issue_context` |
| Move a ticket | `update_issue` |
| Attach a picture, hosted server | `upload_issue_attachment` |
| Attach a picture, local server | `upload_local_issue_attachment` |
| Comment, with those pictures | `create_comment` |
| File a ticket, or a child | `create_issue`, with `parent_issue_id` for a child |
| List a sprint | `list_issues` with `project_id` and `cycle_id`; follow `next_cursor` |
| Anything else | `call_plane_api` |

Names can differ in another Plane MCP. Check its tool list once, during setup.

## Comments

- [ ] One or two sentences an outsider can follow
- [ ] A decision has its reason
- [ ] A screen change has screenshots, light and dark, at PASS
- [ ] No progress notes

## Tickets

- [ ] Large, separate work, from `TICKET.md`
- [ ] A fault in a ticket's own work is a comment on it, not a new ticket
- [ ] A child sits in its parent's sprint
- [ ] What a ticket waits for is written on it, so the most logical one can be picked next
