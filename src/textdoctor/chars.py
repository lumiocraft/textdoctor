"""Characters that are invisible in an editor but change how text behaves.

These are the usual suspects behind "the file looks fine but the upload
breaks", "the same string does not match", and "my Arabic file renders in the
wrong order".
"""

from __future__ import annotations

from dataclasses import dataclass

# Zero-width characters: invisible, and they break equality checks, search,
# and any code that slices strings by character count.
INVISIBLE = {
    0x00AD: "soft hyphen",
    0x200B: "zero width space",
    0x200C: "zero width non-joiner",
    0x200D: "zero width joiner",
    0x200E: "left-to-right mark",
    0x200F: "right-to-left mark",
    0x2060: "word joiner",
    0xFEFF: "byte order mark (zero width no-break space)",
}

# Bidirectional controls change the visual order of text. They are also the
# mechanism behind "trojan source": code that reads one way to a human and
# another way to a parser.
BIDI_CONTROLS = {
    0x202A: "left-to-right embedding",
    0x202B: "right-to-left embedding",
    0x202C: "pop directional formatting",
    0x202D: "left-to-right override",
    0x202E: "right-to-left override",
    0x2066: "left-to-right isolate",
    0x2067: "right-to-left isolate",
    0x2068: "first strong isolate",
    0x2069: "pop directional isolate",
}

# Spaces that look like a normal space but are not one. A CSV cell padded with
# a non-breaking space will not match a value padded with U+0020.
ODD_SPACES = {
    0x00A0: "non-breaking space",
    0x2009: "thin space",
    0x202F: "narrow no-break space",
    0x205F: "medium mathematical space",
    0x3000: "ideographic space",
}

TATWEEL = 0x0640  # kashida: a stretching character, sometimes pasted by accident

ALL_NAMED = {}
ALL_NAMED.update(INVISIBLE)
ALL_NAMED.update(BIDI_CONTROLS)
ALL_NAMED.update(ODD_SPACES)
ALL_NAMED[TATWEEL] = "tatweel (kashida)"

ARABIC_INDIC_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")


@dataclass(frozen=True)
class Hit:
    """One occurrence of a problem character."""

    offset: int
    line: int
    column: int
    codepoint: int
    name: str

    @property
    def char(self) -> str:
        return chr(self.codepoint)

    def describe(self) -> str:
        return "U+%04X %s" % (self.codepoint, self.name)


def _positions(text: str, wanted):
    line = 1
    column = 1
    for offset, ch in enumerate(text):
        code = ord(ch)
        if code in wanted:
            yield Hit(offset, line, column, code, ALL_NAMED.get(code, "unnamed"))
        if ch == "\n":
            line += 1
            column = 1
        else:
            column += 1


def find_hits(text: str, include_spaces: bool = True, include_tatweel: bool = True):
    """Return every invisible, bidi or odd-space character in ``text``."""
    wanted = set(INVISIBLE) | set(BIDI_CONTROLS)
    if include_spaces:
        wanted |= set(ODD_SPACES)
    if include_tatweel:
        wanted.add(TATWEEL)
    return list(_positions(text, wanted))


def summarize(hits):
    """Count hits by character, preserving first-seen order."""
    counts = {}
    for hit in hits:
        key = hit.describe()
        entry = counts.setdefault(
            key,
            {
                "name": hit.name,
                "codepoint": "U+%04X" % hit.codepoint,
                "count": 0,
                "first_line": hit.line,
                "first_column": hit.column,
            },
        )
        entry["count"] += 1
    return list(counts.values())


def clean(text: str, strip_tatweel: bool = False, keep_bom: bool = False) -> str:
    """Remove problem characters, replacing odd spaces with a normal space.

    A byte order mark is kept only when ``keep_bom`` is true, because some
    consumers (Excel) need one at the very start of a file.
    """
    out = []
    for offset, ch in enumerate(text):
        code = ord(ch)
        if code == 0xFEFF:
            if keep_bom and offset == 0:
                out.append(ch)
            continue
        if code in INVISIBLE or code in BIDI_CONTROLS:
            continue
        if code in ODD_SPACES:
            out.append(" ")
            continue
        if code == TATWEEL and strip_tatweel:
            continue
        out.append(ch)
    return "".join(out)


def normalize_digits(text: str) -> str:
    """Map Arabic-Indic and Persian digits to ASCII digits."""
    return text.translate(ARABIC_INDIC_DIGITS)


def has_bidi_control(text: str) -> bool:
    return any(ord(ch) in BIDI_CONTROLS for ch in text)
