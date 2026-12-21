"""Word fixes after Whisper: brand and place names, then the user's own corrections."""

import re

from . import places, vocab


class WordFixer:
    """Built from the settings; fix(text) applies names first and the user's own
    corrections last, so theirs always win."""

    def __init__(self, cfg):
        self.fix_names = cfg["fix_names"]
        self.hotwords = ", ".join(cfg["words"]) or None     # what Whisper should listen for
        self.names = list(cfg["words"])
        self.replacements = [
            (re.compile(r"(?<!\w)" + re.escape(heard) + r"(?!\w)", re.IGNORECASE), typed)
            for heard, typed in cfg["replacements"].items()
        ]

    def fix(self, text):
        if self.fix_names:
            text = places.fix_places(vocab.fix_names(text))
        for pattern, typed in self.replacements:
            text = pattern.sub(lambda _m, t=typed: t, text)
        return text
