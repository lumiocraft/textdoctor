"""Delimiter detection and a quick structural check for CSV files.

Excel in most of the world writes semicolons, some tools write tabs, and a
"CSV" that uses commas inside unquoted text is not a CSV at all. Knowing the
real delimiter before parsing is the difference between 7 columns and 1.
"""

from __future__ import annotations

import csv
import io
from dataclasses import dataclass, field

CANDIDATES = (",", ";", "\t", "|")


@dataclass
class CsvInfo:
    delimiter: str
    rows: int
    columns: int
    ragged_rows: list = field(default_factory=list)
    header: list = field(default_factory=list)

    @property
    def delimiter_name(self) -> str:
        return {"\t": "tab", "|": "pipe"}.get(self.delimiter, repr(self.delimiter))


def _count_outside_quotes(line: str, delimiter: str) -> int:
    count = 0
    in_quotes = False
    for ch in line:
        if ch == '"':
            in_quotes = not in_quotes
        elif ch == delimiter and not in_quotes:
            count += 1
    return count


def sniff_delimiter(text: str, sample_lines: int = 60):
    """Return ``(delimiter, confidence)`` or ``(None, 0.0)`` for single-column data."""
    lines = [line for line in text.splitlines()[:sample_lines] if line.strip()]
    if len(lines) < 2:
        return None, 0.0

    best = (None, 0.0, 0)
    for delimiter in CANDIDATES:
        counts = [_count_outside_quotes(line, delimiter) for line in lines]
        non_zero = [c for c in counts if c > 0]
        if not non_zero:
            continue
        typical = max(set(non_zero), key=non_zero.count)
        agreement = non_zero.count(typical) / len(lines)
        if typical >= 1 and agreement > best[1]:
            best = (delimiter, agreement, typical)
    if best[0] is None or best[1] < 0.6:
        return None, 0.0
    return best[0], best[1]


def analyze(text: str, delimiter: str) -> CsvInfo:
    reader = csv.reader(io.StringIO(text), delimiter=delimiter)
    rows = list(reader)
    if not rows:
        return CsvInfo(delimiter=delimiter, rows=0, columns=0)
    widths = [len(row) for row in rows]
    columns = max(set(widths), key=widths.count)
    ragged = [index + 1 for index, width in enumerate(widths) if width != columns]
    return CsvInfo(
        delimiter=delimiter,
        rows=len(rows),
        columns=columns,
        ragged_rows=ragged,
        header=rows[0][:columns],
    )


def looks_like_csv(path_name: str, text: str):
    """Return CsvInfo when the file is plausibly a delimited table, else None."""
    lower = path_name.lower()
    if not lower.endswith((".csv", ".tsv", ".txt", ".dat")):
        return None
    delimiter, confidence = sniff_delimiter(text)
    if delimiter is None:
        return None
    info = analyze(text, delimiter)
    explicit_table = lower.endswith((".csv", ".tsv"))
    minimum_columns = 2 if explicit_table else 3
    if info.columns < minimum_columns or info.rows < 2:
        return None
    if _looks_like_prose(text, delimiter):
        return None
    return info


def _looks_like_prose(text: str, delimiter: str) -> bool:
    """Prose split on commas looks like a two-column table; long fields do not."""
    fields = []
    for line in text.splitlines()[:60]:
        if not line.strip():
            continue
        fields.extend(part.strip() for part in line.split(delimiter))
    if not fields:
        return False
    long_fields = sum(1 for field in fields if len(field) > 60)
    return long_fields / len(fields) > 0.5
