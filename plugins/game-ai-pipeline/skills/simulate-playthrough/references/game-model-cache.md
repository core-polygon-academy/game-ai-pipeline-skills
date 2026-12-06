# The game model cache

`game-model.md` (in `docs/design/playthrough/`, or wherever this project keeps design docs) accumulates
what previous runs derived about how the game works, so each new question starts from constants
instead of rediscovering them. Establishing the clock, the data source, and the wiring status is
most of the cost of a playthrough question, and it is the same work every time.

## What belongs in it

Facts that are **derived** and **stable**: the clock conversion, decay and income rates and
where they're read, progression gates and their real trigger conditions, wiring status per
system, and the source-of-truth file for content.

What does not belong: the reports themselves (those are separate files), anything you didn't
verify, and anything trivially greppable — a cached copy of a JSON file is a liability, since
it can drift from the real one and buys nothing.

## Format

Every fact carries a citation. A fact without one cannot be re-verified and will eventually be
believed when it shouldn't be.

```markdown
# Game model — <project>

> Derived cache for playthrough analysis. Every claim cites the code it came from.
> Verify anything load-bearing against its citation before relying on it.

## Staleness
| Section | Derived from | Fingerprint | Derived on |
|---|---|---|---|
| Clock | `path/to/Clock.cs`, `content/Balance.json` | `a1b2c3d4` | 2026-07-25 |
| Economy | `path/to/Income.cs`, `content/Balance.json` | `e5f6a7b8` | 2026-07-25 |

## Clock
- One in-game day = **720 real seconds** (600 day + 120 night) — `Balance.json` day_seconds/night_seconds
- Day hour = 60s, night hour = 8.57s — `DayClock.cs:32-37`
- Clock is **held** by: any blocking popup, minigames, cutscenes — `ClockPause.cs:76-79`

## Progression gates
| Gate | Real condition | Fires after | Source |
|---|---|---|---|
| Chapter 2 | any pet Mood < 75 | ~36 min in-app clock | `content/Chapters.json` |

## Wiring status
| System | Status | Evidence |
|---|---|---|
| Shop income | **display only — never granted** | no grant call downstream of `GetIncome()` |
| Daily login quest | **never fires** | `QuestEvent.DailyLogin` has no emit site |
```

The wiring table is the highest-value part. It is expensive to derive, easy to get wrong from
data files alone, and it's what stops the next run from confidently reporting a system that
doesn't run.

## Staleness

Fingerprint the sources each section was derived from:

```bash
# from repo root; git hashes file contents the same way on every OS
git hash-object path/to/Clock.cs content/Balance.json | git hash-object --stdin | cut -c1-8
```

Record it per section, not per file, so a change in one area doesn't invalidate the whole cache.
On each run, recompute and compare:

- **Match** → the section is still good. Spot-check anything load-bearing anyway; a fingerprint
  proves the file didn't change, not that the previous run read it correctly.
- **Mismatch** → re-derive that section and update its row. Don't silently keep the old numbers.
- **No cache** → derive what the current question needs and write the file. Don't try to model
  the whole game up front; let it accumulate across runs.

Prefer content-version stamps when the project already has one (a content build hash, a schema
version). They're cheaper to compare and more meaningful than a file hash.

## Keeping it honest

Note where the cache and the design docs disagree — that gap is usually a real finding and it's
worth preserving across runs rather than rediscovering.

When a cached claim turns out to be wrong, fix it in place and don't leave the old value
alongside. A cache with two competing numbers is worse than no cache, because the next run has
to re-derive to break the tie, which is exactly the cost this file exists to avoid.
