# Code Writing / Editing Rules

- **Match the file you're in** — `k1/installer.sh` declares `function name() {` and the scripts in
   `tools/` use `name() {`. Indentation is 4 spaces in most files and 2 in some.
- **Keep each script's shebang** — some scripts are `sh` and some are `bash`, in every folder.
- **Find the base directory the way the other scripts do** — scripts in `tools/` run on both the
   printer and a Pi.

   ```sh
   # Bad
   CONFIG_HELPER=/usr/data/pellcorp/tools/config-helper.py

   # Good
   BASEDIR=$HOME
   if grep -Fqs "ID=buildroot" /etc/os-release; then
       BASEDIR=/usr/data
   fi
   CONFIG_HELPER="$BASEDIR/pellcorp/tools/config-helper.py"
   ```
- **Stop on failure** — a half-finished install is worse than a stopped one.

   ```sh
   # Bad
   cp /usr/data/pellcorp/config/bltouch.cfg /usr/data/printer_data/config/

   # Good
   cp /usr/data/pellcorp/config/bltouch.cfg /usr/data/printer_data/config/ || exit $?
   ```
- **Every installer step is safe to run again** — an update runs every step again on a printer
   that already has the files.

   ```sh
   grep -q "fluidd" /usr/data/pellcorp.done
   if [ $? -ne 0 ]; then
       # do the work
       echo "fluidd" >> /usr/data/pellcorp.done
       sync
   fi
   ```
- **A step returns 1 when a service needs a restart** — in `k1/installer.sh` the restarts at the
   end depend on it. Return 0 when nothing changed.
- **Use `INFO:`, `WARN:` and `ERROR:` messages** — `rpi/installer-ui.sh` reads these prefixes.
- **Edit config with `config-helper.py`** — it keeps new values above the `SAVE_CONFIG` block.

   ```sh
   # Bad
   sed -i 's/^position_max:.*/position_max: 226/' printer.cfg

   # Good
   $CONFIG_HELPER --replace-section-entry "stepper_y" "position_max" "226" || exit $?
   ```
- **Check for the feature, not the printer model** — the check then holds for printers added
   later.

   ```sh
   # Bad
   if [ "$MODEL" = "K1C" ]; then

   # Good
   if $CONFIG_HELPER --section-exists "temperature_fan chamber_fan"; then
   ```
- **Per-model values go in patches and mounts** — add a variant such as
   `k1/patches/loadcells.cfg.k1m` or `mounts/<probe>/<Mount>-<model>.overrides` instead of
   branching inside a shared file.
- **Macros offer `_SAF_` hooks** — users add their own steps without editing shipped files.

   ```
   {% if printer["gcode_macro _SAF_START_PRINT_END"] != null %}
     _SAF_START_PRINT_END {rawparams}
   {% endif %}
   ```
- **User settings go in `_PARAMS` and `_VARIABLES` macros** — one `variable_<name>` per setting,
   with a short comment above it.

   ```
   [gcode_macro _HOMING_PARAMS]
   variable_safe_z: 3
   # force move for homing after M84 or power off
   variable_force_move: True
   gcode:
   ```
- **Calibration macros refuse to run while printing**

   ```
   {% if printer.print_stats.state != "printing" %}
     PID_CALIBRATE HEATER=heater_bed TARGET={params.BED_TEMP|default(65)}
   {% else %}
     RESPOND TYPE=error MSG='Not available while printing'
   {% endif %}
   ```
- **No `/usr/data` paths in `config/`** — those files are shared with the Pi. Use `~` in Klipper
   settings such as `[virtual_sdcard]`. `$HOME` only works in `gcode_shell_command`.
- **Existing installs keep working after an update** — a change to the config layout needs a
   `fixup_*` or `fix_*` step that repairs older installs.
- **New Python code needs tests** — follow the Unit Test Rules below.

# Unit Test Rules

- **Run the tests from the repository root**

   ```bash
   python3 -m venv .venv
   .venv/bin/pip install packages/ConfigUpdater-3.2-py2.py3-none-any.whl
   .venv/bin/python -m unittest discover -s tests -p 'test_*.py' -v
   ```
- **One test class per function** — named after it, such as `OverrideCfgTest`.
- **Name tests after the behaviour** — such as
   `test_adds_value_to_new_section_before_save_config`.
- **Config inputs go in `tests/fragments/`** — one small file per case.
- **Assert on the result** — not only that the function ran.

   ```python
   # Bad
   config_helper.override_cfg(updater, FRAGMENTS / "delete-entry-from-missing-section.cfg")

   # Good
   updated = config_helper.override_cfg(updater,
                                        FRAGMENTS / "delete-entry-from-missing-section.cfg")
   self.assertFalse(updated)
   self.assertFalse(updater.has_section("missing"))
   ```
- **Test around `SAVE_CONFIG`** — new sections and values must land above it.
- **Syntax-check shell scripts** — they have no test suite. Use the shell named in the script's
   first line: `sh -n` for `sh`, `bash -n` for `bash`.

# Pull Request Rules

- **AI/LLMs must not write the PR description.** The contributor writes it in their own words.
