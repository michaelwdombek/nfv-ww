# Copyright: michaelwdombek (https://github.com/michaelwdombek)
# GNU General Public License v3.0+ (see https://www.gnu.org/licenses/gpl-3.0.txt)
"""Removable disks on the laptop, described for a person picking the one to flash.

Input is `lsblk --json --bytes -o PATH,NAME,TYPE,SIZE,VENDOR,MODEL,SERIAL,TRAN,RM,ID-LINK,
FSTYPE,LABEL,PARTLABEL,MOUNTPOINTS` (tree form, no --list). Only whole disks on USB or an SD
slot are listed. Each gets:

    by_id     /dev/disk/by-id/<name> (what pi_device takes), or '' without one
    path      /dev/sdX, /dev/mmcblkN
    kind      SD card | USB stick/reader | USB disk
    name      model, or the card name from the id link (SD cards report no model)
    size      bytes;  size_gb: rounded to 0.1 GB
    content   what is on it now, e.g. "Home Assistant OS (hassos-boot, hassos-data)"
    usable    false with `reason` when it must not be written (in use, no card inserted)
"""

from __future__ import annotations

_GB = 1e9


def _label(dev):
    return dev.get("label") or dev.get("partlabel") or ""


def _walk(dev):
    for child in dev.get("children") or []:
        yield child
        yield from _walk(child)


def _name(disk):
    model = " ".join(p.strip() for p in (disk.get("vendor"), disk.get("model")) if p and p.strip())
    if model:
        return model
    link = disk.get("id-link") or ""
    # mmc-SM32G_0xf7f29d7d -> SM32G
    if link.startswith("mmc-"):
        return link[4:].rsplit("_", 1)[0]
    return disk.get("name") or "?"


def _kind(disk):
    if disk.get("tran") == "mmc" or str(disk.get("name", "")).startswith("mmcblk"):
        return "SD card"
    return "USB stick/reader" if disk.get("rm") else "USB disk"


def _content(disk, known):
    parts = [c for c in disk.get("children") or [] if c.get("type") == "part"]
    if not parts:
        if disk.get("fstype"):
            lbl = _label(disk)
            return f"{disk['fstype']} file system{' ' + repr(lbl) if lbl else ''}, no partition table"
        return "empty (no partitions)"
    labels = [_label(p) for p in parts if _label(p)]
    for entry in known or []:
        if set(labels) & set(entry.get("labels") or []):
            return f"{entry['name']} ({', '.join(labels)})"
    desc = ", ".join(
        " ".join(x for x in (p.get("fstype") or "unformatted", _label(p)) if x) for p in parts
    )
    return f"{len(parts)} partition{'s' if len(parts) != 1 else ''}: {desc}"


def _blockers(disk):
    reasons = []
    if not int(disk.get("size") or 0):
        return ["no card inserted"]
    mounts = [m for d in [disk, *_walk(disk)] for m in d.get("mountpoints") or [] if m]
    foreign = [m for m in mounts if not m.startswith("/run/media/")]
    if foreign:
        reasons.append("mounted at " + ", ".join(foreign))
    holders = [d.get("name") for d in _walk(disk) if d.get("type") != "part"]
    if holders:
        reasons.append("in use by " + ", ".join(holders) + " (LVM, RAID or LUKS)")
    if not disk.get("id-link"):
        reasons.append("no /dev/disk/by-id link")
    return reasons


def media_disks(lsblk, known_labels=None):
    """List the USB disks and SD cards in an lsblk tree (see module doc)."""
    disks = []
    for disk in (lsblk or {}).get("blockdevices") or []:
        if disk.get("type") != "disk":
            continue
        if disk.get("tran") not in ("usb", "mmc") and not str(disk.get("name", "")).startswith("mmcblk"):
            continue
        reasons = _blockers(disk)
        size = int(disk.get("size") or 0)
        link = disk.get("id-link") or ""
        disks.append({
            "by_id": f"/dev/disk/by-id/{link}" if link else "",
            "path": disk.get("path"),
            "kind": _kind(disk),
            "name": _name(disk),
            "serial": (disk.get("serial") or "").strip(),
            "size": size,
            "size_gb": round(size / _GB, 1),
            "content": _content(disk, known_labels) if size else "",
            "usable": not reasons,
            "reason": "; ".join(reasons),
        })
    return disks


def media_disk_line(disk):
    """One line for a prompt: 'SD card SM32G, 31.9 GB: Home Assistant OS (...)'."""
    head = f"{disk['kind']} {disk['name']}"
    if not disk["size"]:
        return f"{head}: {disk['reason']}"
    line = f"{head}, {disk['size_gb']} GB: {disk['content']}"
    return line if disk["usable"] else f"{line}. Not usable: {disk['reason']}"


class FilterModule:
    def filters(self):
        return {"media_disks": media_disks, "media_disk_line": media_disk_line}
