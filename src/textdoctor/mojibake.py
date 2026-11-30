"""Repair text that was decoded with the wrong code page.

Mojibake happens when UTF-8 bytes are read as a single-byte encoding such as
Windows-1252 or Windows-1256: "أحمد" turns into "Ø£ØÙ…Ø¯" and "café" turns
into "cafÃ©". The bytes are still there, just interpreted with the wrong table,
so the repair is to re-encode with the code page that was wrongly used and
decode the result as UTF-8.

The score below looks for the fingerprint of a wrong decode: two "suspect"
characters glued together (Â£, Ã©, â€, ط£) or a suspect character glued to a
letter from another script. Ordinary accented text such as "café" or "Grüße"
scores zero, because the accent sits next to an ASCII letter.
"""

from __future__ import annotations

REPLACEMENT = "\ufffd"

# Code pages that are usually the culprit, in the order we try them.
CANDIDATE_CODEPAGES = ("cp1252", "cp1256", "cp1251", "iso-8859-1")

# Typographic characters produced when bytes 0x80-0x9F are decoded as cp1252.
TYPOGRAPHIC = frozenset("–—‘’“”…€™‚„†‡ˆ‰Š‹ŒŽ˜š›œžŸ")

# Characters that are a strong tell on their own: they are the Latin-1 reading
# of a UTF-8 lead byte. Legit German "Grüße" has two accented letters side by
# side, but neither of them is one of these.
STRONG_MARKERS = frozenset("ÃÂØÙâæïðþ")


def _is_suspect(code: int) -> bool:
    """Bytes 0x80-0xFF, Latin Extended-A and their typographic aliases."""
    if 0x80 <= code <= 0x17F:
        return True
    return chr(code) in TYPOGRAPHIC


def _is_foreign_letter(ch: str) -> bool:
    """A letter outside the Latin scripts: Arabic, Cyrillic, Hebrew, CJK, Greek."""
    if not ch.isalpha():
        return False
    code = ord(ch)
    return (
        0x0370 <= code <= 0x03FF  # Greek
        or 0x0400 <= code <= 0x04FF  # Cyrillic
        or 0x0590 <= code <= 0x05FF  # Hebrew
        or 0x0600 <= code <= 0x06FF  # Arabic
        or 0x0900 <= code <= 0x0DFF  # Indic
        or 0x0E00 <= code <= 0x0EFF  # Thai
        or 0x1100 <= code <= 0x11FF  # Hangul Jamo
        or 0x2E80 <= code <= 0x9FFF  # CJK
        or 0xAC00 <= code <= 0xD7AF  # Hangul
        or 0xF900 <= code <= 0xFAFF  # CJK compatibility
        or 0x3040 <= code <= 0x30FF  # Hiragana, Katakana
    )


def score(text: str) -> int:
    """How much the text looks like the result of a wrong decode. Lower is better."""
    total = 0
    previous = None
    for ch in text:
        code = ord(ch)
        if code == 0xFEFF:
            total += 1
        elif 0x00 <= code <= 0x1F and ch not in "\t\n\r":
            total += 3  # C0 controls never belong in text
        elif 0x7F <= code <= 0x9F:
            total += 3  # C1 controls are almost always a wrong decode
        if previous is not None:
            prev_code = ord(previous)
            if _is_suspect(code) and _is_suspect(prev_code):
                if ch in STRONG_MARKERS or previous in STRONG_MARKERS:
                    total += 1
            elif (_is_suspect(code) and _is_foreign_letter(previous)) or (
                _is_suspect(prev_code) and _is_foreign_letter(ch)
            ):
                total += 2
        previous = ch
    total += 5 * text.count(REPLACEMENT)
    return total


def _encode_loose(text: str, codepage: str):
    """Encode to bytes, keeping undefined code page slots as their byte value.

    Windows-1252 leaves five byte values undefined, so a strict encode fails on
    text that came from those bytes. For any character below U+0100 the raw
    byte value is a safe fallback.
    """
    out = bytearray()
    for ch in text:
        try:
            out += ch.encode(codepage)
            continue
        except UnicodeEncodeError:
            pass
        code = ord(ch)
        if code < 256:
            out.append(code)
            continue
        return None
    return bytes(out)


def fix(text: str, passes: int = 2):
    """Return ``(repaired_text, codepage_or_None)``.

    ``codepage`` is the encoding that was wrongly used, or None when the text
    was left alone. Two passes catch a file that was exported, reopened and
    exported again.
    """
    current = text
    used = None
    for _ in range(max(1, passes)):
        baseline = score(current)
        if baseline == 0:
            break
        best_text = current
        best_score = baseline
        best_codepage = None
        for codepage in CANDIDATE_CODEPAGES:
            raw = _encode_loose(current, codepage)
            if raw is None:
                continue
            try:
                candidate = raw.decode("utf-8")
            except UnicodeDecodeError:
                continue
            if REPLACEMENT in candidate or "\x00" in candidate:
                continue
            candidate_score = score(candidate)
            if candidate_score < best_score:
                best_text, best_score, best_codepage = candidate, candidate_score, codepage
        if best_codepage is None:
            break
        current = best_text
        used = best_codepage
    return current, used


def looks_broken(text: str) -> bool:
    return score(text) > 0
