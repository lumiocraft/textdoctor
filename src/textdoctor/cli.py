"""Command line entry point for textdoctor."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .chars import BIDI_CONTROLS, clean, find_hits, normalize_digits, summarize
from .csvsniff import looks_like_csv
from .encoding import decode
from .mojibake import fix as fix_mojibake
from .mojibake import score as mojibake_score
from .report import FileReport, plural, render


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="textdoctor",
        description="Find out why a text or CSV file looks wrong, then fix it.",
        epilog="Exit codes: 0 clean, 1 problems found (with --check), 2 could not read a file.",
    )
    parser.add_argument("files", nargs="+", help="files to inspect")
    parser.add_argument("--version", action="version", version="textdoctor " + __version__)
    parser.add_argument("--json", action="store_true", help="print a machine-readable report")
    parser.add_argument("--check", action="store_true", help="exit 1 when a file has problems (for CI)")
    parser.add_argument("--fix", action="store_true", help="write a repaired copy of each file")
    parser.add_argument("--in-place", action="store_true", help="with --fix, overwrite the input file")
    parser.add_argument("--out", metavar="PATH", help="with --fix and one input file, write here")
    parser.add_argument("--excel", action="store_true", help="with --fix, write UTF-8 with a BOM so Excel opens it correctly")
    parser.add_argument("--encoding", metavar="NAME", help="force the input encoding instead of detecting it")
    parser.add_argument("--no-mojibake", action="store_true", help="do not attempt to repair a wrong code page")
    parser.add_argument("--digits", action="store_true", help="convert Arabic-Indic digits to 0-9")
    parser.add_argument("--strip-tatweel", action="store_true", help="remove tatweel (kashida) padding")
    parser.add_argument("--examples", type=int, default=3, help="how many invisible characters to list per file (default 3)")
    parser.add_argument("--quiet", action="store_true", help="only print files that have problems")
    return parser


def inspect_file(path: Path, args) -> FileReport:
    report = FileReport(path=str(path))
    try:
        data = path.read_bytes()
    except OSError as error:
        report.error = str(error)
        return report

    report.size = len(data)
    decoded = decode(data, forced=args.encoding or "")
    report.encoding = decoded.encoding
    report.encoding_reason = decoded.reason
    report.bom = decoded.bom
    text = decoded.text

    if decoded.replacement_count:
        report.problems.append(
            "%s could not be decoded and became U+FFFD" % plural(decoded.replacement_count, "character")
        )
    if decoded.encoding not in ("utf-8", "utf-8-sig"):
        report.problems.append("file is %s, not UTF-8" % decoded.encoding)

    if not args.no_mojibake:
        before = mojibake_score(text)
        repaired, codepage = fix_mojibake(text)
        if codepage:
            text = repaired
            report.mojibake_fixed = True
            report.mojibake_codepage = codepage
            report.mojibake_before = before
            report.problems.append("text was decoded with the wrong code page (%s); repaired" % codepage)

    hits = find_hits(text)
    if hits:
        report.invisible = summarize(hits)
        report.invisible_total = len(hits)
        report.bidi_controls = sum(1 for hit in hits if hit.codepoint in BIDI_CONTROLS)
        if report.bidi_controls:
            report.problems.append(
                "%s: they can reorder how the text displays"
                % plural(report.bidi_controls, "bidirectional control character")
            )
        other = report.invisible_total - report.bidi_controls
        if other:
            report.problems.append(plural(other, "invisible or look-alike space character"))

    if args.digits:
        converted = normalize_digits(text)
        report.digits_normalized = sum(1 for a, b in zip(text, converted) if a != b)
        text = converted

    csv_info = looks_like_csv(path.name, text)
    if csv_info is not None:
        report.csv = {
            "delimiter": csv_info.delimiter,
            "delimiter_name": csv_info.delimiter_name,
            "rows": csv_info.rows,
            "columns": csv_info.columns,
            "ragged_rows": csv_info.ragged_rows,
            "header": csv_info.header,
        }
        if csv_info.ragged_rows:
            report.problems.append(
                "%s with a different number of columns than the rest"
                % plural(len(csv_info.ragged_rows), "row")
            )

    if args.fix:
        repaired_text = clean(text, strip_tatweel=args.strip_tatweel)
        if args.excel:
            repaired_text = "\ufeff" + repaired_text.lstrip("\ufeff")
        changed = repaired_text != decoded.text or report.mojibake_fixed
        if args.out and len(args.files) > 1:
            report.problems.append("--out needs exactly one input file")
        elif changed:
            target = Path(args.out) if args.out else (
                path if args.in_place else path.with_name(path.stem + ".fixed" + path.suffix)
            )
            try:
                target.write_text(repaired_text, encoding="utf-8", newline="")
                report.wrote = str(target)
            except OSError as error:
                report.problems.append("could not write %s: %s" % (target, error))
    return report


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    reports = [inspect_file(Path(name), args) for name in args.files]

    if args.json:
        print(json.dumps([report.as_dict() for report in reports], ensure_ascii=False, indent=2))
    else:
        print("textdoctor " + __version__)
        print("")
        for report in reports:
            if args.quiet and not report.problems and not report.error:
                continue
            print(render(report, examples=args.examples))
            print("")

    if any(report.error for report in reports):
        return 2
    if args.check and any(report.problems for report in reports):
        return 1
    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
