"""Screenshots of every screen and talk-box state, for checking the design (--preview)."""

import time
from pathlib import Path


from ..app import make_app
from .. import config
from .talkbox import TalkBox
from .window import MainWindow


SAMPLES = [
    ("Running five minutes late, save me a seat near the window.", "discord", 0.27),
    ("Remind me to push the build before Friday and update the readme with the new hotkey.", "code", 0.41),
    ("Can you send me the notes from today's class?", "chrome", 0.23),
]


def render_previews(out_dir):
    """Save screenshots of every screen and talk-box state, with made-up sample data."""
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    app = make_app(offscreen=True)
    cfg = config.load()
    mics = ["麦克风 (2- Logi USB Headset)", "Microphone (Realtek High Definition Audio)"]
    levels = [abs(((i * 37) % 23) / 23 - 0.5) * 1.6 + (0.25 if 20 < i % 60 < 45 else 0) for i in range(120)]

    win = MainWindow(cfg, mics)
    win.show()
    win.on_state("ready", "Ready on GPU")
    app.processEvents()
    win.grab().save(str(out / "1-window-empty.png"))

    now = time.time()
    extra = [("ok", "discord", 0.18), ("be there in five", "discord", 0.21),
             ("the essay is due on thursday", "winword", 0.34), ("gg", "discord", 0.16),
             ("can we move practice to six", "discord", 0.24), ("thanks for the help today", "olk", 0.29),
             ("push the fix after lunch", "code", 0.38), ("on my way", "discord", 0.19)]
    for n, (text, app_name, latency) in enumerate(extra + SAMPLES):
        win.dictation.on_state("listening", "")
        win.dictation.on_dictated({"text": text, "seconds": 3.0, "latency": latency, "raw": text,
                                   "grammar": n % 3 == 0, "app": app_name,
                                   "time": now - 60 * (len(SAMPLES) + len(extra) - n)})
    win.on_state("ready", "Ready on GPU")
    win.on_state("listening", "Listening")
    for v in levels:
        win.dictation.on_level(min(1.0, v))
    win.dictation.on_partial("so the plan for tonight is ranked until ten and then")
    app.processEvents()
    win.grab().save(str(out / "2-window-listening.png"))

    notes = [
        {"id": "a1", "text": "Biology lecture: the mitochondria makes ATP through cellular respiration. "
                             "Quiz on chapter 4 next Tuesday, bring the lab sheet.",
         "raw": "", "grammar": True, "seconds": 1834.0, "created": now - 3600, "edited": None},
        {"id": "a2", "text": "Call with the team: ship the hotkey fix Friday, Sam tests the Mac build, "
                             "next sync Monday at 4.", "raw": "", "grammar": False, "seconds": 612.0,
         "created": now - 86400 * 2, "edited": now - 86400},
        {"id": "a3", "text": "Grocery list: oat milk, eggs, rice, and the good hot sauce.", "raw": "",
         "grammar": False, "seconds": 6.0, "created": now - 86400 * 5, "edited": None},
    ]
    win.notes.on_notes(notes)
    win.notes.on_grammar("ready")
    win.show_tab(1)
    app.processEvents()
    win.grab().save(str(out / "2b-window-notes.png"))
    win.notes.search.setText("ship")
    app.processEvents()
    win.grab().save(str(out / "2c-window-notes-search.png"))
    win.notes.search.setText("")
    win.notes.cards["a2"].start_edit()
    app.processEvents()
    win.grab().save(str(out / "2d-window-notes-edit.png"))
    win.notes.cards["a2"]._cancel()

    win.show_tab(2)
    win.cleanup.on_grammar("ready", "Ready, using qwen2.5:3b")
    win.cleanup.try_input.setPlainText("um so i was gonna say we meet at 3 no wait 4 lol")
    win.cleanup.on_tried({"raw": "", "text": "So I was gonna say we meet at 4 lol.",
                          "changed": True, "latency": 0.38})
    app.processEvents()
    win.grab().save(str(out / "3-window-cleanup.png"))

    win.show_tab(3)
    app.processEvents()
    win.grab().save(str(out / "3b-window-settings.png"))
    from PySide6.QtWidgets import QScrollArea
    scroll = win.settings.findChild(QScrollArea)
    scroll.verticalScrollBar().setValue(win.settings.hands_row.y() - 40)
    app.processEvents()
    win.grab().save(str(out / "3c-window-settings-hands-free.png"))
    scroll.verticalScrollBar().setValue(win.settings.game_row.y() - 60)
    app.processEvents()
    win.grab().save(str(out / "3d-window-settings-gaming.png"))
    win.settings.on_update({"state": "downloading", "version": "1.4.1", "percent": 62, "current": "1.4.0"})
    scroll.verticalScrollBar().setValue(scroll.verticalScrollBar().maximum())
    app.processEvents()
    win.grab().save(str(out / "3e-window-settings-updates.png"))
    win.settings.on_update({"state": "ready", "version": "1.4.1", "percent": 100, "current": "1.4.0"})
    app.processEvents()
    win.grab().save(str(out / "3f-window-settings-update-ready.png"))
    scroll.verticalScrollBar().setValue(0)

    # The same window at the smallest size and a large one, to check it reflows.
    for name, size in (("small", (640, 620)), ("wide", (1400, 900))):
        win.resize(*size)
        for tab in range(4):
            win.show_tab(tab)
            app.processEvents()
            win.grab().save(str(out / f"9-{name}-{tab}.png"))
    win.resize(880, 820)

    box = TalkBox()
    box.setWindowOpacity(1.0)
    box.mode = "listening"
    for v in levels:
        box.trace.push(min(1.0, v))
    box.text = "so the plan for tonight is ranked until ten and then"
    box.grab().save(str(out / "4-box-listening.png"))
    box.mode, box.text = "listening", ""
    box.trace.clear()
    for v in levels[:14]:
        box.trace.push(min(1.0, v))
    box.grab().save(str(out / "5-box-listening-start.png"))
    box.begin("Hands-free · tap Caps Lock")
    app.processEvents()
    box.grab().save(str(out / "5b-box-hands-free.png"))
    box.begin("Note · computer + mic · tap Caps Lock")
    app.processEvents()
    box.grab().save(str(out / "5c-box-note.png"))
    box._stop_motion()
    for v in levels + [0.0] * 12:
        box.trace.push(min(1.0, v))
    box.mode = "transcribing"
    box.sweep = 40.0
    box.text = "so the plan for tonight is ranked until ten and then we stop"
    box.grab().save(str(out / "6-box-finishing.png"))
    box.mode = "done"
    box.grab().save(str(out / "7-box-done.png"))
    box.mode, box.text = "empty", ""
    box.grab().save(str(out / "7b-box-empty.png"))
    box.mode, box.text = "error", "Couldn't open the microphone. Check it's plugged in."
    box.grab().save(str(out / "7c-box-error.png"))
    return 0
