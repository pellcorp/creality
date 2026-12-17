import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


CONFIG_OVERRIDES_PATH = Path(__file__).parents[1] / "tools" / "config-overrides.py"
FRAGMENTS = Path(__file__).parent / "fragments"


class ComparableValueTest(unittest.TestCase):
    def generate(self, original, updated):
        with tempfile.TemporaryDirectory() as directory:
            overrides_file = Path(directory) / "overrides.cfg"

            result = subprocess.run(
                [
                    sys.executable,
                    str(CONFIG_OVERRIDES_PATH),
                    "--original", str(FRAGMENTS / original),
                    "--updated", str(FRAGMENTS / updated),
                    "--overrides", str(overrides_file),
                ],
                capture_output=True,
                text=True,
            )

            self.assertEqual(result.returncode, 0, result.stderr)
            return overrides_file.read_text() if overrides_file.exists() else None

    def test_comment_only_change_does_not_write_override(self):
        overrides = self.generate("overrides-max-temp-40-old.cfg", "overrides-max-temp-40-new.cfg")

        self.assertIsNone(overrides)

    def test_value_change_writes_override(self):
        overrides = self.generate("overrides-max-temp-40-old.cfg", "overrides-max-temp-50-new.cfg")

        self.assertIsNotNone(overrides)
        self.assertIn("variable_max_temp: 50", overrides)
        self.assertNotIn("#", overrides)

    def test_hash_inside_semicolon_comment_does_not_write_override(self):
        overrides = self.generate(
            "overrides-semicolon-comment-old.cfg", "overrides-semicolon-comment-new.cfg"
        )

        self.assertIsNone(overrides)

    def test_semicolon_without_whitespace_is_part_of_the_value(self):
        overrides = self.generate(
            "overrides-semicolon-in-value.cfg", "overrides-semicolon-removed-from-value.cfg"
        )

        self.assertIsNotNone(overrides)
        self.assertIn("description: Test", overrides)
        self.assertNotIn(";", overrides)


if __name__ == "__main__":
    unittest.main()
