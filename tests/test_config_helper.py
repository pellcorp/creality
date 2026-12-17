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

    def test_patches_replace_commented_entry_in_place_and_are_idempotent(self):
        with tempfile.TemporaryDirectory() as directory:
            config_file = Path(directory) / "macro.cfg"
            config_file.write_text((FRAGMENTS / "commented-macro-entry.cfg").read_text())
            expected = (
                "[gcode_macro _AFC_CUT_TIP_VARS]\n"
                'variable_safe_move_first          : "x"\n'
                "# Safe location\n"
                "variable_safe_loc_x: 110\n"
                "# Safe margin\n"
                "variable_safe_margin_xy: 0,0\n"
                "\n"
                "#*# <---------------------- SAVE_CONFIG ---------------------->\n"
                "#*# DO NOT EDIT THIS BLOCK OR BELOW. The contents are auto-generated.\n"
                "#*# [gcode_macro _AFC_CUT_TIP_VARS]\n"
                "#*# variable_safe_loc_x = -1\n"
            )

            for run in range(2):
                result = subprocess.run(
                    [
                        sys.executable,
                        str(CONFIG_HELPER_PATH),
                        "--file", str(config_file),
                        "--patches", str(FRAGMENTS / "commented-macro-entry-patches.cfg"),
                    ],
                    capture_output=True,
                    text=True,
                )

                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(config_file.read_text(), expected, f"run {run + 1}")


class ReplaceCommentedSectionValueTest(unittest.TestCase):
    def setUp(self):
        self.updater = ConfigUpdater(
            strict=False,
            allow_no_value=True,
            space_around_delimiters=False,
            delimiters=(":", "="),
        )

    def test_replaces_hash_commented_entries_with_optional_spacing(self):
        with (FRAGMENTS / "commented-entry-spacing.cfg").open() as config_file:
            self.updater.read_file(config_file)

        for key in ("first", "second", "third"):
            updated = config_helper._replace_commented_section_value(
                self.updater["probe"], key, "123"
            )

            self.assertTrue(updated)
            self.assertEqual(self.updater["probe"][key].value.strip(), "123")

        self.assertEqual(
            str(self.updater),
            "[probe]\nfirst: 123\nsecond: 123\nthird: 123\nspeed: 5\n",
        )

    def test_leaves_other_comment_formats_and_multiline_values_unchanged(self):
        original = (FRAGMENTS / "commented-entry-lookalikes.cfg").read_text()
        self.updater.read_string(original)

        updated = config_helper._replace_commented_section_value(
            self.updater["probe"], "z_offset", "123"
        )

        self.assertFalse(updated)
        self.assertEqual(str(self.updater), original)
        self.assertNotIn("z_offset", self.updater["probe"])

    def test_does_not_replace_comments_outside_target_section(self):
        original = (FRAGMENTS / "commented-entry-other-section.cfg").read_text()
        self.updater.read_string(original)

        updated = config_helper._replace_commented_section_value(
            self.updater["probe"], "z_offset", "123"
        )

        self.assertFalse(updated)
        self.assertEqual(str(self.updater), original)

    def test_keeps_repeated_surrounding_comments_in_place(self):
        with (FRAGMENTS / "commented-entry-repeated-comments.cfg").open() as config_file:
            self.updater.read_file(config_file)

        updated = config_helper._replace_commented_section_value(
            self.updater["probe"], "z_offset", "123"
        )

        self.assertTrue(updated)
        self.assertEqual(
            str(self.updater),
            "[probe]\n# Keep this comment\nspeed: 5\nz_offset: 123\n# Keep this comment\n",
        )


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

    def test_keeps_inline_comment_when_replacing_macro_variable(self):
        updater = self.updater(
            "[gcode_macro _HOMING_PARAMS]\nvariable_home_x: 150    # X position\ngcode:\n"
        )

        updated = config_helper.replace_section_value(
            updater, "gcode_macro _HOMING_PARAMS", "variable_home_x", "110"
        )

        self.assertTrue(updated)
        self.assertEqual(
            str(updater),
            "[gcode_macro _HOMING_PARAMS]\nvariable_home_x: 110    # X position\ngcode:\n",
        )

    def test_does_not_rewrite_macro_variable_when_only_the_comment_differs(self):
        original = "[gcode_macro _HOMING_PARAMS]\nvariable_home_x: 150    # X position\ngcode:\n"
        updater = self.updater(original)

        updated = config_helper.replace_section_value(
            updater, "gcode_macro _HOMING_PARAMS", "variable_home_x", "150"
        )

        self.assertFalse(updated)
        self.assertEqual(str(updater), original)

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

    def test_replaces_comment_at_end_of_section(self):
        updater = self.updater((FRAGMENTS / "commented-entry-at-end.cfg").read_text())

        updated = config_helper.replace_section_value(updater, "probe", "z_offset", "123")

        self.assertTrue(updated)
        self.assertEqual(str(updater), "[probe]\nspeed: 5\nz_offset: 123\n")

    def test_updates_active_entry_before_considering_comment(self):
        updater = self.updater((FRAGMENTS / "commented-and-active-entry.cfg").read_text())

        updated = config_helper.replace_section_value(updater, "probe", "z_offset", "123")

        self.assertTrue(updated)
        self.assertEqual(
            str(updater),
            "[probe]\n# z_offset: -1\nz_offset: 123\nspeed: 5\n",
        )

    def test_adds_missing_entry_without_changing_other_comment_formats(self):
        original = (FRAGMENTS / "commented-entry-lookalikes.cfg").read_text()
        updater = self.updater(original)

        updated = config_helper.replace_section_value(updater, "probe", "z_offset", "123")

        self.assertTrue(updated)
        self.assertEqual(str(updater), original + "z_offset: 123\n")


class CommentSectionEntryTest(unittest.TestCase):
    def test_comments_entries_and_is_idempotent(self):
        cases = (
            (
                "active entry",
                "[probe]\npin: PA1\nz_offset: 1.5 # calibrated\nspeed: 5\n\n",
                "[probe]\npin: PA1\n#z_offset: 1.5 # calibrated\nspeed: 5\n\n",
            ),
            (
                "multiline entry",
                "[probe]\nz_offset:\n    1.5\n    2.0\nspeed: 5\n\n",
                "[probe]\n#z_offset:\n#    1.5\n#    2.0\nspeed: 5\n\n",
            ),
            (
                "missing entry",
                "[probe]\npin: PA1\nspeed: 5\n\n",
                "[probe]\npin: PA1\nspeed: 5\n\n",
            ),
            (
                "empty section",
                "[probe]\n\n",
                "[probe]\n\n",
            ),
            (
                "already commented entry",
                "[probe]\n# z_offset: 1.5\nspeed: 5\n\n",
                "[probe]\n# z_offset: 1.5\nspeed: 5\n\n",
            ),
            (
                "existing comment and active entry",
                "[probe]\n# z_offset: 1.5\nz_offset: 2.0\nspeed: 5\n\n",
                "[probe]\n# z_offset: 1.5\nspeed: 5\n\n",
            ),
            (
                "missing section",
                "[other]\nz_offset: 1.5\n",
                "[other]\nz_offset: 1.5\n",
            ),
        )
        with tempfile.TemporaryDirectory() as directory:
            config_file = Path(directory) / "probe.cfg"
            for name, original, expected in cases:
                with self.subTest(case=name):
                    config_file.write_text(original)
                    # Re-read the saved config to catch duplicated comments.
                    for run in range(2):
                        result = subprocess.run(
                            [
                                sys.executable,
                                str(CONFIG_HELPER_PATH),
                                "--file", str(config_file),
                                "--comment-section-entry", "probe", "z_offset",
                            ],
                            capture_output=True,
                            text=True,
                        )
                        self.assertEqual(result.returncode, 0, result.stderr)
                        self.assertEqual(config_file.read_text(), expected, f"run {run + 1}")


if __name__ == "__main__":
    unittest.main()
