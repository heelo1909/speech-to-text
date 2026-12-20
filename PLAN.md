# Local Push-to-Talk Dictation — Build Plan

Goal: hold a key, speak, let go, and clean text appears wherever the cursor is.
It runs fully on this PC (RTX 5060 + Ryzen 5 9600X) with no subscription and no cloud.

---

## 1. Why Wispr Flow feels so good (from its public docs and behavior)

Wispr Flow isn't one model. It's a pipeline, and most of the "magic" comes after
speech recognition:

| What it does | Why it matters |
|---|---|
| **Works in any app** with a global hold-to-talk key | No copy/paste, no switching windows |
| **Fast speech recognition** (in the cloud) | Text shows up about a second after you let go |
| **AI cleanup pass** (a language model rewrites the raw transcript) | Removes "um/uh", adds punctuation, applies self-corrections ("at 3, no, 4" → "at 4"), formats lists |
| **Context awareness** (knows which app you're in) | More casual tone in chat, more formal in email, handles names and code terms |
| **Personal dictionary and snippets** | Spells your names and jargon right; short phrases expand to longer text |
| **Handles quiet or whispered speech** | Usable in shared spaces |

Its recognition and cleanup models run on Wispr's servers, not inside the app.
Decompiling the app would mostly turn up UI, hotkey and audio-upload code, not the
part that makes it good. The pipeline above is the part worth copying, and every
piece of it has a free local equivalent.

> Note: **Whisper** (OpenAI's open-source speech model, MIT license, free) is a
> different thing from **Wispr** Flow (the paid app). The names are just similar.
> We'll use Whisper.

---

## 2. Our local version: architecture

```
[Hold Right Ctrl] → record mic (16 kHz) → [release]
      → Whisper large-v3-turbo on GPU (faster-whisper, silence trimmed by VAD)
      → (optional) local LLM cleanup via Ollama
      → custom word replacements
      → paste at cursor (clipboard saved and restored)
```

| Piece | Choice | Notes |
|---|---|---|
| Speech recognition | `faster-whisper`, model **large-v3-turbo**, float16 on CUDA | About 1–1.5 GB VRAM, stays loaded; should transcribe a sentence in well under a second on the 5060. Falls back to CPU (`small.en`, int8) if the GPU fails. |
| Silence trimming | Built-in Silero VAD (`vad_filter=True`) | Cuts dead air so it's faster and stops Whisper inventing text during silence |
| Custom vocabulary | Whisper `hotwords` / `initial_prompt` + a replacement list | Your names, gamer tags, jargon |
| Cleanup (phase 3) | **Ollama** with a small model (e.g. Qwen 2.5 3B or Llama 3.2 3B) | About 2–3 GB more VRAM, adds roughly 0.3–1 s. Can be switched off. |
| Context (phase 4) | Read the focused window's title (Win32 API) | Pick a tone/format per app (Discord vs Word vs VS Code) |
| Hotkey | `keyboard` library, hold **Right Ctrl** (configurable) | Doesn't block the key for other apps |
| Text insertion | Clipboard + Ctrl+V, then put the old clipboard back | Most reliable method for any app and any characters |
| Feedback | Short start/stop beeps + system tray icon (`pystray`) | Shows idle / listening / thinking |
| Startup | Shortcut in the Windows Startup folder, launched with `pythonw` | No console window |

**VRAM budget:** about 1.5 GB (Whisper) + about 2.5 GB (optional LLM) ≈ 4 GB of 8 GB.
That's fine alongside Valorant, Roblox and Minecraft.

---

## 3. Build phases

**Phase 1 — Core (the "it works" version)**
- Python 3.12 environment kept inside `D:\speech-to-text` (uv; its default AppData location failed here)
- Install `faster-whisper`, `sounddevice`, `numpy`, `keyboard`, `pyperclip`, plus CUDA libraries (`nvidia-cublas-cu12`, `nvidia-cudnn-cu12`)
- `dictate.py`: hold-to-talk → transcribe on GPU → paste at cursor
- Test: confirm the GPU loads (the RTX 50-series is new, so verify CUDA works), time a sample transcription

**Phase 2 — Daily-driver polish**
- `config.toml` (hotkey, model, language, beeps on/off)
- Tray icon with status and a Quit option
- Start with Windows
- Custom word list

> **Status (2026-12-20):** Phases 1–3 are done, along with a full UI (app window, Cleanup
> tab, frosted talk box, geometric background) and per-app tone from Phase 4.
> Snippets are what's left.

**Phase 3 — Wispr-style cleanup** ✅
- Install Ollama and a 3B model (portable, inside the project)
- Prompt it to remove fillers, fix punctuation, apply self-corrections, and keep your meaning (no rewording)
- Toggles in the Cleanup tab: grammar, slang, tone, names; safety check falls back to raw text
- Built-in brand/company/game name spelling (`localdictation/vocab.py`)

**Phase 4 — Context smarts**
- ✅ Per-app styles based on the focused window (chat / writing / code)
- ⬜ Snippets (say "my email" → inserts it)

---

## 4. Things to know

- **Valorant / Vanguard:** a global key hook and simulated Ctrl+V are the same
  techniques Discord push-to-talk uses, so this should be fine. Pasting into
  in-game chat may be blocked by the game itself.
- **Pick a hotkey your games don't use.** Right Ctrl is unbound by default in all three.
- **Privacy:** audio never leaves the PC.
