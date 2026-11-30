"""Work out which encoding a file is really in, then decode it.

There is no reliable way to detect an encoding in general, so this module keeps
the question narrow: is this file UTF-8, UTF-16, or a single-byte code page
(Windows-1256, Windows-1252, Windows-1251)? It picks the decode that produces
the most plausible text and says why, and the CLI always lets you override it.
"""

from __future__ import annotations

from dataclasses import dataclass

BOMS = (
    (b"\xff\xfe\x00\x00", "utf-32-le", "UTF-32 LE byte order mark"),
    (b"\x00\x00\xfe\xff", "utf-32-be", "UTF-32 BE byte order mark"),
    (b"\xef\xbb\xbf", "utf-8-sig", "UTF-8 byte order mark"),
    (b"\xff\xfe", "utf-16-le", "UTF-16 LE byte order mark"),
    (b"\xfe\xff", "utf-16-be", "UTF-16 BE byte order mark"),
)

SINGLE_BYTE_CANDIDATES = ("cp1256", "cp1252", "cp1251", "iso-8859-1")

SCRIPT_BONUS = (
    (0x0600, 0x06FF, 3.0),  # Arabic
    (0x0750, 0x077F, 3.0),  # Arabic supplement
    (0x0590, 0x05FF, 3.0),  # Hebrew
    (0x0400, 0x04FF, 3.0),  # Cyrillic
    (0x0370, 0x03FF, 2.5),  # Greek
    (0x0900, 0x0DFF, 3.0),  # Indic
    (0x2E80, 0x9FFF, 3.0),  # CJK
    (0x3040, 0x30FF, 3.0),  # Kana
    (0xAC00, 0xD7AF, 3.0),  # Hangul
)


@dataclass
class Decoded:
    text: str
    encoding: str
    bom: str = ""
    reason: str = ""
    replacement_count: int = 0


def _is_latin_letter(ch: str) -> bool:
    return ch.isalpha() and ord(ch) < 0x250


def _is_foreign_letter(ch: str) -> bool:
    if not ch.isalpha():
        return False
    code = ord(ch)
    return (
        0x0370 <= code <= 0x04FF  # Greek, Cyrillic
        or 0x0590 <= code <= 0x06FF  # Hebrew, Arabic
        or 0x0900 <= code <= 0x0DFF  # Indic
        or 0x2E80 <= code <= 0x9FFF  # CJK
        or 0xAC00 <= code <= 0xD7AF  # Hangul
    )


def _mixed_word_penalty(text: str) -> float:
    """A word that mixes Latin and another script is usually a wrong decode."""
    penalty = 0.0
    for word in text.split():
        has_latin = any(_is_latin_letter(ch) for ch in word)
        has_foreign = any(_is_foreign_letter(ch) for ch in word)
        if has_latin and has_foreign:
            penalty += 4.0
    return penalty


def _plausibility(text: str) -> float:
    score = 0.0
    for ch in text:
        code = ord(ch)
        if code < 0x80:
            if ch.isalpha() or ch in " \t\r\n.,;:!?-_/()[]\"'0123456789":
                score += 0.05
            continue
        if 0x80 <= code <= 0x9F:
            score -= 4.0  # C1 control: the classic sign of a wrong decode
            continue
        bonus = 0.0
        for low, high, weight in SCRIPT_BONUS:
            if low <= code <= high:
                bonus = weight
                break
        if bonus:
            score += bonus
        elif ch.isalpha():
            score += 0.2  # accented Latin letters are plausible but weak evidence
        elif ch in "\u2013\u2014\u2018\u2019\u201c\u201d\u2026\u20ac\u00a0":
            score += 0.05
    return score - _mixed_word_penalty(text)


def _script_summary(text: str) -> str:
    counts = {
        "Arabic": sum(1 for ch in text if 0x0600 <= ord(ch) <= 0x06FF),
        "Cyrillic": sum(1 for ch in text if 0x0400 <= ord(ch) <= 0x04FF),
        "Hebrew": sum(1 for ch in text if 0x0590 <= ord(ch) <= 0x05FF),
        "CJK": sum(1 for ch in text if 0x2E80 <= ord(ch) <= 0x9FFF),
    }
    parts = ["%s letters" % name for name, count in counts.items() if count]
    return ", ".join(parts)


def decode(data: bytes, forced: str = "") -> Decoded:
    """Decode ``data`` and report which encoding was used and why."""
    if forced:
        text = data.decode(forced, errors="replace")
        return Decoded(
            text=text,
            encoding=forced,
            reason="forced with --encoding",
            replacement_count=text.count("\ufffd"),
        )

    for bom, encoding, description in BOMS:
        if data.startswith(bom):
            text = data.decode(encoding, errors="replace").lstrip("\ufeff")
            return Decoded(
                text=text,
                encoding=encoding,
                bom=description,
                reason=description,
                replacement_count=text.count("\ufffd"),
            )

    try:
        text = data.decode("utf-8")
        return Decoded(text=text, encoding="utf-8", reason="valid UTF-8, no byte order mark")
    except UnicodeDecodeError:
        pass

    scores = []
    for encoding in SINGLE_BYTE_CANDIDATES:
        text = data.decode(encoding, errors="replace")
        scores.append((_plausibility(text), encoding, text))

    # Windows-1252 is the default guess. A code page that only produces
    # plausible-looking text because every byte became a letter from another
    # script (Windows-1251 turning "café" into Cyrillic) has to win by a clear
    # margin before we believe it.
    baseline = next(entry for entry in scores if entry[1] == "cp1252")
    best = baseline
    for entry in scores:
        if entry[1] == "cp1252":
            continue
        if entry[0] > baseline[0] * 1.5 and entry[0] > baseline[0] + 5:
            if entry[0] > best[0]:
                best = entry

    score, encoding, text = best
    scripts = _script_summary(text)
    controls = sum(1 for ch in text if 0x80 <= ord(ch) <= 0x9F)
    reason = "decoded as %s (best plausibility, %s)" % (encoding, "%.1f" % score)
    if scripts:
        reason += "; %s" % scripts
    if controls:
        reason += "; %d control characters remain" % controls
    return Decoded(
        text=text,
        encoding=encoding,
        reason=reason,
        replacement_count=text.count("\ufffd"),
    )
