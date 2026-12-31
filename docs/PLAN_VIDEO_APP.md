# Plan: the video app (YouTube videos and movies)

State on 2026-12-31. **Proposed, nothing built.** Proposed name: `dionysus`. It is made from the
template, the engine (`hephaestus`) and the common project (`muse`) of `PLAN_RESTRUCTURE.md`.

## 1. What it makes

| Format | Typical length | What matters most |
| --- | --- | --- |
| Shorts (vertical) | under a few minutes | speed, captions, many variants |
| YouTube videos: explainers, narrated, filmed by you | minutes | script, voice, pacing, thumbnail, publishing |
| Films: short first, then long | minutes to hours | consistent characters and places, shot control, sound mix |

One app, one model of a production. A format is a preset (aspect, length, stages), not separate
code. Footage you filmed and generated footage go on the same timeline.

## 2. The model of a production

```
Production ─► Script ─► Scenes ─► Shots ─► Takes (versions)
     │
     ├─► Bible: characters, places, props, voices, style
     ├─► Timeline: picture, dialogue, music, effects, captions
     └─► Releases: render + thumbnail + title, description, chapters, disclosures
```

- A shot is an asset in the engine's library, a take is a version. Nothing is overwritten.
- Each take keeps its workflow, so it can be changed and made again.
- The timeline points at takes and is a plain JSON file. Rendering it is a fixed pipeline, not an
  agent's choice.
- Changing a line, a voice or a character marks the shots that used it as out of date. Nothing is
  redrawn without being asked.

## 3. Features

"Engine" says what exists today: **yes**, **partly**, or **no**.

### 3.1 Writing and planning

| Feature | Engine |
| --- | --- |
| Idea to outline to script, with an agent; you edit and approve each | partly: agent step, script node |
| Import a script (plain text, Fountain) and split it into scenes | no |
| Shot list per scene: framing, movement, length, dialogue | partly: `text.shots` writes four prompts from fixed presets |
| Storyboard of stills, then an animatic with temporary voice | partly: stills yes, animatic no |
| Character, place and style bible, with reference pictures | partly: multi-reference picture editing |
| Time and cost estimate before a run | no |

### 3.2 Picture

| Feature | Engine |
| --- | --- |
| Stills with camera moves (pan, zoom, parallax) | partly: stills and depth; no camera-move node |
| Generated clips from words, a picture or key frames | partly: Wan 2.1 VACE 1.3B, short clips; no node animates from a single picture |
| Restyle, swap an object, extend | partly: `video.extend` smears |
| Consistent character across shots | no: the main unsolved problem |
| Lip-sync to dialogue | partly: tried on one front-facing portrait |
| Import filmed footage; proxies; cut by scene | partly: import and trim; no scene detection |
| Background removal, tracking, colour match, face refine | partly: each tried once or a few times |
| Upscale and frame interpolation for video | no: video resize adds no detail |
| Titles, lower thirds, motion graphics | no |
| 3D scenes rendered in Blender (animation, previz) | partly: render and rig nodes |

### 3.3 Sound

| Feature | Engine |
| --- | --- |
| Narration and dialogue, preset voices | yes |
| A cloned voice, with a consent record | partly: cloning yes, consent no |
| Record your own lines; change voice | partly: no recorder |
| Music and sound effects | yes |
| Separate voice from music in imported footage | yes |
| Several tracks, ducking, loudness target per destination | no |

### 3.4 Editing and finishing

| Feature | Engine |
| --- | --- |
| Timeline editor: tracks, trim, split, move, transitions | no: a cut list of at most 64 entries over 4 videos |
| Edit by the transcript: delete words to cut footage | no |
| Cut silences and filler words | no |
| Captions with word timing, translation, styles | partly: transcription gives plain text, no timing |
| Final render: resolution, aspect, frame rate, sound | no: join, cut and crop **drop the sound** |
| Reframe landscape to vertical following the subject | partly: tracking and crop |
| Export to other editors (evaluate OpenTimelineIO) | no |
| Dubbing into another language | no |

### 3.5 Publishing and channel

| Feature | Engine |
| --- | --- |
| Thumbnail variants; title, description, tags, chapters | partly: pictures and text |
| Upload and schedule on YouTube, captions and thumbnail included | no |
| Content calendar and series | no |
| Channel analytics back into planning | no |
| Film export: high-quality master, cinema formats later | no |

### 3.6 Agents and review

From `muse`: task board, agent team (writer, director, editor, sound, publisher as
roles), autopilot, notes pinned to a moment of the video, approval gates, side-by-side takes.
"How a result is checked" is a low-resolution render you watch, plus automatic checks: missing
takes, silence, clipping, loudness, captions against speech, black or frozen frames.

## 4. Where generation runs

Local generation alone will not carry long video on the Mac used so far. Measured there (M1 Pro,
16 GB): 17 frames at 320x320 took 7 minutes. One clip animated from a still with Wan 2.1 VACE 1.3B (576x320, 33 frames,
20 steps) took 29 minutes and was not usable: the water smeared and an object appeared from
nowhere. So the app chooses per shot:

1. local models;
2. your own ComfyUI, or a GPU machine on your network;
3. a paid remote model, off by default, with the price shown and approved before each run.

Stills with camera moves need no video model, which is why they come first. Speech, cloning and
transcription use MLX conversions; what runs them on Windows and Linux has to be chosen and checked.

## 5. Rules the app must follow

- **Publishing is always a person's click.** The app sets the privacy status itself, private by
  default: the API's own default is now `public`, and unverified API projects are no longer held to
  private (YouTube revision history, 2026-11-02).
- **YouTube disclosure:** realistic altered or synthetic content must be declared
  (`status.containsSyntheticMedia`). The app proposes the answer from each take's record.
- **YouTube monetisation:** its "inauthentic content" policy covers mass-produced or template-like
  videos. Batch features must not push that way.
- **EU:** the AI Act's deepfake labelling duty applies from 2026-08-02. This rests on search
  summaries, not the legal text; check it, and the machine-readable marking duty, before release.
- **People:** no real person's face or voice without a recorded consent.
- **Licences:** as in Apollo. Chatterbox, Demucs and GFPGAN are recorded as conditional.
- **Rights:** every imported clip, track and picture records where it came from.

## 6. What comes from `mystery-pipeline`

The owner's earlier engine for faceless documentary channels (`~/Projects/mystery-pipeline`, about
3,700 lines, read on 2026-12-31). Its narrated-documentary flow is step V1. Nothing of it was run
here. Take the ideas and the working pieces, rewritten to the engine's contracts.

| Take | Why | Where it goes |
| --- | --- | --- |
| Channels: one engine, a folder per channel, settings layered app, channel, voice, production | the plan had no channel | `dionysus`, above the production |
| Two human gates tied to a hash of what was approved; a changed script drops the media | stale media never reaches a render | `muse` studio approvals |
| Research to claims with sources, FACT, THEORY and SPECULATION labels, a review sheet | facts can be checked scene by scene | `dionysus` |
| `script.md`: a plain, editable scene format | people and agents both edit it | `dionysus`, the script |
| Wikimedia Commons search filtered by licence, with `credits.json` | real material, with credits | `muse` |
| Word-timed captions with faster-whisper, SRT output | fills the caption gap, and runs on a CPU on any system | `muse` media |
| Music ducked under the voice, loudness at -14 LUFS | fills the mixing gap | `muse` render |
| Depth parallax, fog, rotating camera moves, titles, lower thirds, end screen | much better than a plain zoom | `muse` render |
| Clips cached by a key of everything that shapes them | only changed scenes render again | engine stage cache |
| Shorts, thumbnail, description with chapters, sources and credits | the whole release | `dionysus` |
| YouTube upload: booked weekly slots, never twice, `containsSyntheticMedia` | publishing is solved | `dionysus` |
| Recorded-voice option; role prompts (scout, researcher, writer, checker, editor) | | studio team roles |

| Leave | Why |
| --- | --- |
| Its own image, voice and model calls | the engine's providers, with licences and opt-ins |
| Its own stage runner and `state.json` | the engine's runs and versions |
| Ollama-only text client | the assistant and external agents |
| macOS-only paths (`ffmpeg-full` under Homebrew), shell wrapper | must run on Windows, Linux and macOS |
| The colour grade written into `render.py` | a channel's style belongs in the channel |
| `secrets/` beside each channel | the OS keychain |

- Its README says unaudited uploads stay private. Google lifted that on 2026-11-02 (§5).
- Duo episodes (host and sidekick) are removed in its uncommitted changes, so they are left out
  unless wanted again.
- Commons CC BY-SA images carry share-alike terms: decide whether videos may use them.
- The channel itself (brand, fonts, music, episodes) moves as content, not code.

## 7. Order of work

Each step is usable on its own. Engine work goes into the engine, so Apollo gains it too.

| Step | Delivers | Engine work | Done when |
| --- | --- | --- | --- |
| V0. Trial | a one-minute scene with one character in several shots, by hand with workflows | none | you have watched it and decided what quality is acceptable and which of §4 to use |
| V1. Narrated video | script, scenes, stills with camera moves, narration, music, captions, render, export | timeline format, render with sound, mixing, timed transcription, camera-move node | a 3-minute video is made and watched end to end |
| V2. Publish | thumbnails, metadata, upload, schedule, disclosure | none | a private upload appears on a test channel |
| V3. Edit footage | timeline editor, transcript editing, silence cuts, vertical reframe | proxies, scene detection | a filmed video is edited without another editor |
| V4. Generated shots | bible, storyboard, animatic, per-shot generation, lip-sync | longer clips, character consistency, video upscale and interpolation | a 2-minute short with dialogue |
| V5. Films | long productions, dubbing, film masters | resume and redo per shot at scale | decided after V4 |

V1 is the minimal video app that phase 7 of the restructure uses to prove reuse. V0 needs only
what is in Apollo today, so it can run before any restructuring.

## 8. To decide

1. Which comes first: narrated YouTube videos (recommended), editing your own footage, or films?
2. May it use paid remote video models, and with what monthly limit?
3. Which GPUs can you use besides the Mac?
4. Local app for you alone, or later for other people too? Accounts, storage and the YouTube API
   audit and quotas depend on it.
5. Its name (proposed: `dionysus`).
