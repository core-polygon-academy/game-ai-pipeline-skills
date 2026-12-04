# Planning (`start`)

The one moment the user is in the loop. Everything after approval runs unattended, so a gap left here becomes a guess at 3 a.m. Planning is done when the user has approved the ticket list, `max_parallel` and the permission allowlist together.

1. **Understand the goal.** Read what exists in the folder (code, `.blend` files, docs, briefs). Ask the user only what the folder cannot tell you: the definition of done for the whole project, quality bar, hard constraints. One round of questions.

   **Decision style.** The default is **decided by the master and reported afterwards, unless the user says otherwise.** This covers the review points in the source material: gates, sign-offs, and "you approve" or "before you accept" steps in a plan, deck or brief. These become tickets the master settles. The builder writes the report with recommendations. The master decides, writes the gate's record stating that the master decided under this default, logs `L decide --impact high`, and keeps going. The report waits for the user's later review. The same default covers spending (credits, paid API calls, downloads) and retries, within a budget the user names or the source material states. Each spend and retry is logged, and a retry also gets a high-impact decision.
   Always tell the user this default in the same round of questions, so they can name the points that must stop instead.
   Things only the user can do always stop the run, whatever the decision style: logging in, accepting terms or consent, paying, passing a CAPTCHA, or giving information only they hold, such as which account to use. Their ticket blocks. A gate that also asks for such facts is still settled; those items are left open in its record, never marked done.

2. **Pick the profile.** `profiles/blender.md`, `profiles/document.md` or `profiles/code.md` from this skill. None fits → write `.long-horizon/profile.md` with the same four sections (Verify, Cleanup, Checkpoint, Resources). Either way, write a **Decision style** paragraph into the project's `.long-horizon/profile.md`, or append it to the chosen profile's copy there: the default above, or the user's stated exceptions in their words, plus the spending budget. Builders and gate tickets follow that paragraph, not their own rule. Then `L init --project "<name>" --goal "<one line>" --profile <name> --max-parallel <n>`.

3. **Cut tickets.** Each ticket is one deliverable a single subagent finishes in one context window, roughly 20–90 minutes: one terrain block, one game-element entry, one sub-module. Size it S (≈20–30 min), M (≈30–60) or L (≈60–90); anything bigger is split now. Put foundation tickets first (shared conventions, templates, scaffolding, the base scene) and order the rest so the first ticket of each kind lands early, because that is where a wrong direction is cheapest to catch.

   For each ticket, write `.long-horizon/tickets/T-NNN.md` from `templates/ticket.md` and register it:
   `L add T-NNN --title "..." --size M --depends T-001,T-002 --resources blender,tile_07 --skill <name>`
   - **resources**: everything two tickets must not touch at once (the profile names the exclusive ones, e.g. `blender`). `L next` never runs two tickets sharing one.
   - **skill**: set when an existing skill owns the domain (e.g. `digital-twin-pipeline` for a block's polish). The builder invokes it inside the ticket.
   - **acceptance criteria**: each line a file, a number, a test or an image someone can check. "Looks good" is not a criterion.
   - **steps**: numbered and idempotent (safe to run twice), so recovery can resume mid-ticket.
   - **gates**: a review point from the source material becomes a ticket whose criteria are "report written" and "master's decision recorded". Its criteria never wait on the user's reply, unless the user named it a stop in the Decision style.

4. **Set `max_parallel`.** 1 when the work runs through one live app (Blender, Unity) or tickets mostly chain. Up to 3 when tickets are independent files or modules. The profile gives the default.

5. **Draft the permission allowlist.** List the tools and commands the tickets will run (MCP tools, build and test commands, scripts). Propose the entries for the project's `.claude/settings.local.json` under `permissions.allow`, so an unattended subagent never stalls on a prompt. Write the file only after approval.

6. **Ask for approval** in one message: ticket table (id, title, size, depends, skill), total points and a rough range from the sizes, `max_parallel`, the allowlist, the Decision style (default or the user's exceptions, plus the spending budget), and the reminder that the run is unattended (judgment calls go to DECISIONS.md) and works best in auto mode. Apply the user's edits with `L edit` / `L add` / `L drop`.

7. On approval: write the allowlist, `L approve`, then enter the run loop in SKILL.md.
