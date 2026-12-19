# Changelog

## 1.0.0 (unreleased)

Initial release, taken from an internal collection (roles `homeassistant` and `media` only).

- `media` role and `playbooks/flash.yml`: write Home Assistant OS 18.5 (Pi 4 or Pi 5) to an
  SD card or USB disk on the laptop, with disk discovery and safety checks.
- `pi_network`: static IPv4 address, written to the boot partition while flashing.
- `media_target=bootloader`: an SD card that updates the Raspberry Pi 5 bootloader for NVMe
  boot (`BOOT_ORDER=0xf416`, `PCIE_PROBE=1` with `pi_pcie_probe`), from a pinned
  `rpi-eeprom` commit. With `pi_boot: nvme`, the image step switches the PCIe connector on in
  `config.txt` (`pi_pcie_probe`, `pi_pcie_gen3`).
- `homeassistant_areas`: rooms of a new instance, instead of the default ones.
- `homeassistant` role, `playbooks/homeassistant.yml` and module `ha_addon`: set up a new Home
  Assistant over its API (needs `egors.homeassistant` and ansible-core 2.20), including Zigbee
  (ZHA) on `homeassistant_zha_device`. Stops with a clear message, before changing anything,
  when the owner was created by someone else. Waits until Home Assistant answers
  (`homeassistant_wait_timeout`) before onboarding.
- Zigbee2MQTT instead of ZHA (`homeassistant_zigbee2mqtt_port`): Mosquitto and Zigbee2MQTT
  add-ons, MQTT integration, and the Zigbee network on the first start (module
  `zigbee2mqtt_onboarding`). `ha_addon` can add an add-on repository (`repository`).
