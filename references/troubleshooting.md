# Troubleshooting

Measure first: `bin/heavy.py --status` and `bin/health.py`.

| You see | Do |
| --- | --- |
| Builds wait, machine half idle | `HEAVY_SLOTS` too low, or free memory under `HEAVY_MIN_FREE_GB`. Change one |
| Builds wait, machine full | Fewer agents. More of them only makes the line longer |
| A merge takes hours | `CHECK_CMD` tests too much. Test what changed since `BASE` |
| A ticket keeps coming back | QA adds findings on each return. Returned points only; the rest to the fast lane |
| The coordinator is always busy | It is relaying messages |
| An agent never starts, or acts on old orders | Its queue is stuck or replaying. See "Stuck agent" in `roles.md` |
| Merge loop stopped | "STOP" in `merging.md` |
| A slot cannot be given back | A shell is still inside, work is not committed, or it is someone else's |
| Merged cleanly, tests fail | Two tickets disagree in meaning. The later one adapts |
| A test fails at random | It measures the machine. Control its clock, or compare with a run beside it |
| It passed, but fails in real use | Someone tested with special settings. Try the defaults |
