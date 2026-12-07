#!/bin/sh

if ! grep -Fqs "ID=buildroot" /etc/os-release; then
  echo "FATAL: Only for execution on K1 Series"
  exit 1
fi

# this script is for internal use for testing quickly new installation
# of branch main and an update branch for various probes
/etc/init.d/S55klipper_service stop
rm /usr/share/klipper
rm -rf /overlay/upper/usr/share/klipper
rm /usr/bin/klipper_mcu
rm /overlay/upper/usr/bin/klipper_mcu
# for KE we don't remove klipper_mcu
if [ -e /overlay/upper/etc/init.d/S57klipper_mcu ]; then
rm /overlay/upper/etc/init.d/S57klipper_mcu
fi
rm /overlay/upper/etc/init.d/S55klipper_service
rm /overlay/upper/etc/init.d/S99start_app
mount -o remount /
rm -rf /usr/data/printer_data/config/*
/etc/init.d/S55klipper_service start
rm /usr/data/pellcorp.done
rm -rf /usr/data/pellcorp-overrides
rm -rf /usr/data/pellcorp-backups