---
name: browser-audio-production
description: Source and integrate project BGM and sound effects from Pixabay, and optional voiceover from Google AI Studio, using the user's browser. Use when a user asks to add audio to a game, website, prototype or video and names either service, or asks for browser-sourced BGM, SFX or speech.
---

# Browser audio production

Use the browser the user authorized to select audio, then package playable files in the project. Follow the current runtime's browser and computer-use instructions for tab access, site permissions, downloads and native Save dialogs. This skill is about the audio workflow; it grants no additional access.

## 1. Define the audio coverage

Read the project and list the moments that need music, effects and speech. For voiceover, identify exact text, speaker, language and stable cue ID for every line. Decide whether the request covers all dialogue, narration, learning lines or selected scenes from the user's wording and project context. If scope remains material and ambiguous, ask once while continuing independent asset work. **Done when each requested audio class has a cue list and a clear coverage count.**

## 2. Source Pixabay music and effects

Open [Pixabay Music](https://pixabay.com/music/) and [Sound Effects](https://pixabay.com/sound-effects/) in the authorized browser. Search by scene mood and action; preview candidates in context. Choose a small, coherent set with suitable duration, loop points and unobtrusive dynamics. Inspect each asset's own page before downloading.

Check the current [Pixabay Content License](https://pixabay.com/service/license-summary/) and any asset-specific notices at the time of use. The summary permits use and adaptation and says attribution is optional, while restricting standalone distribution; the full license controls. Save the asset page URL, creator, title, download date and local filename in the project. Use the site's download control. If the browser offers a native macOS Save sheet, use available computer-use control to name the file and click Save; ask the user only if that control is unavailable. If download fails, use an official asset URL through another authorized tool only when the browser and tool policies permit it. **Done when every selected source file exists locally, decodes, and has provenance.**

## 3. Generate voice only when requested or needed

Use the authorized [Google AI Studio speech editor](https://aistudio.google.com/generate-speech). Inspect the signed-in tab and preserve any existing draft before changing it; obtain direction if replacement would discard user work. Work with the editor as it actually appears. A “No API key selected” label alone does not establish that generation is unavailable.

Choose a consistent built-in voice for each speaker. Record the displayed model and exact voice/style settings. Enter the exact line text, generate, listen for wording and pronunciation, then download with a filename tied to its cue ID. Use the native Save sheet yourself when available. Regenerate an inaccurate take before indexing it. For language-learning content, flag any pronunciation requiring native-speaker review. Keep downloaded masters and make compressed playback copies when useful. Google documents [speech generation and voice controls](https://ai.google.dev/gemini-api/docs/speech-generation); recheck them if the editor changes. **Done when each promised spoken cue has a saved, checked file and recorded generation settings.**

## 4. Integrate and mix

Store audio under a project asset directory and map stable cue IDs to local filenames. Start browser playback after a user gesture. Loop BGM at a restrained level, play SFX on the relevant action, and lower music during speech. Stop or transition audio when scene, line or screen changes. Add independent music, effects and voice controls where the product has settings. Provide replay for instructional or dialogue lines when appropriate. Preserve existing saves when adding preferences. Avoid network requests during local playback unless the user requested streaming.

Check that audio filenames and paths resolve from the actual entry point. Keep visual and text support usable when audio is muted or unavailable. **Done when every requested cue is wired, controls work, and old progress still loads.**

## 5. Verify and hand off

Decode or probe every packaged file, compare the cue inventory with the playback map, and test representative transitions, mute settings, music ducking and voice replay. Use a browser playback check when the runtime permits opening the project; obey a browser's local-file or URL restrictions and report any blocked acceptance check. Document source links, license check, voice prompts, model, file conversions and unvoiced scope. Report the number of voiced cues and any review still needed. **Done when the requested coverage is accounted for and remaining limits are explicit.**
