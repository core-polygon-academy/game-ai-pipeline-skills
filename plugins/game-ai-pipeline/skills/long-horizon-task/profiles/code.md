# Profile: Code

For platforms built feature by feature and module by module.

**Shape.** Foundation tickets first (scaffold, shared types, auth, data layer), then one ticket per feature slice through every layer it needs. `max_parallel` defaults to 2 when modules live in separate directories, 1 otherwise. Resources: the directories a ticket writes (`src/billing`), plus `deps` for anything touching the lockfile or package manifest and `schema` for migrations — both exclusive.

**Branch.** Work on `long-horizon/<project-slug>`; create it at approval if the folder is a git repo. Never push.

## Verify
- The project's own checks pass: build, type check, lint, tests (find the commands in the manifest or CI config).
- New behaviour has tests that fail without the change.
- The ticket touched only its declared resources: `git status` shows no files outside them.

## Cleanup
- `git status` and `git stash list`: changes inside the ticket's resources from an interrupted step are rolled back to the last commit (`git restore` / `git clean` limited to those paths); changes outside them belong to another ticket and are left alone.
- Kill background processes the journal lists (dev servers, watchers) and free their ports.
- Remove temp branches, containers and test databases the journal lists.

## Checkpoint
One commit per verified ticket, staging only its declared resources: `git add <paths>` then `git commit -m "<id>: <title>"`. The master commits, one ticket at a time, so parallel tickets never share a commit.
