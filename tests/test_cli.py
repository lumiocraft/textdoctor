import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from textdoctor.cli import main


def broken_arabic_csv() -> bytes:
    """Arabic CSV that was saved as UTF-8 but reopened as Windows-1252."""
    text = "الاسم;العمر\nأحمد;٢٠\nمنى;٢٢\n"
    return text.encode("utf-8").decode("cp1252", errors="replace").encode("utf-8")


class CliTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def run_cli(self, *args):
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            code = main(list(args))
        return code, buffer.getvalue()

    def test_clean_file_exits_zero(self):
        path = self.dir / "clean.csv"
        path.write_text("name,age\nahmed,20\n", encoding="utf-8")
        code, output = self.run_cli(str(path), "--check")
        self.assertEqual(code, 0)
        self.assertIn("clean", output)

    def test_mojibake_file_is_reported_and_repaired(self):
        path = self.dir / "messy.csv"
        path.write_bytes(broken_arabic_csv())
        code, output = self.run_cli(str(path), "--check")
        self.assertEqual(code, 1)
        self.assertIn("mojibake", output)

        code, _ = self.run_cli(str(path), "--fix")
        self.assertEqual(code, 0)
        fixed = path.with_name("messy.fixed.csv")
        self.assertTrue(fixed.exists())
        self.assertIn("أحمد", fixed.read_text(encoding="utf-8"))

    def test_fix_with_excel_adds_bom(self):
        path = self.dir / "messy.csv"
        path.write_bytes(broken_arabic_csv())
        self.run_cli(str(path), "--fix", "--excel")
        fixed = path.with_name("messy.fixed.csv").read_bytes()
        self.assertTrue(fixed.startswith(b"\xef\xbb\xbf"))

    def test_invisible_characters_are_flagged(self):
        path = self.dir / "hidden.txt"
        path.write_text("hello\u200bworld\u202e", encoding="utf-8")
        code, output = self.run_cli(str(path), "--check")
        self.assertEqual(code, 1)
        self.assertIn("bidirectional", output)

    def test_json_output_shape(self):
        path = self.dir / "messy.csv"
        path.write_bytes(broken_arabic_csv())
        code, output = self.run_cli(str(path), "--json")
        self.assertEqual(code, 0)
        report = json.loads(output)[0]
        self.assertTrue(report["mojibake"]["fixed"])
        self.assertEqual(report["csv"]["delimiter"], ";")
        self.assertTrue(report["problems"])

    def test_json_output_is_serializable_with_invisible_characters(self):
        path = self.dir / "hidden.txt"
        path.write_text("a\u200bb\u202e", encoding="utf-8")
        code, output = self.run_cli(str(path), "--json")
        self.assertEqual(code, 0)
        report = json.loads(output)[0]
        self.assertEqual(report["invisible"]["total"], 2)
        self.assertEqual(report["invisible"]["by_character"][0]["first_column"], 2)

    def test_missing_file_exits_two(self):
        code, output = self.run_cli(str(self.dir / "nope.txt"))
        self.assertEqual(code, 2)
        self.assertIn("error", output)

    def test_digits_flag(self):
        path = self.dir / "digits.txt"
        path.write_text("٢٠٢٦", encoding="utf-8")
        self.run_cli(str(path), "--fix", "--digits")
        self.assertEqual(path.with_name("digits.fixed.txt").read_text(encoding="utf-8"), "2026")


if __name__ == "__main__":
    unittest.main()
