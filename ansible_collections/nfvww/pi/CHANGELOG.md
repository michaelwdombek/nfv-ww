# Changelog

## 1.0.0 (unreleased)

Initial release, taken from an internal collection (roles `homeassistant` and `media` only).

- `media` role and `playbooks/flash.yml`: write Home Assistant OS 18.5 (Pi 4 or Pi 5) to an
  SD card or USB disk on the laptop, with disk discovery and safety checks.
- `homeassistant` role, `playbooks/homeassistant.yml` and module `ha_addon`: set up a new Home
  Assistant over its API (needs `egors.homeassistant` and ansible-core 2.20), including Zigbee
  (ZHA) on `homeassistant_zha_device`. Stops with a clear message, before changing anything,
  when the owner was created by someone else.
