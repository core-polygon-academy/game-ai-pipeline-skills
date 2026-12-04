# Zone 03 alive pass — 16/16 done · ETA —
Status: done
Last: T-016 ✅ 2.5 h
Running: —
Blockers: —
Decisions: 47 total, 1 high-impact → DECISIONS.md
Active time: 16 h · first ETA: 1.5–5.5 h of work

Goal: Make zone 03 in the walkable demo look as alive as images/z03-concept-view{1,2}_{1,2}.png: Hall look, wet reflective floor, billboard crowd, ceiling, counter, props, signage, stall, walls, atmosphere
Profile: local · max_parallel: 2

| # | Ticket | Size | Status | Took | Notes |
|---|---|---|---|---|---|
| T-001 | Pipeline without scene-detail | M | ✅ done | 22 min |  |
| T-002 | Compare harness, baseline and gap list | S | ✅ done | 16 min |  |
| T-003 | Element concept sheets | M | ✅ done | 10 min |  |
| T-004 | Hall look (new default) | M | ✅ done | 30 min |  |
| T-005 | Floor: wet diamond-plate steel | M | ✅ done | 47 min |  |
| T-006 | Wet floor reflections | L | ✅ done | 25 min |  |
| T-007 | Crowd billboard sprites | L | ✅ done | 1.5 h |  |
| T-008 | Crowd billboard system | L | ✅ done | 36 min |  |
| T-009 | Ceiling: trusses, ducts, AC units, lights | L | ✅ done | 1.4 h |  |
| T-010 | Permit Counter hero | L | ✅ done | 1.3 h |  |
| T-011 | Queue belts, trolleys and luggage | M | ✅ done | 1.4 h |  |
| T-012 | Signage, columns and floor markings | M | ✅ done | 1.0 h |  |
| T-013 | Board Island: noodle stall and waiting pod | L | ✅ done | 2.0 h |  |
| T-014 | Walls: services, glazing and banners | L | ✅ done | 3.0 h |  |
| T-015 | Atmosphere: steam, haze, dust | M | ✅ done | 3.6 h |  |
| T-016 | Integration, budget and final compare | M | ✅ done | 2.5 h |  |

## Log (newest first)

- 2026-10-13 06:38 project finished → FINAL.md
- 2026-10-13 06:37 T-016 done
- 2026-10-13 06:09 T-016 verifying
- 2026-10-13 04:05 T-016 started (attempt 1)
- 2026-10-13 04:05 T-015 done
- 2026-10-13 03:25 T-014 done
- 2026-10-13 03:01 T-015 verifying
- 2026-10-13 03:00 T-014 verifying
- 2026-10-13 00:28 T-014 and T-015 run in parallel: T-014 rebuilds the GLB (z03_pipeline), T-015 edits demo src only (demo_render). Contract: T-014 tags wall vents that should steam with extras.fx='steam' (+ kind 'vent'); T-015 handles every fx:steam anchor generically. T-015 reruns shots/perf if the GLB is rebuilt mid-run.
- 2026-10-13 00:28 T-015 started (attempt 1)
- 2026-10-13 00:28 T-014 started (attempt 1)
- 2026-10-13 00:27 T-013 done
- 2026-10-13 00:23 T-013 verifying
- 2026-10-12 22:25 T-013 started (attempt 1)
- 2026-10-12 22:25 T-012 done
- 2026-10-12 22:19 T-012 verifying
- 2026-10-12 21:24 T-012 started (attempt 1)
- 2026-10-12 21:24 T-011 done
- 2026-10-12 21:20 T-011 verifying
- 2026-10-12 19:59 T-011 started (attempt 1)
- 2026-10-12 19:58 T-010 done
- 2026-10-12 19:55 T-010 verifying
- 2026-10-12 18:43 T-010 started (attempt 1)
- 2026-10-12 18:42 T-009 done
- 2026-10-12 18:40 T-009 verifying
- 2026-10-12 17:22 T-006 done
- 2026-10-12 17:17 T-006 verifying
- 2026-10-12 17:17 T-009 started (attempt 1)
- 2026-10-12 17:17 T-008 done
- 2026-10-12 17:13 T-008 verifying
- 2026-10-12 16:58 T-006 started (attempt 1)
- 2026-10-12 16:57 T-005 done
- 2026-10-12 16:55 T-005 verifying
- 2026-10-12 16:41 T-008 started (attempt 1)
- 2026-10-12 16:40 T-007 done
- 2026-10-12 16:38 T-007 verifying
- 2026-10-12 16:10 T-005 started (attempt 1)
- 2026-10-12 16:10 T-004 done
- 2026-10-12 16:07 T-004 verifying
- 2026-10-12 15:53 T-004 builder died on an API timeout before its first journal line; no side effects; resuming it
- 2026-10-12 15:51 T-007 builder died on an API timeout during step 3 (walker back sheets); no codex jobs left running; resuming the same builder with its context
- 2026-10-12 15:39 T-004 started (attempt 1)
- 2026-10-12 15:39 T-002 done
- 2026-10-12 15:22 T-002 started (attempt 1)
- 2026-10-12 15:22 T-001 done
- 2026-10-12 15:15 T-001 verifying
- 2026-10-12 15:10 T-007 started (attempt 1)
- 2026-10-12 15:10 T-003 done
- 2026-10-12 15:08 T-003 verifying
- 2026-10-12 15:00 T-003 started (attempt 1)
- 2026-10-12 15:00 T-001 started (attempt 1)
- 2026-10-12 15:00 plan approved: 16 tickets
- 2026-10-12 14:57 plan created
