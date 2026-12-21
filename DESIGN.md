# Local Dictation: design notes

Written while building the UI with the `frontend-design` and `ui-ux-pro-max` skills
(in `D:\Projects\.claude\skills`). Read this before changing the look.

## Brief

- **What it is:** a push-to-talk dictation tool. Hold a key, talk, and the words get typed wherever the cursor is.
- **Who it's for:** one person, using it next to games (Valorant, Roblox, Minecraft), chat and schoolwork.
- **Its main job:** prove it's hearing you, show what it heard, and stay out of the way.
- **Direction (chosen by the user):** "neon dusk": the minutes after sunset in a city of
  glass. Deep blue night, a violet-to-magenta band where the sun went down, and cyan light.
  It replaced the first direction, "studio console" (slate and amber).

## Tokens

| Name | Hex | Role |
|---|---|---|
| Ink | `#070B1F` | deepest: title bar, top of the sky |
| Night | `#0B1230` | window background |
| Panel | `#121B42` | cards, inputs |
| Panel hi | `#1A2557` | hover/pressed |
| Rule | `#28356F` | dividers, panel borders, switch track (decorative edges) |
| Field edge | `#5268B8` | edges of inputs and buttons: 3.5:1 on Night, 3.2:1 on Panel |
| Text | `#EEF1FF` | main text, 16:1 on Night |
| Muted | `#9AA6D0` | secondary text, 7.6:1 on Night, 6.9:1 on Panel |
| Dim | `#5D6898` | switched-off controls (meant to read as unavailable) |
| Cyan | `#3EE6FF` | live signal, primary action, focus, selection (Ink text on it: 13:1) |
| Violet | `#7B5CFF` | the sunset band; "working on it" |
| Magenta | `#E25BD6` | the sunset band's hot edge |
| Rec | `#FF4FB8` | recording only (the pen tip and status chip while it listens) |
| Lavender | `#B7C8FF` | the setting sun, rims |
| Mint | `#5BF0C2` | ready, done |
| Error / error text | `#FF5C7A` / `#FF8A9E` | problems; never used for "recording" (text 8.2:1) |

Recording and errors used to share one red. They're now separate (hot pink vs. red), so
"it's listening" never looks like "something's wrong".

**Type:** Barlow (DIN-like, from road-sign lettering, so it reads like equipment labels) for
everything; Barlow Semi Condensed for the title and section headings. Scale in px:
14 / 16 / 20 / 26. Sentence case everywhere. Font files and their OFL license are in `assets/fonts`.

## Principles

- **One bold element:** the chart recorder, a cyan pen line drawing your voice. It appears
  in both the talk box and the app window. The horizon scene is the illustration around it.
  Everything else stays flat: one panel colour, one border colour, no drop shadows.
- **Futuristic without the clichés:** no striped synthwave sun, no chrome text, no glitch
  effects. The future-feel comes from light: cyan rim light along the ridges, a lavender
  rim on the talk box glass, and a faint cyan floor grid at the bottom of the window.
- **Every state has a word as well as a colour:** Loading / Ready on GPU / Listening / Transcribing / Needs attention.
- **Motion only answers the user:** the talk box rises in over 160 ms and fades out in 110 ms
  (leaving is quicker than arriving), the recording lamp pulses while the key is held, and switches slide.
  All of it is off when Windows' "Animation effects" setting is off.
- **The talk box never takes focus or clicks** (Qt flags plus WS_EX_NOACTIVATE/TRANSPARENT).
  `--selftest` checks this.

## The chart recorder: how this app draws your voice (`desktop/src/lib/recorder.ts`)

The one memorable element. Graph paper scrolls left under a pen fixed near the right edge,
and the pen draws your loudness as a line, like a lab chart recorder. The talk box and the
Dictation tab's strip both use it, so a voice looks the same everywhere in the app.

- The line is cyan; a faint cyan wash fills under it.
- The pen tip says the state, and the text beside it always says it too (colour is never
  the only cue): hot pink dot with a breathing halo = listening, violet ring with a lavender arc =
  finishing (the paper runs on flat while the pen is lifted), mint check = typed,
  grey ring = heard nothing, red cross = problem.
- A light 3-sample average and a 0.75 power curve, because raw mic levels jitter faster
  than a voice changes and quiet speech otherwise hugs the baseline.
- Smooth scrolling: between mic levels (every 32 ms) the paper slides by a fraction of a
  step, repainted every animation frame (~63 fps, under 1.3 ms a frame). With Windows
  animation effects off, the paper only advances with each level and nothing breathes.

## Talk box (`desktop/src/talkbox.tsx`)

- 360×44 px, bottom centre, never takes focus or clicks.
- One line of text on the left, the pen at x = W-24. The line fades to about 15% under the
  text so words stay readable, and runs at full strength over the last ~100 px.
- Speech text is cut from the left (you see your latest words); an error is cut from the
  right (you see the start, where the problem is named).
- Frosted glass: Windows acrylic blur, slate tint at 72% (88% without blur, which keeps light
  text at about 5:1 over a white window), a sheen fading down from the top, a fine rim.
- Graph paper: 6 px minor rules, 24 px major rules; vertical rules move with the paper.

## Page banners

Cleanup and Settings open with a slim (84 px) slice of the horizon scene and one sentence.
They used to repeat the tab's name as a big title, which said the same thing twice.

## Background (`paintBackdrop` in `desktop/src/lib/scene.ts`)

- Quiet on purpose, so the scene cards carry the illustration: Night deepening to Ink at the
  top, a violet glow from the top-right corner as if the sunset were just out of frame, a few
  faint lavender rings spreading from it, and a cyan floor grid along the bottom at 2–3%.
- Each tab shifts the glow a little. Never animated; cached per window size.
- It replaced scattered plotting-paper motifs (scatter plots, lattices, traces), which the
  user found too random: the illustration now lives in one integrated scene per card.

## Cleanup tab

- Switches apply instantly and save (unlike Settings, which has a Save button), because each
  one is a single on/off with no dependencies on other fields. A note says so.
- Slang and tone switches are disabled (35% opacity, grey labels) while grammar is off,
  because they only affect the grammar pass.
- "Try it" uses the same pipeline as dictation, with a "Going into" picker to show the per-app tone.

## Changes made in review

- I dropped all-caps "silkscreen" labels (a real desk has them, but the skill flags them as a template tell).
- I dropped one-card-per-dictation history in favour of a plain divided list.
- The tabs had a heavy focus box on open; focus now shows only when tabbing with the keyboard.
- I added space between the divider and the first settings section.
- I rejected the design generator's teal/orange + Inter suggestion as a generic default.

## Ideas not yet tried

- A light "daytime" variant of the same tokens.
- Letting the talk box widen with longer phrases instead of trimming the oldest words.
