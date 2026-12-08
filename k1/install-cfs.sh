#!/bin/sh

CONFIG_HELPER="/usr/data/pellcorp/tools/config-helper.py"
PATCHES=/usr/data/pellcorp/k1/patches
CONFIG_DIR=/usr/data/printer_data/config
AFC_DIR=/usr/data/AFC-Klipper-Add-On

MODEL=$(/usr/bin/get_sn_mac.sh model)
model=
if [ "$MODEL" = "CR-K1" ] || [ "$MODEL" = "K1C" ] || [ "$MODEL" = "K1 SE" ]; then
    model=k1
elif [ "$MODEL" = "CR-K1 Max" ]; then
    model=k1m
elif [ "$MODEL" = "Nebula Pad" ] && [ -f /usr/data/pellcorp-backups/printer.factory.cfg ]; then
    model=$(grep MODEL: /usr/data/pellcorp-backups/printer.factory.cfg | awk -F ':' '{print $2}')
fi

if [ ! -f $PATCHES/cfs.cfg.${model} ]; then
    echo "ERROR: CFS is not supported for your printer ($MODEL)"
    exit 1
fi

cutter_y=$(awk -F '[:,]' '/^variable_pin_loc_xy/{y=$3} /^variable_cut_move_dist/{d=$2} END{print y+d}' $PATCHES/cfs.cfg.${model})
y_max=$($CONFIG_HELPER --file $CONFIG_DIR/printer.cfg --get-section-entry "stepper_y" "position_max" | awk '{printf "%g", $1}')
# these are the Y maximums of the pellcorp firmware configs, which get raised to the CFS firmware ones
cfs_y_max=
case "$model:$y_max" in
    k1:226 | k1:227) cfs_y_max=227.5 ;;
    k1m:306) cfs_y_max=307.5 ;;
esac
if awk -v max="${cfs_y_max:-$y_max}" -v cutter="$cutter_y" 'BEGIN{exit !(max < cutter)}'; then
    echo "ERROR: AFC is not supported, your toolhead cannot reach the cutter"
    exit 1
fi

probe=$(grep "\-probe" /usr/data/pellcorp.done 2> /dev/null | awk -F '-' '{print $1}')
if [ "$probe" != "loadcells" ]; then
    # a probe behind the nozzle has a y_offset which is larger than its x_offset
    if [ -f $CONFIG_DIR/${probe}.cfg ] && awk -F '[:=]' '/^x_offset/{x=$2+0} /^y_offset/{y=$2+0} END{if (x<0) x=-x; exit !(y>x)}' $CONFIG_DIR/${probe}.cfg; then
        echo "ERROR: AFC is not supported with a rear mounted probe"
        exit 1
    fi
    echo "WARN: AFC was made and tested with load cells, please watch your printer"
fi

if [ ! -d $AFC_DIR/.git ]; then
    echo "INFO: Installing AFC ..."
    git clone --branch main https://github.com/AFCProject/AFC-Klipper-Add-On.git $AFC_DIR || exit $?
fi
ln -sf $AFC_DIR/ /root

afc_installed() {
    [ -e /usr/data/klipper/klippy/extras/AFC.py ] && grep -qsE "^\[AFC_(stepper|lane) " $CONFIG_DIR/AFC/*.cfg
}

if ! afc_installed; then
    echo
    echo "INFO: Starting the AFC installer, choose your unit and quit when it is done"
    $AFC_DIR/install-afc.sh -b main -k /usr/data/klipper -m $CONFIG_DIR/moonraker.conf -y /usr/share/klippy-env/bin -p $CONFIG_DIR || exit $?

    if ! afc_installed; then
        echo "ERROR: No AFC unit was installed"
        exit 1
    fi
fi

echo "INFO: Setting up CFS ..."
if [ -n "$cfs_y_max" ]; then
    $CONFIG_HELPER --file $CONFIG_DIR/printer.cfg --replace-section-entry "stepper_y" "position_max" "$cfs_y_max" || exit $?
fi
# --overrides only changes the sections which each file already has
for file in AFC.cfg AFC_Hardware.cfg AFC_Macro_Vars.cfg; do
    $CONFIG_HELPER --file $CONFIG_DIR/AFC/$file --overrides $PATCHES/cfs.cfg --quiet || exit $?
    $CONFIG_HELPER --file $CONFIG_DIR/AFC/$file --overrides $PATCHES/cfs.cfg.${model} --quiet || exit $?
done

# a unit file is named after the AFC unit it is for, and is applied to each config which has one
for unit in $PATCHES/units/*.cfg; do
    for file in $(grep -l "^\[$(basename $unit .cfg) " $CONFIG_DIR/AFC/*.cfg); do
        $CONFIG_HELPER --file $file --overrides $unit --quiet || exit $?
    done
done
cp $PATCHES/custom.cfg $CONFIG_DIR/AFC/custom.cfg || exit $?

if [ -f $CONFIG_DIR/loadcells_wipe.cfg ]; then
    $CONFIG_HELPER --file loadcells_wipe.cfg --replace-section-entry "gcode_macro _LOAD_CELL_WIPE_VARIABLES" "variable_cfs" "True" || exit $?
fi
sync

echo "INFO: Restarting Kalico ..."
sudo systemctl restart klipper
