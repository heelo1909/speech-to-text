"""The talk key: hold to talk, double-tap for hands-free, Esc to throw a recording away.
Shift + the key starts a note, which keeps recording until the key is pressed again.

TalkKey is the whole decision tree for one key, with no keyboard library or microphone in it,
so it can be tested by calling down() and up() with a fake clock. KeyboardHooks is the thin
adapter that feeds it real key presses.
"""

import logging
import sys
import threading
import time

log = logging.getLogger("dictate")

DOUBLE_TAP = 0.45            # a second press this soon after a tap starts hands-free
HANDS_FREE_MAX = 300         # hands-free finishes by itself after 5 minutes
NOTE_MAX = 3 * 60 * 60       # a note (a call, a lecture) can run up to 3 hours
TOGGLE_KEYS = {"caps lock", "scroll lock", "num lock"}


class TalkKey:
    """Turns key presses into start / finish / cancel.

    start(hands_free) returns False if recording couldn't start (no microphone, say).
    finish(was_tap) is told whether the key was only tapped, so the caller can drop it.
    """

    def __init__(self, start, finish, cancel, clock=time.monotonic):
        self._start, self._finish, self._cancel = start, finish, cancel
        self.clock = clock
        self.hands_free_enabled = True
        self.min_hold = 0.3                 # presses shorter than this are taps
        self.blocked = lambda: False        # e.g. "a game is running and dictation is off"
        self.recording = False
        self.hands_free = False
        self.note = False                   # this recording goes to Notes (Shift was held)
        self._down = False                  # Windows repeats a held key's press
        self._pressed_at = 0.0
        self._last_tap = -1.0               # when the last tap ended
        self._swallow_up = False            # the press that began or ended hands-free
        self._lock = threading.Lock()

    def down(self, note=False):
        """The key went down. note=True when Shift is held too: dictate into a note."""
        with self._lock:
            if self._down:
                return
            self._down = True
            now = self.clock()
            if self.hands_free:                         # tap while hands-free: done
                self._swallow_up = True
                self._stop(finish=True, was_tap=False)
                return
            if self.recording or self.blocked():
                return
            # A note is a toggle: Shift + key starts it, the key again ends it.
            double = note or (self.hands_free_enabled and now - self._last_tap < DOUBLE_TAP)
            self._last_tap = -1.0
            self._pressed_at = now
            self.note = note
            if not self._start(double):
                return
            self.recording = True
            if double:
                self.hands_free = True
                self._swallow_up = True                 # letting go keeps it listening

    def up(self):
        with self._lock:
            self._down = False
            if self._swallow_up:
                self._swallow_up = False
                return
            if self.recording and not self.hands_free:
                tap = self.clock() - self._pressed_at < self.min_hold
                if tap:
                    self._last_tap = self.clock()       # maybe the first half of a double tap
                self._stop(finish=True, was_tap=tap)

    def escape(self):
        """Throw away a hands-free recording or a note in progress."""
        with self._lock:
            if self.recording and self.hands_free:
                self._stop(finish=False, was_tap=False)

    def time_out(self):
        """Hands-free ran too long: finish it as if the key were tapped."""
        with self._lock:
            if self.recording and self.hands_free:
                log.info("Hands-free reached its time limit; finishing")
                self._stop(finish=True, was_tap=False)

    def _stop(self, finish, was_tap):
        self.recording = False
        self.hands_free = False
        if finish:
            self._finish(was_tap)
        else:
            self._cancel()


class KeyboardHooks:
    """Connects a TalkKey to the real keyboard (the `keyboard` library's global hooks)."""

    def __init__(self, talk_key):
        self.talk_key = talk_key
        self._key_hooks = []
        self._esc_hook = None
        self.key = ""

    def bind(self, key):
        """Listen to `key`; raises ValueError for a key name the library doesn't know."""
        import keyboard
        self.unbind()
        # A toggle key used to talk is kept from Windows, so holding Caps Lock leaves caps off.
        suppress = key in TOGGLE_KEYS
        self._key_hooks = [
            keyboard.on_press_key(key, lambda _e: self.talk_key.down(note=self._shift_held()),
                                  suppress=suppress),
            keyboard.on_release_key(key, lambda _e: self.talk_key.up(), suppress=suppress),
        ]
        self.key = key

    def _shift_held(self):
        """Shift + hotkey dictates into a note. (If the hotkey is itself a Shift key, the
        other Shift counts.)"""
        import keyboard
        if self.key == "right shift":
            return keyboard.is_pressed("left shift")
        if self.key == "left shift":
            return keyboard.is_pressed("right shift")
        return keyboard.is_pressed("shift")

    def unbind(self):
        import keyboard
        for hook in self._key_hooks:
            try:
                keyboard.unhook(hook)
            except (KeyError, ValueError):
                pass
        self._key_hooks = []
        self.watch_escape(False)

    def watch_escape(self, on):
        """Only listen to Esc while hands-free is on, so it's untouched the rest of the time."""
        import keyboard
        if self._esc_hook is not None:
            try:
                keyboard.unhook(self._esc_hook)
            except (KeyError, ValueError):
                pass
            self._esc_hook = None
        if on:
            self._esc_hook = keyboard.on_press_key("esc", lambda _e: self.talk_key.escape())

    @staticmethod
    def release_all():
        import keyboard
        try:
            keyboard.unhook_all()
        except Exception:  # noqa: BLE001 - shutting down anyway
            pass


class MacHooks:
    """The macOS adapter, using pynput. macOS asks for the Input Monitoring permission the
    first time (System Settings > Privacy & Security). Keys can't be held back from other
    apps here, so a Caps Lock hotkey would still toggle caps; Right Option is the default."""

    NAMES = {"right alt": "alt_r", "right ctrl": "ctrl_r", "right cmd": "cmd_r",
             "right shift": "shift_r", "left ctrl": "ctrl_l", "ctrl": "ctrl",
             "caps lock": "caps_lock", "insert": "insert", "pause": "pause"}

    def __init__(self, talk_key):
        self.talk_key = talk_key
        self.key = ""
        self._target = None
        self._escape = False
        self._listener = None
        self._shift = set()
        pin_keyboard_layout()


    def _resolve(self, name):
        from pynput.keyboard import Key
        attr = self.NAMES.get(name, name if name.startswith("f") and name[1:].isdigit() else None)
        target = getattr(Key, attr, None) if attr else None
        if target is None:
            raise ValueError(name)
        return target

    def bind(self, key):
        from pynput import keyboard
        self._target = self._resolve(key)
        self.key = key
        if self._listener is None:
            self._listener = keyboard.Listener(on_press=self._on_press, on_release=self._on_release)
            self._listener.daemon = True
            self._listener.start()

    def _on_press(self, k):
        from pynput.keyboard import Key
        if k in (Key.shift, Key.shift_l, Key.shift_r) and k != self._target:
            self._shift.add(k)
        if k == self._target:
            self.talk_key.down(note=bool(self._shift))
        elif self._escape and k == Key.esc:
            self.talk_key.escape()

    def _on_release(self, k):
        self._shift.discard(k)
        if k == self._target:
            self.talk_key.up()

    def unbind(self):
        self._target = None
        self._escape = False

    def watch_escape(self, on):
        self._escape = on

    def release_all(self):
        if self._listener is not None:
            self._listener.stop()
            self._listener = None


def pin_keyboard_layout():
    """Read the Mac keyboard layout once, here on the main thread, and have pynput reuse it.

    pynput's listener (and its typing Controller) ask macOS for the current keyboard layout
    from their own background threads. Since macOS 14 that call is only allowed on the main
    thread, and macOS stops the whole app when it's made anywhere else: the app quit right as
    the speech model finished loading, when the hotkey started listening. Call this on the
    main thread before any listener starts."""
    if sys.platform != "darwin":
        return
    try:
        import contextlib
        from pynput._util import darwin as util
        from pynput.keyboard import _darwin as keyboard_darwin
        if getattr(util, "_ld_pinned", False):
            return
        with util.keycode_context() as context:
            pinned = context

        @contextlib.contextmanager
        def pinned_context():
            yield pinned

        util.keycode_context = pinned_context
        keyboard_darwin.keycode_context = pinned_context
        util._ld_pinned = True
    except Exception:  # noqa: BLE001 - an older or newer pynput: carry on as it is
        log.exception("Couldn't pin the keyboard layout for pynput")


def make_hooks(talk_key):
    """The keyboard adapter for this system."""
    return MacHooks(talk_key) if sys.platform == "darwin" else KeyboardHooks(talk_key)
