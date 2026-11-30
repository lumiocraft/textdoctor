import unittest

from textdoctor.csvsniff import analyze, looks_like_csv, sniff_delimiter


class CsvSniffTest(unittest.TestCase):
    def test_semicolon(self):
        text = "name;age;city\nahmed;20;giza\nmona;22;cairo\n"
        self.assertEqual(sniff_delimiter(text)[0], ";")

    def test_tab(self):
        text = "name\tage\nahmed\t20\nmona\t22\n"
        self.assertEqual(sniff_delimiter(text)[0], "\t")

    def test_comma_inside_quotes_is_not_a_delimiter_signal(self):
        text = 'name;note\nahmed;"likes, commas, a lot"\nmona;"also, here"\n'
        self.assertEqual(sniff_delimiter(text)[0], ";")

    def test_ragged_rows(self):
        text = "a;b;c\n1;2;3\n4;5\n6;7;8\n"
        info = analyze(text, ";")
        self.assertEqual(info.rows, 4)
        self.assertEqual(info.columns, 3)
        self.assertEqual(info.ragged_rows, [3])

    def test_prose_is_not_csv(self):
        text = "This is a note, with commas.\nAnd another line, with commas.\n"
        info = looks_like_csv("notes.txt", text)
        self.assertIsNone(info)

    def test_single_column_file(self):
        self.assertEqual(sniff_delimiter("one\ntwo\nthree\n"), (None, 0.0))


if __name__ == "__main__":
    unittest.main()
