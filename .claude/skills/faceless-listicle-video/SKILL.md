---
name: faceless-listicle-video
description: >-
  Produce faceless "listicle explainer" YouTube videos in the slideshow style of
  channels like Uncivil Engineer (e.g. "Weirdest Trains Ever Made Explained").
  Use when the user wants to make this kind of video: a voiceover-driven slideshow
  that counts through a list of things (trains, planes, weapons, animals, etc.),
  built from a mix of photos, video clips, and memes on plain slides with a Comic
  Sans title, a corner clipart icon, and punchy bottom captions. Covers the whole
  pipeline: topic + script, sourcing/generating footage, voiceover, slide
  rendering, and ffmpeg assembly.
---

# Faceless Listicle Video Producer

This skill produces a specific, easy-to-replicate format: a **faceless
slideshow explainer**. A narrator counts through a list of items; each item gets
a few plain slides carrying a photo / clip / meme, and the pacing is driven
entirely by the voiceover. No talking head, no fancy editing software — it is a
screen-recorded-style slideshow with a voiceover on top.

## The exact visual recipe (match this precisely)

This is reverse-engineered frame-by-frame from the reference video. Every slide
follows the same anatomy:

| Element | Spec |
|---|---|
| **Canvas** | 1920×1080 (16:9) video frame |
| **Slide** | A 4:3 area centered inside the frame, leaving **pillarbox bars** left & right |
| **Bars** | Solid color matching the slide theme (e.g. dark maroon `#3b0a0a`, or black `#000`) |
| **Background** | Plain **white** (`#ffffff`) — occasionally solid black for a segment |
| **Title** | Top-center, **Comic Sans-style rounded font**, black, ~64px, the item name (e.g. "The Meat Grinder", "Jet Train") |
| **Icon** | Small cartoon/clipart of the item in the **top-left corner** — the recurring "logo" for that segment |
| **Media** | Real photo / clip / meme **centered**. If comparing two things, **two images side-by-side** |
| **Caption** | Bottom, one **punchy line / hook word**. Two styles: `yellow-outline` (yellow fill + black stroke, comic font — e.g. "FIRST") or `bold-black` (plain bold sans — e.g. "OVER 180 MILES PER HOUR!") |

### Format rules
- **Faceless.** The creator never appears.
- **Listicle structure.** One item = a small cluster of slides: title → media beat(s) → punchy caption, then a **hard cut** to the next item.
- **Pacing follows the voiceover.** A slide stays on screen exactly as long as its narration line. No crossfades — hard cuts only.
- **Footage is a mix:** still photos, short video clips, and memes. Lean on photos; sprinkle clips and memes for energy.
- **Tone:** conversational, slightly dramatic, "wait til you see this one" energy.

## Pipeline

Work through these steps in order. Each step writes into a per-episode working
directory: `episodes/<slug>/` (assets, audio, slides, output).

### 1. Topic & research
- Settle the angle: `<superlative> <category> <Explained/Ranked>` — e.g. "Weirdest Trains Ever Made", "Most Dangerous Aircraft Ever Built".
- Pick **5–12 items**. Each needs: a name, one surprising hook, 2–4 sentences of facts.
- Optional research/validation tools (if available in session):
  - `vidiq_keyword_research`, `vidiq_youtube_search`, `vidiq_outliers` — find proven topics & demand.
  - `vidiq_generate_titles` / `vidiq_score_title` — title options.
  - `WebSearch` / `WebFetch` — gather facts (note: this environment's proxy may block some hosts).

### 2. Script → `episode.json`
Write the whole episode as data using the schema in
`templates/episode.example.json`. Structure:
- `meta`: title, slug, voice.
- `theme`: background, bar color, font, caption defaults.
- `items[]`: each with `name`, `icon`, and `beats[]`.
- Each **beat** = one slide = one narration line. Fields: `media` (1 or 2 paths), `caption`, `captionStyle`, `narration`.

Keep each `narration` line to one breath/idea so slide timing feels natural. The
first beat of the video should be a **hook** (the most shocking item or a "stick
around for #1" promise).

### 3. Source / generate footage
Populate `episodes/<slug>/assets/`. Footage is a **mix of videos, images, and memes**:
- **Icons (corner clipart):** generate with `openart_generate_image` — prompt for "simple flat clipart illustration of <item>, white background, sticker style".
- **Photos / images:** real photos are best. Use `WebFetch` to pull from permissive sources, or generate with `openart_generate_image`. Memes: generate or drop in supplied files.
- **Video clips:** `vidiq_generate_broll`, `vidiq_generate_clips`, or `openart_generate_video`. Keep clips 2–5s.
- Always record final local paths back into `episode.json`.
- **Licensing:** prefer public-domain / CC / user-supplied / AI-generated assets. Flag anything copyrighted before publishing.

### 4. Voiceover
Per-beat audio gives perfect, effortless sync (slide duration = its audio length).
- List voices: `vidiq_voiceover_list_voices`. Generate: `vidiq_voiceover_generate` per beat's `narration`, OR clone with `vidiq_voiceover_clone`.
- Save as `episodes/<slug>/audio/beat_###.mp3` in beat order.
- (No TTS tool available? Document a manual record step, or fall back to a single full-script track + manual timings.)

### 5. Render slides
```
python3 scripts/render_slides.py episodes/<slug>/episode.json
```
Renders one PNG per beat into `episodes/<slug>/slides/slide_###.png` using a
Chromium (Playwright) HTML renderer for pixel-accurate fonts and the
yellow-outline caption. Video beats render a **frame without the center media**
(the clip is overlaid at assembly). Center media box: **x=480, y=160, w=960, h=720**.

### 6. Assemble
```
python3 scripts/assemble_video.py episodes/<slug>/episode.json
```
Pairs each slide with its `audio/beat_###.mp3`, makes a clip of that audio's
length (hard cuts, no transitions), overlays any video beats into the center
box, concatenates all beats, and muxes the narration. Optional: lay a quiet
background music bed under the voiceover. Output: `episodes/<slug>/output/final.mp4`.

### 7. Title & thumbnail (publish prep)
- Thumbnail: `vidiq_generate_thumbnail` / `vidiq_score_thumbnail`, or compose one matching the slide style (big item photo + bold caption word).
- Title/description/tags: `vidiq_generate_titles`, `vidiq_keyword_research`.

## Conventions
- Everything for one video lives under `episodes/<slug>/`.
- `episode.json` is the single source of truth — every other step reads/writes it.
- Beat numbering is global and zero-padded (`000`, `001`, …) so slides and audio align by index.

## Tool quick-reference
- **Research:** `vidiq_keyword_research`, `vidiq_youtube_search`, `vidiq_outliers`, `WebSearch`
- **Watch reference videos:** `vidiq_video_watch` (costs credits), or have the user supply screenshots
- **Images / icons / memes:** `openart_generate_image`
- **Video clips / b-roll:** `vidiq_generate_broll`, `vidiq_generate_clips`, `openart_generate_video`
- **Voiceover:** `vidiq_voiceover_list_voices`, `vidiq_voiceover_generate`, `vidiq_voiceover_clone`
- **Local render/assemble:** Chromium at `/opt/pw-browsers/chromium`, `ffmpeg`, Python + Pillow (all preinstalled)
- **Packaging/upload:** `vidiq_compose`, `vidiq_generate_video`, `vidiq_generate_thumbnail`

## Notes on this environment
- The proxy blocks direct YouTube/yt-dlp downloads and some web hosts. To study a
  reference video, use `vidiq_video_watch` (credits) or ask the user for screenshots.
- A Comic Sans-like font improves fidelity. Install one (`apt-get install fonts-comic-neue`)
  or drop a `.ttf` in `assets/fonts/`; the renderer falls back through
  `'Comic Sans MS', 'Comic Neue', 'Chalkboard SE', cursive`.
