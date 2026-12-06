# Making backups automatic (optional)

This skill is invoked by the model. That means coverage depends on the model recognizing that a
task is destructive — reliable for bulk rewrites and deletions, not guaranteed for every single
edit. If the user wants *every* file touch backed up with no judgment involved, that is a
harness-level behavior, and the harness mechanism is a **PreToolUse hook**.

Nothing here is installed by default. Only do this when the user explicitly asks for automatic
backups; it changes their settings file, and it fires on every matching tool call for as long as
it is configured.

## What the hook does

`trashcan.py hook` reads the PreToolUse payload on stdin and snapshots whatever the call is
about to change:

| Tool | Backed up |
|---|---|
| `Edit`, `Write`, `MultiEdit` | `tool_input.file_path`, if it already exists |
| `NotebookEdit` | `tool_input.notebook_path` |
| `Bash` | Existing paths named in the command, **only** when it matches a destructive pattern: `rm`, `mv`, `truncate`, `shred`, `sed -i`, `>` redirection, `git reset --hard`, `git clean -fd`, `git checkout --` |

It always exits 0. A backup failure must never block the user's work, so problems go to stderr
and the tool call proceeds. It writes nothing when there is nothing to save — a new file being
created has no prior version, and a harmless `ls` matches no pattern.

## Install

Pick a scope. Global covers every project; project-local covers one repo.

| File | Scope |
|---|---|
| `~/.claude/settings.json` | all projects |
| `<project>/.claude/settings.json` | one project, shareable |
| `<project>/.claude/settings.local.json` | one project, gitignored |

Hooks cannot see `${CLAUDE_SKILL_DIR}`, and a plugin's folder changes with each update, so first copy the script to a fixed place:

```bash
mkdir -p "$HOME/.claude/hooks" && cp "${CLAUDE_SKILL_DIR}/scripts/trashcan.py" "$HOME/.claude/hooks/trashcan.py"
```

Then merge this into the chosen file — if a `hooks` key already exists, add to its `PreToolUse`
array rather than replacing it:

```json
{
  "hooks": {
    "PreToolUse": [
      {
        "matcher": "Edit|Write|MultiEdit|NotebookEdit",
        "hooks": [
          {
            "type": "command",
            "command": "python3 \"$HOME/.claude/hooks/trashcan.py\" hook",
            "timeout": 30
          }
        ]
      },
      {
        "matcher": "Bash",
        "hooks": [
          {
            "type": "command",
            "command": "python3 \"$HOME/.claude/hooks/trashcan.py\" hook",
            "timeout": 30
          }
        ]
      }
    ]
  }
}
```

Use `$HOME` rather than `~` — the tilde is not reliably expanded in every execution context. On Windows, write `py -3` (or `python`) in place of `python3` if `python3` is not found. Copy the script again after updating the skill to pick up fixes.
Hooks are read at session start, so restart Claude Code (or run `/hooks`) after editing.

## Verify without waiting for a real edit

```bash
cd <some-project>
echo '{"hook_event_name":"PreToolUse","cwd":"'$PWD'","tool_name":"Edit",
       "tool_input":{"file_path":"'$PWD'/README.md"}}' \
  | python3 "$HOME/.claude/hooks/trashcan.py" hook
python3 "$HOME/.claude/hooks/trashcan.py" list .
```

A snapshot labeled `edit` should appear. If nothing does, check that the path exists and that
the JSON parsed — parse errors print to stderr and exit 0 by design.

## The cost, stated honestly

Every matching tool call does a file copy and a SHA-256. That is milliseconds for source files
and invisible in practice, but two things are worth knowing before turning it on:

- **Snapshot count grows fast.** One per edit, and agents edit a lot. Since this skill never
  auto-prunes, run `trashcan.py status .` occasionally and `prune --keep 20` when it bothers
  you. If you would rather it self-manage, add a retention flag to the hook command.
- **Large files get copied too.** There is no size cap by default. If the agent edits large
  generated files or assets, add a guard to the hook invocation or exclude those paths.

## Uninstall

Remove the `PreToolUse` entries you added and restart. Existing snapshots are untouched —
`trashcan/` and every recovery command keep working exactly as before, since the CLI has no
dependency on the hook.
