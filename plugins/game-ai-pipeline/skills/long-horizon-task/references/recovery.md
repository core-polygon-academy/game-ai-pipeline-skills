# Recovery (`resume`)

A previous session died (crash, restart, closed terminal, usage pause). Recovery is done when no ticket is `running` or `verifying` in `L status --json` without a live subagent behind it, every interrupted ticket's leftovers are cleaned or adopted, and the plan is `running` again.

1. **Read state.** `L status --json` and the profile. Show the user the status header and ask once whether to resume (one word is enough). If the plan is `paused` and its `--until` time has not passed, say when it can resume and stop.

2. **For each ticket listed in `open`** (it was in flight when the session died):
   - `L recover <id>`: closes its timer at the last journal entry and returns it to pending, so dead time is not counted.
   - Dispatch a **recovery** subagent (references/prompts.md) with the ticket file, its journal and the profile's Cleanup section. It compares the journal with the real state on disk or in the app, removes or adopts partial artefacts, and returns either `continue from step N` or `restart`.
   - `continue` → `L start <id> --resume` and dispatch a builder told to start at step N. `restart` → leave it pending; the run loop restarts it as a normal attempt.
   - Recovery subagents for tickets that share a resource run one at a time.

3. **Blocked tickets.** List them with their reasons; the user may resolve some now (`L unblock <id>`).

4. `L run` if the plan was paused or halted, then enter the run loop in SKILL.md.
