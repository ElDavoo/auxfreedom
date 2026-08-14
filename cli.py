#!/usr/bin/env python3
"""Command line for AUX / AC Freedom accounts.

    ./cli.py list                      # families and devices
    ./cli.py state                     # live state of the first device
    ./cli.py on | off
    ./cli.py temp 22
    ./cli.py mode cool|heat|auto|dry|fan
    ./cli.py bind --mac AA:BB:CC:DD:EE:FF --name "Bedroom" --aeskey <32hex>
    ./cli.py unbind --did <did>

Credentials come from a config file (default ./config.json, or $AUXFREEDOM_CONFIG):

    {"email": "you@example.com", "password": "...", "region": "eu"}
"""

from __future__ import annotations

import argparse
import json
import os
import sys

from auxfreedom import AuxCloud
from auxfreedom.bind import add_endpoint, delete_endpoint, did_from_mac, make_endpoint
from auxfreedom.control import AuxControlError, AuxDevice, describe, query_online


def load_config(path: str | None) -> dict:
    path = path or os.environ.get("AUXFREEDOM_CONFIG", "config.json")
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def connect(cfg: dict) -> AuxCloud:
    cloud = AuxCloud(region=cfg.get("region", "eu"))
    cloud.login(cfg["email"], cfg["password"])
    return cloud


def first_family(cloud: AuxCloud) -> str:
    fams = cloud.families()
    if not fams:
        raise SystemExit("account has no families")
    return fams[0]["familyid"]


def cmd_list(cloud, args) -> int:
    for fam in cloud.families():
        fid = fam["familyid"]
        print(f"family {fam.get('name')!r}  id={fid}")
        for e in cloud.devices(fid):
            online = query_online(cloud, e["endpointId"], e.get("devSession", ""))
            print(f"  - {e.get('friendlyName')!r}  did={e['endpointId']}  "
                  f"mac={e.get('mac')}  online={online}")
    return 0


def cmd_state(cloud, args) -> int:
    fid = first_family(cloud)
    devs = cloud.devices(fid)
    if not devs:
        raise SystemExit("no devices")
    dev = AuxDevice(cloud, devs[0])
    print(f"{devs[0].get('friendlyName')}: {describe(dev.get())}")
    return 0


def _first_device(cloud) -> AuxDevice:
    devs = cloud.devices(first_family(cloud))
    if not devs:
        raise SystemExit("no devices")
    return AuxDevice(cloud, devs[0])


def cmd_power(cloud, args) -> int:
    _first_device(cloud).set_power(args.cmd == "on")
    print(f"turned {args.cmd}")
    return 0


def cmd_temp(cloud, args) -> int:
    _first_device(cloud).set_temperature(float(args.value))
    print(f"target set to {args.value}C")
    return 0


def cmd_mode(cloud, args) -> int:
    _first_device(cloud).set_mode(args.value)
    print(f"mode set to {args.value}")
    return 0


def cmd_bind(cloud, args) -> int:
    fid = first_family(cloud)
    did = args.did or did_from_mac(args.mac)
    endpoint = make_endpoint(did, args.mac.replace(":", "").replace("-", "").lower(),
                             args.name, args.aeskey)
    out = add_endpoint(cloud, fid, endpoint)
    print(f"bind: status={out.get('status')} msg={out.get('msg')}")
    return 0 if out.get("status") == 0 else 1


def cmd_unbind(cloud, args) -> int:
    out = delete_endpoint(cloud, first_family(cloud), args.did)
    print(f"unbind: status={out.get('status')} msg={out.get('msg')}")
    return 0 if out.get("status") == 0 else 1


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--config")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("list")
    sub.add_parser("state")
    sub.add_parser("on")
    sub.add_parser("off")
    p = sub.add_parser("temp"); p.add_argument("value")
    p = sub.add_parser("mode"); p.add_argument("value", choices=["cool", "heat", "auto", "dry", "fan"])
    p = sub.add_parser("bind")
    p.add_argument("--mac", required=True)
    p.add_argument("--name", default="Air conditioner")
    p.add_argument("--aeskey", required=True, help="32-hex device key from a real pairing")
    p.add_argument("--did", help="override; defaults to 20 zeros + MAC")
    p = sub.add_parser("unbind"); p.add_argument("--did", required=True)

    args = parser.parse_args()
    cloud = connect(load_config(args.config))

    handlers = {
        "list": cmd_list, "state": cmd_state, "on": cmd_power, "off": cmd_power,
        "temp": cmd_temp, "mode": cmd_mode, "bind": cmd_bind, "unbind": cmd_unbind,
    }
    args.cmd = args.command
    try:
        return handlers[args.command](cloud, args)
    except AuxControlError as err:
        print(f"error: {err}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
