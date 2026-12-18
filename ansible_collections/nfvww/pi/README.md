# nfvww.pi

Home Assistant OS on a Raspberry Pi 4 or 5, in two steps:

1. Role `media` (`playbooks/flash.yml`): write the image to an SD card or USB SSD on the laptop.
2. Role `homeassistant` (`playbooks/homeassistant.yml`): set up the new instance over its API.

The hosts come from the inventory of this repository (group `homeassistant`); every host needs
`pi_os: haos` and `pi_model: 4` or `5`.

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

At the end it prints the next steps.

New Home Assistant OS release: change URL and checksum in `roles/media/defaults/main.yml`
(the checksum is the digest of the GitHub release asset).

## Role `homeassistant`: set up a new Home Assistant

Runs on the controller against the `homeassistant` group, over the Home Assistant API, with
[`egors.homeassistant`](https://github.com/Egor-S/homeassistant-ansible) (pinned to a reviewed
commit in `requirements.yml`: review each upgrade before changing it) and `websocket-client`
on the controller.

```bash
ansible-playbook ansible_collections/nfvww/pi/playbooks/homeassistant.yml -l ha-01
```

A new instance: run it right after the first boot, **before** anyone opens the setup page.
Onboarding works only once, and whoever completes it becomes the owner. If the owner exists
already and the role cannot log in as it, the role stops before changing anything and says
so. Every step is idempotent, so later runs only bring back settings that changed.

`--check` stops after onboarding while onboarding is pending. Once there is an owner, `--check`
still logs in, and that creates a token (valid one day) in Home Assistant.

1. Onboarding: creates the owner (`homeassistant_owner_username`, password from the vault).
2. Logs in as the owner; the token lasts one day and is never written anywhere.
3. Core configuration: name, location (`homeassistant_latitude` / `_longitude`, left alone
   when unset), time zone, country, currency, units, internal URL.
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

Secrets (`inventory/group_vars/homeassistant/vault.yml`, git-ignored, at least 16 characters
each; template: `vault.yml.example` next to it): `vault_homeassistant_owner_password`,
`vault_homeassistant_backup_password` and one per user in `homeassistant_users`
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
