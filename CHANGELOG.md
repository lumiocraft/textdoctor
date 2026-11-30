# Changelog

## 0.1.0 - 2026-11-30

First release.

- Detect the encoding of a text or CSV file: BOMs, UTF-8, and the single-byte code pages Windows-1256, Windows-1252 and Windows-1251.
- Repair mojibake produced by decoding UTF-8 bytes with a single-byte code page, including Arabic, Cyrillic, CJK and accented Latin text.
- Find zero-width characters, bidi controls, odd spaces and tatweel.
- Detect the CSV delimiter and report ragged rows.
- `--fix` writes a clean UTF-8 copy, with `--excel` for a BOM Excel understands.
- `--check` and `--json` for CI.
