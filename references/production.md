# Blender production notes

Paths below refer to a generated episode. Use the commands in SKILL.md.

## Building an episode

1. **Script.** Write a two-column table (narration | picture) and a caption first, and show the user unless they said "just make it". Put the narration in `voice/script.json`: one segment per sentence, with `gap` 0.25–0.45 s and a short `id` per beat. Use draft timings first. For the narrated version, check the recorded duration against the requested runtime.

2. **Characters** (`chars/draw_chars.py`).
   - `OUTFITS` holds the colours, hats and accessories per character kind.
   - `CARDS` maps `name: (kind, expr, pose, look)`.
   - Expressions: deadpan, neutral, smile, angry, wide, sly, soot, shout, worried, eat.
   - Arm poses: idle, mess, pot, watch, rifle, wave, point, pointback, cup, mug, crossed, paper, yogurt, spoon, fists, peek, shake.
   - Add new outfits and poses there. Canvas 600×1000, SS=3, soles at y=975. The head must overlap the collar.

3. **World** (`blender/lib_world.py`, built on import).
   - Keep the generic parts: reset/collections, `nodes_mat / ramp / bump / mat_flat / mat_wood`, `rounded_box_mesh`, `place`, `look_rot`, the light & world section (sun object "sun", dusk sky gradient, **fog cube**), the render settings (EEVEE, AgX Medium High Contrast, exposure 0.35), and `CARD_H/CARD_W/card_mesh`.
   - Replace the trench-specific terrain, dressing, wire, craters and props with the new set. Provide `ground_h(x, y)` for placing cards on terrain.
   - Interiors are separate `room()` boxes far away on x (HQ at x=200, kitchen at 300, computer room at 400 in the example; `room()` lives in film.py).

4. **Film** (`blender/film.py`). Reuse the helpers where appropriate:
   - `card(name, loc, t_on, t_off, path=, bob=)`: camera-facing card with auto blinks and visibility keys.
   - `hop(ob, t)`.
   - `seq_card(prefix, n, loc, t0, size, loop=)`. Always wrap looping ones in `visible()`, or they persist across every later shot.
   - `boom()`, `puff()`, `muzzle()`, `flash_light()`.
   - `shot(name, t0, t1, keys, fstop=, focus=, shake=)`, where keys are `(u, cam_loc, target, roll_deg, lens_mm)`.
   - `extra()` / `build_crowds()`: shared-material crowd cards, visible over a list of time ranges.
   - `light_key()` presets (dusk, evening, night, golden) and `custom_light()` for time-lapses.

   Cut times come from the voice words: `SHOT_ORDER = [(name, seg_start("id") | word_t("id", "word", nth) - 0.1), …]`, then `T0[name]`, `T1[name]`. Replace the section from `# cut times` to the lighting timeline with the new episode's shots.

5. **Check stills.** Build a contact sheet and look at every shot:
   - Cards in frame, faces readable, crowds present in wide shots.
   - No grey blobs, i.e. stray looping smoke.
   - Night still dark.
   - Effects visible on their exact frame. `muzzle` is visible for 4 frames from `fr(t)`, so render that frame.

6. **Render, then audio, then finish.** Afterwards, check a 1-frame-per-3-s contact sheet of the mp4 and the loudness (`ffmpeg -af ebur128`), then report.

7. **Score** (`audio/music.py`).
   - Instruments: `pluck` (pizzicato), `pad`, `piano`, `celesta`, `bass`, `snare`, `timpani`.
   - Helpers: `arp()`, `bassline()`, `pads()`, `snare_roll()`, `march()`.
   - Rewrite only the `the score` section, mapping story beats to `S["shot_name"]` start times.
   - Stop the music dead on a big impact. Use a drone and timpani for "the authorities find out". Use pizzicato comedy for absurd routines. Close on warm (or bittersweet) chords that ring out.

---

## Gotchas (every one of these happened in a real episode)
- **Visibility helpers must only make hide_render constant.** A `show_ranges()` helper that calls `set_interp(ob, "CONSTANT")` on every F-curve turns any movement keyed on that object into hard steps (stutter). Use `set_interp(ob, "CONSTANT", "hide_render")`.
- **White objects on pale skies vanish.** For white jets/clouds/snow, use a deep blue sky, cut haze, give the object a cool grey underside, and make the final frame saturated (golden hour or sunset). Check the last frame first.
- **Night scenes go to mud on phones.** Use a cool moonlight key, warm practical glows (lit tent canvas, lanterns), and night exposure around +0.4.
- **EEVEE world volume makes the scene black.** Use the fog cube (density ~0.0032), not a world volume.
- **`fr(t) = floor(t*30+0.5)+1`.** Python `round()` banker's rounding made two light keys land on one frame, and a 220 kW flare stayed on all film. Key lights explicitly at `fr(a)-1`, `fr(a)`, ….
- **Blender 5 layered actions.** F-curves live in `action.layers[].strips[].channelbags[].fcurves`; use `fcurves_of()`.
- **Cards face the active camera** through a LOCKED_TRACK (TRACK_NEGATIVE_Y, LOCK_Z) to the `CamDir` empty, which is keyed every frame to the active camera. Straight top-down cameras therefore see cards edge-on: use oblique high angles (45–60°) instead.
- **Firestep / trench soldiers only show heads in aerial shots.** Put crowds on open ground in loose ranks, and keep the camera within about 15 m so faces read.
- **Flare plus fog washes a night shot white.** Drop the flare energy (60 kW → 9 kW) in shots that look toward the light.
- **Muzzle flashes behind a parapet are invisible.** Place them in front of the shooter, in frame.
- **Captions don't need libass.** They are PIL composites in `finish.py`. `REPLACE` merges number words, e.g. ("Nineteen", "fifteen") → "1915". `SMALL` function words glue to the next word, so captions are at most 2 words.
- **Camera swings off target between sparse keys.** A tracking shot with only 3 keys pointed at the grass for half a second. Sample moving-subject shots densely, e.g. 9 keys along the subject's path, or interpolate the camera rotation as quaternions (this also fixes 90° flips on cameras looking along -y).
- **Scene setup speed.** The trench template steps every frame to key CamDir and builds meshes through `bpy.ops`, which takes 12+ minutes on big scenes. Keying CamDir only at the camera keyframes and building meshes directly with `bpy.data` brings setup down to about 35 s; do that once your sets grow.
- **Check the finished mp4, not just stills.** Contact-sheet the final video every 2.5 s, plus 4 fps across any fast move, to catch transient bad frames. Re-render only the broken range with `--range a-b` (take the render lock), then rerun finish.py.
