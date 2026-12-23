# Plane

## States

`Backlog > Ready > In progress > In review > Done`, plus `Needs a person` (set by the coordinator) and `Cancelled`. `bin/plane.py states <KEY>` creates the missing ones. A project may add its own.

## How it updates

Agents run `bin/report.sh`, which adds a line to `events.tsv`. Every 30 minutes the tracker:

1. runs `bin/report.sh new`
2. sets each ticket to the state of its latest event, and puts all the new notes in one comment
3. runs `bin/report.sh copied <last line that is really in Plane>`

| Event | State | Comment |
| --- | --- | --- |
| START | In progress | Started by <who> |
| READY | In review | Ready for QA at <short sha>: <note> |
| FAIL | In progress | Returned by QA: <note> |
| PASS | In review | Passed QA: <note>, with screenshots when a screen changed |
| QUEUED | In review | |
| MERGED | Done | Merged at <short sha> |
| BLOCKED | unchanged | Blocked: <note> |

- [ ] Done only on MERGED, never on PASS
- [ ] Look at the last comment first, so nothing is posted twice
- [ ] `SHOP-12b` is a follow-up: comment on `SHOP-12`, do not reopen it

## Comments and tickets

- [ ] A sentence or two an outsider can follow. No progress notes
- [ ] A fault in a ticket's own work is a comment on it, not a new ticket
- [ ] A child sits in its parent's sprint

Pictures: `upload_issue_attachment` (`upload_local_issue_attachment` when the server runs locally with an upload folder), then `create_comment` with the ids it returns. No tool for something: `call_plane_api`.
