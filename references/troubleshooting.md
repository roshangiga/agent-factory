# Troubleshooting

Start with `bin/heavy.py --status` (which builds are running and waiting) and `merges/loop.log` (what the merge script is doing).

| Problem | What to do |
| --- | --- |
| Builds are slow although much of the processor is idle | The account may have its own limit. On Linux: `systemctl show user-$(id -u).slice -p CPUQuotaPerSecUSec -p MemoryHigh`, and `cpu.stat` in `/sys/fs/cgroup/user.slice/user-$(id -u).slice` shows how often it is held back. Ask the owner to raise it, or do it if you may |
| Builds wait although the machine is not busy | `bin/heavy.py --status` shows why: the ceiling `HEAVY_SLOTS`, too little free memory for `HEAVY_MIN_FREE_GB`, or the load. Change that setting now; waiting builds use it at once |
| Small tests wait behind long builds | Start them with `bin/heavy.py --short` |
| Builds wait and the machine is busy | Use fewer agents |
| Many branches merge, but hardly any ticket closes | Tickets are cut into too many branches, or findings became work of their own. Put what is left of a ticket into one branch, and count closed tickets at every reminder |
| Merging takes hours | `CHECK_CMD` tests too much. Let it run only the tests that the change since `BASE` touches, and all tests once a day with `FULL_CHECK_CMD` |
| QA returns the same ticket again and again | QA should check only the problems it reported. New small ones go through the fast lane |
| The coordinator is always busy | It is passing messages along. Workers and QA should talk directly |
| An agent does not start, or follows old instructions | Old messages are still waiting for it. See "When an agent does not start" in `roles.md` |
| The disk is full | Run `bin/cleanup.sh`. The merge script also runs it every hour. If it does not free enough, add the project's build folders to `BUILD_DIRS` |
| The merge script stopped | See "When it prints STOP" in `merging.md` |
| A checkout cannot be given back | A terminal is still open in it, some work is not committed, or it belongs to another agent |
| Tickets merge without conflicts but tests fail | Two tickets expect different things. Change the newer one |
| A test fails only sometimes | It probably depends on how fast the machine is. Change the test so it does not |
| QA passed it, but it fails for real users | It was tested with special settings. Test with the normal ones |
