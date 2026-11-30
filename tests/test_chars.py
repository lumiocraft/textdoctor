import unittest

from textdoctor.chars import clean, find_hits, has_bidi_control, normalize_digits, summarize


class CharsTest(unittest.TestCase):
    def test_finds_zero_width_and_bidi(self):
        text = "hello\u200bworld\u202e!"
        hits = find_hits(text)
        self.assertEqual([hit.codepoint for hit in hits], [0x200B, 0x202E])
        self.assertEqual(hits[0].column, 6)
        self.assertTrue(has_bidi_control(text))

    def test_counts_by_character(self):
        hits = find_hits("a\u200bb\u200bc\u200f")
        summary = summarize(hits)
        self.assertEqual(len(summary), 2)
        self.assertEqual(summary[0]["count"], 2)
        self.assertEqual(summary[1]["codepoint"], "U+200F")

    def test_clean_replaces_odd_spaces(self):
        self.assertEqual(clean("a\u00a0b\u200bc"), "a bc")

    def test_clean_keeps_leading_bom_when_asked(self):
        self.assertEqual(clean("\ufeffname", keep_bom=True), "\ufeffname")
        self.assertEqual(clean("\ufeffname"), "name")
        self.assertEqual(clean("mid\ufefffile"), "midfile")

    def test_tatweel(self):
        self.assertEqual(clean("مـرحبا", strip_tatweel=True), "مرحبا")
        self.assertEqual(clean("مـرحبا"), "مـرحبا")

    def test_digits(self):
        self.assertEqual(normalize_digits("٢٠٢٦"), "2026")
        self.assertEqual(normalize_digits("۱۴۰۵"), "1405")


if __name__ == "__main__":
    unittest.main()
