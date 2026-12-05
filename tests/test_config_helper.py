import importlib.util
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from configupdater import ConfigUpdater


REPOSITORY_ROOT = Path(__file__).parents[1]
FRAGMENTS = Path(__file__).parent / "fragments"
CONFIG_HELPER_PATH = REPOSITORY_ROOT / "tools" / "config-helper.py"
SPEC = importlib.util.spec_from_file_location("config_helper", CONFIG_HELPER_PATH)
config_helper = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(config_helper)


class OverrideCfgTest(unittest.TestCase):
    def test_deleted_entry_does_not_create_missing_section(self):
        updater = ConfigUpdater(
            strict=False,
            allow_no_value=True,
            space_around_delimiters=False,
            delimiters=(":", "="),
        )
        with (FRAGMENTS / "existing-section.cfg").open() as config_file:
            updater.read_file(config_file)

        updated = config_helper.override_cfg(
            updater,
            FRAGMENTS / "delete-entry-from-missing-section.cfg",
        )

        self.assertFalse(updated)
        self.assertFalse(updater.has_section("missing"))
        self.assertEqual(updater["existing"]["value"].value, "unchanged")


class ReplaceSectionValueTest(unittest.TestCase):
    @staticmethod
    def updater(config):
        updater = ConfigUpdater(
            strict=False,
            allow_no_value=True,
            space_around_delimiters=False,
            delimiters=(":", "="),
        )
        updater.read_string(config)
        return updater

    def assert_z_offset_follows_section(self, updater):
        rendered = str(updater)
        self.assertIn("[load_cell_probe]\nz_offset: 0.0\n", rendered)
        self.assertNotIn("[load_cell_probe]\n\nz_offset: 0.0\n", rendered)

    def test_adds_value_to_new_section_at_end_of_file(self):
        updater = self.updater("[printer]\nkinematics: corexy\n")
        config_helper.add_section(updater, "load_cell_probe")

        updated = config_helper.replace_section_value(
            updater, "load_cell_probe", "z_offset", "0.0"
        )

        self.assertTrue(updated)
        self.assert_z_offset_follows_section(updater)
        self.assertTrue(str(updater).endswith("[load_cell_probe]\nz_offset: 0.0\n\n"))

    def test_adds_value_to_new_section_before_save_config(self):
        updater = self.updater(
            "[printer]\n"
            "kinematics: corexy\n"
            "\n"
            "#*# <---------------------- SAVE_CONFIG ---------------------->\n"
            "#*# DO NOT EDIT THIS BLOCK OR BELOW. The contents are auto-generated.\n"
        )
        config_helper._normalise_save_config(updater)
        config_helper.add_section(updater, "load_cell_probe")

        updated = config_helper.replace_section_value(
            updater, "load_cell_probe", "z_offset", "0.0"
        )

        self.assertTrue(updated)
        self.assert_z_offset_follows_section(updater)
        self.assertLess(
            str(updater).index("z_offset: 0.0"),
            str(updater).index("SAVE_CONFIG"),
        )

    def test_adds_value_to_existing_section_at_end_of_file(self):
        for trailing_space in ("", "\n"):
            with self.subTest(trailing_space=bool(trailing_space)):
                updater = self.updater(f"[load_cell_probe]\n{trailing_space}")

                updated = config_helper.replace_section_value(
                    updater, "load_cell_probe", "z_offset", "0.0"
                )

                self.assertTrue(updated)
                self.assert_z_offset_follows_section(updater)

    def test_adds_value_to_existing_section_before_save_config(self):
        for section_space in ("", "\n"):
            with self.subTest(section_space=bool(section_space)):
                updater = self.updater(
                    "[load_cell_probe]\n"
                    f"{section_space}"
                    "#*# <---------------------- SAVE_CONFIG ---------------------->\n"
                    "#*# DO NOT EDIT THIS BLOCK OR BELOW. The contents are auto-generated.\n"
                )
                config_helper._normalise_save_config(updater)

                updated = config_helper.replace_section_value(
                    updater, "load_cell_probe", "z_offset", "0.0"
                )

                self.assertTrue(updated)
                self.assert_z_offset_follows_section(updater)
                self.assertLess(
                    str(updater).index("z_offset: 0.0"),
                    str(updater).index("SAVE_CONFIG"),
                )

    def test_adds_value_after_existing_options_and_before_trailing_space(self):
        updater = self.updater("[load_cell_probe]\nfoo: bar\n\n")

        updated = config_helper.replace_section_value(
            updater, "load_cell_probe", "z_offset", "0.0"
        )

        self.assertTrue(updated)
        self.assertEqual(
            str(updater),
            "[load_cell_probe]\nfoo: bar\nz_offset: 0.0\n\n",
        )

    def test_replaces_existing_value_without_moving_it(self):
        updater = self.updater(
            "[load_cell_probe]\nz_offset: 1.5\nreference_tare_counts: -100101\n\n"
        )

        updated = config_helper.replace_section_value(
            updater, "load_cell_probe", "z_offset", "0.0"
        )

        self.assertTrue(updated)
        self.assertEqual(
            str(updater),
            "[load_cell_probe]\nz_offset: 0.0\nreference_tare_counts: -100101\n\n",
        )

    def test_handles_trailing_space_with_incorrect_container(self):
        updater = self.updater("[load_cell_probe]\n\n")
        section = updater["load_cell_probe"]
        # Reproduce the ownership mismatch reported by ConfigUpdater in the
        # installer traceback while keeping the block in the section structure.
        section.last_block._container = updater

        updated = config_helper.replace_section_value(
            updater, "load_cell_probe", "z_offset", "0.0"
        )

        self.assertTrue(updated)
        self.assert_z_offset_follows_section(updater)


class CommentSectionEntryTest(unittest.TestCase):
    def assert_commented_config(self, original, expected):
        with tempfile.TemporaryDirectory() as directory:
            config_file = Path(directory) / "probe.cfg"
            config_file.write_text(original)
            # Re-read the saved file on each run to catch duplicate comments.
            for run in range(2):
                result = subprocess.run(
                    [
                        sys.executable,
                        str(CONFIG_HELPER_PATH),
                        "--file", str(config_file),
                        "--comment-section-entry", "probe", "z_offset", "0.0",
                    ],
                    capture_output=True,
                    text=True,
                )
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(config_file.read_text(), expected, f"run {run + 1}")

    def test_preserves_existing_commented_entry(self):
        for comment in (
            "# z_offset: 1.5",
            "#z_offset: 1.5",
            "  # Z_OFFSET : 1.5 # calibrated",
            "; z_offset = 1.5",
        ):
            with self.subTest(comment=comment):
                config = f"[probe]\n# Calibration\n{comment}\nspeed: 5\n\n"
                self.assert_commented_config(config, config)

    def test_removes_active_entry_when_comment_already_exists(self):
        self.assert_commented_config(
            "[probe]\n# z_offset: 1.5\nz_offset: 2.0\nspeed: 5\n\n",
            "[probe]\n# z_offset: 1.5\nspeed: 5\n\n",
        )

    def test_adds_commented_default_once(self):
        self.assert_commented_config("[probe]\n\n", "[probe]\n#z_offset: 0.0\n\n")

    def test_comments_active_entry_in_place(self):
        for entry in (
            "z_offset: 0.0",
            "z_offset: 2.0 # calibrated",
            "Z_OFFSET = 1.5",
        ):
            with self.subTest(entry=entry):
                prefix = "[probe]\npin: PA1\n# Calibration\n"
                suffix = "\nspeed: 5\n\n"
                self.assert_commented_config(
                    prefix + entry + suffix,
                    prefix + "#" + entry + suffix,
                )

    def test_comments_active_entry_without_trailing_newline(self):
        self.assert_commented_config(
            "[probe]\nz_offset: 2.0",
            "[probe]\n#z_offset: 2.0",
        )

    def test_only_matches_exact_key_in_target_section(self):
        config = (
            "[other]\n# z_offset: 1.5\n\n"
            "[probe]\n"
            "# z_offset_adjustment: 1.5\n"
            "# Set z_offset: after calibration\n"
        )
        self.assert_commented_config(
            config,
            config.replace("[probe]\n", "[probe]\n#z_offset: 0.0\n"),
        )

    def test_missing_section_is_unchanged(self):
        config = "[other]\nz_offset: 1.5\n"
        self.assert_commented_config(config, config)

    def test_does_not_match_comment_inside_multiline_option(self):
        config = "[probe]\nactivate_gcode:\n  # z_offset: 1.5\n  G4 P500\n\n"
        self.assert_commented_config(
            config, config.replace("[probe]\n", "[probe]\n#z_offset: 0.0\n")
        )

    def test_adds_comment_before_unterminated_option(self):
        config = "[probe]\nspeed: 5"
        self.assert_commented_config(config, "[probe]\n#z_offset: 0.0\nspeed: 5")


if __name__ == "__main__":
    unittest.main()
