# Profile: Document

For long documents built item by item: game-element bibles, item and enemy lists, specs, catalogues.

**Shape.** One file per item (`items/<slug>.md`) written by its own ticket, plus a foundation ticket that fixes the item template (required headings, fields, tone, length) and a final assembly ticket that builds the index or merged document. Items are independent, so `max_parallel` defaults to 3. Resource per item: its slug; `template` is held by the foundation and assembly tickets.

## Verify
- The item file exists and has every required heading of the template, each non-empty.
- Field values satisfy the template's rules (number ranges, enums, length limits).
- Names and references to other items resolve: no item cites one that does not exist in the plan.
- Facts the item states about shared canon match the canon file the foundation ticket wrote.

## Cleanup
- An item file missing required headings is partial: delete it and restart the ticket, or continue from the first missing heading when the earlier sections pass Verify.
- Delete scratch files listed as SIDE-EFFECT in the journal.

## Checkpoint
Each item lives in its own file, so the file is the checkpoint. If the folder is a git repo, also follow the commit rule in `code.md`.
