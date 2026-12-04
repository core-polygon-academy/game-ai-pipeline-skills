---
name: asset-preproduction
description: >-
  Pre-production asset manager for images, audio and 3D models: works out which assets a
  project needs, builds bible sheets (character turnarounds, expressions, location floor
  plans, prop sheets), then gathers, generates, reviews, renames and archives the assets
  ahead of implementation, and publishes a one-page asset board. Use for "what assets do we
  need", "gather/create assets for this project", "make a character/location bible or model
  sheet", "review our generated images", "organize/rename/archive our assets", or "make an
  asset overview board". A single one-off image goes to codex-image-gen; wiring audio
  into code stays with browser-audio-production.
---

# Asset pre-production

`$SKILL_DIR` in this skill's reference files and scripts means this skill's folder, `${CLAUDE_SKILL_DIR}`; `$SKILL_DIR/../<name>` is a sibling skill.

Act as the pre-production lead of an animation studio. Every asset is tracked in one **manifest**, and recurring entities are locked down in **bibles** before any shot-level asset is made. Every later asset is drawn from its bible.

## Before any stage

1. Work inside the **preproduction root**, `<project>/preproduction/`: every file this skill writes goes there (manifest, bibles, assets, 3D workspaces, scripts, board, archive), even when the project has its own asset folders. Pre-production is a candidate pool, and production pulls only the assets it adopts. Reuse an existing `preproduction/`, otherwise create it. Files outside the root are read and linked in place. Paths in this skill and its references are relative to the root.
2. Read the project's `AGENTS.md` / `CLAUDE.md`, README and design docs. Project conventions override this skill's defaults for naming, folder layout inside the root, art direction, delegation and prompt preservation. Where an authoritative entity file already exists (a character profile, a style guide), link to it rather than restating it.
3. Locate the existing asset tree: image, audio, model, archive and reference folders. Note the engine (Unity `Assets/`, web `public/`, Blender files, plain HTML). Treat Unity, Unreal or Blender character/environment work as a **3D project**.
4. Find the manifest. Use the existing `ASSET-MANIFEST.md` if there is one; otherwise create one from [references/manifest-template.md](references/manifest-template.md) at `docs/assets/ASSET-MANIFEST.md`. Rows the manifest already holds mark where a previous run stopped.
5. Pick the entry stage. The full pipeline is the default. Start later when the user asks for a single stage, such as "just review" (stage 4), "just tidy" (stage 5) or "just the board" (stage 6).

## 1. Asset list

Ask the user for a **scope tier** unless they already gave one:

- **minimal**: assets the design docs or code explicitly reference (a named scene, character, cue or prop).
- **balanced**: everything needed to implement the documented features.
- **maximum**: also nice-to-haves (variants, extra expressions, ambient layers, colour script).

Derive the list from the design data, then match each row to existing files. Mark entities that recur across two or more assets as bible candidates.

**Checkpoint:** show the manifest. In the same message, ask about every `missing` row: "do you have a source? (path / no)". **Done when** the user approves the list, and each `missing` row has either a user source or an explicit "no".

## 2. Bibles

Build bibles for the tier's entities following [references/bible-sheets.md](references/bible-sheets.md): characters, locations, recurring props and the project style guide. Existing sheets count as partial coverage, and only the missing views are added. Keep user-approved sheets in place unless the user asks to replace them.

**Checkpoint:** present every bible. **Done when** the user approves each one or gives revisions, and the revisions have been applied.

## 3. Gather and create

For each `missing` row, try sources in order: the user's supplied source, then [references/sourcing.md](references/sourcing.md) (images, audio, 3D through the `image-to-3d-model` skill, licence policy, provenance). Always attach the matching bible sheets as references when generating. Each acquired asset gets a sidecar file and a manifest row update before moving on. **Done when** every approved row is `sourced`, `generated` or `blocked`, and each `blocked` row states its reason.

## 4. Review

Apply [references/review-checklists.md](references/review-checklists.md) to every new asset. On the first run, also review the existing assets. Regenerate a failing new asset up to 2 times, then show the user the best attempt and say what is still off. Existing assets that fail are only flagged. **Done when** every row has a review verdict recorded in the manifest.

## 5. Organize

Write a reorganization plan following [references/organization.md](references/organization.md): renames, moves, archive candidates, orphans, and every file whose references change.

**Checkpoint:** the user approves the plan before anything moves. Snapshot with the `trashcan` skill, apply the plan, update the references, then grep again for every old path. **Done when** no old path remains referenced, the archive record is written, and the manifest paths match the disk.

## 6. Board

Publish the team overview following [references/board.md](references/board.md): one 16:9 HTML slide (built with the `web-design-engineer` skill if it is installed), exported to PNG. **Done when** both PNGs exist at 1920×1080 and 3840×2160, you have viewed the 1× PNG, and every count and spec on it matches the manifest. The board is a view of the manifest: after any later change to a row it shows, edit the HTML and re-export both PNGs.

## Hand-off

Report the counts per status and tier, the blocked rows and their reasons, the orphans awaiting a decision, any remaining user review, and the board PNG path.
