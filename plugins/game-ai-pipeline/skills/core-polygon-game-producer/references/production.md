# Production: GDD to playable build

Work the steps in order; each one ending in "user approves" waits for that approval.

## 1. House rules

The project root holds `TECH-STACK.md` and `PROJECT-STRUCTURE.md` (or `docs/standard/`), with `CLAUDE.md` telling every agent to follow them. If missing, install them with `core-polygon-project-standard` when it is available, or write them with the user: engine and language version, code style and naming, and where scripts, scenes, assets and design docs live. For Unity code, `unity-clean-code` applies when installed.

## 2. Check for Matt Pocock's skills

Look in the session's skill list for `to-spec` and `to-tickets` under any prefix (`to-spec`, `matt-to-spec`, `mattpocock-skills:to-spec`). They are user-invoked: you cannot run them, so hand the user the exact line to type.

If they are missing, offer the install, then a Claude Code restart:

```
claude plugin install mattpocock-skills@claude-plugins-official
```

If the user declines, write the spec and tickets yourself in the same shapes below.

## 3. Spec (user approves)

Hand the user this line, using the name the skill has in their list and the project's real GDD path:

```
/to-spec Write a spec from docs/design/gdd.md. Save it as docs/design/spec.md. Do not post it to an issue tracker.
```

The spec covers problem, solution, user stories with acceptance criteria, implementation decisions, testing decisions, and out of scope. Check it against GDD sections 8 (scope) and 9 (done checks) before the user approves.

## 4. Tickets (user approves)

```
/to-tickets Cut docs/design/spec.md into tickets. One Markdown file each in docs/design/tickets/. No issue tracker.
```

Each ticket is a vertical slice (`01-player-movement.md`): What to build, Blocked by, `Status: ready-for-agent`, acceptance checkboxes. The first ticket should give a playable greybox; art comes after the loop works.

## 5. Implement

Every ticket is built by Matt Pocock's `/implement` process: test-first at agreed seams, typecheck and tests as it goes, a code-review pass, then a commit. What changes with scope is who drives it.

Before the first ticket, confirm the test seam with the user and record it in `TECH-STACK.md`: `node --test` on pure game logic plus a `?bot=1` URL flag that plays and screenshots for three.js; EditMode tests on plain C# classes, run through Unity MCP, for Unity. Unity tickets need the Unity MCP connected ([engines.md](engines.md)). Bots prove a ticket works; the user still judges feel.

**Scope is large** when there are more than 6 open tickets, the build will run past one sitting (about 3 hours), or the user wants it to run unattended. Otherwise it is small.

### Small: the user drives `/implement`

Hand the user one line per ticket, in frontier order (the tickets whose blockers are all done):

```
/implement docs/design/tickets/01-player-movement.md
```

After each one, check its acceptance boxes against the result, tick them in the ticket file, set `Status: done`, and hand over the next line.

### Large: `long-horizon-task` drives, each builder follows `/implement`

`/implement` is user-typed, so builder subagents cannot invoke it; they read and follow its file instead. Find it first: the `SKILL.md` of the `implement` skill in the session's skill list (a `matt-implement/` or `implement/` folder under the Claude config's `skills/` or `plugins/cache/` directory).

Invoke `long-horizon-task` with:

```
start "Build every ticket in docs/design/tickets/. One long-horizon ticket per file, its Blocked by lines as depends, its acceptance boxes as the acceptance criteria. Profile: code. Each builder reads <path to implement SKILL.md> and follows that process inside its ticket, leaving the commit to the master's checkpoint. Follow TECH-STACK.md and PROJECT-STRUCTURE.md."
```

Set `max_parallel` to 1 for Unity (one live editor). When the run finishes, tick the boxes and set `Status: done` in each `docs/design/tickets/` file the run completed, and bring `FINAL.md`'s high-impact decisions to the user.

## 6. Then playtest

Hand off to stage 5 in [stages.md](stages.md). Bugs return here as new tickets and go through step 5 again; a running long-horizon plan takes them through `long-horizon-task amend`.
