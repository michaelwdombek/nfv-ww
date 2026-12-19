#!/usr/bin/python
# -*- coding: utf-8 -*-
# GNU General Public License v3.0+ (see https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

DOCUMENTATION = r"""
module: ha_addon
short_description: Install, configure and start a Home Assistant OS add-on
description:
  - Manages a Supervisor add-on through the WebSocket command C(supervisor/api) of Home Assistant Core.
  - The REST proxy C(/api/hassio/...) refuses install, options and start, even for an admin
    (C(PATHS_ADMIN) in C(homeassistant/components/hassio/http.py)), so it is not used.
  - Uses the connection code of C(egors.homeassistant); the token must belong to an admin.
  - O(options) is merged into the add-on's current options, so options not given are kept.
options:
  url:
    description: Base URL of Home Assistant, for example V(http://192.0.2.10).
    type: str
    required: true
  token:
    description: Access token of an admin user, for example from C(egors.homeassistant.login).
    type: str
    required: true
  validate_certs:
    description: Whether to validate TLS certificates for an V(https) O(url).
    type: bool
    default: true
  timeout:
    description: Timeout in seconds for one request; install and start may take minutes.
    type: int
    default: 600
  repository:
    description:
      - URL of the add-on repository that holds O(slug), added to the add-on store when it is missing.
      - Not needed for the add-ons of Home Assistant itself (C(core_...)).
    type: str
  slug:
    description: Add-on slug, for example V(core_ssh) (Terminal & SSH).
    type: str
    required: true
  state:
    description: V(started) installs, configures and starts; V(present) does not start it.
    type: str
    choices: [started, present]
    default: started
  options:
    description: Add-on options to set (merged into the current ones).
    type: dict
    default: {}
  network:
    description: 'Host ports by container port, for example C({"22/tcp": 22}). Only the given ports are changed.'
    type: dict
  boot:
    description: Start the add-on when Home Assistant OS boots.
    type: str
    choices: [auto, manual]
requirements:
  - websocket-client
  - egors.homeassistant
notes:
  - "Runs on the controller (C(delegate_to: localhost))."
  - Check mode reports the changes without making them.
"""

EXAMPLES = r"""
- name: Terminal & SSH with key login only
  nfvww.pi.ha_addon:
    url: http://192.0.2.10
    token: "{{ ha_login.token }}"
    slug: core_ssh
    options:
      authorized_keys: "{{ common_authorized_keys }}"
      password: ""
    network: {"22/tcp": 22}
    boot: auto
  delegate_to: localhost
"""

RETURN = r"""
addon:
  description: Slug, version, state, boot and network of the add-on after the run.
  returned: always
  type: dict
changed_parts:
  description: What was changed (repository, install, options, network, boot, start).
  returned: always
  type: list
  elements: str
"""

from ansible_collections.egors.homeassistant.plugins.module_utils.api import HomeAssistantModule


class Supervisor:
    def __init__(self, module):
        self.module = module

    def api(self, endpoint, method="get", data=None):
        params = dict(endpoint=endpoint, method=method, timeout=self.module.params["timeout"])
        if data is not None:
            params["data"] = data
        result = self.module.call("supervisor/api", **params)
        # Core answers with the Supervisor's "data"; unwrap the full envelope too, should it come.
        if isinstance(result, dict) and result.get("result") == "ok" and "data" in result:
            result = result["data"]
        return result if result is not None else {}


def summary(info):
    return dict((key, info.get(key)) for key in ("slug", "name", "version", "state", "boot", "network"))


def main():
    module = HomeAssistantModule(
        dict(
            repository=dict(type="str"),
            slug=dict(type="str", required=True),
            state=dict(type="str", choices=["started", "present"], default="started"),
            options=dict(type="dict", default={}),
            network=dict(type="dict"),
            boot=dict(type="str", choices=["auto", "manual"]),
            # Override the egors default (10 s): install and start wait for the Supervisor.
            timeout=dict(type="int", default=600),
        ),
        supports_check_mode=True,
    )
    p = module.params
    sv = Supervisor(module)
    slug = p["slug"]
    changed = []

    if p["repository"]:
        def key(source):
            return (source or "").lower().rstrip("/")

        repositories = sv.api("/store/repositories")
        if key(p["repository"]) not in [key(r.get("source")) for r in repositories]:
            changed.append("repository")
            if module.check_mode:
                # The store does not know the add-on yet, so there is nothing more to compare.
                module.exit_json(changed=True, changed_parts=changed + ["install"],
                                 addon=dict(slug=slug, state="not installed"))
            sv.api("/store/repositories", method="post", data=dict(repository=p["repository"]))

    store = sv.api("/store/addons/%s" % slug)
    if not store.get("installed"):
        changed.append("install")
        if module.check_mode:
            module.exit_json(changed=True, changed_parts=changed, addon=dict(slug=slug, state="not installed"))
        sv.api("/store/addons/%s/install" % slug, method="post")

    info = sv.api("/addons/%s/info" % slug)

    update = {}
    current_options = info.get("options") or {}
    merged = dict(current_options, **p["options"])
    if merged != current_options:
        update["options"] = merged
        changed.append("options")
    if p["network"] is not None:
        current_network = info.get("network") or {}
        network = dict(current_network, **p["network"])
        if network != current_network:
            update["network"] = network
            changed.append("network")
    if p["boot"] is not None and p["boot"] != info.get("boot"):
        update["boot"] = p["boot"]
        changed.append("boot")

    if update and not module.check_mode:
        sv.api("/addons/%s/options" % slug, method="post", data=update)

    running = info.get("state") == "started"
    if p["state"] == "started":
        if not running:
            changed.append("start")
            if not module.check_mode:
                sv.api("/addons/%s/start" % slug, method="post")
        elif update and not module.check_mode:
            # New options take effect on restart.
            changed.append("restart")
            sv.api("/addons/%s/restart" % slug, method="post")

    if changed and not module.check_mode:
        info = sv.api("/addons/%s/info" % slug)
    module.exit_json(changed=bool(changed), changed_parts=changed, addon=summary(info))


if __name__ == "__main__":
    main()
