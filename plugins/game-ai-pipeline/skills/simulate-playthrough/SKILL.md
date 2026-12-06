---
name: simulate-playthrough
description: >-
  Simulate what a player actually experiences in this game by reading the codebase — what they
  can do at a given point, what the moment-to-moment loop is, how long until the next gate or
  unlock fires, and where the pacing breaks — then write it up as a markdown report for game
  and level designers. Use this whenever someone asks a question about player experience that
  can only be answered by tracing game code: "simulate a playthrough", "what can the player do
  after the tutorial", "how long until chapter 2 / the next unlock", "is the early game too
  slow", "what does the first hour look like", "analyze this as a level designer", "walk me
  through the new player experience", "how long to reach level 5", "what's the progression
  curve", "is there enough to do between X and Y". Trigger it even when the user never says
  "simulate" or "playthrough" — any question about player pacing, progression timing, economy
  balance, gate/unlock conditions, or "what is the player doing during this stretch" belongs
  here. Also use it when asked to check whether a game feature is actually wired up end to end,
  or to refresh/rebuild the cached game model in docs/design/playthrough/.
---

# Simulate a playthrough from the codebase

Designers need to know what the game *actually does*, not what it was specified to do. Design
docs go stale, features get half-wired, and balance numbers live in files nobody has read in
months. This skill answers player-experience questions by deriving the answer from source, and
writes it down so the next question is cheaper.

## The one thing that matters most

**A number that no code path applies is not a number — it is a display artifact.**

The most damaging thing you can put in a designer's report is a confident figure for a system
that does not run. They will plan around it. Real examples of this failure mode: income that is
computed and rendered into a label but never granted; a quest whose progress event is never
fired; an outcome handler that is a `TODO` stub; a threshold trigger that is already true on
first boot because it compares an absolute counter instead of an elapsed one.

Every one of those *looks* implemented from the data files. You only catch them by following
the value to the code that applies it. So: for each quantity that matters to your conclusion,
find the line that actually mutates player state. If you cannot find it, that is your headline
finding, not a footnote. `references/wiring-audit.md` has the specific checks.

## Output: match the size of the answer to the size of the question

Read what was asked before deciding what to write.

**A narrow question** ("how long until chapter 2?", "can they afford a second zone?") gets a
direct answer in chat: the number, the derivation that produced it, and the assumptions it
rests on. Do not write a file unless asked. A designer who asked one question does not want a
300-line document.

**A broad question** ("simulate the first hour", "analyze the early game") gets a written report,
plus a short summary in chat covering the headline finding and anything that surprised you. Use
the template in `references/report-template.md`.

Either way, update the cached model (below) with whatever you newly derived.

## Where these files go

`docs/design/playthrough/` by default. If the project already has a documentation convention — a `docs/`
tree with its own structure, a `design/` folder, a wiki directory — follow that instead and put
them where a designer on this project would actually look. What matters is that they're findable
and committed, not the exact path.

## The cached game model

`game-model.md`, sitting alongside the reports, is the accumulated and cited answer to "how does
this game actually work" — clock, economy, progression gates, and wiring status. It exists so
that the second and tenth playthrough question don't re-derive the same constants.

**Read it first, if it exists.** Then verify staleness before you trust it: it records the
source files it was derived from and a fingerprint. If the sources changed, re-derive the
affected sections rather than re-deriving everything.

**Treat it as a cache, not as truth.** It is a previous run's reading of the code, and it can
be wrong or outdated. When a cached figure is load-bearing for your conclusion, re-check the
one line it came from. Cheap insurance; the whole report rests on those numbers.

**Write back what you learned**, with `file.ext:line` citations, so the next run inherits it.
Format and staleness mechanics are in `references/game-model-cache.md`.

## Method

### 1. Establish the model

Anything the cache already covers and whose fingerprint still matches, you can take from there —
that's what it's for. Derive the rest, and cite it with file and line:

- **The data source of truth.** Games usually have one — content JSON, a spreadsheet export, a
  ScriptableObject tree, constants in code. Find which one the *runtime* reads. Projects often
  have several that disagree; the one that ships is the one the loader points at.
- **The clock.** What is one in-game time unit in real seconds? Which systems tick on it? This
  is the conversion factor for every "how long until" answer, and it is almost never 1:1.
- **What stops the clock.** Menus, modal popups, cutscenes, minigames, offline periods. The gap
  between "X minutes of game time" and "X minutes of a person's life" is usually large, and if
  you miss it every duration you report is wrong.
- **The flow.** The state machine or scene graph the player moves through, and what is reachable
  from each state.

Prefer code over design docs whenever they disagree, and say so in the report when they do —
stale docs are themselves a finding worth reporting.

### 2. Audit wiring before you simulate

For every system your answer depends on, confirm the path from trigger to applied effect. A
system can break at any link: the event never fires, the handler is a stub, the value is
computed but not persisted, the UI shows it but nothing grants it.

Do this *before* simulating, because an unwired system changes the simulation rather than
adding a footnote to it. See `references/wiring-audit.md`.

### 3. Simulate, tick by tick

Do not divide. Rates with thresholds, exemptions, or cascades do not behave linearly, and
division will give you a confidently wrong number.

Build a table: one row per tick, one column per tracked value, and a note on the row where
something changes regime. The regime changes are the interesting part — that is where a
secondary penalty arms, or a period exemption kicks in, or a resource crosses a threshold that
accelerates everything after it. `references/simulation-method.md` has the procedure and a
worked example of division getting it wrong by a wide margin.

### 4. Branch by player type

There is no average player, and reporting one hides the failure cases. At minimum simulate:

- **The passive player** — opens the game, does nothing much, waits.
- **The engaged player** — does the thing the game is nudging them toward.

These diverge hard when a gate is keyed on a *negative* condition (a stat falling, a resource
running out). The engaged player prevents the condition and never passes the gate at all. That
inversion is invisible if you only simulate one path, and it is usually the most important
thing in the report.

Where the branches converge on the same answer, say so — it means the conclusion is robust.

### 5. Report

Lead with what a designer would act on. Anchor every claim to `file.ext:line`. Distinguish
clearly between:

- what the code does (verified),
- what you inferred (assumption, and what it rests on),
- what you could not determine (say so plainly, don't paper over it).

Separate "this is a balance problem" from "this is a bug". A designer can retune a balance
number themselves; a bug needs an engineer, and conflating them wastes both their time.

## Pitfalls that have actually produced wrong answers

- **Absolute vs elapsed counters.** A "days passed" value computed from an absolute calendar
  position is not elapsed time. Check what the counter reads on a brand-new save — if it isn't
  zero, every threshold against it is already true.
- **Wrapping counters.** A day-of-season or day-of-month value resets. Anything comparing "is
  this later than that" against a wrapping counter breaks after one cycle.
- **Inclusive vs exclusive ranges.** `Random.Range(int, int)` excludes its upper bound in Unity
  but many equivalents include it. This quietly shifts every average you compute.
- **Period exemptions.** Systems that skip ticking during night/offline/paused states. If you
  assume all ticks tick, your durations come out short by exactly the exempt fraction.
- **Client-authoritative values.** If the client can send an arbitrary amount, the "balance" you
  are analyzing is advisory. Worth flagging even when the designer only asked about pacing.
- **Dead code that reads as live.** Unreachable states, force-hidden buttons, registries with no
  registrations, `[Obsolete]` shims. Confirm something is reachable before you put it in a
  report as content the player will encounter.

## Reference files

Read these when you reach the step that needs them, not upfront.

- `references/wiring-audit.md` — how to confirm a system is connected end to end
- `references/simulation-method.md` — tick simulation, time bases, worked example
- `references/game-model-cache.md` — cache format and staleness detection
- `references/report-template.md` — report structure for broad questions
