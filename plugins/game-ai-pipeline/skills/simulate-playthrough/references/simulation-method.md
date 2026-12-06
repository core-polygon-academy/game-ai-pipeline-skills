# Simulation method

## Pick the right time base first

Durations are the most common thing to get wrong, because several different clocks are in play
and they are not interchangeable. Name which one you're reporting in.

| Time base | What it means | Where it goes wrong |
|---|---|---|
| **Tick / in-game unit** | Whatever the sim advances by — an in-game hour, a turn, a day | Natural unit for simulating; meaningless to a designer until converted |
| **In-app clock time** | Real seconds with the game running and the clock unpaused | The honest answer to "how long"; requires knowing what pauses the clock |
| **Wall-clock time** | What a person with a stopwatch sees | Always ≥ in-app clock; the gap is menus, cutscenes, modals, load |
| **Elapsed real time** | Calendar time including the app being closed | Only equals the others if the game simulates offline progress — check, don't assume |

Report in-app clock time as the primary number, then say what pushes wall-clock above it. A
designer hears "36 minutes" and pictures someone sitting there for 36 minutes; if half of that
requires them to *not* open any menu, that's a materially different experience and they need to
know.

Offline progression deserves an explicit check. If nothing simulates it, progress only accrues
while the app is open, which makes every duration a statement about session length, not about
days-since-install.

## Simulate, don't divide

Division assumes a constant rate. Game systems are full of things that break that assumption:
threshold penalties that arm partway through, period exemptions that skip some ticks, resources
that cap, effects that compound.

Build a table. One row per tick, one column per tracked value, plus a note column. You do not
need every tick — you need the ticks where the regime changes, plus enough around them to show
the trend.

### Worked example — where division was wrong by a full day

A real case. Values decayed per in-game hour: stat A −0.5, stats B and C −2 each, all starting
at 100. The gate fired when A dropped below 75.

**The naive answer:** `25 ÷ 0.5 = 50` hours.

Both parts of that are wrong.

*First correction — not all ticks tick.* The decay routine returned early during the night
period, 11 of every 24 hours. So a "day" only advances the sim by 13 ticks, and hours are not
equal in real seconds either: the day segment ran 60 real seconds per hour, the night segment
about 8.6. You cannot convert ticks to minutes without that split.

*Second correction — a second penalty arms partway through.* Below 25, stats B and C each
applied an *additional* −5 to stat A. B and C both fell at 2/hour from 100, so they crossed
together, and from that tick on A fell at 10.5/hour instead of 0.5 — twenty-one times faster.

| Tick | B / C | A | Note |
|---|---|---|---|
| 1–37 | 100 → 26 | 100 → 81.5 | baseline decay only |
| 38 | 24 | 81 | both cross below 25; penalty arms *next* tick |
| 39 | 22 | **70.5** | −5, −5, −0.5 → crosses the gate |

**39 ticks, not 50.** The cascade pulled the gate a full in-game day earlier. A report built on
the division would have been wrong by about 20% of the total, and — worse — would have missed
that the interesting mechanic is the cascade, not the base rate.

Note the off-by-one worth watching: at tick 38 the penalty check runs *before* the decay that
pushes B and C below the threshold, so the penalty doesn't apply until tick 39. Read the order
of operations inside the tick; don't assume.

## Order of operations inside a tick

When several effects share a tick, the order changes the answer. Read the function and write
the order down. Typically:

1. penalties evaluated against *current* (pre-decay) values
2. accumulators advanced
3. base decay applied
4. derived/aggregate state recomputed

A penalty that reads pre-decay values lags one tick behind the threshold crossing. Over a long
simulation that's noise; near a gate boundary it's the whole answer.

## Converting ticks to a real duration

With unequal segments, sum the segments rather than multiplying by an average:

```
ticks 1..N  →  (full cycles × cycle_real_seconds) + (remainder ticks × their segment's seconds)
```

Then state the checkpoint granularity. A condition becoming true is not the same as the game
*noticing*. If the evaluator only runs on a day tick or on specific gameplay events, the player
experiences the gate at the next checkpoint, not at the crossing. Report the moment they
experience it, and note the crossing separately if the two differ.

## Sanity checks before you report a number

- Re-derive it a second way and see if you land in the same place.
- Check the boundary: does the condition use `<` or `<=`? At exactly the threshold, does it fire?
- Check tick 0 and tick 1. A surprising number of counters are already past their threshold on a
  brand-new save.
- Ask what happens after one full cycle (season, month, level). Wrapping counters break here.
- State your assumptions inline. "Assuming the player never feeds the pet" is load-bearing and
  the designer needs to see it to judge whether the scenario is realistic.
