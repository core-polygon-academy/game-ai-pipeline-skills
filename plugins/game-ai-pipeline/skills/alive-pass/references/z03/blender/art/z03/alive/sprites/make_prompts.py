#!/usr/bin/env python3
"""Write src/<sheet>.prompt.txt for every sheet of the crowd cast (T-007).

Sheets per identity:
  walker   -> <id>_front.png (4-frame walk toward camera), <id>_back.png (4-frame walk away)
  standing -> <id>_views.png (front | 3/4 | back)
  seated   -> <id>_seated.png (front)
Prints one line per sheet: <sheet> <refs...> so a runner can pick them up.
"""
import json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
cast = json.load(open(os.path.join(HERE, "cast.json")))["identities"]

STYLE = (
    "Anime-styled semi-realistic game character sprite sheet for a winter train-station ticket hall; match the people in the "
    "attached reference concept exactly in rendering style: crisp clean linework, painterly cel-shaded semi-realistic surfaces, "
    "believable adult proportions (about 7.5 heads tall), muted winter palette of cream/off-white parkas, black tactical "
    "backpacks with small burnt-orange details, charcoal, navy and grey coats, dark boots, soft cool white overhead fluorescent "
    "key light from above with a faint warm rim light. Camera: eye level at 1.6 m, long telephoto lens, nearly orthographic, "
    "straight-on, no perspective distortion, every figure at the same scale with its feet on the same invisible horizontal "
    "baseline near the bottom of the image."
)
BG = (
    "Background: one perfectly flat, solid, pure chroma-key green #00FF00 filling the entire image, edge to edge; no floor, "
    "no ground line, no cast or contact shadows, no gradient, no vignette, no reflections, no props or scenery. The figures "
    "contain no green at all. Leave clear green gaps between figures, nothing overlapping or touching, nothing cut off by "
    "the image edges. No text, no labels, no frame numbers, no watermark."
)
SAME = "The SAME single person in every figure: identical face, hair, outfit, colours, bag and proportions in every frame."

WALK = (
    "Layout: a wide landscape image with exactly 4 full-body figures in one row, evenly spaced left to right, head to toe "
    "fully visible. They are the 4 frames of a natural walk cycle, {dir}: frame 1 left foot forward at heel contact; frame 2 "
    "passing pose, legs together, body slightly higher; frame 3 right foot forward at heel contact; frame 4 passing pose. "
    "Arms swing opposite to the legs, subtle and natural."
)
DIR_FRONT = "walking straight toward the camera, seen from the FRONT, face visible"
DIR_BACK = ("walking straight away from the camera, seen from directly BEHIND (back view, back of the head and the bag "
            "facing the camera, face not visible)")

VIEWS_FULL = (
    "Layout: a wide landscape character turnaround with exactly 3 full-body figures in one row, evenly spaced, head to "
    "toe fully visible, the same relaxed standing pose in each: left = FRONT view facing the camera, middle = 3/4 view "
    "turned toward the right of the image, right = BACK view facing directly away from the camera."
)
VIEWS_WAIST = (
    "Layout: a wide landscape character turnaround with exactly 3 upper-body figures in one row, evenly spaced, each "
    "shown from the top of the head down to the waist, the body cut off by a straight horizontal line at the waist exactly "
    "at the bottom edge of the image, same pose in each: left = FRONT view facing the camera, middle = 3/4 view turned "
    "toward the right of the image, right = BACK view facing directly away from the camera."
)
SEATED = (
    "Layout: a single full-body figure, centred, seen from the FRONT facing the camera, sitting on a completely invisible "
    "seat (no chair, stool, bench or box is drawn: the person seems to sit in the air), head to toe fully visible."
)


ANCHOR = ("The second attached image is the approved first sheet of this sprite set, a style reference only: match its "
          "rendering, line quality, shading, lighting and green background exactly, but draw the character described here, "
          "not that man.")
TROLLEY = "The third attached image is the model sheet of the luggage trolley: copy its design."


def sheets(ident):
    i, d = ident["id"], ident["desc"]
    extra = [] if i == "w01_parka_pack_m" else [ANCHOR] + ([TROLLEY] if "trolley" in i else [])
    if ident["kind"] == "walker":
        yield f"{i}_front", " ".join([STYLE, "Character: " + d + ".", WALK.format(dir=DIR_FRONT), SAME] + extra + [BG])
        yield f"{i}_back", " ".join([STYLE, "Character: " + d + ".", WALK.format(dir=DIR_BACK), SAME,
                                     "The second attached image shows this exact person from the front: copy the outfit, "
                                     "bag and colours exactly, only seen from behind.", BG])
    elif ident["kind"] == "standing":
        lay = VIEWS_WAIST if ident["crop"] == "waist" else VIEWS_FULL
        bg = BG.replace("nothing cut off by the image edges", "nothing cut off by the image edges except the waist cut "
                        "at the bottom edge") if ident["crop"] == "waist" else BG
        yield f"{i}_views", " ".join([STYLE, "Character: " + d + ".", lay, SAME] + extra + [bg])
    else:
        yield f"{i}_seated", " ".join([STYLE, "Character: " + d + ".", SEATED] + extra + [BG])


if __name__ == "__main__":
    src = os.path.join(HERE, "src")
    os.makedirs(src, exist_ok=True)
    for ident in cast:
        for name, prompt in sheets(ident):
            with open(os.path.join(src, name + ".prompt.txt"), "w") as f:
                f.write(prompt + "\n")
            print(name)
