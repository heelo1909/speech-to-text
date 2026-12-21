"""Voice notes: dictations kept in the app instead of typed into another one.

Saved as JSON in the app's data folder (notes.json), so they're still there next time.
Writes go to a temporary file first and then replace the old one, so a crash mid-save
can't leave a half-written file. Nothing here ever leaves the computer.
"""

import json
import logging
import threading
import time
import uuid
from pathlib import Path

log = logging.getLogger("dictate")


class Notes:
    def __init__(self, path):
        self.path = Path(path)
        self._lock = threading.Lock()
        self._notes = self._read()

    def _read(self):
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            return [n for n in data.get("notes", []) if isinstance(n, dict) and "id" in n]
        except FileNotFoundError:
            return []
        except (OSError, ValueError):
            # Keep the unreadable file aside rather than overwriting someone's notes.
            backup = self.path.with_name(f"notes.unreadable-{int(time.time())}.json")
            log.exception("notes.json couldn't be read; keeping it as %s", backup.name)
            try:
                self.path.replace(backup)
            except OSError:
                pass
            return []

    def _write(self):
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps({"version": 1, "notes": self._notes}, ensure_ascii=False, indent=1),
                       encoding="utf-8")
        tmp.replace(self.path)

    def all(self):
        """Newest first."""
        with self._lock:
            return sorted((dict(n) for n in self._notes), key=lambda n: n["created"], reverse=True)

    def add(self, text, raw="", grammar=False, seconds=0.0):
        note = {"id": uuid.uuid4().hex[:12], "text": text, "raw": raw or text, "grammar": grammar,
                "seconds": round(seconds, 1), "created": time.time(), "edited": None}
        with self._lock:
            self._notes.append(note)
            self._write()
        return dict(note)

    def update(self, note_id, text, grammar=None):
        with self._lock:
            for n in self._notes:
                if n["id"] == note_id:
                    n["text"] = text
                    n["edited"] = time.time()
                    if grammar is not None:
                        n["grammar"] = grammar
                    self._write()
                    return dict(n)
        return None

    def get(self, note_id):
        with self._lock:
            return next((dict(n) for n in self._notes if n["id"] == note_id), None)

    def delete(self, note_id):
        with self._lock:
            before = len(self._notes)
            self._notes = [n for n in self._notes if n["id"] != note_id]
            if len(self._notes) != before:
                self._write()
                return True
        return False
