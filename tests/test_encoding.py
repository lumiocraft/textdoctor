import unittest

from textdoctor.encoding import decode


class EncodingTest(unittest.TestCase):
    def test_utf8_plain(self):
        result = decode("hello".encode("utf-8"))
        self.assertEqual(result.encoding, "utf-8")
        self.assertEqual(result.text, "hello")

    def test_utf8_with_bom(self):
        result = decode("\ufeffhello".encode("utf-8"))
        self.assertEqual(result.encoding, "utf-8-sig")
        self.assertIn("byte order mark", result.bom)
        self.assertEqual(result.text, "hello")

    def test_utf16_with_bom(self):
        result = decode("hello".encode("utf-16"))
        self.assertEqual(result.encoding, "utf-16-le")
        self.assertEqual(result.text, "hello")

    def test_cp1256_arabic(self):
        result = decode("الاسم;العمر\nأحمد;20\n".encode("cp1256"))
        self.assertEqual(result.encoding, "cp1256")
        self.assertIn("أحمد", result.text)

    def test_cp1252_accented(self):
        result = decode("café;naïve;10€\n".encode("cp1252"))
        self.assertEqual(result.encoding, "cp1252")
        self.assertIn("café", result.text)

    def test_forced_encoding(self):
        result = decode("café".encode("cp1252"), forced="cp1252")
        self.assertEqual(result.encoding, "cp1252")
        self.assertEqual(result.text, "café")


if __name__ == "__main__":
    unittest.main()
