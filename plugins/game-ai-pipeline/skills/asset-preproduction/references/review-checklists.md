# Review checklists

Open every image with the Read tool, and record a verdict in the manifest's Review column. For a failure, name the specific check that failed so the regeneration prompt can target it.

## Images

- **Anatomy:** five fingers per hand, correct number of limbs, joints bending the right way, matching eyes, no fused or floating body parts.
- **Identity:** the face, hairstyle, build and outfit match the entity's bible and source reference photo.
- **Cross-image consistency:** a prop, character or location that appears in several images looks identical in each, with the same shape, colour, pattern, logo placement and layout. Compare against the bible first. With no bible, compare against the earliest approved image of the same entity, and view them side by side.
- **Floor plan agreement:** location views match the SVG plan: furniture positions, door and window placement, camera marker.
- **Style:** the rendering matches the style guide and the sibling assets.
- **Text:** no garbled lettering, stray signatures or watermarks; any intended text reads exactly as specified.
- **Fit for use:** resolution and aspect ratio suit the slot (backdrop 16:9, sprite portrait, icon square); sprites have a clean transparent background when needed.
- **Composition:** no duplicated or merged subjects, nothing important cropped, the focal point is where the slot needs it.

## 3D models

Render a preview (front, ¾ and back) via Blender MCP, headless Blender or the Unity scene capture, then check:

- scale against the bible
- textures present and not stretched
- normals facing outward
- poly count within budget
- pivot at the base
- the silhouette matches the orthographic sheet

## Audio — technical only

Probe each file with `ffprobe`: it decodes, the duration is in the expected range, and the channels and sample rate are sane. Record `technical-only`. Content review (listening, transcription) is deferred for now.

## Regeneration

Regenerate a failing **new** asset up to 2 times. Each time, sharpen the prompt on the failed check and keep the same references. After the second miss, show the user the best attempt and the remaining defect. A failing **existing** asset is only `flagged`; regenerate it only when the user asks.
