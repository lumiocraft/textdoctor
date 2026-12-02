# textdoctor

<p align="center">
  <a href="https://github.com/lumiocraft/textdoctor/actions/workflows/ci.yml"><img src="https://github.com/lumiocraft/textdoctor/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <a href="LICENSE"><img src="https://img.shields.io/github/license/lumiocraft/textdoctor?color=555555" alt="License"></a>
  <a href="https://github.com/lumiocraft/textdoctor/releases/latest"><img src="https://img.shields.io/github/v/release/lumiocraft/textdoctor?color=555555" alt="Release"></a>
</p>

Find out why a text or CSV file looks wrong, then fix it.

One command tells you which encoding a file is really in, whether its text was decoded with the wrong code page, which invisible characters are hiding in it, and whether the "CSV" is actually a table. Add `--fix` and it writes a clean UTF-8 copy.

```console
$ textdoctor examples/students-mojibake.csv --check
textdoctor 0.1.0

examples/students-mojibake.csv
  size          315 bytes
  encoding      utf-8
  why           valid UTF-8, no byte order mark
  mojibake      repaired (cp1252 was used by mistake)
  invisible     1 character: 1× tatweel (kashida) U+0640
  csv           delimiter ';' · 5 rows × 3 columns · 1 ragged row (4)
  verdict       3 problems
                - text was decoded with the wrong code page (cp1252); repaired
                - 1 invisible or look-alike space character
                - 1 row with a different number of columns than the rest
```

## What it looks like

Each image is a rendered card of the tool's real output, produced by running it on the files in `examples/`. Nothing is edited.

Invisible and reordering characters:

![textdoctor on hidden-chars.txt](docs/images/hidden-chars.png)

A CSV saved as cp1256:

![textdoctor on students-cp1256.csv](docs/images/cp1256-csv.png)

A CSV that was decoded with the wrong code page and repaired:

![textdoctor on students-mojibake.csv](docs/images/mojibake-csv.png)

## The problems it is built for

- **Mojibake.** UTF-8 bytes read as Windows-1252 or Windows-1256: `أحمد` becomes `Ø£ØÙ…Ø¯`, `café` becomes `cafÃ©`. The data is still there, just interpreted with the wrong table.
- **Excel and Arabic (or Greek, or Hebrew) text.** A file saved as Windows-1256 opens as `????` or as Latin gibberish somewhere else. A file saved as UTF-8 without a BOM opens as gibberish in Excel.
- **Semicolon CSVs.** Excel in most locales writes `;`. Code that assumes `,` reads one column instead of seven and nobody notices until the import is wrong.
- **Ragged rows.** A row with a different number of columns than the rest silently shifts every column after it.
- **Invisible characters.** Zero-width spaces, bidi controls, non-breaking spaces and tatweel padding break string equality, search, and the visual order of right-to-left text. Bidi controls are also how "trojan source" hides code that reads one way to a person and another way to a compiler.

## Install

No dependencies, Python 3.9 or newer.

```console
$ pip install git+https://github.com/lumiocraft/textdoctor.git
```

Or run it from a checkout:

```console
$ PYTHONPATH=src python3 -m textdoctor --help
```

## Usage

```console
textdoctor FILE [FILE ...] [--check] [--json] [--fix] [--excel] [--in-place]
                         [--out PATH] [--encoding NAME] [--digits]
                         [--strip-tatweel] [--no-mojibake] [--examples N] [--quiet]
```

| Flag | What it does |
| --- | --- |
| `--check` | Exit 1 when a file has problems. Use it in CI. |
| `--json` | Print the same findings as JSON, one object per file. |
| `--fix` | Write a repaired copy next to the input (`name.fixed.ext`). |
| `--in-place` | With `--fix`, overwrite the input instead. |
| `--out PATH` | With `--fix` and one input, write to this path. |
| `--excel` | With `--fix`, write UTF-8 with a BOM so Excel opens it correctly. |
| `--encoding NAME` | Force the input encoding instead of detecting it. |
| `--digits` | Convert Arabic-Indic (`٢٠٢٦`) and Persian (`۱۴۰۵`) digits to `0-9`. |
| `--strip-tatweel` | Remove kashida padding (`مـرحبا` becomes `مرحبا`). |
| `--no-mojibake` | Report the file without attempting a repair. |
| `--quiet` | Only print files that have problems. |

Exit codes: `0` clean, `1` problems found with `--check`, `2` a file could not be read.

### Repair a file for Excel

```console
$ textdoctor data/students.csv --fix --excel --digits
...
  wrote         data/students.fixed.csv
```

The output is UTF-8 with a BOM, Arabic-Indic digits become ASCII digits, invisible characters are removed, and mojibake is repaired. The original file is untouched.

### Gate a repository in CI

```yaml
- name: Check data files
  run: textdoctor data/*.csv --check
```

### Look at the findings as JSON

```console
$ textdoctor examples/hidden-chars.txt --json
[
  {
    "path": "examples/hidden-chars.txt",
    "size": 164,
    "encoding": "utf-8",
    "encoding_reason": "valid UTF-8, no byte order mark",
    "bom": "",
    "mojibake": {
      "fixed": false,
      "wrong_codepage": "",
      "sequences_before": 0
    },
    "invisible": {
      "total": 3,
      "bidi_controls": 1,
      "by_character": [
        { "name": "zero width space", "codepoint": "U+200B", "count": 1, "first_line": 2, "first_column": 35 },
        { "name": "right-to-left override", "codepoint": "U+202E", "count": 1, "first_line": 3, "first_column": 46 },
        { "name": "non-breaking space", "codepoint": "U+00A0", "count": 1, "first_line": 4, "first_column": 26 }
      ]
    },
    "digits_normalized": 0,
    "csv": {},
    "problems": [
      "1 bidirectional control character: they can reorder how the text displays",
      "2 invisible or look-alike space characters"
    ],
    "wrote": "",
    "error": ""
  }
]
```

## How it decides

**Encoding.** Byte order marks are trusted first. Then the file is tried as strict UTF-8. If that fails, the single-byte code pages Windows-1256, Windows-1252 and Windows-1251 are scored by how plausible the decoded text looks: letters from real scripts count in favour, C1 control characters count heavily against, and a word that mixes Latin letters with Cyrillic or Arabic ones counts against. Windows-1252 is the default guess and a code page that turns Latin text into fake Cyrillic has to win by a clear margin.

**Mojibake.** A wrong decode leaves a fingerprint: `Ã©`, `Â£`, `Ø£`, `ط£`, or a Latin-1 symbol glued to a letter from another script. The repair re-encodes with the code page that was wrongly used and decodes the result as UTF-8, and it is only accepted when the result scores cleaner than the input. Ordinary accented text (`café`, `Grüße`, `«café» 10€`) scores zero and is left alone.

**CSV.** Candidate delimiters (`,` `;` tab `|`) are counted outside quotes across the first lines. A file counts as a table when one delimiter appears a consistent number of times per line. Prose split on commas, and files with fewer than three columns that are not named `.csv`/`.tsv`, are left alone.

## Limits

- Encoding detection is a guess. It is reliable on files long enough to contain a paragraph, and it can be wrong on a single word or on text that is mostly numbers. When you know the encoding, pass `--encoding`.
- Mojibake repair only reverses a wrong decode. If the wrong code page could not represent the original characters and wrote `?` instead, those bytes are gone and no tool can bring them back.
- `--fix` cleans text, not structure. It will not reorder columns, repair a broken quote, or merge a ragged row.
- Bidi controls are removed by `--fix`. If you intentionally ship them (some RTL layouts do), check the report first.

## Tests

```console
$ PYTHONPATH=src python3 -m unittest discover -s tests
```

32 tests, standard library only: mojibake round trips through Windows-1252 and Windows-1256, encoding detection with and without BOMs, delimiter detection, ragged rows, invisible characters, and the CLI end to end including exit codes.

## License

MIT. See [LICENSE](LICENSE).

---

Made by Lumiocraft - https://github.com/lumiocraft
