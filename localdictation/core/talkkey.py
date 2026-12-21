"""The talk key: hold to talk, double-tap for hands-free, Esc to throw a recording away.

TalkKey is the whole decision tree for one key, with no keyboard library or microphone in it,
so it can be tested by calling down() and up() with a fake clock. KeyboardHooks is the thin
adapter that feeds it real key presses.
"""

import logging
import threading
import time

log = logging.getLogger("dictate")

DOUBLE_TAP = 0.45            # a second press this soon after a tap starts hands-free
HANDS_FREE_MAX = 300         # hands-free finishes by itself after 5 minutes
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
        self._down = False                  # Windows repeats a held key's press
        self._pressed_at = 0.0
        self._last_tap = -1.0               # when the last tap ended
        self._swallow_up = False            # the press that began or ended hands-free
        self._lock = threading.Lock()

    def down(self):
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
            double = self.hands_free_enabled and now - self._last_tap < DOUBLE_TAP
            self._last_tap = -1.0
            self._pressed_at = now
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
        """Throw away a hands-free recording."""
        with self._lock:
            if self.recording and self.hands_free:
                self._stop(finish=False, was_tap=False)

    def time_out(self):
        """Hands-free ran too long: finish it as if the key were tapped."""
        with self._lock:
            if self.recording and self.hands_free:
                log.info("Hands-free reached %d s; finishing", HANDS_FREE_MAX)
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
            keyboard.on_press_key(key, lambda _e: self.talk_key.down(), suppress=suppress),
            keyboard.on_release_key(key, lambda _e: self.talk_key.up(), suppress=suppress),
        ]
        self.key = key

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
