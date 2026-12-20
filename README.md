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
- **Your vocabulary:** a word list for names and game terms, plus corrections ("chat gpt" → "ChatGPT").

## Requirements

- Windows 10 or 11
- [uv](https://docs.astral.sh/uv/) (it installs the right Python by itself)
- An NVIDIA GPU is recommended but not required

## Setup

1. Clone or download this repo.
2. Double-click **`Start Dictation.bat`**. The first time, it runs `setup.bat` to build a
   private Python environment in this folder. On the first launch, the Whisper model
   (about 1.6 GB) downloads into `models\`.
3. When the status says **Ready on GPU** (or CPU), click into any text box, hold
   **Right Ctrl**, talk, and let go.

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

| Part | File |
|---|---|
| Hotkey, microphone, Whisper, pasting | `localdictation/engine.py` |
| Talk box overlay | `localdictation/overlay.py` |
| App window and settings | `localdictation/window.py` |
| Colours, type, stylesheet | `localdictation/theme.py` (see [DESIGN.md](DESIGN.md)) |
| Settings file and start with Windows | `localdictation/config.py` |
| Tray icon and wiring | `localdictation/app.py` |

Speech recognition uses [faster-whisper](https://github.com/SYSTRAN/faster-whisper) with
the `large-v3-turbo` model. The UI is [PySide6](https://doc.qt.io/qtforpython-6/) (Qt).
The roadmap is in [PLAN.md](PLAN.md).

## Credits

- The Barlow typeface is by Jeremy Tribby, under the SIL Open Font License ([assets/fonts/OFL.txt](assets/fonts/OFL.txt)).
- The Whisper model is by OpenAI, under the MIT license.
