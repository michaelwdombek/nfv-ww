# nfvww.pi

Home Assistant OS on a Raspberry Pi 4 or 5, in two steps:

1. Role `media` (`playbooks/flash.yml`): write the image to an SD card or USB SSD on the laptop.
2. Role `homeassistant` (`playbooks/homeassistant.yml`): set up the new instance over its API.

The hosts come from the inventory of this repository (group `homeassistant`); every host needs
`pi_os: haos` and `pi_model: 4` or `5`. A Pi 5 can boot from an NVMe SSD: see
[Raspberry Pi 5 with NVMe](#raspberry-pi-5-with-nvme).

## Role `media`: write a card or SSD

Runs on the laptop (`flash.yml`, `hosts: localhost`), root only for the disk work (`-K`).

```bash
ansible-playbook ansible_collections/nfvww/pi/playbooks/flash.yml -K -e pi_host=ha-01
ansible-playbook ansible_collections/nfvww/pi/playbooks/flash.yml -K \
  -e pi_host=ha-01 -e pi_device=/dev/disk/by-id/usb-<...>
```

1. Without `pi_device` it lists the USB disks and SD cards with what is on them now, and asks
   for the number of the one to write:

   ```
   Disks that can be written for ha-01:
     1) SD card SM32G, 31.9 GB: Home Assistant OS (hassos-boot, hassos-overlay, hassos-data)
        /dev/disk/by-id/mmc-SM32G_0x00000000
   Not usable:
     -  USB disk ..., 2000.4 GB: 3 partitions: ext4 ... Not usable: mounted at /home/...
   ```

   The OS names come from partition labels (`media_known_labels`). An empty card reader shows
   up as "no card inserted". With `-e media_confirm=false`, `pi_device` is required.
2. Downloads the image to `~/.cache/nfvww-pi/` and checks it against the pinned sha256. A cached
   file with the right checksum is reused.
3. Checks the disk and refuses anything but a USB disk or an SD card, or a disk with partitions
   mounted outside `/run/media` or held by LVM, RAID or LUKS. Desktop automounts are unmounted.
4. Shows device, model, size and current content, and asks for the host name
   (`-e media_confirm=false` skips that).
5. `wipefs`, then writes the image with `dd`. Home Assistant OS needs no first-boot files.
   With `pi_boot: nvme` and `pi_pcie_probe` (or `pi_pcie_gen3`), it adds `dtparam=pciex1`
   (and `dtparam=pciex1_gen=3`) to `config.txt` on `hassos-boot`, in a marked `[all]` block.
   With `pi_network` it adds a static address and/or Wi-Fi, see below.

At the end it prints the next steps.

New Home Assistant OS release: change URL and checksum in `roles/media/defaults/main.yml`
(the checksum is the digest of the GitHub release asset).

### Static address

Default is DHCP (use a reservation). For a static IPv4 address on the wired port, in the host vars:

```yaml
ansible_host: 192.0.2.10
pi_network:
  address: 192.0.2.10/24
  gateway: 192.0.2.1
  dns: [192.0.2.1]       # optional, default: the gateway
```

`flash.yml` writes it as a NetworkManager profile to `CONFIG/network/` on `hassos-boot`; Home
Assistant OS imports it on the first boot and deletes `CONFIG`. It only takes effect when
flashing; later changes: Settings > System > Network. Tested on a Pi 5 over Wi-Fi (below); the
wired profile is imported the same way.

### Wi-Fi

A Pi without a cable: `pi_network.wifi`, with or without a static address (without
`address`/`gateway`: DHCP, so use a reservation). The password comes from the vault.

```yaml
ansible_host: 192.0.2.10
pi_network:
  address: 192.0.2.10/24     # optional; leave out address, gateway and dns for DHCP
  gateway: 192.0.2.1
  wifi:
    ssid: MyNetwork
    psk: "{{ vault_pi_wifi_psk }}"
    security: wpa2           # wpa2 (default): WPA2, or WPA2/WPA3 mixed; wpa3: WPA3 only
    # hidden: true           # SSID not broadcast
```

Only the Wi-Fi profile is written; the wired port keeps the Home Assistant OS default (DHCP).
The SSID and password are checked before anything is written (1-32 characters; 8-63
printable ASCII characters or 64 hexadecimal digits; no control characters, no leading or
trailing spaces) and are never printed. Until the first boot the password is on `hassos-boot` in
plain text, so do not leave the disk lying around. If the Pi never shows up, the SSID or
password is probably wrong: plug in a cable (DHCP) and fix it in Settings > System > Network.
Tested on a Raspberry Pi 5 with Home Assistant OS 18.5 (WPA2, static address): it was on the
network at the first boot.

## Raspberry Pi 5 with NVMe

Tested once: Home Assistant OS 18.5 on a Pi 5 in an Argon NEO 5 M.2 NVMe case booted from the
NVMe **without the bootloader card**, with the bootloader the Pi came with (its settings were not
read) and `dtparam=pciex1` (from `pi_pcie_probe`) in `config.txt`. Raspberry Pi's documentation
says the bootloader needs `PCIE_PROBE=1` for boards without HAT+, so a Pi with an older or
changed bootloader may still need the card (step 3). The card itself is not tested on hardware
yet: it is built and read back on the laptop.

Host vars:

```yaml
pi_model: 5
pi_boot: nvme
pi_pcie_probe: true    # NVMe boards without HAT+ (e.g. Argon NEO 5 M.2 NVMe); HAT+ boards: false
pi_pcie_gen3: false    # optional, faster, not certified by Raspberry Pi
```

1. **Image on the NVMe**: put the SSD into a USB enclosure on the laptop (an NVMe in the
   laptop's own M.2 slot is refused on purpose) and run `flash.yml` as usual.
2. SSD into the Pi, no SD card, power on (a screen on HDMI helps), then `homeassistant.yml`. It
   waits until Home Assistant answers.
3. **Bootloader card**, only if the Pi does not boot from the NVMe (on HDMI the bootloader
   screen keeps trying SD and USB). Once per Pi, any SD card:

   ```bash
   ansible-playbook ansible_collections/nfvww/pi/playbooks/flash.yml -K -e pi_host=ha-01 -e media_target=bootloader
   ```

   Downloads `pieeprom-*.bin`, `recovery.bin` and `rpi-eeprom-config` from a pinned
   `raspberrypi/rpi-eeprom` commit (checked by sha256), keeps the image's own config and sets
   only `BOOT_ORDER=0xf416` (NVMe, SD, USB) and, with `pi_pcie_probe`, `PCIE_PROBE=1`. It reads
   the config back from `pieeprom.upd`, writes `pieeprom.sig` (sha256 and time, as
   `rpi-eeprom-digest` does without a key) and puts the three files on a new FAT32 partition.
   Needs `python3`, `sfdisk` and `mkfs.vfat` on the laptop.

   On the Pi 5: card in, power on, wait for a green screen (HDMI) and a fast blinking LED,
   power off, card out. A red screen means the update failed: the old bootloader stays.
   Argon's own script for the NEO 5 sets the same `BOOT_ORDER` and `PCIE_PROBE`, plus
   `BOOT_UART=1`, `WAKE_ON_GPIO=0` and `POWER_OFF_ON_HALT=1`, which this role leaves as they are.

   Then the NVMe back in, no SD card, power on.

New bootloader release: change `media_eeprom_commit`, the file name and the checksums in
`roles/media/defaults/main.yml`.

## Role `homeassistant`: set up a new Home Assistant

Runs on the controller against the `homeassistant` group, over the Home Assistant API, with
[`egors.homeassistant`](https://github.com/Egor-S/homeassistant-ansible) (pinned to a reviewed
commit in `requirements.yml`: review each upgrade before changing it) and `websocket-client`
on the controller.

```bash
ansible-playbook ansible_collections/nfvww/pi/playbooks/homeassistant.yml -l ha-01
```

A new instance: run it right after the first boot, **before** anyone opens the setup page. It
first waits until Home Assistant answers (`homeassistant_wait_timeout`, default 1200 s: the
first boot downloads Home Assistant Core); `ansible_host` must be the Pi's address.
Onboarding works only once, and whoever completes it becomes the owner. If the owner exists
already and the role cannot log in as it, the role stops before changing anything and says
so. Every step is idempotent, so later runs only bring back settings that changed.

`--check` stops after onboarding while onboarding is pending. Once there is an owner, `--check`
still logs in, and that creates a token (valid one day) in Home Assistant.

1. Onboarding: creates the owner (`homeassistant_owner_username`, password from the vault).
2. Logs in as the owner; the token lasts one day and is never written anywhere.
   Then areas (`homeassistant_areas`, a list of names; unset: the default rooms stay). On a new
   instance the default rooms are replaced by the list; later runs only add missing ones.
3. Core configuration: name (`homeassistant_location_name`, default: the inventory name),
   location (`homeassistant_latitude` / `_longitude`, left alone when unset), time zone,
   country, currency, units, internal URL.
4. Analytics: all off.
5. Users without admin rights (`homeassistant_users`); a password is set only on creation.
6. Automatic backups: daily, encrypted with `homeassistant_backup_password`, to
   `homeassistant_backup_agent_ids` (default `hassio.local`, the Pi itself).
7. Terminal & SSH add-on with `homeassistant_ssh_authorized_keys` (default:
   `common_authorized_keys`), key login only, port 22. Uses `nfvww.pi.ha_addon` (WebSocket
   `supervisor/api`): the REST proxy `/api/hassio/...` refuses add-on install, options and
   start, even for an admin. `homeassistant_ssh_addon: false` skips it.
8. Zigbee (ZHA) on `homeassistant_zha_device` (a `/dev/serial/by-id/...` path; unset: no
   ZHA). Runs only while there is no ZHA entry: it forms a new network, and running it again
   would drop every paired device. Plain REST calls (`tasks/zha.yml`), because the flow
   forms the network in a progress step, which `egors.homeassistant.config_entry` stops on.
   Afterwards Home Assistant still lists the radio under Discovered (ZHA keeps it, for
   moving to a new radio). Click **Ignore** there: accepting it reconfigures the network.
9. Or Zigbee2MQTT on `homeassistant_zigbee2mqtt_port` (`tcp://<address>:<port>` for a network
   radio, or a `/dev/serial/by-id/...` path; unset: no Zigbee2MQTT; not together with ZHA):
   Mosquitto add-on, MQTT integration, Zigbee2MQTT add-on, then its Zigbee network
   (`homeassistant_zigbee2mqtt_channel`, `_network_key`, `_pan_id`, `_ext_pan_id`). The network is
   set on the first start only, with `nfvww.pi.zigbee2mqtt_onboarding`; later changes are not
   applied, because they would drop every paired device. Joining stays off: allow it in the
   Zigbee2MQTT page while pairing. Tested on a Pi 4 with a network radio (`zstack`).

Secrets (`inventory/group_vars/homeassistant/vault.yml`, git-ignored, at least 16 characters
each; template: `vault.yml.example` next to it): `vault_homeassistant_owner_password`,
`vault_homeassistant_backup_password`, for Zigbee2MQTT `vault_homeassistant_zigbee2mqtt_network_key`
(32 hexadecimal digits: `openssl rand -hex 16`) and one per user in `homeassistant_users`
(`vault_homeassistant_<username>_password`, mapped in the host vars). Keep the backup key in a
password manager too: without it no encrypted backup can be restored.

```bash
cp inventory/group_vars/homeassistant/vault.yml.example inventory/group_vars/homeassistant/vault.yml
# fill in the values, then:
ansible-vault encrypt inventory/group_vars/homeassistant/vault.yml
ansible-vault edit inventory/group_vars/homeassistant/vault.yml
```

Tested against the Home Assistant 2026.12.2 container (fresh onboarding, second run 0 changed,
restart, owner created by someone else, ZHA without a radio). The container has no
Supervisor and no radio, so the Terminal & SSH add-on, ZHA on the real radio and automatic
backups are **not tested yet**.

Restoring a backup instead of setting up a new instance: open the setup page, choose
"Upload backup" and enter the backup encryption key; do not run this role first.
