import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


CONFIG_OVERRIDES_PATH = Path(__file__).parents[1] / "tools" / "config-overrides.py"


class ComparableValueTest(unittest.TestCase):
    def generate(self, original, updated):
        with tempfile.TemporaryDirectory() as directory:
            original_file = Path(directory) / "original.cfg"
            updated_file = Path(directory) / "updated.cfg"
            overrides_file = Path(directory) / "overrides.cfg"
            original_file.write_text(original)
            updated_file.write_text(updated)

            result = subprocess.run(
                [
                    sys.executable,
                    str(CONFIG_OVERRIDES_PATH),
                    "--original", str(original_file),
                    "--updated", str(updated_file),
                    "--overrides", str(overrides_file),
                ],
                capture_output=True,
                text=True,
            )

            self.assertEqual(result.returncode, 0, result.stderr)
            return overrides_file.read_text() if overrides_file.exists() else None

    def test_comment_only_change_does_not_write_override(self):
        overrides = self.generate(
            "[gcode_macro _PARAMS]\nvariable_max_temp: 40    # old\ngcode:\n",
            "[gcode_macro _PARAMS]\nvariable_max_temp: 40    # new\ngcode:\n",
        )

        self.assertIsNone(overrides)

    def test_value_change_writes_override(self):
        overrides = self.generate(
            "[gcode_macro _PARAMS]\nvariable_max_temp: 40    # old\ngcode:\n",
            "[gcode_macro _PARAMS]\nvariable_max_temp: 50    # new\ngcode:\n",
        )

        self.assertIsNotNone(overrides)
        self.assertIn("variable_max_temp: 50", overrides)
        self.assertNotIn("#", overrides)


if __name__ == "__main__":
    unittest.main()
