# nfv-ww

Ansible for Home Assistant OS on a Raspberry Pi: write the image to an SD card or USB SSD,
then set up the new instance over its API (owner, core configuration, users, encrypted
backups, Terminal & SSH add-on, Zigbee). Details: [the collection README](ansible_collections/nfvww/pi/README.md).

## Requirements

- Raspberry Pi 4 or 5, SD card, USB SSD or (Pi 5) NVMe SSD, optionally a Zigbee radio.
- A Linux controller/laptop with Python, ansible-core 2.20 or later, `xz`, `lsblk`, `wipefs`,
  `partprobe` and sudo or su (for writing the card).

## Quickstart

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
ansible-galaxy collection install -r requirements.yml   # egors.homeassistant, pinned

cp .envrc.example .envrc            # SSH key and vault password file; then: source .envrc
# Inventory: inventory/hosts.yml (address), inventory/group_vars/all/main.yml (SSH keys),
# inventory/host_vars/ha-01.yml (location, Zigbee radio, users).
cp inventory/group_vars/homeassistant/vault.yml.example inventory/group_vars/homeassistant/vault.yml
# fill in the passwords, then:
ansible-vault encrypt inventory/group_vars/homeassistant/vault.yml

# Pi 5 from NVMe: the NVMe in a USB enclosure. Only if the Pi does not boot from it: the bootloader
# card (see the collection README):
#   ansible-playbook ansible_collections/nfvww/pi/playbooks/flash.yml -K -e pi_host=ha-01 -e media_target=bootloader
# 1. Write the card or SSD (asks which disk, and for the host name before erasing it)
ansible-playbook ansible_collections/nfvww/pi/playbooks/flash.yml -K -e pi_host=ha-01
# 2. Boot the Pi, wait until http://<address> answers, and do NOT open the setup page. Then:
ansible-playbook ansible_collections/nfvww/pi/playbooks/homeassistant.yml -l ha-01
```

Secrets never go into this repository, not even encrypted: `vault.yml` and `.envrc` are
git-ignored.

## License

GPL-3.0-or-later, see [LICENSE](LICENSE).
