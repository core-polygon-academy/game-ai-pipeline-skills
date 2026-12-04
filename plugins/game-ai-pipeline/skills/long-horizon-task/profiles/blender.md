# Profile: Blender

For scene work through the Blender MCP: large maps, digital twins, terrain tiles, asset sets.

**Resources.** `blender` is exclusive (one live instance), so `max_parallel` defaults to 1. Add a per-area resource (`tile_07`) when tickets also touch files outside Blender in parallel-safe ways.

**Naming.** Temporary objects, collections and images a ticket creates carry the prefix `_tmp_<id>_` (e.g. `_tmp_T014_bakeplane`); work-in-progress collections are named `<id>_wip`. This is what makes cleanup findable.

## Verify
- The ticket's versioned file exists and opens: `<scene>_<id>.blend`.
- Scene facts by query, not by eye: object and polygon counts, bounding boxes, material assignments, missing textures (`bpy.data.images` with no file), against the criteria's numbers.
- Visual criteria: a render or `look` capture saved to `.long-horizon/evidence/<id>_*.png`, then compared against the reference the criterion names.

## Cleanup
- Reopen the last accepted versioned `.blend` (the newest `_<id>.blend` of a `done` ticket); the live scene after a crash is untrusted.
- Remove leftovers in that file: anything named `_tmp_<id>_*`, collections `<id>_wip`, orphan data (`bpy.ops.outliner.orphans_purge`).
- Delete SIDE-EFFECT files from the journal (bake outputs, exports under `tmp/`).
- Blender not responding over MCP → block the ticket with reason "Blender not reachable" and halt; the user must restart it.

## Checkpoint
Save `<scene>_<id>.blend` beside the working file after verification; the next ticket opens it. Never overwrite an accepted version.
