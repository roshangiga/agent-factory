# Troubleshooting

Measure before you name a cause. `bin/heavy.py --status` and `bin/health.py` first.

## Slow

| You see | Usual cause | Do |
| --- | --- | --- |
| Builds wait, machine half idle | `HEAVY_SLOTS` too low, or free memory under `HEAVY_MIN_FREE_GB`; `heavy.py --status` shows both | Change one, then look again |
| Builds wait, machine full | Too many agents | Fewer agents, or smaller checks |
| One merge takes hours | Its checks run too much | Test only what changed |
| Verdicts take over an hour | QA reruns or widens checks, or waits for builds | Diff only; verdict on review, the rest later |
| A ticket returns three times | New findings on each return | Returned points only; the rest to the fast lane |
| Coordinator always busy | It relays messages | Workers and QA talk directly |

## Stuck

| You see | Do |
| --- | --- |
| Agent never starts | Clear its queue, send one full brief. Still stuck: move the ticket |
| Agent acts on old orders | Its queue is being replayed. One message that replaces them all |
| Merge loop stopped | `merging.md`, "It printed STOP" |
| Slot cannot be returned | A shell is still inside it, or work is not committed |
| Two workers took one number | Both must use `bin/claim.sh` |

## Wrong

| You see | Do |
| --- | --- |
| Findings missing from a branch | They were saved for "the next branch". Use the fast lane, and list each in READY |
| Merged cleanly, tests fail | Two tickets disagree in meaning. The later one adapts |
| A test fails at random | It measures the machine. Control its clock, or compare with a run beside it |
| A percentage has not moved for days | Nobody updates it. Check the code again, or drop it |
| A feature works in tests, not in use | Try it with the default settings, as a real user |
| Two backends, one route moved | Move routes together with the data they share |

## Habits that go wrong

- Repeating a cause nobody checked
- Treating a remark from the owner as an order, or an example as a rule
- Handing a reviewer your conclusion instead of the code
- Deleting by pattern in a shared folder
- "Passed", when part of the check never ran
