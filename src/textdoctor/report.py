"""Turn the findings for one file into a report object and readable text."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class FileReport:
    path: str
    size: int = 0
    encoding: str = ""
    encoding_reason: str = ""
    bom: str = ""
    mojibake_fixed: bool = False
    mojibake_codepage: str = ""
    mojibake_before: int = 0
    invisible: list = field(default_factory=list)
    invisible_total: int = 0
    bidi_controls: int = 0
    digits_normalized: int = 0
    csv: dict = field(default_factory=dict)
    problems: list = field(default_factory=list)
    wrote: str = ""
    error: str = ""

    def as_dict(self) -> dict:
        return {
            "path": self.path,
            "size": self.size,
            "encoding": self.encoding,
            "encoding_reason": self.encoding_reason,
            "bom": self.bom,
            "mojibake": {
                "fixed": self.mojibake_fixed,
                "wrong_codepage": self.mojibake_codepage,
                "sequences_before": self.mojibake_before,
            },
            "invisible": {
                "total": self.invisible_total,
                "bidi_controls": self.bidi_controls,
                "by_character": self.invisible,
            },
            "digits_normalized": self.digits_normalized,
            "csv": self.csv,
            "problems": self.problems,
            "wrote": self.wrote,
            "error": self.error,
        }


def plural(count: int, singular: str, plural_form: str = "") -> str:
    word = singular if count == 1 else (plural_form or singular + "s")
    return "%d %s" % (count, word)


def _human_size(size: int) -> str:
    if size < 1024:
        return "%d bytes" % size
    if size < 1024 * 1024:
        return "%.1f KB" % (size / 1024)
    return "%.1f MB" % (size / (1024 * 1024))


def render(report: FileReport, examples: int = 3) -> str:
    lines = []
    if report.error:
        return "%s\n  error         %s" % (report.path, report.error)

    lines.append(report.path)
    lines.append("  size          %s" % _human_size(report.size))

    encoding = report.encoding
    if report.bom:
        encoding += " (%s)" % report.bom
    lines.append("  encoding      %s" % encoding)
    if report.encoding_reason:
        lines.append("  why           %s" % report.encoding_reason)

    if report.mojibake_fixed:
        lines.append(
            "  mojibake      repaired (%s was used by mistake)" % report.mojibake_codepage
        )
    else:
        lines.append("  mojibake      none")

    if report.invisible_total:
        parts = []
        for entry in report.invisible[:examples]:
            parts.append("%d× %s %s" % (entry["count"], entry["name"], entry["codepoint"]))
        extra = len(report.invisible) - len(parts)
        if extra > 0:
            parts.append("%d more kind(s)" % extra)
        lines.append("  invisible     %s: %s" % (plural(report.invisible_total, "character"), ", ".join(parts)))
    else:
        lines.append("  invisible     none")

    if report.csv:
        csv_line = "delimiter %s · %s rows × %s columns" % (
            report.csv.get("delimiter_name", "?"),
            report.csv.get("rows", 0),
            report.csv.get("columns", 0),
        )
        ragged = report.csv.get("ragged_rows") or []
        if ragged:
            csv_line += " · %s (%s)" % (
                plural(len(ragged), "ragged row"),
                ", ".join(str(row) for row in ragged[:5]),
            )
        lines.append("  csv           %s" % csv_line)

    if report.problems:
        lines.append("  verdict       %s" % plural(len(report.problems), "problem"))
        for problem in report.problems:
            lines.append("                - %s" % problem)
    else:
        lines.append("  verdict       clean")

    if report.wrote:
        lines.append("  wrote         %s" % report.wrote)
    return "\n".join(lines)
