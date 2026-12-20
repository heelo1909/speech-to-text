# Local Dictation: design notes

Written while building the UI with the `frontend-design` and `ui-ux-pro-max` skills
(in `D:\Projects\.claude\skills`). Read this before changing the look.

## Brief

- **What it is:** a push-to-talk dictation tool. Hold a key, talk, and the words get typed wherever the cursor is.
- **Who it's for:** one person, using it next to games (Valorant, Roblox, Minecraft), chat and schoolwork.
- **Its main job:** prove it's hearing you, show what it heard, and stay out of the way.
- **Direction (chosen by the user):** "studio console", a recording desk at night.

## Tokens

| Name | Hex | Role |
|---|---|---|
| Slate | `#1F2530` | window background (blue, not near-black) |
| Console | `#282F3C` | panels, inputs |
| Raised | `#313A49` | hover/pressed |
| Rail | `#3B4555` | dividers, borders, switch track |
| Paper | `#ECE6D9` | main text |
| Fader | `#A0A8B6` | secondary text, 6.5:1 on slate |
| Lamp | `#F2A83A` | amber: live signal, primary action, focus |
| Lamp off | `#3F3829` | unlit meter segment |
| Tally | `#E5534B` | red: recording, clip light |
| Tally text | `#F07A72` | red for error text (passes 4.5:1) |
| Sage | `#8DBE8F` | ready |

**Type:** Barlow (DIN-like, from road-sign lettering, so it reads like equipment labels) for
everything; Barlow Semi Condensed for the title and section headings. Scale in px:
14 / 16 / 20 / 26. Sentence case everywhere. Font files and their OFL license are in `assets/fonts`.

## Principles

- **One bold element:** the LED meter bridge (columns of amber segments, top segment red).
  It appears in both the talk box and the app window. Everything else is flat and quiet:
  no gradients, no shadows, a single panel (the live card).
- **Every state has a word as well as a colour:** Loading / Ready on GPU / Listening / Transcribing / Needs attention.
- **Motion only answers the user:** the talk box rises in over 160 ms and fades out in 110 ms
  (leaving is quicker than arriving), the recording lamp pulses while the key is held, and switches slide.
  All of it is off when Windows' "Animation effects" setting is off.
- **The talk box never takes focus or clicks** (Qt flags plus WS_EX_NOACTIVATE/TRANSPARENT).
  `--selftest` checks this.

## Talk box: frosted glass (our own take)

- 300×40 px (it was 440×56) so it covers less of the screen; 14px text, a 4-cell meter, and a 4px lamp.
- Windows acrylic blur behind it (`SetWindowCompositionAttribute`), corners rounded by DWM.
- On top: slate tint at 70% (86% if Windows gives no blur), a white sheen fading down from the
  top edge, a 1px rim brighter at the top, and a soft dark shadow under the text.
- Why 70%: at 42% the light text dropped to about 3:1 over a white window. 70% keeps about 5:1
  while still showing the blur.
- Unlit meter cells are frosted white (14% alpha) here rather than the brown "lamp off" colour,
  which looked dirty on glass.

## Background: plotting-paper art (`backdrop.py`)

- Original line art drawn in code: graph paper, a scatter plot with its fitted curve, polar
  rings with plotted points and one amber arc, stacked signal traces, a triangle lattice with a
  few shaded cells, nearest-neighbour constellations, histogram bars, and registration marks.
- Each tab has its own seed, so each gets a different set of motifs, sizes and positions.
  The art is stable (the same every time you open that tab), never animated, and cached per window size.
- Lines sit at 3–9% opacity; only a few tiny amber points or arcs per tab.
- A slate fade covers the left 70% (85% → 0% opacity) so the art grows from the right and
  bottom while the reading column stays calm. Added after a review where traces ran behind helper text.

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
