# Local Dictation

Hold a key, talk, let go, and your words get typed wherever your cursor is: in Discord,
a browser, a game's chat box, anything. It runs entirely on your own Windows PC with
OpenAI's open-source [Whisper](https://github.com/openai/whisper) model, so there's no
subscription and your audio never leaves the computer.

- **Push to talk:** hold Right Ctrl (or another key you pick) while you speak.
- **Talk box:** a small strip at the bottom of the screen shows it's listening, with a live
  level meter and your words as you say them. It never takes focus, so text still lands in your app.
- **App window:** live transcript, history with copy buttons, and settings.
- **Fast:** about 0.3 s to transcribe a sentence on an NVIDIA GPU. It falls back to the CPU automatically.
- **Grammar cleanup:** a small local AI model fixes punctuation, capitals and grammar, removes
  "um" and "uh", and keeps only your correction when you say "3, no wait, 4". It keeps your slang
  (switchable), and matches tone to the app: casual in Discord, full sentences in Word. If its
  version changes your words too much, or answers what you dictated instead of cleaning it,
  your original words are typed instead.
- **Names spelled right:** over 100 brand, company and game names (YouTube, iPhone, ChatGPT,
  PlayStation, Valorant...), plus your own word list and corrections.
- **Hands-free:** double-tap the hotkey to keep listening without holding it; tap again to finish, or press Esc to throw it away.
- **Game mode:** while VALORANT, Roblox or Minecraft (or a game you add) is running, the grammar model pauses to free about 2 GB of graphics memory, and comes back when you close it.
- **Noise reduction (optional):** turns down steady background sound before Whisper hears it. Off by default, because Whisper already handles noise well.
- **Cleanup tab:** switch each step on or off, and try messy sentences without dictating.

## Requirements

- Windows 10 or 11
- [uv](https://docs.astral.sh/uv/) (it installs the right Python by itself)
- An NVIDIA GPU is recommended but not required

## Setup

1. Clone or download this repo.
2. Run **`setup.bat`**. It builds a private Python environment in this folder and downloads
   [Ollama](https://github.com/ollama/ollama) (about 1.7 GB), which runs the grammar model.
   Nothing is installed system-wide.
3. Double-click **`Start Dictation.bat`**. On first launch, the Whisper model (about 1.6 GB)
   downloads into `models\`, and the grammar model (about 2 GB) into `llm\`.
4. When the status says **Ready on GPU** (or CPU), click into any text box, hold
   **Right Ctrl**, talk, and let go.

Graphics memory (measured on an RTX 5060): Whisper uses about 1 GB (int8), and the grammar
model about 2.1 GB more while on, so about 3.1 GB in total. The grammar model unloads after 30
idle minutes, and turning it off in the Cleanup tab frees it at once.

If you move the folder, `Start Dictation.bat` notices and rebuilds the environment automatically.

## Using it

| Want to... | Do this |
|---|---|
| Dictate | Hold the hotkey, talk, release |
| Open the window | Click the microphone icon in the tray |
| Keep it running | Close the window; it stays in the tray |
| Start with Windows | Settings tab, or right-click the tray icon |
| Quit | Right-click the tray icon → Quit |
| Troubleshoot | Run `Dictation (console).bat` to see each step |

Settings live in [`config.toml`](config.toml). Most of them can be changed in the app's Settings tab.

## Command line

```
python dictate.py                  open the app
python dictate.py --tray           start hidden in the tray
python dictate.py --console        also log to the console
python dictate.py --file a.wav     transcribe a WAV file and print it
python dictate.py --preview DIR    save UI screenshots with sample data
python dictate.py --selftest       load the model, show the talk box, check it didn't take focus
```

## How it's built

The code is in two halves: `core` works with no screen at all, and `ui` is everything you see.
`app.py` connects them.

| Part | File |
|---|---|
| Decides what happens when (connects the parts below) | `localdictation/core/engine.py` |
| Hold to talk, double-tap hands-free, Esc | `localdictation/core/talkkey.py` |
| Microphone and loudness | `localdictation/core/audio.py` |
| Whisper on the GPU or CPU | `localdictation/core/speech.py` |
| Noise reduction | `localdictation/core/denoise.py` |
| Brand, place and your own word fixes | `localdictation/core/words.py`, `vocab.py`, `places.py` |
| Grammar model: running it and its safety checks | `localdictation/core/grammar.py` |
| Spotting a running game | `localdictation/core/games.py` |
| Which app has focus, and pasting into it | `localdictation/core/output.py` |
| How the app draws your voice | `localdictation/ui/recorder.py` |
| Talk box | `localdictation/ui/talkbox.py` |
| Main window and its tabs | `localdictation/ui/window.py`, `ui/pages/` |
| Horizon scene and background | `localdictation/ui/scene.py`, `ui/backdrop.py` |
| Colours, type, stylesheet | `localdictation/ui/theme.py` (see [DESIGN.md](DESIGN.md)) |
| Tray icon | `localdictation/ui/tray.py` |
| Screenshots of every screen (`--preview`) | `localdictation/ui/previews.py` |
| Settings file and start with Windows | `localdictation/config.py` |

Speech recognition uses [faster-whisper](https://github.com/SYSTRAN/faster-whisper) with
the `large-v3-turbo` model. The UI is [PySide6](https://doc.qt.io/qtforpython-6/) (Qt).
The roadmap is in [PLAN.md](PLAN.md).

## License

Local Dictation is open source under the [MIT License](LICENSE): you can use, change and
share it, as long as the license notice stays with it.

## Credits

It's built on other people's work, each under its own license:

- The Barlow typeface is by Jeremy Tribby, under the SIL Open Font License ([assets/fonts/OFL.txt](assets/fonts/OFL.txt)).
- The Whisper speech models are by OpenAI, under the MIT license.
- [faster-whisper](https://github.com/SYSTRAN/faster-whisper) and [CTranslate2](https://github.com/OpenNMT/CTranslate2) run Whisper on Windows (MIT).
- [MLX](https://github.com/ml-explore/mlx) and MLX Whisper run it on the Apple GPU (MIT).
- [Ollama](https://github.com/ollama/ollama) runs the grammar model (MIT); the Qwen 2.5 model is under its own license from Alibaba.
- The UI uses [Qt for Python (PySide6)](https://doc.qt.io/qtforpython-6/), under the LGPL.
- The Windows full download includes NVIDIA's cuBLAS and cuDNN runtime libraries, which NVIDIA allows apps to redistribute under its own license terms.
