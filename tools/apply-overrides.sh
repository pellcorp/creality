#!/bin/sh

BASEDIR=$HOME
if grep -Fqs "ID=buildroot" /etc/os-release; then
    BASEDIR=/usr/data
fi
CONFIG_HELPER="$BASEDIR/pellcorp/tools/config-helper.py"
SAVE_CONFIG_HELPER="$BASEDIR/pellcorp/tools/save-config-helper.py"

apply_overrides() {
    local old_probe=$1
    local probe=$2

    return_status=0
    if [ -f $BASEDIR/pellcorp-overrides.cfg ] || [ -d $BASEDIR/pellcorp-overrides ]; then
        echo
        echo "INFO: Applying overrides ..."

        overrides_dir=$BASEDIR/pellcorp-overrides
        if [ -f $BASEDIR/pellcorp-overrides.cfg ]; then
            overrides_dir=/tmp/overrides.$$
            mkdir $overrides_dir
            file=
            while IFS= read -r line; do
                echo "$line" | grep -q "\--"
                if [ $? -eq 0 ]; then
                    file=$(echo $line | sed 's/-- //g')
                    touch $overrides_dir/$file
                elif [ -n "$file" ] && [ -f $overrides_dir/$file ]; then
                    echo "$line" >> $overrides_dir/$file
                fi
            done < "$BASEDIR/pellcorp-overrides.cfg"
        fi

        files=$(find $overrides_dir -maxdepth 1 ! -name 'printer-*.cfg' -a ! -name ".printer.cfg" -a -name "*.cfg" -o -name "*.conf" -o -name "*.ini" -o -name "*.json" -o -name "printer.cfg.save_config")
        for file in $files; do
            file=$(basename $file)

            # check to see if we need to handle any legacy -k1.cfg / -k1m.cfg / -f004.cfg overrides
            base_file=$(echo "$file" | sed "s/-${model}//g")
            if [ "$base_file" = "cartographer.cfg" ] && [ -f $BASEDIR/printer_data/config/cartotouch.cfg ]; then
                base_file=cartotouch.cfg
            elif [ "$base_file" = "btteddy.cfg" ] && [ -f $BASEDIR/printer_data/config/eddyng.cfg ]; then
                base_file=eddyng.cfg
            elif [ "$base_file" = "sensorless.cfg" ] && [ -f $BASEDIR/printer_data/config/homing.cfg ]; then
              # this is for ancient migration of SENSORLESS_PARAMS
              sed -i 's/gcode_macro SENSORLESS_PARAMS/gcode_macro _SENSORLESS_PARAMS/g' $overrides_dir/sensorless.cfg
              # this is for recent migration of sensorless.cfg to homing.cfg
              sed -i 's/gcode_macro _SENSORLESS_PARAMS/gcode_macro _HOMING_PARAMS/g' $overrides_dir/sensorless.cfg
              base_file=homing.cfg
            elif [ "$base_file" = "homing_override.cfg" ] && [ -f $BASEDIR/printer_data/config/homing.cfg ]; then
               # for rpi migration from homing_override.cfg to homing.cfg
              sed -i 's/gcode_macro _SENSORLESS_PARAMS/gcode_macro _HOMING_PARAMS/g' $overrides_dir/homing_override.cfg
              base_file=homing.cfg
            fi

            if [ "$file" != "$base_file" ] && [ -f "$BASEDIR/pellcorp/k1/$base_file" ] && [ -f $BASEDIR/printer_data/config/${base_file} ]; then
                $CONFIG_HELPER --file ${base_file} --overrides $overrides_dir/$file || exit $?
            elif [ "$file" != "$base_file" ] && [ -f "$BASEDIR/pellcorp/config/$base_file" ] && [ -f $BASEDIR/printer_data/config/${base_file} ]; then
                $CONFIG_HELPER --file ${base_file} --overrides $overrides_dir/$file || exit $?
            elif [ "$base_file" = "webcam.ini" ]; then
                $CONFIG_HELPER --file ${base_file} --overrides $overrides_dir/$file || exit $?
            elif [ "$file" = "moonraker.secrets" ]; then
                echo "INFO: Restoring $BASEDIR/printer_data/$file ..."
                cp $overrides_dir/$file $BASEDIR/printer_data/
            elif [ "$file" = "grumpyscreen.ini" ]; then
                echo "INFO: Restoring $BASEDIR/printer_data/config/$file ..."

                # delete a bunch of stuff we no longer support in grumpyscreen.ini
                sed -i '/# if you do not have MMU you can hide the MMU button/d' $BASEDIR/pellcorp-overrides/grumpyscreen.ini
                sed -i '/hide_mmu.*/d' $BASEDIR/pellcorp-overrides/grumpyscreen.ini
                sed -i '/# if you do not have spoolman you can hide the spoolman button/d' $BASEDIR/pellcorp-overrides/grumpyscreen.ini
                sed -i '/hide_spoolman.*/d' $BASEDIR/pellcorp-overrides/grumpyscreen.ini

                sed -i '/# afc = .*/d' $BASEDIR/pellcorp-overrides/grumpyscreen.ini
                sed -i '/# none = no MMU.*/d' $BASEDIR/pellcorp-overrides/grumpyscreen.ini
                sed -i '/backend:.*/d' $BASEDIR/pellcorp-overrides/grumpyscreen.ini

                # no longer support configuring the invert z icon
                sed -i '/invert_z_icon/d' $BASEDIR/pellcorp-overrides/grumpyscreen.ini

                cp $overrides_dir/$file $BASEDIR/printer_data/config/
            elif [ "$file" = "calibration.json" ]; then
                echo "INFO: Restoring $BASEDIR/grumpyscreen/$file ..."
                cp $overrides_dir/$file $BASEDIR/grumpyscreen/$file
            elif [ "$file" = "KAMP_Settings.cfg" ]; then # KAMP_Settings.cfg is gone apply any overrides to start_end.cfg
                # remove any overrides for these values which do not apply to Smart Park and Line Purge
                sed -i '/variable_verbose_enable/d' $BASEDIR/pellcorp-overrides/KAMP_Settings.cfg
                sed -i '/variable_mesh_margin/d' $BASEDIR/pellcorp-overrides/KAMP_Settings.cfg
                sed -i '/variable_fuzz_amount/d' $BASEDIR/pellcorp-overrides/KAMP_Settings.cfg
                sed -i '/variable_probe_dock_enable/d' $BASEDIR/pellcorp-overrides/KAMP_Settings.cfg
                sed -i '/variable_attach_macro/d' $BASEDIR/pellcorp-overrides/KAMP_Settings.cfg
                sed -i '/variable_detach_macro/d' $BASEDIR/pellcorp-overrides/KAMP_Settings.cfg

                $CONFIG_HELPER --file start_end.cfg --overrides $overrides_dir/$file || exit $?
            elif [ "$file" = "fan_control.cfg" ]; then # we are going to apply fan control overrides to printer.cfg now
                $CONFIG_HELPER --file printer.cfg --overrides $overrides_dir/$file || exit $?
            elif [ -L $BASEDIR/printer_data/config/$file ] || [ "$file" = "belts_calibration.cfg" ]; then
                echo "WARN: Ignoring $file ..."
            elif [ -f "$BASEDIR/pellcorp-backups/$file" ] || [ -f "$BASEDIR/pellcorp/config/$file" ] || [ -f "$BASEDIR/pellcorp/k1/$file" ]; then
                if [ -f $BASEDIR/printer_data/config/$file ]; then
                    if [ "$file" = "printer.cfg" ]; then
                        $CONFIG_HELPER --file $file --overrides $overrides_dir/$file || exit $?

                        # for legacy installations get rid of the btteddy_zoffset
                        if grep -q "^\[include btteddy_zoffset.cfg\]" "$BASEDIR/printer_data/config/printer.cfg"; then
                          $CONFIG_HELPER --remove-include "btteddy_zoffset.cfg" || exit $?
                        fi

                        # migrating the probe fragments, actually we are just going to be dropping the section
                        # and we might miss migrating a manually modified z-offset, but if users had followed the
                        # docs the z_offset would be defined in the save config so im just going to assume they did the right thing
                        if [ "$probe" = "bltouch" ]; then
                          if grep -q "^\[bltouch\]" "$BASEDIR/printer_data/config/printer.cfg"; then
                            echo "WARN: Migrating bltouch.cfg from printer.cfg ..."
                            $CONFIG_HELPER --remove-section "bltouch"
                          fi
                        elif [ "$probe" = "microprobe" ] || [ "$probe" = "klicky" ]; then
                          if grep -q "^\[probe\]" "$BASEDIR/printer_data/config/printer.cfg"; then
                            echo "WARN: Migrating ${probe}.cfg from printer.cfg ..."
                            $CONFIG_HELPER --remove-section "probe"
                          fi
                        elif [ "$probe" = "cartotouch" ]; then
                          if grep -q "^\[scanner\]" $BASEDIR/printer_data/config/printer.cfg; then
                            echo "WARN: Migrating cartotouch.cfg from printer.cfg ..."
                            $CONFIG_HELPER --remove-section "scanner"
                          fi
                        elif [ "$probe" = "cartographer" ]; then
                          if grep -q "^\[cartographer\]" "$BASEDIR/printer_data/config/printer.cfg"; then
                            echo "WARN: Migrating cartographer.cfg from printer.cfg ..."
                            $CONFIG_HELPER --remove-section "cartographer"
                          fi
                        elif [ "$probe" = "beacon" ]; then
                          if grep -q "^\[beacon\]" "$BASEDIR/printer_data/config/printer.cfg"; then
                            echo "WARN: Migrating beacon.cfg from printer.cfg ..."
                            $CONFIG_HELPER --remove-section "beacon"
                          fi
                        elif [ "$probe" = "btteddy" ]; then
                          if grep -q "^\[probe_eddy_current btt_eddy\]" "$BASEDIR/printer_data/config/printer.cfg"; then
                            echo "WARN: Migrating btteddy.cfg from printer.cfg ..."
                            $CONFIG_HELPER --remove-section "probe_eddy_current btt_eddy"
                          fi
                        elif [ "$probe" = "eddyng" ]; then
                          if grep -q "^\[probe_eddy_ng btt_eddy\]" "$BASEDIR/printer_data/config/printer.cfg"; then
                            echo "WARN: Migrating eddyng.cfg from printer.cfg ..."
                            $CONFIG_HELPER --remove-section "probe_eddy_ng btt_eddy"
                          fi
                        elif [ "$probe" = "loadcells" ]; then
                          if grep -q "^\[load_cell_probe\]" "$BASEDIR/printer_data/config/printer.cfg"; then
                            echo "WARN: Migrating loadcells.cfg from printer.cfg ..."
                            $CONFIG_HELPER --remove-section "load_cell_probe"
                          fi
                        fi

                        if [ "$probe" != "loadcells" ]; then
                          if grep -q "^\[load_cell_probe\]" "$BASEDIR/printer_data/config/printer.cfg"; then
                            echo "WARN: Migrating loadcells_zoffset.cfg from printer.cfg ..."
                            $CONFIG_HELPER --remove-section "load_cell_probe"
                          fi
                        fi
                    else
                      if [ "$file" = "homing.cfg" ]; then
                        tmc_driver=$($CONFIG_HELPER --list-sections tmc% | grep stepper_x | awk -F ' ' '{print $1}')
                        if [ -n "$tmc_driver" ]; then
                          override_home_current=$($CONFIG_HELPER --file $BASEDIR/pellcorp-overrides/homing.cfg --get-section-entry "gcode_macro _HOMING_PARAMS" "variable_homing_current")
                          if [ -n "$override_home_current" ]; then
                            echo "WARN: Migrating homing.cfg homing current to printer.cfg ..."
                            for stepper in stepper_x stepper_y stepper_y1; do
                              if $CONFIG_HELPER --section-exists "$tmc_driver $stepper"; then
                                if $CONFIG_HELPER --section-entry-contains "$stepper" "endstop_pin" "${tmc_driver}_${stepper}:virtual_endstop"; then
                                  $CONFIG_HELPER --replace-section-entry "$tmc_driver $stepper" "home_current" "$override_home_current" || exit $?
                                fi
                              fi
                            done
                          fi

                          x_homing_retract_dist=$($CONFIG_HELPER --file $BASEDIR/pellcorp-overrides/homing.cfg --get-section-entry "gcode_macro _HOMING_PARAMS" "variable_homing_move_away_x")
                          if [ -n "$x_homing_retract_dist" ]; then
                            if $CONFIG_HELPER --section-exists "stepper_x"; then
                              if $CONFIG_HELPER --section-entry-contains "stepper_x" "endstop_pin" "${tmc_driver}_stepper_x:virtual_endstop"; then
                                current_homing_retract_dist=$($CONFIG_HELPER --get-section-entry "stepper_x" "homing_retract_dist" --default-value "0" --integer)
                                if [ $current_homing_retract_dist -lt $x_homing_retract_dist ]; then
                                   echo "WARN: Migrating homing.cfg homing retract distance for stepper_x to printer.cfg ..."
                                   $CONFIG_HELPER --replace-section-entry "stepper_x" "homing_retract_dist" "$x_homing_retract_dist" || exit $?
                                fi
                              fi
                            fi
                          fi
                          y_homing_retract_dist=$($CONFIG_HELPER --file $BASEDIR/pellcorp-overrides/homing.cfg --get-section-entry "gcode_macro _HOMING_PARAMS" "variable_homing_move_away_y")
                          if [ -n "$y_homing_retract_dist" ]; then
                            for stepper in stepper_y stepper_y1; do
                              if $CONFIG_HELPER --section-exists "$stepper"; then
                                if $CONFIG_HELPER --section-entry-contains "$stepper" "endstop_pin" "${tmc_driver}_${stepper}:virtual_endstop"; then
                                  current_homing_retract_dist=$($CONFIG_HELPER --get-section-entry "stepper_y" "homing_retract_dist" --default-value "0" --integer)
                                  if [ $current_homing_retract_dist -lt $y_homing_retract_dist ]; then
                                    echo "WARN: Migrating homing.cfg homing retract distance for $stepper to printer.cfg ..."
                                    $CONFIG_HELPER --replace-section-entry "$stepper" "homing_retract_dist" "$y_homing_retract_dist" || exit $?
                                  fi
                                fi
                              fi
                            done
                          fi
                        fi
                      fi
                      $CONFIG_HELPER --file $file --overrides $overrides_dir/$file || exit $?
                    fi

                    if [ "$file" = "moonraker.conf" ]; then  # we moved cartographer to a separate cartographer.conf include
                        $CONFIG_HELPER --file moonraker.conf --remove-section "update_manager cartographer"
                    fi
                fi
            elif [ "$file" != "printer.cfg.save_config" ]; then
                echo "INFO: Restoring $BASEDIR/printer_data/config/$file ..."
                cp $overrides_dir/$file $BASEDIR/printer_data/config/
            fi
            # fixme - we currently have no way to know if the file was updated assume if we got here it was
            return_status=1
        done

        if [ -f $overrides_dir/moonraker.asvc ]; then
            echo "INFO: Applied additions to $BASEDIR/printer_data/moonraker.asvc"
            cat $overrides_dir/moonraker.asvc >> $BASEDIR/printer_data/moonraker.asvc
        fi

        # we want to apply the save config last
        if [ -f $overrides_dir/printer.cfg.save_config ]; then
            # if the printer.cfg already has SAVE_CONFIG skip applying it again
            if ! grep -q "#*# <---------------------- SAVE_CONFIG ---------------------->" $BASEDIR/printer_data/config/printer.cfg; then
                echo
                echo "INFO: Applying save config state to $BASEDIR/printer_data/config/printer.cfg"
                echo "" >> $BASEDIR/printer_data/config/printer.cfg
                cat $overrides_dir/printer.cfg.save_config >> $BASEDIR/printer_data/config/printer.cfg

                if [ -n "$old_probe" ] && [ -n "$probe" ] && [ "$old_probe" != "$probe" ]; then
                  echo
                  echo "INFO: Removing $old_probe save config ..."
                  $BASEDIR/pellcorp/tools/cleanup-save-config.sh $old_probe
                fi

                if grep -q "temperature_probe btt_eddy" $BASEDIR/printer_data/config/printer.cfg; then
                  $SAVE_CONFIG_HELPER --remove-section 'temperature_probe btt_eddy'
                fi

                # this section actually needs to run every time it ensures for various probes we comment out
                # the default value so that the save config value applies cleanly
                if [ "$probe" = "bltouch" ]; then
                  if $CONFIG_HELPER --save-config --section-entry-exists "bltouch" "z_offset"; then
                    $CONFIG_HELPER --file "bltouch.cfg" --comment-section-entry "bltouch" "z_offset"
                  fi
                elif [ "$probe" = "microprobe" ] || [ "$probe" = "klicky" ]; then
                  if $CONFIG_HELPER --save-config --section-entry-exists "probe" "z_offset"; then
                    $CONFIG_HELPER --file "${probe}.cfg" --comment-section-entry "probe" "z_offset"
                  fi
                elif [ "$probe" = "cartotouch" ]; then
                  for entry in mode scanner_touch_z_offset; do
                    if $CONFIG_HELPER --save-config --section-entry-exists "scanner" "$entry"; then
                      $CONFIG_HELPER --file "cartotouch.cfg" --comment-section-entry "scanner" "$entry"
                    fi
                  done
                elif [ "$probe" = "loadcells" ]; then
                  if $CONFIG_HELPER --save-config --section-entry-exists "load_cell_probe" "z_offset"; then
                    $CONFIG_HELPER --file "loadcells.cfg" --comment-section-entry "load_cell_probe" "z_offset"
                  fi
                fi

                if [ "$probe" != "loadcells" ]; then
                  if $CONFIG_HELPER --save-config --section-entry-exists "load_cell_probe" "z_offset"; then
                    $CONFIG_HELPER --file "loadcells_zoffset.cfg" --comment-section-entry "load_cell_probe" "z_offset"
                  fi
                fi

                return_status=1
            else
                echo "WARN: Skipped applying save config state to $BASEDIR/printer_data/config/printer.cfg"
            fi
        fi

        # these files are not used anymore
        if [ "$probe" = "btteddy" ]; then
          [ -f $BASEDIR/printer_data/config/variables.cfg ] && rm $BASEDIR/printer_data/config/variables.cfg
          [ -f $BASEDIR/printer_data/config/btteddy_zoffset.cfg ] && rm $BASEDIR/printer_data/config/btteddy_zoffset.cfg
        fi

        if [ -d /tmp/overrides.$$ ]; then
            rm -rf /tmp/overrides.$$
        fi
        sync
    fi
    return $return_status
}

mkdir -p $BASEDIR/backups/

old_probe=$1
probe=$2
apply_overrides "${old_probe}" "${probe}"

exit $?
