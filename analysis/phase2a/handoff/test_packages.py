"""Check local handoff boundaries and reproducible ZIP bytes."""
import unittest

from .__main__ import DATA, FIGURES, TABLES, archive, package, verify


class Packages(unittest.TestCase):
    def test_roles(self):
        common = {"analytical.csv", "dictionary.csv", "schema.json", "preprocessing_report.md", "SHA256SUMS.txt"}
        for role in "AB":
            files = package(role)
            extra = {"ML_LEAKAGE_GUIDE.md"} if role == "B" else (
                {f"tables/{k}.csv" for k in TABLES}
                | {f"figures/{k}.{ext}" for k in FIGURES for ext in ("pdf", "png")})
            self.assertEqual(set(files), common | extra | {f"README_{role}.md"})
            self.assertTrue(files["analytical.csv"] == (DATA/"analytical.csv").read_bytes())
            data = archive(files)
            self.assertTrue(data == archive(dict(reversed(list(files.items())))))
            verify(data, files)

    def test_bad_checksum(self):
        files = {"README.md": b"modified", "SHA256SUMS.txt": b"invalid"}
        with self.assertRaisesRegex(ValueError, "SHA256SUMS"):
            verify(archive(files), files)

    def test_unexpected_member(self):
        with self.assertRaisesRegex(ValueError, "members"):
            verify(archive({"unexpected.csv": b""}), {})
