---
name: 3d-stickman-animation
description: Create original vertical stickman explainer animations with illustrated character cards in a 3D Blender world. Use for stick figure shorts, storyboards, animated history or science explainers, shot planning, narration, captions and MP4 production. Also works for text-only planning and offline storyboard exports.
license: Apache-2.0
---

# 3D Stickman Animation

Turn one idea into an original short. Follow the requested duration, audience, language and format. Default to 9:16 at 30 fps and a single story of about a minute. Use the user's language for narration unless specified otherwise. Keep all project changes in a fresh episode directory.

## Choose a deliverable

- **Chat only.** Provide a timed storyboard with spoken lines, character actions, camera positions, cuts, sound cues and a closing caption. Include a ready-to-save JSON narration file when the user wants production files.
- **Python available.** Build the editable project and offline HTML storyboard. Offer the files directly or package the episode for download. If Pillow is unavailable, the board still works with numbered panels.
- **Blender and media tools available.** Build the scene, review stills and render if requested. Distinguish estimated timing, a storyboard, a rendered still and a completed video in the handoff. Report what actually ran.

Resolve paths relative to this SKILL.md. Run the following commands from this directory or use the absolute path to scripts/episode.py. Replace EPISODE with a writable output directory outside the installed skill. Quote paths containing spaces. Python 3.10+ is required for code execution.

## Story and blocking

1. Choose a concrete situation that makes the idea visible. For example, show two queues feeding one elevator to explain a bottleneck. Frame the first decision in the opening seconds. Keep the payoff in the same world. Create original characters and scenes.
2. Plan a beat sheet. For each beat specify time, narration, action, shot size, camera move and a sound cue. Keep the head touching the collar, use grounded poses, and show scale through foreground and background action. Reserve the lower middle of frame for readable captions.
3. Start a project only when files are needed.

```sh
python scripts/episode.py doctor
python scripts/episode.py new EPISODE
```

The bundled **trench** project is a worked example with 10 narration beats and 22 shots. A new directory starts as a copy. For a new subject, replace its story and shot cues together. Never present the example as a custom episode.

Edit `EPISODE/voice/script.json`. Use unique IDs, positive sentence durations, pauses in seconds, and a voice matching the language. The optional `card` names a PNG stem in `chars/out`. The optional `shot` is the visible storyboard direction. Here is one beat.

```json
{
  "voice": "en-US-ChristopherNeural",
  "segments": [
    {
      "id": "queue",
      "text": "Two lines formed, but there was still only one elevator.",
      "rate": "+8%",
      "pitch": "+0Hz",
      "gap": 0.35,
      "card": "commuter",
      "shot": "Crane up from the doors to reveal both lines."
    }
  ]
}
```

Generate approximate timing and the board. Run the assets command only if the cast and effects scripts match the story and Pillow is available. For a text-only board skip that command. Draft timing uses whitespace tokens, so review non-English pacing manually.

```sh
python scripts/episode.py draft EPISODE
python scripts/episode.py assets EPISODE
python scripts/episode.py board EPISODE
```

Open `EPISODE/storyboard.html`. Check every beat against the narration. The HTML embeds available character images and works offline.

## Full production

Read [production notes](references/production.md) for Blender, camera and sound details. Full production needs Blender 5.0, FFmpeg with libx264 and AAC, ffprobe, fonts and the Python packages in requirements.txt. Set BLENDER to the executable path if needed.

- Customize `chars/draw_chars.py`, `fx/draw_fx.py`, `blender/lib_world.py`, `blender/film.py` and `audio/music.py`. Editing narration alone cannot change a scene. Match every segment ID, timed word and shot name used by the film and score. Remove old hard-coded cues and check caption substitutions in `audio/finish.py`.
- For a local preview, use draft timings and run `python scripts/episode.py stills EPISODE --frames 1,90 --scale 0.4`. This builds the world and saves stills without submitting any text.
- The `voice` command sends the narration text to Microsoft’s online speech service via edge-tts. Only run it with permission to send that text. For offline production, supply the pair described in [local narration](references/narration.md).
- Use a font with coverage for the script. Check the first caption and the longest word. Review stills again with actual voice timings before a long render.

```sh
python scripts/episode.py voice EPISODE
python scripts/episode.py board EPISODE
python scripts/episode.py stills EPISODE
python scripts/episode.py render EPISODE
```

Inspect the PNGs in `stills/film`, especially transitions and fast effects. Run one full render at a time. The final MP4 is inside EPISODE and named after the directory. Verify video and audio streams with ffprobe and review frames through the last cut. If only sound or captions changed, move the previous MP4 aside and run `python scripts/episode.py finish EPISODE` with the original full frame sequence. If timing changed, regenerate the animation.
