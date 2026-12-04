# Organization

## Hierarchy

Everything lives under the preproduction root. Keep the structure an existing root already has; a new root gets this tree:

```
preproduction/
  assets/
    images/{backgrounds,characters,props,ui,illustrations}/
    audio/{bgm,sfx,ambient,voice}/
    models/{characters,props,environments}/
    references/        # user source photos, never renamed or archived
  bible/{characters,locations,props}/<entity>/
  3d/<Name>/           # image-to-3d-model workspaces; out/ holds the deliverable
  tools/               # generation and build scripts written during the run
  docs/assets/         # manifest, sourcing sheets, board/
  Archive/             # mirrors original paths
```

## Naming

Use `<category>-<subject>[-<variant>]-v<NN>.<ext>` in lowercase kebab-case, for example:

- `background-cafe-v01.png`
- `character-elise-smile-v02.png`
- `sfx-door-chime-v01.ogg`
- `model-coffee-cup-v01.glb`

Bible sheets use the form `bible-<entity>-<sheet>-v<NN>`, for example `bible-elise-turnaround-v01.png`. Rename the sidecar with its asset. Leave a project's established naming pattern in place and fit new files to it.

## The plan

The plan lists:

- **Renames and moves:** old path → new path.
- **Reference updates:** every file and line that cites an old path. Search code, HTML, CSS, JSON, Markdown, scene files and cue maps for the full path, the basename, and URL-encoded forms (`%20`).
- **Archive:** files that are **superseded** (a newer version of the same asset exists) **and** unreferenced anywhere.
- **Orphans:** unreferenced files with no newer version. List them for the user to decide; they may be source material.
- **Protected files:** source reference photos, user uploads and everything outside the preproduction root stay exactly where they are.

## Applying it

1. Back up with the `trashcan` skill before the first move.
2. Move or rename each asset together with its `.meta` file, if it has one, so Unity GUID links survive.
3. Move archived files to `Archive/` under the same relative path. Write `Archive/<YYYY-MM-DD>-assets.json` listing each file's original path, archive path, reason and replacement.
4. Update the references. Grep again for every old path and basename; the stage is done only when the grep is empty, apart from the archive record.
5. Update the manifest paths and the `.bible.md` links.
