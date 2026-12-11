# Camera style guide

Built from two references (study copies, shot lists and contact sheets in `references/`, for study only, not for use in our video):

1. **"Orbital Strike Cannon VS Unstable SMP"** by Wemmbu (https://youtu.be/oBZ7ydMaQis, 36:37), the story reference: how an SMP video is shot and paced.
2. **"Cinematic Shots, Scene & Angles for – Flashback Mod | Minecraft"** by ItzToby_ (https://youtu.be/cJHG68M50mY, 71 s), a labelled technique showcase: how individual cinematic shots are built.

## Story pacing (Wemmbu reference)

Measured by automatic cut detection over the whole video (218 shots); shot types judged by eye from mid-shot frames of 101 shots (the first 10 minutes and minutes 24–27).

**The camera is the player's eyes.** Roughly three quarters of the sampled shots are first-person POV with the full game HUD: hotbar, hearts, armour, the held sword and the totem in the off hand. The story is told as "what I saw and did", not as a film watched from outside.

| Shot type | Share of sampled shots (estimate) | Used for |
|---|---|---|
| First-person POV with HUD | ~75% | travel, building, fights, conversations with other players |
| Inventory / crafting screens | ~15% | preparation and loot beats, cut fast between screen and world |
| Third person (front or behind) | ~5–8% | showing off the character or new gear, posed moments with other players |
| Wide establishing / aerial | ~5–8% | introducing a location (a castle, a city, the map from above), usually at the start of a segment |

**Rhythm alternates between long takes and bursts.**

- Median shot 3.2 s, mean 10 s: lengths split into two groups. 62 shots under 1 s and 60 over 8 s, with the longest continuous takes 35–85 s.
- Long takes carry travel, exploring and talking. Bursts of 0.2–2 s cuts carry action, reveals and preparation montages (inventory → world → inventory).
- Cut rate swings by section: 10–11 cuts a minute in busy stretches, 1–4 a minute in calm ones. Overall about 6 a minute.

**Edit tricks layered on the footage** (seen in the sub-second shots): punch-in zooms on the HUD (health, items), white flash frames on big moments, name tags and on-screen text, and comedic inserts.

**What this means for our video**

- The POV camera must look like the game: arm and held item in view, hotbar and hearts on screen. HUD and item sprites would come from your assets folder (GUI textures), the same way blocks do.
- Third person and free-camera cinematic shots are seasoning: reveals, establishing shots and big moments, not the main coverage.
- Write scenes as alternating long POV takes and short cut bursts. The scripted-physics approach fits this, since long takes of movement are cheap to generate.

### Sound and the cut (Wemmbu reference audio)

Measured from the audio track: speech timing from Whisper (timings only, no transcript kept in this guide), level per second from ffmpeg. Data: `references/oBZ7ydMaQis/audio.json`, `loudness.csv`.

- **The video is talked through.** Voiceover covers 59% of the runtime, delivered fast (about 170 words a minute while talking, about 100 averaged over the whole video).
- **Talk stops for action.** 52 stretches of more than 5 s with no talking add up to 9 minutes (24% of the video), the longest 27 s. Those stretches are carried by music and game sound.
- **Cuts follow the talking.** 58% of cuts land at a pause or the end of a sentence, so the edit is mostly cut to the voiceover, not the other way round.
- **Cuts hit on sound.** The level around a cut averages 3.4 dB above the video's average: a sound effect or music hit marks the cut. The loudest moments (explosions) mostly fall inside takes, not on cuts.
- Short bursts carry slightly less talking (52%) than medium shots (69%): montages run on music.

**For our video:** write the voiceover first and cut picture to its pauses. Leave talk-free gaps of 5 to 30 s for action set pieces, and put a sound hit (whoosh, impact, music accent) on most cuts.

## Cinematic shots (ItzToby_ reference)

### What it shows overall

- **11 shots, 3.8–13 s each, average 6.5 s.** Every shot is one slow, continuous camera move. Nothing is handheld or jittery except the POV shot.
- Every shot is labelled with its timing curve: **Linear** (constant speed), **Easy out** (decelerates into the end), **Linear + Smooth** (constant speed with rounded start, end and path).
- Recorded in Flashback (a replay-and-camera mod) with field of view overridden per shot, camera roll, optional camera shake, time of day set (sunset, noon), and Bliss shaders (soft shadows, volumetric light, depth of field). Much of the "cinematic" feel comes from the lighting and the lens, not only from the camera moves.
- Composition aids are on in the editor: a rule-of-thirds grid and a centre guide.

### The techniques, with a Blender recipe for each

Lens guide (Blender default 36 mm sensor, 16:9): **~15 mm ≈ the game's normal 70° FOV**, 35–50 mm = natural, **75 mm+ = telephoto**.

| # | Technique | What you see | Timing | Blender recipe |
|---|---|---|---|---|
| 1 | **Dolly zoom** | Building stays the same size while the background stretches or squeezes | Linear | Animate camera distance and focal length together so the subject's frame height stays fixed (focal ∝ distance). Linear F-curves. |
| 2 | **Reverse dolly + roll** | Starts tilted close on a tower, pulls back while the roll returns to level | Easy out | Keys: close with Y-roll 15–25°, then far and level. Ease-out bezier on location and rotation. |
| 3 | **Bird's eye + 180** | High overhead looking down at a player walking through fields; camera orbits half a turn | Linear + Smooth | Parent camera to an empty above the player; rotate the empty 180° over the shot; camera tilted 50–70° down. Bezier with gentle handles. |
| 4 | **Rule of thirds** | Player on a third line, landmark in the background, slow lateral track | Linear | Turn on the camera's thirds guide (Camera → Viewport Display → Composition Guides); slow linear truck parallel to the action. |
| 5 | **Depth of field reveal** | Blurred foreground pillar slides away to reveal a sharp building behind | Linear | Camera DOF on, focus object = the building, f-stop 1.4–2.8; truck sideways past a near block. |
| 6 | **POV** | First-person walk through a village path, light camera shake | Linear + Smooth | Camera at eye height 1.62 on the player rig, game head-bob formula; or a smooth path plus small noise on rotation for shake. |
| 7 | **Leading lines** | Sunset silhouette: mountain slopes and terrain edges converge on the sun, player silhouetted | Linear + Smooth | Low sun behind the subject, high contrast; compose the slopes towards the frame's focal point; slow push-in. |
| 8 | **Tele-macro** | Very narrow lens on small details (a bench, flower pots), shallow focus, slow slide | Linear | 100–200 mm, DOF on with focus on the prop, a few blocks away; slow linear slide. |
| 9 | **Background compression** | Distant temple looks huge and close behind blurred blossoms | Linear | 120 mm+ from far away; foreground leaves out of focus; the narrow lens flattens depth. |
| 10 | **Bird's eye + rotation (rising)** | Top-down over the whole village, rotating while rising into the clouds | Linear | Camera pointing straight down, Z rotation plus a rise in height; fog or volumetric clouds at the top to end the shot. |

## How this maps to our camera setup

| Our camera mode | Techniques it covers |
|---|---|
| Red POV (eye height 1.62, 70° FOV, head bob, +15% FOV sprinting) | 6 |
| Third person behind / front (4 blocks, pulls in at walls) | gameplay-style coverage between cinematic shots |
| Free cinematic camera | 1, 2, 3, 4, 5, 7, 8, 9, 10 |

## Looks to add to our scenes

- Time-of-day control: sunset and golden hour carry many of these shots.
- Depth of field on the cinematic camera.
- Volumetric light and fog for the shader look (EEVEE volumetrics, or Cycles for final renders).
- Composition guides on every camera while blocking shots.
