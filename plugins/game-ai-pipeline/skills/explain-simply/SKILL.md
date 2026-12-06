---
name: explain-simply
description: Explain a task you just finished in plain language — the root cause of the problem, what you actually did, what bugs or problems you found, and exactly what the user has to do next — then save it as a dated markdown file in docs/explanations/. Use this whenever the user asks you to explain, simplify, or recap work you have already done: "explain in simple terms", "explain simply", "ELI5", "what did you just do", "I don't understand what you changed", "summarise what happened", "recap this for me", "what's left for me to do", "what do I need to do now", "write up what you did", "document this for the team". Trigger it even when the user does not use the word "explain" — any request to make finished work understandable, or any sign the user has lost the thread of a long task, belongs here. Also offer it unprompted after a long, multi-file, or multi-hour task where the user was not watching each step. Not for explaining code the user wrote, not for planning work that has not happened yet, and not for general tutorials — this is specifically for handing back work you did.
---

# Explain Simply

You spent the whole task inside the problem. The user did not. They have a rough idea of
what they asked for and almost no idea what you found, what you changed, what broke, or
what is now waiting on them.

This skill closes that gap. Write an explanation that someone who was not watching can
read in two or three minutes and come away knowing what happened and what to do.

---

## What "simple" actually means here

**Simple means fewer prerequisites, not less information.**

The reader should not need to know what a presigned URL, an advisory lock, or a race
condition is. They should still learn the real numbers, the real file names, and the real
consequences. Stripping out the specifics does not make an explanation simple — it makes
it useless. "I fixed the caching issue" tells the reader nothing they can act on.

The reader is a developer who knows their own project but was not watching you work.
Keep concrete detail. Drop internal machinery.

---

## The method

### 1. Translate every term into its consequence

This is the single highest-value move. Do not define jargon — replace it with what
happens because of it.

| Instead of | Write |
|---|---|
| "The S3 URLs are presigned with `X-Amz-Expires=86400`" | "The photo links stop working after 24 hours, so images would break the next day" |
| "There was an N+1 query" | "Loading one page hit the database 300 times instead of once" |
| "Added a Postgres advisory lock" | "Only one server can run the sync at a time now — before, all 8 ran it at once" |
| "Race condition on concurrent writes" | "If two people saved at the same moment, one person's work vanished with no error" |

Test: if a sentence would need a second sentence to explain a word in it, rewrite the
first sentence.

### 2. Lead with the problem, not the fix

A fix is meaningless to someone who does not feel the problem. Set up what was wrong and
why it mattered, then say what you did. This is also how you avoid the most common failure
of these write-ups — a list of changes that reads like a receipt.

### 3. Find the actual root cause

The root cause is not the symptom, and it is not the file you edited.

- Symptom: "the admin page was slow"
- Change: "added an index"
- **Root cause: "the query loaded every row in the table and filtered them in memory,
  which was fine at 100 rows and stopped being fine at 40,000"**

Say *why it was that way* when you know. Often the original code was reasonable for the
situation it was written in. That framing is more truthful and less blamey than implying
someone was careless.

If the task was building something new rather than fixing something, there is no root
cause. Replace that section with "why this was needed" — the problem the new thing solves.

### 4. Separate the three kinds of problems

Lumping these together destroys the reader's ability to judge risk. Keep them apart:

- **Problems that were already there** — you found them, they were not caused by this
  work. These matter most, because the user does not know about them yet.
- **Problems you introduced and fixed** — be straightforward. Saying "I got this wrong and
  caught it" builds more trust than silence, and tells the user which areas are freshly
  written and worth a closer look.
- **Problems still open** — anything you could not fix, deliberately deferred, or were not
  sure about.

### 5. Be honest about what you actually verified

This is where explanations mislead most often, usually without meaning to. There is a real
difference between:

- it compiles
- the tests pass
- I ran it and watched it work
- I reasoned carefully but never executed it

Say which one applies. If nothing was run against a real database, real API, or real
device, say so plainly and put it near the top of the "what you need to do" section. A
reader who thinks something is proven when it is not will deploy it.

Never let "all tests pass" stand in for "it works".

### 6. Give one clear next action

If six things are outstanding, say which one matters most and why. A flat list of six
items leaves the reader to guess, and they will guess wrong or do nothing.

Anything that needs the user specifically — a password, a device, a deploy, a decision,
access you do not have — belongs here and must be unmissable.

### 7. Write plainly

- Short sentences. One idea each.
- Concrete nouns over abstract ones. "The login page" not "the authentication layer".
- Avoid idioms and figures of speech. They are the first thing to fail for a reader whose
  first language is not English, and they add nothing.
- Prefer active voice: "I deleted the old file", not "the old file was removed".
- No filler praise, no "great question", no restating the request back.

---

## Output structure

Adapt the headings to the task — a pure bug fix and a new feature need different shapes.
The four things the reader must always leave with are: **why this happened, what changed,
what is broken or risky, and what they do next.**

```markdown
# <Plain-language title of what this was about>

<One or two sentences a person could read and understand on their own.>

---

## The problem

<What was wrong, in terms of what it did to the user or the app. No implementation.>

## What was causing it

<The root cause. Why it was that way. If this was new work rather than a fix,
retitle this "Why this was needed".>

## What I did

<The changes, grouped by what they achieve — not a file list. Three to six points.
Name the files only where the reader would need to find them.>

## What I found along the way

### Problems that were already there
<Pre-existing issues you discovered but did not cause. Say whether you fixed them.>

### Problems I caused and fixed
<Bugs introduced during this work, found and corrected.>

### Still open
<Anything unresolved, deferred, or uncertain.>

## What I checked

<Exactly what was verified and how. Then, plainly, what was NOT checked.>

## What you need to do next

1. <The most important thing, and why it is first.>
2. <Then the rest, in order.>

<Call out anything that needs you specifically — a device, a password, a deploy,
a decision only you can make.>

## Words I used that might be unfamiliar

<Optional. Only for terms you genuinely could not avoid — usually tool or library
names the reader may need to search for. One line each. If you managed to avoid
jargon entirely, leave this section out.>
```

---

## Saving the file

Write to `docs/explanations/YYYY-MM-DD-<short-slug>.md`, relative to the project root.

- Get the date with `date +%Y-%m-%d` rather than guessing it.
- Slug: three or four words describing the task, kebab-case —
  `2026-07-29-external-data-cache.md`, `2026-08-02-login-timeout-fix.md`.
- Create `docs/explanations/` if it does not exist. If the project has no `docs/`
  directory at all, use `explanations/` at the project root instead — do not invent a
  `docs/` tree in a project that has deliberately avoided one.
- If a file with that name already exists, append `-2`, `-3` and so on. Do not overwrite:
  two explanations on one day are two separate pieces of work.

Then **also give the explanation in the chat**. The user asked to understand something;
making them open a file first is a worse experience. The chat version can be slightly
tighter than the file, but it must contain the same four essentials — problem, what
changed, what is broken, what they do next.

Finish by telling them where the file is, in one short line.

---

## Reconstructing when you have lost the context

If the conversation was compacted, or you are picking this up in a fresh session, do not
guess. Rebuild the picture from evidence:

- `git status` and `git diff` (and remember nested repositories — a diff at the root may
  show nothing while a subdirectory is full of changes)
- `git log` for what was committed
- Any planning or review documents the work produced
- The files themselves

If you genuinely cannot reconstruct part of it, say so in the file rather than inventing a
plausible story. "I could not determine why X was changed" is useful. A confident wrong
explanation is worse than an admitted gap.

---

## Failure modes to avoid

**A list of changed files.** `Modified: auth.service.ts, user.controller.ts` is an
inventory, not an explanation. The reader wants to know what is different about their
software now.

**Jargon with a parenthetical.** "Added an advisory lock (a database-level mutex)" has not
helped anyone. Either say what it does in plain words or leave it out.

**Vague to the point of empty.** "I improved the data layer for better maintainability"
survives no contact with a real question. If a sentence would be equally true of a hundred
other tasks, delete it.

**Hiding problems to look competent.** The user will find them later, and the cost of
finding them later is much higher — both to them and to their trust in you.

**Implying success you did not verify.** Especially "the tests pass" used to suggest the
feature works.

**Burying the action items.** If the user has to do something, that cannot be the last
line of a long document.

**Padding it out.** Two or three minutes of reading is the target. If the underlying work
has detailed documentation, link to it and keep this short. Length is not thoroughness.

---

## A worked example of the translation step

Raw context after a caching task:

> Upstream image URLs are S3 presigned links with `X-Amz-Expires=86400`, so `SOURCE_HASH`
> computed over `RAW` would differ every sync as the signature rotates. Mirrored bytes to
> `EXTERNAL_ASSET` keyed by sha256, deduped, served with an immutable `Cache-Control`.

The same thing, written for the reader:

> The supplier's photo links self-destruct after 24 hours. That mattered in two ways. First, if
> we saved just the link, every photo would break the next day — exactly the situation the
> cache is supposed to survive. So I download the actual image files and keep them.
>
> Second, those links look different on every single request, even when the photo has not
> changed at all. My first version would have seen that as "the photo changed" and
> re-downloaded all of them, every night, forever. I now compare the part of the link that
> stays the same.

Same facts. Same specifics. No term that needs its own explanation. The second version is
longer, and that is fine — simple does not mean short.
