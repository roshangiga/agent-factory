# Plane

## States

`Backlog`, `Ready`, `In progress`, `In review`, `Done`, `Needs a person`, `Cancelled`.

`bin/plane.py states <KEY>` creates the ones your project does not have. You can add your own. The coordinator uses `Needs a person` for things only a human can do, such as a deploy.

## How tickets get updated

Agents do not change tickets themselves. They run `bin/report.sh`, which writes what happened to a file. Every 30 minutes the tracker copies the new lines to Plane:

1. Run `bin/report.sh new` to see them.
2. For each ticket, set the state that belongs to its latest event, and write one comment with all the new notes.
3. Run `bin/report.sh copied <number of the last line you copied>`.

| Event | State in Plane | Comment |
| --- | --- | --- |
| START | In progress | Started by <who> |
| READY | In review | Ready for QA: <note> |
| FAIL | In progress | Returned by QA: <note> |
| PASS | In review | Passed QA: <note>. Add screenshots if a screen changed |
| QUEUED | In review | no comment |
| MERGED | Done | Merged, <short commit id> |
| BLOCKED | do not change | Blocked: <note> |

- [ ] A ticket is Done when it is merged, not when it passes QA
- [ ] Read the last comment first, so you do not post the same thing twice
- [ ] `SHOP-12b` is a small fix for `SHOP-12`. Comment on `SHOP-12` and leave its state alone

## Comments and tickets

- [ ] Write one or two sentences that anyone can understand
- [ ] Do not post "still working on it"
- [ ] If a ticket's own work has a bug, comment on that ticket. Do not create a new one
- [ ] Put a child ticket in the same sprint as its parent

To add a picture, upload it with `upload_issue_attachment`, then use the id it returns in `create_comment`. If the Plane server runs on your own machine with an upload folder set, use `upload_local_issue_attachment` instead. When there is no tool for something, use `call_plane_api`.
