# Asset manifest template

The manifest is the single tracking file for every stage. Re-runs read it to resume. Copy the block below and keep one table per category.

```markdown
# Asset manifest — <project>

Scope tier: <minimal | balanced | maximum>   Last updated: <YYYY-MM-DD>
Root: preproduction/   Bibles: bible/   Board: docs/assets/board/   Archive record: Archive/<YYYY-MM-DD>-assets.json

## Characters
| ID | Description | Tier | Status | Path | Source / licence | Review | User source? |
|---|---|---|---|---|---|---|---|
| CHR-elise-sprite-smile | Elise, café outfit, smiling, transparent | minimal | generated | assets/ui/character-elise-smile-v01.png | codex-image-gen → [prompt](…prompt.md) | pass | no |

## Backgrounds / locations
## Props
## UI
## Audio — BGM / SFX / ambient / voice
## 3D models
## Orphans awaiting decision
```

## Columns

- **ID**: `<CAT>-<subject>[-<variant>]`. Stable across renames; code and cue maps may cite it. Category codes: `CHR`, `BG`, `PROP`, `UI`, `BGM`, `SFX`, `AMB`, `VO`, `MDL`, `BIB`.
- **Tier**: the lowest tier that includes the asset.
- **Status**:
  - `have`: already in the project.
  - `missing`: needed, not yet found.
  - `sourced`: downloaded or supplied.
  - `generated`: created by the agent.
  - `blocked`: cannot proceed; the reason goes in Review.
  - `rejected`: failed review.
  - `approved`: passed review.
- **Source / licence**: a link to the asset's sidecar plus a short licence tag (`CC0`, `CC-BY <author>`, `Pixabay`, `user`, `generated`).
- **Review**: `pass`, `fail: <reason>`, `flagged: <reason>` (existing asset), or `technical-only` (audio).
- **User source?**: the answer collected at the stage 1 checkpoint.
