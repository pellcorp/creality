#!/usr/bin/env python3

#
# https://github.com/pyscaffold/configupdater
#

import optparse, os, re, sys
import os.path
from configupdater import ConfigUpdater
from configupdater.block import Comment, Space

if os.path.isdir("/usr/data/printer_data/config"):
    PRINTER_CONFIG_DIR = "/usr/data/printer_data/config"
else:
    PRINTER_CONFIG_DIR = f"{os.environ['HOME']}/printer_data/config"

def remove_section_value(updater, section_name, key):
    if updater.has_section(section_name):
        section = updater.get_section(section_name, None)
        if section:
            current_value = section.get(key, None)
            if current_value:
                del section[key]
                return True
    return False


def get_section_value(updater, section_name, key):
    if updater.has_section(section_name):
        section = updater.get_section(section_name, None)
        if section:
            current_value = section.get(key, None)
            if current_value:
                value = current_value.value
                if '#' in value:
                    return value.split('#', 1)[0].strip()
                elif ';' in value:
                    return value.split(';', 1)[0].strip()
                else:
                    return value.strip()
    return None


# ignore the first element in the array
def __lines_differ(current_lines, new_lines):
    if len(current_lines) != len(new_lines):
        return True
    for index, line in enumerate(current_lines):
        if index > 0 and line != new_lines[index]:
            return True
    return False


def replace_section_multiline_value(updater, section_name, key, lines):
    if updater.has_section(section_name):
        section = updater.get_section(section_name, None)
        if section:
            current_value = section.get(key, None)
            if not current_value or __lines_differ(current_value.lines, lines):
                lines[0] = '\n'
                lines[-1] = lines[-1].rstrip()
                if key not in section:
                    section.last_block.add_before.option(key, '')
                section[key].set_values(lines, indent='', separator='', prepend_newline=False)
                return True
    return False


def _replace_commented_section_value(section, key, value):
    pattern = re.compile(r'^[ \t]*#[ \t]*' + re.escape(key) + r'[ \t]*:', re.IGNORECASE)
    for block in section.structure:
        # Only standalone comments are entries; skip multiline option bodies.
        if not isinstance(block, Comment):
            continue
        for index, line in enumerate(block.lines):
            if not pattern.match(line):
                continue

            # Split a comment block to keep surrounding comments in place.
            if index:
                before = Comment(container=section)
                for before_line in block.lines[:index]:
                    before.add_line(before_line)
                section.structure.insert(block.container_idx, before)
            block.add_before.option(key, f' {value.strip()}')
            block.lines[:] = block.lines[index + 1:]
            if not block.lines:
                block.detach()
            return True
    return False


def replace_section_value(updater, section_name, key, value):
    if updater.has_section(section_name):
        section = updater.get_section(section_name, None)
        if section is not None:
            current_value = section.get(key, None)
            if current_value:
                comment = None
                if 'gcode_macro' in section_name and key.startswith('variable_') and '#' not in value and len(current_value.lines) == 1:
                    comment = re.search(r'[ \t]+#.*$', current_value.value.rstrip())
                existing_value = current_value.value[:comment.start()].strip() if comment else current_value.value
                if key in section and existing_value != (value.strip() if comment else value):
                    # note there is a single space prefixed which seems to
                    # be the general format of the creality printer config files
                    section[key] = f' {value.strip()}{comment.group(0) if comment else ""}'
                    return True
            else:
                if _replace_commented_section_value(section, key, value):
                    return True
                # special a-type personality changes
                if key == 'gear_ratio' and 'rotation_distance' in section:
                    rotation_distance = section.get('rotation_distance', None)
                    rotation_distance.add_before.option(key, f' {value.strip()}')
                elif section_name == 'ui' and (key == 'hide_mmu' or key == 'hide_spoolman') and 'display_sleep_sec' in section:
                    display_sleep_sec = section.get('display_sleep_sec', None)
                    display_sleep_sec.add_before.option(key, f' {value.strip()}')
                else:
                    trailing_block = section.last_block
                    section[key] = f' {value.strip()}'
                    if isinstance(trailing_block, (Comment, Space)):
                        option = section[key].detach()
                        option.attach(section)
                        section.structure.insert(len(section.structure) - 1, option)
                return True
    return False


def comment_section_value(updater, section_name, key):
    section = updater.get_section(section_name, None)
    if section is None:
        return False

    # Commented options are usually Comment blocks, so section.get() misses them.
    pattern = re.compile(r'^\s*[#;]\s*' + re.escape(key) + r'\s*[:=]', re.IGNORECASE)
    for block in section.structure:
        # Indented comments can be parsed as options; skip multiline option bodies.
        lines = block.lines if isinstance(block, Comment) else block.lines[:1]
        if any(pattern.match(line) for line in lines):
            return remove_section_value(updater, section_name, key)

    current_value = section.get(key, None)
    if current_value is not None:
        comment = Comment(container=section)
        for line in str(current_value).splitlines(keepends=True):
            comment.add_line(f'#{line}')
        index = current_value.container_idx
        current_value.detach()
        section.structure.insert(index, comment)
        return True

    return False


# the section is everything in the square brackets
def remove_section(updater, section):
    changed=False
    # some creality config files repeat sections
    while updater.has_section(section):
        updater.remove_section(section)
        changed=True
    return changed


def _normalise_save_config(updater):
    # ConfigUpdater attaches trailing comments to the preceding section.  Move
    # Klipper's generated SAVE_CONFIG block to the document level so adding a
    # section after the last real section places it before SAVE_CONFIG.
    sections = updater.sections()
    if not sections:
        return

    last_section = updater[sections[-1]]
    trailing_blocks = []
    for block in reversed(last_section.structure):
        if not isinstance(block, (Comment, Space)):
            break
        trailing_blocks.append(block)

    trailing_blocks.reverse()
    save_config_index = next(
        (index for index, block in enumerate(trailing_blocks)
         if isinstance(block, Comment) and "SAVE_CONFIG" in str(block)),
        None)
    if save_config_index is not None:
        for block in trailing_blocks[save_config_index:]:
            block.detach()
            block.attach(updater)
            updater.append(block)


def _last_section(updater):
    sections = updater.sections()
    return sections[-1] if sections else None


# so return the first section which is not an include
def _first_section(updater):
    first_section = None
    for section in updater.sections():
        if not section.startswith("include "):
            first_section = section
            break
    return first_section


def _last_include(updater):
    last_include = None
    for section in updater.sections():
        if section.startswith("include "):
            last_include = section
    return last_include


def remove_include(updater, include):
    if updater.has_section(f"include {include}"):
        updater.remove_section(f"include {include}")
        return True
    return False


def add_include(updater, include, printer_cfg=False):
    if not updater.has_section(f"include {include}"):
        first_section = _first_section(updater)
        if printer_cfg:
            updater[first_section].add_before.section(f"include {include}").space(1)
        else:
            last_include = _last_include(updater)
            if last_include:
                updater[last_include].add_after.section(f"include {include}").space(1)
            else:
                updater[first_section].add_before.section(f"include {include}").space(1)
        return True
    return False


def _add_section_after(updater, previous_section, new_section):
    previous_section = updater[previous_section]
    builder = previous_section.add_after
    # Terminate the previous line before checking for a blank separator.
    if not str(previous_section).endswith('\n'):
        builder.space()
    if not isinstance(previous_section.last_block, Space):
        builder.space()
    return builder.section(new_section)


def add_section(updater, section_name):
    if not updater.has_section(section_name):
        last_section = _last_section(updater)
        if last_section:
            _add_section_after(updater, last_section, section_name).space()
        else:  # file is basically empty
            updater.add_section(section_name)
    return True


def has_deleted_value(section):
    for entry in section:
        value = section.get(entry, None)
        if value and value.value == '__DELETED__':
            return True
    return False


def override_cfg(updater,
                 override_cfg_file,
                 allow_delete_section=True,
                 allow_delete_entry=True,
                 allow_new_section=True,
                 include_sections=None,
                 exclude_sections=None):
    overrides = ConfigUpdater(strict=False, allow_no_value=True, space_around_delimiters=False, delimiters=(':'))
    updated = False
    with open(override_cfg_file, 'r') as file:
        overrides.read_file(file)
        for section_name in overrides.sections():
            if (exclude_sections and section_name in exclude_sections) or (include_sections and section_name not in include_sections):
                continue

            section = overrides.get_section(section_name, None)
            section_action = section.get('__action__', None)
            if section_action and section_action.value == 'DELETED':
                if allow_delete_section and updater.has_section(section_name):
                    if remove_section(updater, section_name):
                        updated = True
            elif updater.has_section(section_name):
                for entry in section:
                    value = section.get(entry, None)
                    if value and value.value == '__DELETED__':
                        if allow_delete_entry and remove_section_value(updater, section_name, entry):
                            updated = True
                    elif value and len(value.lines) > 1:
                        if replace_section_multiline_value(updater, section_name, entry, value.lines):
                            updated = True
                    elif value and len(value.lines) == 1:
                        if replace_section_value(updater, section_name, entry, value.value):
                            updated = True
            elif 'include ' in section_name:
                include = section_name.replace('include ', '')
                if add_include(updater, include):
                    updated = True
            elif 'gcode_macro' not in section_name and 'gcode_shell_command' not in section_name and allow_new_section:
                new_section = overrides.get_section(section_name, None)
                if new_section and not has_deleted_value(new_section):
                    last_section = _last_section(updater)
                    if last_section:
                        new_section = new_section.detach()
                        builder = _add_section_after(updater, last_section, new_section)
                        if not isinstance(new_section.last_block, (Comment, Space)):
                            builder.space()
                    else:  # file is basically empty
                        updater.add_section(new_section.detach())
                    updated = True
    return updated


def main():
    exit_code = 0
    opts = optparse.OptionParser("Config Helper")
    opts.add_option("", "--file", dest="config_file", default=f'{PRINTER_CONFIG_DIR}/printer.cfg')
    opts.add_option("", "--save-config", dest="save_config", default=False, action='store_true',
                    help="Read only #*# SAVE_CONFIG entries without modifying the file")
    opts.add_option("", "--output", dest="output")
    opts.add_option("", "--remove-section", dest="remove_section", nargs=1, type="string")
    opts.add_option("", "--add-macro", dest="add_macro", nargs=3, type="string")
    opts.add_option("", "--remove-macros", dest="remove_macros", type="string")
    opts.add_option("", "--remove-section-entry", dest="remove_section_entry", nargs=2, type="string")
    opts.add_option("", "--get-section-entry", dest="get_section_entry", nargs=2, type="string")
    opts.add_option("", "--section-entry-contains", dest="section_entry_contains", nargs=3, type="string")
    opts.add_option("", "--section-entry-exists", dest="section_entry_exists", nargs=2, type="string")
    opts.add_option("", "--section-entries", dest="section_entries", nargs=1, type="string")
    # all these are for --get-section-entry only, saves me doing bash arithmetic
    opts.add_option("", "--integer", dest="integer", default=False, action='store_true')
    opts.add_option("", "--default-value", dest="default_value")
    opts.add_option("", "--divisor", dest="divisor", nargs=1, type="int")
    opts.add_option("", "--minus", dest="minus", nargs=1, type="int")
    opts.add_option("", "--plus", dest="plus", nargs=1, type="int")
    opts.add_option("", "--quiet", dest="quiet", default=False, action='store_true')
    opts.add_option("", "--replace-section-entry", dest="replace_section_entry", nargs=3, type="string")
    opts.add_option("", "--comment-section-entry", dest="comment_section_entry", nargs=2, type="string",
                    help="Comment an existing entry; leave missing entries unchanged")
    opts.add_option("", "--remove-include", dest="remove_include", nargs=1, type="string")
    opts.add_option("", "--add-include", dest="add_include", nargs=1, type="string")
    opts.add_option("", "--include-exists", dest="include_exists", nargs=1, type="string")
    opts.add_option("", "--section-exists", dest="section_exists", nargs=1, type="string")
    opts.add_option("", "--sections-exist", dest="sections_exist", nargs=1, type="string")
    opts.add_option("", "--list-sections", dest="list_exists", nargs=1, type="string")
    opts.add_option("", "--includes-exist", dest="includes_exist", default=False, action='store_true')
    opts.add_option("", "--sections", dest="sections", default=False, action='store_true')
    opts.add_option("", "--add-section", dest="add_section", nargs=1, type="string")
    opts.add_option("", "--ignore-missing", dest="ignore_missing", default=False, action='store_true')
    opts.add_option("", "--overrides", dest="overrides", nargs=1, type="string")
    opts.add_option("", "--exclude-sections", dest="exclude_sections", default=False)
    opts.add_option("", "--include-sections", dest="include_sections", default=False)
    opts.add_option("", "--patches", dest="patches", nargs=1, type="string")
    options, _ = opts.parse_args()

    if '/' in options.config_file and os.path.exists(options.config_file):
        config_file = options.config_file
    elif os.path.exists(f"{PRINTER_CONFIG_DIR}/{options.config_file}"):
        config_file = f"{PRINTER_CONFIG_DIR}/{options.config_file}"
    elif os.path.exists(f"{os.environ['HOME']}/{options.config_file}"):  # mostly for local testing
        config_file = f"{os.environ['HOME']}/{options.config_file}"
    elif options.ignore_missing:
        sys.exit(exit_code)
    else:
        raise Exception(f"Config File {options.config_file} not found")

    read_only = False
    updater = ConfigUpdater(strict=False, allow_no_value=True, space_around_delimiters=False, delimiters=(":", "="))

    # Reading generated SAVE_CONFIG entries must be read only.
    if options.save_config or 'printer.cfg.save_config' == os.path.basename(config_file):
        read_only = True
        with open(config_file, 'r') as file:
            lines = ""
            for line in file:
                if options.save_config and not line.startswith("#*#"):
                    continue
                if "SAVE_CONFIG" in line or "DO NOT EDIT" in line:
                    line = line.replace("#*#", "#")
                elif line == "#*#":
                    line = ""
                else:
                    line = line.replace("#*# ", "")
                    line = line.replace("#*#", "")
                    line = line.replace(" = ", ": ")
                lines += line
            updater.read_string(lines)
    else:
        with open(config_file, 'r') as file:
            updater.read_file(file)
        _normalise_save_config(updater)

    basename = os.path.basename(config_file)
    printer_cfg = 'printer.cfg' == basename
    moonraker_conf = 'moonraker.conf' == basename
    webcam_conf = 'webcam.conf' == basename
    crowsnest_conf = 'crowsnest.conf' == basename

    updated = False
    if options.remove_macros:
        for macro in options.remove_macros.split(","):
            macro_removed = remove_section(updater, f"macro \"{macro}\"")
            if macro_removed:
                updated = True
    elif options.remove_section:
        updated = remove_section(updater, options.remove_section)
    elif options.remove_section_entry:
        updated = remove_section_value(updater, options.remove_section_entry[0], options.remove_section_entry[1])
    elif options.section_entry_exists:
        value = get_section_value(updater, options.section_entry_exists[0], options.section_entry_exists[1])
        if value:
            exit_code = 0
        else:
            exit_code = 1
    elif options.section_entry_contains:
        value = get_section_value(updater, options.section_entry_contains[0], options.section_entry_contains[1])
        if value and options.section_entry_contains[2] in value:
            exit_code = 0
        else:
            exit_code = 1
    elif options.get_section_entry:
        value = get_section_value(updater, options.get_section_entry[0], options.get_section_entry[1])
        if value:
            if options.integer or options.divisor or options.plus or options.minus:
                value = float(value)

            if options.divisor:
                value = value / options.divisor

            if options.plus:
                value = value + int(options.plus)

            if options.minus:
                value = value - int(options.minus)

            if options.integer:
                value = int(value)

            print(value)
        elif options.default_value:
            print(options.default_value)
        else:
            exit_code = 1
    elif options.section_entries:
        # print every entry as key=value regardless of the delimiter used in the file
        section = updater.get_section(options.section_entries, None)
        if section:
            for key in section:
                value = section.get(key, None)
                print(f"{key}={value.value.strip() if value and value.value else ''}")
        else:
            exit_code = 1
    elif options.include_exists:
        if updater.has_section(f"include {options.include_exists}"):
            exit_code = 0
        else:
            exit_code = 1
    elif options.sections:
        for section in updater.sections():
            if 'include ' not in section:
                print(section)
        exit_code = 0
    elif options.list_exists:
        search = options.list_exists
        if search.endswith("%"):
            search = search[:-1]
            for section in updater.sections():
                if section.startswith(search):
                    print(section)
    elif options.section_exists:
        if updater.has_section(options.section_exists):
            exit_code = 0
        else:
            exit_code = 1
    elif options.sections_exist:
        sections_exist = options.sections_exist.split(',')
        for section in sections_exist:
            if not updater.has_section(section):
                exit_code = 1
                break
    elif options.includes_exist:
        exit_code = 1
        for section in updater.sections():
            if 'include ' in section:
                exit_code = 0
                break

    elif options.add_macro:
        macro = f"macro \"{options.add_macro[0]}\""
        added_macro = add_section(updater, macro)
        update_display_name = replace_section_value(updater, macro, "display_name", options.add_macro[1])
        updated_icon = replace_section_value(updater, macro, "icon", options.add_macro[2])
        updated = added_macro or update_display_name or updated_icon
    elif options.comment_section_entry:
        updated = comment_section_value(updater, *options.comment_section_entry)
    elif options.replace_section_entry:
        updated = replace_section_value(updater, options.replace_section_entry[0], options.replace_section_entry[1], options.replace_section_entry[2])
    elif options.remove_include:
        updated = remove_include(updater, options.remove_include)
    elif options.add_include:
        updated = add_include(updater, options.add_include, printer_cfg=printer_cfg)
    elif options.add_section:
        updated = add_section(updater, options.add_section)
    elif options.patches:
        if os.path.exists(options.patches):
            updated = override_cfg(
                updater,
                options.patches,
                allow_delete_section=True,
                allow_delete_entry=True,
                allow_new_section=True)
        else:
            raise Exception(f"Patches Config File {options.overrides} not found")
    elif options.overrides:
        if os.path.exists(options.overrides):
            include_sections = options.include_sections.split(',') if options.include_sections else None
            exclude_sections = options.exclude_sections.split(',') if options.exclude_sections else None
            allow_delete_section = (moonraker_conf or printer_cfg)
            allow_delete_entry = printer_cfg
            allow_new_section = (printer_cfg or moonraker_conf or webcam_conf or crowsnest_conf)
            updated = override_cfg(updater,
                                   options.overrides,
                                   allow_delete_section=allow_delete_section,
                                   allow_delete_entry=allow_delete_entry,
                                   allow_new_section=allow_new_section,
                                   include_sections=include_sections,
                                   exclude_sections=exclude_sections)
        else:
            raise Exception(f"Overrides Config File {options.overrides} not found")
    else:
        print(f"Invalid action")
        exit_code = 1

    if not read_only and updated:
        if options.output:
            with open(options.output, 'w') as file:
                updater.write(file)
        else:
            with open(config_file, 'w') as file:
                if options.overrides and not options.quiet:
                    print(f"Applied overrides to {config_file}")
                elif options.patches and not options.quiet:
                    print(f"Applied mount overrides to {config_file}")
                updater.write(file)
    elif not read_only and options.output:
        with open(options.output, 'w') as file:
            updater.write(file)

    sys.exit(exit_code)


if __name__ == '__main__':
    main()
