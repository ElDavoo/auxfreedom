"""Add or remove a device from an AC Freedom account, without the app.

This is the part no other public implementation has. The vendor app can only add a device
through its pairing UI, which first has to *discover* the unit on the LAN — so a unit that
is provisioned but not answering discovery (or a firmware whose announcement window the app
keeps missing) can never be added through the app. The cloud call underneath has no such
requirement.

    POST /appsync/group/dev/manage?operation=add     header: familyid
    {"endpoints": [ endpoint ]}

The endpoint object carries the device identity plus a base64 ``cookie`` that holds the
"device information" the server insists on. Reversed from the app's
``EndpointUtils.device2EndpointInfo`` and ``ParamAddEndpoint`` / ``BLEndpointInfo``.
"""

from __future__ import annotations

import base64
import json

from .cloud import AuxCloud

# Generic AUX air-conditioner product ids seen in the wild. The device's real productId is
# reported in its discovery/announcement; either of these is accepted by the add call.
PRODUCT_ID_AC = "0000000000000000000000002a4e0000"
PRODUCT_ID_AC_ALT = "000000000000000000000000c0620000"


def make_cookie(aeskey: str, terminalid: int = 1, password: int = 0,
                devtype: int = 20010, devname: str = "Air conditioner",
                extend: str = "") -> str:
    """Build the base64 ``cookie`` the add call requires.

    Despite the SDK naming the helper ``encryptBase64`` it is plain base64 (NO_WRAP) of a
    small JSON object. ``devtype`` is validated loosely — ``0`` is rejected, ``20010``
    (0x4E2A) and ``0xC062`` are accepted.

    ``aeskey``/``terminalid``/``password`` normally come out of a successful LAN pairing
    handshake (``BLPairResult{int id; String key}``). For a device that has never been
    paired they can be synthesised, but the resulting endpoint will list and show online
    while *control* stays blocked until the real values are supplied.
    """
    blob = {"password": password, "devtype": devtype, "devname": devname,
            "lock": False, "aeskey": aeskey, "terminalid": terminalid, "extend": extend}
    return base64.b64encode(json.dumps(blob, separators=(",", ":")).encode()).decode()


def make_endpoint(did: str, mac: str, name: str, aeskey: str,
                  product_id: str = PRODUCT_ID_AC, **cookie_kwargs) -> dict:
    return {
        "endpointId": did,
        "gatewayId": "",
        "friendlyName": name,
        "mac": mac,
        "productId": product_id,
        "cookie": make_cookie(aeskey, devname=name, **cookie_kwargs),
    }


def did_from_mac(mac: str) -> str:
    """The DID of a gateway-less AUX AC is 20 zero nibbles followed by the MAC."""
    clean = mac.replace(":", "").replace("-", "").lower()
    return "0" * 20 + clean


def add_endpoint(cloud: AuxCloud, family_id: str, endpoint: dict) -> dict:
    """Add (or upsert) one endpoint. Re-adding the same endpointId updates it."""
    return cloud.post_json("appsync/group/dev/manage?operation=add",
                           {"endpoints": [endpoint]}, familyid=family_id)


def delete_endpoint(cloud: AuxCloud, family_id: str, did: str) -> dict:
    return cloud.post_json("appsync/group/dev/manage?operation=del",
                           {"endpoints": [{"endpointId": did}]}, familyid=family_id)
