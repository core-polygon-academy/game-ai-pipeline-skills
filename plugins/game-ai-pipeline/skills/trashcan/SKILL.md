---
name: trashcan
description: Back up files to a project-local trashcan/ folder before an AI agent modifies or deletes them, and restore them afterwards. Snapshots are byte-exact, timestamped, SHA-256 verified, and never auto-deleted. Use this BEFORE any destructive or bulk file operation — deleting or moving files, overwriting a file wholesale, running a codemod/formatter/rename across many files, applying a migration or refactor plan, `rm`/`mv`/`git reset --hard`/`git clean`/`sed -i`/shell redirection that clobbers a file, or editing anything untracked or gitignored where git cannot help you. Also use it for recovery, whenever the user says anything like "undo what you just did", "restore that file", "you overwrote my config", "I lost those changes", "can I get the old version back", "revert those edits", "put it back the way it was", or asks what backups exist. Trigger it proactively — the user does not need to say "trashcan" or "backup"; the moment a task involves deleting files or rewriting a batch of them, snapshot first. Prefer this over telling the user to rely on git, since git does not protect untracked, ignored, or never-committed files. Not for database backups, dependency caches, or general disaster recovery.
---

# Trashcan

Make file changes reversible. Copy first, edit second, restore on demand.

All commands are one script:

```bash
python3 ${CLAUDE_SKILL_DIR}/scripts/trashcan.py <subcommand> <project-path> [...]
```

On Windows, use `py -3` or `python` where `python3` is not found. The script is stdlib only and runs the same on Windows, macOS and Linux.

`<project-path>` can be any path inside the project — it resolves to the enclosing git repo
root, or that directory if there is no repo. Snapshots land in `<project>/trashcan/`, which is
added to `.gitignore` automatically.

## Why bother when git exists

Git already protects committed, tracked files, and for those a snapshot is mostly redundant.
The trashcan earns its place on everything git does not cover:

- **Untracked files** — new work that has never been committed. `git checkout` cannot bring
  these back; nothing can.
- **Gitignored files** — `.env.local`, local configs, generated content, build inputs. Often
  the most painful to reconstruct because nobody has a copy.
- **Nested or ignored sub-repos** — common in mixed backend/frontend/game repos, where the
  parent's `git status` shows nothing at all for the child.
- **Move-plus-rewrite in one pass** — a file that is relocated *and* edited leaves git with no
  clean "previous version" to diff against.
- **Projects that are not git repos at all.**

So when deciding whether a snapshot is worth it, the question is not "is this risky?" but
"if this goes wrong, what else has a copy?" When the answer is nothing, snapshot.

## When to snapshot

Take a snapshot **before** starting, not after something looks wrong:

- Deleting or moving files — use `trashcan.py rm` instead of `rm` and it happens for free.
- Bulk edits: roughly three or more files, or any scripted rewrite (`sed -i`, codemod,
  formatter, mass rename, find-and-replace across a tree).
- Overwriting an existing file wholesale rather than editing part of it.
- Applying a migration or refactor plan the user approved — one snapshot before the whole plan,
  and another before its riskiest step.
- Shell commands that clobber: `>` redirection onto an existing file, `truncate`,
  `git reset --hard`, `git clean -fd`, `git checkout -- <path>`.
- Anything touching untracked or gitignored files, however small.

Skip it for single-file edits to tracked, committed code — git has that covered, and
snapshotting every keystroke turns `trashcan/` into noise nobody trusts.

## Commands

```bash
T=${CLAUDE_SKILL_DIR}/scripts/trashcan.py

# snapshot before working
python3 $T backup . src/auth.ts src/db.ts --label refactor-auth --reason "renaming exports"
python3 $T backup . src --label pre-codemod          # a directory, recursively
python3 $T backup . --git-dirty --label pre-bulk     # every modified + untracked file

# delete safely — copies, then removes
python3 $T rm . build/stale.js docs/old/

# see what exists
python3 $T list .
python3 $T status .                    # counts and disk usage
python3 $T find . auth                 # every backup whose path matches "auth"

# recover
python3 $T undo .                      # reverse the most recent snapshot
python3 $T revert .                    # every backed-up file → its newest backup
python3 $T restore-file . src/auth.ts  # one file, newest backup
python3 $T restore . trashcan/2026-07-28T10-15-00Z_refactor-auth
python3 $T prune . --keep 10           # manual only; nothing expires on its own
```

`--label` is a short slug in the folder name; `--reason` is one line stored in the manifest and
shown by `list`. Both are worth setting — three days later `2026-07-28T10-15-00Z_pre-codemod`
with "renaming auth exports across src/" is recoverable knowledge, and a bare timestamp is not.

Add `--dry-run` to any recovery command to see what would change before it changes.

## Choosing a recovery command

The distinction that actually matters when someone says "undo what you did":

- **`undo`** reverses exactly one snapshot — the most recent one. Precise, and right when the
  damage came from a single operation you just performed.
- **`revert`** rolls *every* file the trashcan knows about back to its newest backup. Right when
  the damage is spread across several operations and no single snapshot covers all of it.
- **`restore-file`** targets one path. Right when most of the work was good and one file was
  collateral damage.

`undo` reports any other backed-up files that still differ from their backups, so a partial
recovery does not get mistaken for a complete one. If the user's complaint is broader than what
`undo` fixed, follow up with `revert`.

Recovery is itself reversible: before overwriting anything, a `pre-restore` or `pre-revert`
snapshot captures the current state. Those safety snapshots are deliberately never chosen as
"the newest backup" by `revert` or `restore-file` — they hold the damaged state, so selecting
one would faithfully restore the breakage. Reach them with an explicit `restore` by name, or
`restore-file --include-safety`.

## Working with the user

**Say where the backup is, once, when you take it.** One line — path and file count — then get
on with the task. Narrating every snapshot is noise; never mentioning them means the user never
learns the safety net exists and cannot use it when you are not around.

**Report the untracked count.** `backup` prints how many snapshotted files are untracked by
git. That number is the real value of the operation, and it is worth repeating to the user
because for those files the snapshot is the only copy that exists anywhere.

**Offer the undo when things go wrong.** If the user sounds unhappy with a change, lead with the
exact restore command rather than trying to hand-repair the file. Reconstructing a file from
memory produces something that looks right and silently is not.

**Do not prune in the same session that created snapshots.** The user has not reviewed the
changes yet. When `status` reports the folder is getting large, mention it and let them decide.

**Never put anything inside `trashcan/` on the normal work path.** It is a recovery store, not
a scratch directory, and `rm` refuses to touch it for that reason.

## Notes

Everything is stdlib Python 3 — no dependencies, works in any project regardless of language.
`--help` on any subcommand explains its flags.

To make backups automatic on *every* edit rather than depending on this skill being invoked,
see `references/automate-with-hook.md`. That requires a settings.json hook, which this skill
does not install on its own.
