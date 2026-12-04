---
name: character-from-photo
description: >-
  Design an original character from a reference photo: profile, personality, short
  backstory, an image-prompt guide, and a generated character-sheet set (concept,
  turnarounds, T/A-pose, expressions, details), in one structured folder. Use when the
  user hands over a photo and wants a character, character bible or model sheets from it.
---

# Character from photo

The photo supplies **looks only**. The character is a fictional adult invented here; never name, identify or borrow biography from the real person pictured. If the subject does not clearly read as an adult, stop and tell the user.

Every image goes through the `codex-image-gen` skill's `generate.sh`; read that skill once before the first generation.

## Inputs

- **Photo**: one or more paths. More photos sharpen identity; the first is the primary face reference.
- **User data**: anything supplied (name, age, role, setting, personality, outfits, height) is **confirmed**. Everything you invent is **proposed**. With no user data, design the whole profile from the photo; the likeness choice is the only question you ask.
- **Likeness**: how closely the character mirrors the photo. Exactly one of:
  - **Faithful**: the face, the hair and outfit A all come from the photo, so the character reads as the person pictured, translated into the art style.
  - **Remix**: only the face's structure comes from the photo. Hair (style, length, colour shift), both outfits and accessories are newly designed, so at a glance the character reads as a *different person* inspired by the photo.
- **Style**: default **semi-realistic**, rendered like [`assets/semi-realistic-style-example.png`](assets/semi-realistic-style-example.png). A named style replaces the rendering block (see SHEETS.md); use a user-supplied style image in place of the bundled one.
- **Output root**: the path the user names; else the project's existing character folder if one exists; else `./characters/`.

## Output folder

```
<root>/<slug>/
  <slug>.md                         profile + image-prompt guide (single source of truth)
  reference/<original filename>     byte-exact copy of each source photo
  images/<slug>-<sheet>-<style>-v01.png
  images/<slug>-<sheet>-<style>-v01-prompt.md
```

`<slug>` is the lowercase character name; `<style>` is e.g. `semi-realistic`.

## Steps

1. **Choose likeness.** When the user's request already says *faithful* or *remix* (or plainly means one, e.g. "keep her look", "make it a different person"), take that. Otherwise ask with AskUserQuestion, one question, two options: **Faithful** ("same hair and outfit as the photo, translated into the art style") and **Remix** ("same face structure; new hair, outfits and accessories, so the character reads as a different person"). Done when the profile can record one mode.

2. **Observe.** Read every photo. Write down each identity anchor: face shape, eyes, brows, nose, mouth/smile, skin tone, hair (colour, length, part, style, which side), build, apparent age range, clothing, jewellery/accessories, setting and mood. Note every **asymmetric** feature (side braid, one-wrist bracelet, strap shoulder) as *her/his left or right*. In **remix**, also write the **replace list**: the photo's hair style, each garment and each accessory, the things the design must move away from. Done when a stranger could pick the face out of a crowd from your notes.

3. **Design the profile.** Copy the photos into `reference/`, then write `<slug>.md` from [PROFILE-TEMPLATE.md](PROFILE-TEMPLATE.md). Ground guesses in what the photo shows: styling, setting, expression and posture suggest occupation, temperament and backstory. Give the character two contrasting outfits:
   - **Faithful**: outfit A translated from the photo, outfit B invented to suit the role; hair and accessories as observed.
   - **Remix**: both outfits invented to suit the role; a new hairstyle that changes length *and* silhouette (e.g. long straight → chin-length bob with bangs), optionally a colour shift; new signature accessories. Check each new design against the replace list: every entry is replaced by something visibly different.

   Sample the palette with `magick <photo> -resize 1x1\! txt:-` on crops (skin always; hair and garments in faithful only), or estimate it and mark it approximate. Done when every template section is filled and each line is marked confirmed or proposed.

4. **Generate the concept sheet**, alone and first: it becomes the continuity anchor for everything after. Read [SHEETS.md](SHEETS.md), build the prompt from the profile's image-prompt guide plus the concept layout, and attach the primary photo and the style example. Inspect it (step 6) before continuing.

5. **Generate the remaining sheets**: turnaround for each outfit, T/A-pose, expressions, details. Attach the primary photo and the *concept sheet* (not the style example). Launch them as parallel background jobs with `timeout: 600000`.

6. **Inspect** every image with Read against the identity anchors and that sheet's checks in SHEETS.md. A sheet passes when its title matches its filename, the face matches the photo, every anchor holds (asymmetric features on the correct side in every view), hands have five fingers and every label is spelled exactly. In **remix**, it also passes the replace list: hair, garments and accessories all read as the new design, none as the photo's. On a miss, sharpen the prompt on the failed point and regenerate; after two misses, keep the best attempt and record what is off.

7. **Record.** Write each sidecar `-prompt.md` (format in SHEETS.md) with the exact prompt of the kept attempt, then fill the profile's sheet table. Done when every PNG has a sidecar and a row.

8. **Report** the folder, the likeness mode, a short profile summary (name, age, role, one-line hook), each sheet path, and the defects you recorded. Generated sheets are drafts for the user's review; offer to revise.
