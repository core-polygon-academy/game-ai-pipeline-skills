---
name: long-horizon-task
description: >-
  Runs a long-horizon task (hours to days: a large Blender map, a long design document expanded
  item by item, a platform with many modules) as approved tickets worked by subagents, with
  PROGRESS.md, a live ETA and crash-safe resume. Use when the user starts such a task, says
  resume / status / amend for one, or a session opens in a folder holding .long-horizon/plan.json.
---

# Long-horizon task

`$SKILL_DIR` in this skill's reference files and scripts means this skill's folder, `${CLAUDE_SKILL_DIR}`; `$SKILL_DIR/../<name>` is a sibling skill.

You are the **master**. You plan, dispatch, verify and report; subagents do the work. Everything that matters lives on disk in `.long-horizon/`, so a crash, a compaction or a new session loses nothing: you re-read state every loop and keep none in your head.

`L` below means `python3 ${CLAUDE_SKILL_DIR}/scripts/lht.py` run from the project root. It is the only writer of `plan.json` and re-renders `PROGRESS.md` on every change; never edit either by hand. `L -h` lists every command.

## Commands

| Invocation | Does |
|---|---|
| `start "<goal>"` | Plan → user approval → run. [references/planning.md](references/planning.md) |
| `resume` | Recover interrupted tickets, then run. [references/recovery.md](references/recovery.md) |
| `status` | `L status`, show it, plus blockers and high-impact decisions. Read-only. |
| `amend "<change>"` | Add (`L add`), edit (`L edit`), drop (`L drop`) or unblock tickets; write or update their ticket files; `L log` the change; show the new `L status`. If the plan was running, keep running. |

One project per folder. A `start` where `.long-horizon/` already exists becomes `resume`.

## State

```
.long-horizon/
  plan.json        tickets, status, timers (via L only)
  PROGRESS.md      rendered view for the user
  profile.md       only when no bundled profile fits
  tickets/T-NNN.md the spec: what to build and how to check it (templates/ticket.md)
  journal/T-NNN.log timestamped steps and side effects (via `L journal`)
  DECISIONS.md     judgment calls (via `L decide`)
  FINAL.md         end report
```

`.long-horizon/` is the run's own record and gets archived once the run ends (long-horizon-task-clean-up zips it). Deliverables live in the project tree: pages and decks show copies of renders placed in the project's images folder, and scripts, hooks and build tools the project keeps go under its own folders. `evidence/` holds proof for verification and nothing the project needs.

The **profile** (`profiles/<name>.md`, or `.long-horizon/profile.md`) defines, for its domain, how a ticket is verified, how its side effects are cleaned up, how it is checkpointed, and which resources are exclusive. Read it before planning, resuming or verifying.

## The run loop

The run is unattended: the plan was approved once, and from here you decide alone and record every judgment call in DECISIONS.md. Each pass:

1. **Read state.** `L status --json`. Plan `paused` → stop and report; `done` → nothing to do.
2. **Fill slots.** `L next` lists tickets ready now (dependencies done, resources free, within `max_parallel`). For each: `L start <id>`, then dispatch a **builder** subagent in the background with the prompt from [references/prompts.md](references/prompts.md). Nothing ready and nothing running → step 6.
3. **On a builder's return**, read its summary (never the deliverables themselves) and verify:
   - **S**: check every evidence path it lists against the acceptance criteria yourself.
   - **M / L**: `L verifying <id>`, dispatch a fresh **verifier** subagent (references/prompts.md) and wait for its verdict.
4. **Settle the ticket.**
   - Pass → checkpoint per the profile (git commit, versioned save), then `L done <id>` and relay its output line to the user verbatim, followed by any blockers and `N new decisions (K high-impact)` since the last report.
   - Fail on attempt 1 → `L retry <id> --reason "<what failed>"`; the next builder gets the failure notes.
   - Fail on attempt 2 → `L fail <id> --reason "..."`.
   - Needs something only the user can give → `L block <id> --reason "..."` and move on. That means logging in, accepting terms, paying, passing a CAPTCHA, or facts only they hold. An approval, gate, sign-off, spend or retry is not on that list. Settle it yourself under the profile's **Decision style**, whose default is decided by the master and reported afterwards, unless the user says otherwise. Log it with `L decide --impact high`.
5. **Check usage.** When a usage warning reports the 5-hour or weekly limit at 80 % or more, or a subagent dies on a rate limit: let running tickets finish and settle, start nothing new, `L pause --reason "usage limit" --until "<reset time>"`, notify (below) and stop. Paused time is excluded from the ETA. Otherwise go to 1.
6. **End of queue.** Pending tickets remain but all are blocked or failed → `L halt --reason "..."`, notify, list each blocker with what it needs, stop. Nothing remains → make the project stand alone (below), write `FINAL.md` (below), `L finish`, notify.

**Stand alone**: search the project, outside `.long-horizon/`, for paths into it. Pages that show its images get a copy of each image in the project's images folder and the link rewritten; scripts, hooks or configs that run files kept in it get those files moved into the project tree. Done when only notes citing evidence still point inside.

Keep your own context **thin**: subagent summaries are capped at 15 lines, deliverables stay on disk, and the next action always comes from `L status`, not from memory.

## Notify

Push a notification (PushNotification tool) only on: halted (everything blocked), paused for usage, finished. When the tool is unavailable, the status line of PROGRESS.md carries it; say so once in the terminal.

## FINAL.md

What was delivered, each item with its path; total active time against the first ETA given after calibration; tickets left blocked, failed or dropped, each with its reason; every high-impact decision from DECISIONS.md, for the user to review.
