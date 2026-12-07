"""Make text safe for the bar's fonts, which lack Latin accented glyphs."""

import unicodedata

# Characters that have no ASCII base letter after decomposition.
_REPLACEMENTS = {
    "œ": "oe",
    "Œ": "OE",
    "æ": "ae",
    "Æ": "AE",
    "ß": "ss",
    "ø": "o",
    "Ø": "O",
    "ł": "l",
    "Ł": "L",
    "’": "'",
    "‘": "'",
    "‚": ",",
    "“": '"',
    "”": '"',
    "„": '"',
    "«": '"',
    "»": '"',
    "–": "-",
    "—": "-",
    "‐": "-",
    "‑": "-",
    "−": "-",
    "…": "...",
    " ": " ",
    " ": " ",
}


def strip_accents(text: str) -> str:
    """Replace accented Latin letters and typographic signs with ASCII.

    Only letters whose base is ASCII lose their accent (é -> e), so other
    scripts the bar can draw, such as Cyrillic (Й), are kept as they are.
    """
    out = []
    for char in text:
        if char.isascii():
            out.append(char)
        elif char in _REPLACEMENTS:
            out.append(_REPLACEMENTS[char])
        else:
            base, *marks = unicodedata.normalize("NFD", char)
            if base.isascii() and all(unicodedata.combining(m) for m in marks):
                out.append(base)
            else:
                out.append(char)
    return "".join(out)
