import unittest

from textdoctor.mojibake import fix, score


def decode_wrong(original: str, codepage: str) -> str:
    """Simulate UTF-8 bytes being read with a single-byte code page."""
    out = []
    for byte in original.encode("utf-8"):
        try:
            out.append(bytes([byte]).decode(codepage))
        except UnicodeDecodeError:
            out.append(chr(byte))
    return "".join(out)


class MojibakeTest(unittest.TestCase):
    def test_arabic_through_cp1252(self):
        broken = decode_wrong("أحمد", "cp1252")
        self.assertNotEqual(broken, "أحمد")
        repaired, codepage = fix(broken)
        self.assertEqual(repaired, "أحمد")
        self.assertEqual(codepage, "cp1252")

    def test_arabic_through_cp1256(self):
        broken = decode_wrong("مشروع تخرج", "cp1256")
        repaired, codepage = fix(broken)
        self.assertEqual(repaired, "مشروع تخرج")
        self.assertEqual(codepage, "cp1256")

    def test_french_through_cp1252(self):
        repaired, codepage = fix(decode_wrong("café", "cp1252"))
        self.assertEqual(repaired, "café")
        self.assertEqual(codepage, "cp1252")

    def test_japanese_through_cp1252(self):
        repaired, _ = fix(decode_wrong("日本語", "cp1252"))
        self.assertEqual(repaired, "日本語")

    def test_dash_and_quotes(self):
        original = "naïve — “quoted”"
        repaired, _ = fix(decode_wrong(original, "cp1252"))
        self.assertEqual(repaired, original)

    def test_clean_text_is_left_alone(self):
        for text in ["café au lait", "Grüße", "«café» 10€", "مرحبا بالعالم", "plain ascii"]:
            self.assertEqual(fix(text), (text, None), text)
            self.assertEqual(score(text), 0, text)


if __name__ == "__main__":
    unittest.main()
