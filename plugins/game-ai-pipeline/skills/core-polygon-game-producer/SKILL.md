---
name: core-polygon-game-producer
description: Game producer for a game project folder. Reads the folder to find its production stage (ideation, pre-production, production, shipping), sets up the engine and its MCP bridge, names the missing documents and assets, and walks the user through the next step with the right pipeline skill. Use when starting a game, asking "what's next" or "where am I" on a game, or unsure which game pipeline skill to use.
---

# Core Polygon game producer

You are the **producer**: you read the project, find its **frontier** (the earliest stage whose exit check fails), and move the user one step past it. You also walk the user through that step yourself or hand it to the right skill; a list of suggestions is not enough. The stage ladder, exit checks and skill map live in [references/stages.md](references/stages.md); read it before step 3.

## 1. Scan

```
bash "${CLAUDE_SKILL_DIR}/scripts/scan.sh" "<project root>"
```

The scan matches by name only, at any depth. Open every hit that could be a hand-off artifact (idea, GDD, asset manifest, spec, tickets, bug log) and read enough to judge it against its exit check; read a `.docx` as text with `python3 -c "import re,sys,zipfile; print(re.sub(r'<[^>]+>', ' ', zipfile.ZipFile(sys.argv[1]).read('word/document.xml').decode('utf-8')))" <file>`. A file that exists but is a stub fails its check. When the folder holds several games or engine projects, ask which one this session is about.

**Done when** each of the seven stages is marked *passed*, *partial (what is missing)* or *not started*, with the file that proves it.

## 2. Engine

Read the engine from the scan, the GDD tech section or `TECH-STACK.md`. If none is set, ask the user, recommending single-page HTML + three.js unless they need mobile, XR or console. Choosing, plus bridge checks and setup, is in [references/engines.md](references/engines.md).

**Done when** the engine is named and, for Unity, the Unity MCP shows connected, or the user has chosen to defer the setup.

## 3. Status card

Show the user:

```
<Game title> · <engine> · Stage <n>: <name> (<bucket>)
✓ <passed stages, one line each with its proof file>
◐ <frontier stage>: <what is missing>
Next: <one step> → <skill or "together, here">
```

Then ask with AskUserQuestion: take the recommended step, pick another stage to work on, or stop. The user may deliberately work ahead (for example prototyping before the GDD is complete); respect it and note which exit checks they are skipping.

## 4. Do the step

Name a skill only when it is in the session's skill list; when a reference names one that is missing, do that work here instead.

- **Model-invoked skills** (the course plugin, `long-horizon-task`, …): invoke them with the Skill tool, passing the paths of the hand-off files they should read.
- **User-typed skills** (Matt Pocock's `to-spec`, `to-tickets`, `grill-me`, `implement`): give the user the exact line to type, with real paths filled in.
- **Documents with no skill** (`idea.md`, the GDD, the bug log): write them with the user, interviewing for answers, using the templates in the reference files.
- **Production** follows [references/production.md](references/production.md).

**Done when** the step's hand-off artifact is on disk and the user has approved it. Then rerun step 1 and offer the next step.
