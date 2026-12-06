---
name: long-horizon-task-clean-up
description: >-
  Cleans up leftover long-horizon-task state: scans project folders for .long-horizon runs not yet
  archived (finished, dead or copies), archives selected runs into one zip each, and restores them.
  Use when the user wants to clean up, archive, compact or free space from old .long-horizon
  folders, see which runs are finished or dead, or restore an archived run.
---

# Long-horizon task clean-up

`C` below means `python3 ${CLAUDE_SKILL_DIR}/scripts/lhclean.py` (on Windows, `py -3` or `python` in place of `python3`). It is stdlib only, so it behaves the same on Windows, macOS and Linux. `C -h` lists commands and flags.

## Terms

- **Run**: one long-horizon-task state folder, `.long-horizon/` or a renamed `.long-horizon-<x>/` (a second run in the same project, or a hand-made archive).
- **Group**: `C scan` sorts every unarchived run into one:

  | Group | Meaning | Default advice |
  |---|---|---|
  | live | unfinished, touched within 21 days | keep; it may resume |
  | dead | unfinished, untouched over 21 days (a `running` plan here is a crashed session) | archive once the user confirms it is abandoned |
  | done | `plan.json` says `done` | archive |
  | copy | inside `trashcan/`, `backup/`, `_prev/`, `_Archive/` | archive with `--exclude` on the heavy folders, or tell the user the whole trashcan entry can go |
  | noplan | no `plan.json`: a hand-made archive or a broken run | read its contents with the user before acting |

- **Owned run**: a run below another skill's state file (`ALIVE.md` alive-pass, `progress.json` landscape-architect-team), one plan per round. A later round may read an earlier round's evidence as its baseline, so `C archive` refuses any run whose owner still has a live round.
- **Archive**: `C archive` zips the whole run, verifies the zip, then deletes everything except `PROGRESS.md`, `FINAL.md`, `DECISIONS.md` and the new `ARCHIVED.md` stub. `plan.json` goes into the zip, so long-horizon-task and other tools stop seeing the run. `C restore` reverses it exactly.
- **Where zips go**: by default one archive folder, `~/LongHorizonArchive` (`LHC_ARCHIVE_DIR` overrides; `--to <folder>` for one batch, such as an external drive). Evidence is mostly PNG, MP4 and GLB, which zip barely shrinks, so only moving zips out frees space. `--in-place` keeps each zip in its run folder.
- **Dropping heavy folders**: `--trash checkpoints` sends top-level entries to the system Trash (macOS Finder, Windows Recycle Bin, Linux `gio trash`) instead of the zip; the user can still put them back. `--exclude` deletes for good; use it only when the user says so.
- **Batch**: every `C archive` call is one batch with an id, logged in the archive folder. `C batches` lists them; `C restore --batch <id>` undoes a whole batch.

## Commands

| Invocation | Does |
|---|---|
| `scan` | `C scan`; show it grouped, with the size per group (below). |
| `archive <numbers or paths>` | Archive the selected runs (below). |
| `archived` | `C scan --archived`: every archived run, its date and zip. |
| `restore <path>` | `C restore <path>`; report where the zip was. |
| `undo [batch]` | `C batches`, then `C restore --batch <id>` for the one the user names (default: the latest). |

### scan

1. `C scan` (it scans the current folder; put `--root <folder>` before `scan`, once per folder, when the user names other folders such as their projects folder; `LHC_ROOTS` holds a permanent list). It reads each repo once for files pointing into the runs, about 20 s; `--no-refs` skips that.
2. Show the output, then a short recommendation: which numbers to archive now (done and copy runs with no `BLOCKS` flag), which dead runs need the user's word, and the space each choice frees. Explain the flags in plain words:
   - `BLOCKS: N pages show its images`: web pages display pictures from the run's evidence.
   - `BLOCKS: N scripts use it`: scripts, hooks or configs run code or read project files kept in the run.
   - `holds project files: …`: entries long-horizon-task never writes (a `course/` folder, a script), so the run doubles as project storage.
   - `cited by N files`: notes and data naming its evidence as a source; harmless.

### archive

1. Map the user's numbers to paths from the latest scan, and agree where zips go (the archive folder, `--to <folder>`, or `--in-place`) and whether heavy folders such as `checkpoints` go to the Trash (`--trash`).
2. `C archive --dry-run <paths…> [flags]`. Show every run's zip target, what is kept, `BLOCKED` reasons and git warnings. Get one confirmation for the batch. A blocked run needs the user to say so explicitly before you add `--force`.
   - **Pages show its images**: offer to fix them first. Copy each image out of the run (from the folder, or `git show` when it was already deleted) into an `images/` folder beside the page, following the naming already in that folder, rewrite the links, and check every link resolves. A page pasted into another page by a build script (a deck section, a partial) keeps paths relative to the page it lands in.
   - **Scripts use it**: the run holds working project tooling; leave it out of the batch unless the user moves that tooling out first.
   - **Already deleted before this archive**: tracked files someone removed earlier. `C commit` leaves them out unless the user asks for `--include-earlier`.
3. `C archive <paths…> [flags]` as one call, so the whole selection is one batch; report its batch id.
4. For runs that printed `git: N tracked files`, offer a local commit: `C commit <paths…> --trailer "<your commit attribution line>"`. It makes one commit per repo holding exactly the files now in each zip plus `ARCHIVED.md`, leaves anything else staged or changed in the repo alone, and leaves the zip untracked. A failing pre-commit hook usually means step 2 missed project tooling: restore that run (`C restore`) and tell the user.

Done when every confirmed run printed `archived:` and each git warning has a commit or the user's decision to leave it.
