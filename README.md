<div align="center">

# Local Dictation

**Hold a key, talk, let go. Your words get typed wherever your cursor is.**

Free, open-source push-to-talk dictation that runs entirely on your own computer
with OpenAI's [Whisper](https://github.com/openai/whisper). No account, no subscription,
and your voice never leaves your machine.

[![Latest release](https://img.shields.io/github/v/release/heelo1909/speech-to-text?label=download&color=3EE6FF&labelColor=0B1230)](https://github.com/heelo1909/speech-to-text/releases/latest)
[![MIT License](https://img.shields.io/github/license/heelo1909/speech-to-text?color=7B5CFF&labelColor=0B1230)](LICENSE)
![Windows and macOS](https://img.shields.io/badge/runs_on-Windows_%7C_macOS_%28Apple_Silicon%29-E25BD6?labelColor=0B1230)

<img src="docs/images/dictation.png" alt="The Local Dictation window: your words as you speak them, a neon dusk horizon scene, a live pen-line trace of your voice, this session's stats and a speed chart" width="760">

<br>

<img src="docs/images/talkbox-listening.png" alt="The talk box while listening: your latest words and a pen line drawing your voice" width="420">

<sub>The talk box sits at the bottom of the screen while you talk, and never steals focus from your game or chat.</sub>

</div>

## Download

Get the latest version from the **[Releases page](https://github.com/heelo1909/speech-to-text/releases/latest)**.

| You have | Download | Then |
|---|---|---|
| Windows 10 or 11 | `LocalDictation-…-windows-setup.exe` (about 200 MB) | Double-click it to install (no admin rights needed). If you have an NVIDIA graphics card, it fetches GPU support (about 1.3 GB) the first time it starts. |
| Windows, without installing, with everything at once | `LocalDictation-…-windows-full-gpu.zip` (about 900 MB) | Unzip it anywhere and run `Local Dictation\LocalDictation.exe`. GPU support is already inside. |
| A Mac with an M1, M2, M3 or M4 chip | `LocalDictation-…-mac-apple-silicon.dmg` | Open it and drag **Local Dictation** into Applications. |

The first launch downloads the speech model (about 1.6 GB). After that, it works offline.

> [!NOTE]
> The apps aren't code-signed yet, so your computer will be cautious the first time.
> **Windows:** if SmartScreen says it "protected your PC", click **More info → Run anyway**.
> **Mac:** right-click **Local Dictation** in Applications and choose **Open**, then allow
> **Microphone**, **Input Monitoring** (to see the hotkey) and **Accessibility** (to paste)
> in System Settings → Privacy & Security.

## What it does

- **Push to talk.** Hold the hotkey (Right Ctrl on Windows, Right Option on a Mac; you can change it), speak, and let go. The text is typed into whatever app you're in.
- **Hands-free.** Double-tap the hotkey to keep listening without holding it. Tap again to finish, or press Esc to throw it away.
- **See it working.** The talk box draws your voice as a live pen line and shows your words as you say them.
- **Grammar cleanup (optional).** A small local AI model fixes punctuation and capitals, drops the "um"s, and keeps only your correction when you say "at 3, no wait, 4". It leaves your slang alone, and writes casually in Discord but in full sentences in Word.
- **Names spelled right.** Over 100 brand and game names and 600 countries, capitals and cities, plus your own word list for friends' names, your town, or anything it mishears.
- **Game mode.** While VALORANT, Roblox or Minecraft is running, the grammar model steps aside to free about 2 GB of graphics memory, and comes back when you close the game.
- **Voice notes.** Press Shift with your hotkey to start a note and the hotkey again to stop. On Windows it records what's playing on your computer too (a call, a video, a lecture), so it works as a note taker; you can switch that off. The Notes tab keeps them (saved on your computer, still there tomorrow) with search, editing, and a one-click tidy-up by the grammar model. Ask people before you record them.
- **Updates itself.** The installed Windows app downloads new versions in the background and installs them when you restart it. Mac and the full GPU zip tell you when there's a new version.
- **History.** Everything you dictated this session, with a copy button and how long each one took. It's kept in memory only, never written to disk.

<div align="center">
<img src="docs/images/cleanup.png" alt="The Cleanup tab: switches for grammar, slang, tone and names, and a box to try cleanup on your own words" width="620">
</div>

## How fast is it?

Time to turn 7.8 seconds of speech into text, with the `large-v3-turbo` model:

| Running on | Time |
|---|---|
| Windows, NVIDIA RTX 5060 | about **0.3 s** |
| Mac, Apple Silicon GPU (measured on GitHub's test Mac) | about **2 s** |
| Any CPU, with the smaller `small.en` model (the fallback) | about 3 s |

It works without an NVIDIA card or Apple Silicon; it's just slower. On Windows it uses about
1 GB of graphics memory, or about 3 GB with grammar cleanup on.

## Privacy

Speech recognition and grammar cleanup both run on your computer. Your audio and text are
never uploaded anywhere. The app only goes online to download models the first time you
need them, and its history is cleared when you quit.

## Using it

| To... | Do this |
|---|---|
| Dictate | Hold the hotkey, talk, let go |
| Dictate something long | Double-tap the hotkey, talk, tap it again |
| Take a note | Press **Shift** + the hotkey to start, the hotkey again to stop; it lands in the **Notes** tab |
| Open the window | Click the microphone icon in the tray (Windows) or menu bar (Mac) |
| Keep it running | Close the window; it stays in the tray or menu bar |
| Start it automatically | Settings → **Start with Windows** (or at login on a Mac) |
| Teach it a word | Settings → **Words to listen for** |
| Quit | Right-click the tray or menu-bar icon → **Quit** |

Settings, downloaded models and logs live in `%LOCALAPPDATA%\LocalDictation` on Windows and
`~/Library/Application Support/LocalDictation` on a Mac. Delete that folder to remove everything it downloaded.

<details>
<summary><b>Run it from source</b></summary>

<br>

You need Windows 10/11 and [uv](https://docs.astral.sh/uv/) (it installs the right Python by itself).

1. Clone this repo.
2. Run **`Run\setup.bat`**. It builds a self-contained Python environment for the speech engine and
   downloads [Ollama](https://github.com/ollama/ollama), which runs the grammar model. Nothing is
   installed system-wide.
3. Double-click **`Run\Start Dictation.bat`**. It opens the app in the tray. To see what it's doing
   while you test, use **`Run\Dictation (console).bat`** instead.

Running from source, everything the app downloads or saves (speech models, the grammar
model, your settings, notes and logs) lives in the `data\` folder, which git ignores.

A few switches are handy for testing:

```text
python dictate.py --file a.wav     transcribe a WAV file (a quick test)
python dictate.py --preview DIR    save screenshots of every screen and talk-box state
python dictate.py --selftest       start, load the model, flash the talk box, quit
```

</details>

<details>
<summary><b>Build the downloads yourself</b></summary>

<br>

- **Windows:** `powershell -ExecutionPolicy Bypass -File packaging\build_windows.ps1` packages the
  app with PyInstaller, wraps it in a setup program with [NSIS](https://nsis.sourceforge.io), and
  puts the setup program, `latest.yml` (for the updater) and the full GPU zip in `dist\release`.
- **Mac:** the [Build Mac app](.github/workflows/build-mac.yml) workflow builds the `.dmg` on
  GitHub's Apple Silicon machines. Before it attaches anything to a release, it checks that the
  app transcribes speech on both the CPU and the Apple GPU, and that it draws every screen. To
  build on your own Mac instead, run `bash packaging/build_mac.sh`.

</details>

<details>
<summary><b>How it's built</b></summary>

<br>

One Python program in two halves: `localdictation/core` listens, transcribes and types, and
`localdictation/ui` is the native Qt window, talk box and tray icon. Design notes are in
[DESIGN.md](DESIGN.md).

| Part | File |
|---|---|
| Wiring the engine, window, talk box and tray together | `localdictation/app.py` |
| The main window and its tabs | `localdictation/ui/window.py`, `ui/pages/` |
| The talk box | `localdictation/ui/talkbox.py` |
| How the app draws your voice | `localdictation/ui/recorder.py` |
| Horizon scene and background | `localdictation/ui/scene.py`, `backdrop.py` |
| Colours and type | `localdictation/ui/theme.py` |
| Updates from GitHub Releases | `localdictation/core/updater.py`, `packaging/installer.nsi` |
| Computer audio for notes (Windows) | `localdictation/core/system_audio.py` |
| Decides what happens when | `localdictation/core/engine.py` |
| Hold to talk, double-tap hands-free, Esc | `localdictation/core/talkkey.py` |
| Microphone and loudness | `localdictation/core/audio.py` |
| Whisper on an NVIDIA GPU, the Apple GPU, or the CPU | `localdictation/core/speech.py` |
| Brand, place and your own word fixes | `localdictation/core/words.py`, `vocab.py`, `places.py` |
| Grammar model and its safety checks | `localdictation/core/grammar.py` |
| First-run downloads (GPU support, grammar runtime) | `localdictation/core/downloads.py` |
| Voice notes, saved on this computer | `localdictation/core/notes.py`, `ui/pages/notes.py` |
| Spotting a running game | `localdictation/core/games.py` |
| Which app has focus, pasting, beeps | `localdictation/core/output.py` |
| Settings file | `localdictation/config.py` |

</details>

## License

Local Dictation is open source under the [MIT License](LICENSE): you can use, change and
share it, as long as the license notice stays with it.

## Credits

It's built on other people's work, each under its own license:

- The Whisper speech models are by OpenAI, under the MIT license.
- [faster-whisper](https://github.com/SYSTRAN/faster-whisper) and [CTranslate2](https://github.com/OpenNMT/CTranslate2) run Whisper on Windows (MIT).
- [MLX](https://github.com/ml-explore/mlx) and MLX Whisper run it on the Apple GPU (MIT).
- [Ollama](https://github.com/ollama/ollama) runs the grammar model (MIT); the Qwen 2.5 model is under its own license from Alibaba.
- The app is built with [Qt for Python (PySide6)](https://doc.qt.io/qtforpython-6/), under the LGPL.
- [PyAudioWPatch](https://github.com/s0d3s/PyAudioWPatch) records computer audio for notes on Windows (MIT).
- The Windows setup program is made with [NSIS](https://nsis.sourceforge.io) (zlib license).
- The Barlow typeface is by Jeremy Tribby, under the SIL Open Font License ([assets/fonts/OFL.txt](assets/fonts/OFL.txt)).
- The Windows full download includes NVIDIA's cuBLAS and cuDNN runtime libraries, which NVIDIA allows apps to redistribute under its own license terms.
