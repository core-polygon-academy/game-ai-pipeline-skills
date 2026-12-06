# Report template

For broad questions only. A narrow question gets a direct answer in chat — a designer who asked
one thing does not want a document.

Write to `<topic>.md` alongside the cached model — `docs/design/playthrough/` by default, or wherever
this project keeps design docs. Name it for the question, not the date: `post-tutorial-gap.md`,
`first-hour.md`, `zone-2-pacing.md`.

## Structure

```markdown
# <What this analyzes>

## Context
What was asked and why. State the headline answers up front — a designer should be able to
read this section alone and know whether to read further.

## Player state at <the starting point>
A table: resources, unlocks, what they own, what they've been taught. Cite each.
Call out explicitly what the game has NOT taught them yet — that gap is often the finding.

## What the player can actually do
Split into what works and what doesn't:
- **Works** — activity, cost, where it's reached from
- **Locked / absent / unwired** — and which of those three it is, because they're different problems

## Simulated playthrough
A timeline. Clock time in the left column, what happens on the right. Include the dead
stretches — "nothing new happens for 12 minutes" is a finding, not a gap in the analysis.

## <The gate / question> — the derivation
Show the work: constants with citations, the tick table, the conversion to real time, and the
exact sequence the player experiences. Someone should be able to check your arithmetic without
re-reading the code.

Then the branches — passive player vs engaged player. Where they diverge, say why. Where they
converge, say so; it means the answer is robust.

## Findings
Numbered, most actionable first. Each one: what's wrong, the evidence with a citation, and the
consequence in player terms. Mark clearly whether each is a **balance** issue (a designer can
retune it) or a **bug** (needs an engineer) — conflating them wastes both their time.

## Recommendation
Only if you have one worth making. Say what you'd change and what it costs. If something needs
a decision you can't make, name the decision and who should make it rather than picking silently.

## Verification
How to confirm this in-game: setup required, what to watch, what would falsify the analysis.
Include the case that's currently unreachable if there is one — that's the run that matters most.
```

## What makes these reports useful

**Lead with the answer.** The number, then the derivation. Not a tour of the code ending in a
conclusion.

**Cite everything.** `file.ext:line`. A designer who disagrees needs to be able to check you,
and the next run needs to be able to re-verify without starting over.

**Separate verified from inferred.** "The code does X" and "I assume the player does Y" carry
different weight and must not blur together. Assumptions are fine; unmarked assumptions are not.

**Report dead stretches honestly.** If the player has nothing to do for ten minutes, that is the
most valuable sentence in the report. Don't fill it with a list of technically-available menus.

**Say what you couldn't determine.** A known gap is useful; a confident guess papering over one
is worse than silence.

**Don't pad.** Findings that don't affect the question belong in a short "also noticed" list at
the end, or nowhere. A report where everything is load-bearing beats an exhaustive one the
designer has to triage.
