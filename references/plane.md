# Plane

Plane is what the owner reads. Use the Plane MCP for everything here.

## States

`Backlog > Ready > In progress > In review > Done`, plus `Needs a person` and `Cancelled`.

## How it updates

1. Agents run `bin/report.sh`. Each run adds one line to `events.tsv`.
2. The tracker's reminder fires. It runs `bin/report.sh new`, which prints the lines not yet in Plane.
3. For each line it moves the ticket and adds one comment, as below.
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

- [ ] Several events for one ticket become one comment and one state, the latest
- [ ] A key ending in `b` (`SHOP-12b`) is a follow-up: comment on `SHOP-12`, and do not reopen it
- [ ] Done only on MERGED, never on PASS
- [ ] Before commenting, look at the last comment, so nothing is posted twice

## MCP tools

| To | Use |
| --- | --- |
| Find the project, states, sprints | `list_projects`, `list_issue_statuses`, `list_cycles` |
| Read a ticket with its comments | `get_issue_context` |
| Move a ticket | `update_issue` |
| Comment, with pictures | `upload_local_issue_attachment`, then `create_comment` |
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
