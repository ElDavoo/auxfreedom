"""Read and control an AUX air conditioner through the cloud.

Control goes through ``device/control/v2/sdkcontrol`` as an Alexa-style *directive*. Each
command is end-to-end encrypted between the cloud and the unit with the device's ``aeskey``
— so a bound endpoint whose cookie carries a placeholder key will enumerate and report
online, yet return ``-49002 "server busy"`` when actually controlled. Real control needs
the ``aeskey``/``terminalid`` from a genuine pairing.

Parameter names and the request envelope follow the AUX cloud documentation and prior
community work; see the README for attribution.
"""

from __future__ import annotations

import base64
import json
import time

from .cloud import AuxCloud

# The ``license`` blob the app appends to control requests. Public; from prior work.
LICENSE = (
    "PAFbJJ3WbvDxH5vvWezXN5BujETtH/iuTtIIW5CE/SeHN7oNKqnEajgljTcL0fBQQWM0XAAAAAAnBhJy"
    "hMi7zIQMsUcwR/PEwGA3uB5HLOnr+xRrci+FwHMkUtK7v4yo0ZHa+jPvb6djelPP893k7SagmffZmOkL"
    "SOsbNs8CAqsu8HuIDs2mDQAAAAA="
)

# AUX AC parameter keys (value ×10 for temperatures).
P_POWER = "pwr"
P_MODE = "ac_mode"
P_TARGET = "temp"
P_AMBIENT = "envtemp"
P_FAN = "ac_mark"

DEFAULT_PARAMS = [P_POWER, P_MODE, P_TARGET, P_AMBIENT, P_FAN,
                  "ac_vdir", "ac_hdir", "ac_slp", "scrdisp", "ac_health", "err_flag"]

MODES = {"auto": 0, "cool": 1, "dry": 2, "heat": 4, "fan": 6}
MODE_NAMES = {v: k for k, v in MODES.items()}
FAN_NAMES = {0: "auto", 1: "low", 2: "medium", 3: "high", 4: "turbo", 5: "mute"}


class AuxControlError(RuntimeError):
    pass


class AuxDevice:
    """One controllable endpoint, built from an entry returned by ``AuxCloud.devices``."""

    def __init__(self, cloud: AuxCloud, endpoint: dict) -> None:
        self.cloud = cloud
        self.ep = endpoint
        cookie = json.loads(base64.b64decode(endpoint["cookie"]))
        self._paired_cookie = base64.b64encode(json.dumps({
            "device": {
                "id": cookie["terminalid"],
                "key": cookie["aeskey"],
                "devSession": endpoint["devSession"],
                "aeskey": cookie["aeskey"],
                "did": endpoint["endpointId"],
                "pid": endpoint["productId"],
                "mac": endpoint["mac"],
            }
        }, separators=(",", ":")).encode()).decode()

    def _act(self, act: str, params: list[str], vals: list) -> dict:
        ts = int(time.time())
        did = self.ep["endpointId"]
        body = {"directive": {
            "header": {
                "namespace": "DNA.KeyValueControl", "name": "KeyValueControl",
                "interfaceVersion": "2", "senderId": "sdk",
                "messageType": "controlgw.batch",
                "messageId": f"{did}-{ts}", "timstamp": f"{ts}",
            },
            "endpoint": {
                "devicePairedInfo": {
                    "did": did, "pid": self.ep["productId"], "mac": self.ep["mac"],
                    "devicetypeflag": self.ep.get("devicetypeFlag", 0),
                    "cookie": self._paired_cookie,
                },
                "endpointId": did, "cookie": {},
                "devSession": self.ep["devSession"],
            },
            "payload": {"act": act, "params": params, "vals": vals, "did": did},
        }}
        if act == "get" and len(params) == 1:
            body["directive"]["payload"]["vals"] = [[{"val": 0, "idx": 1}]]

        import requests
        r = requests.post(f"{self.cloud.base}/device/control/v2/sdkcontrol",
                          headers=self.cloud.headers(), params={"license": LICENSE},
                          data=json.dumps(body, separators=(",", ":")).encode(),
                          timeout=25, verify=self.cloud.verify_tls)
        out = r.json()
        event = out.get("event", {})
        if event.get("header", {}).get("name") != "Response":
            raise AuxControlError(f"control failed: {json.dumps(out)[:300]}")
        data = json.loads(event["payload"]["data"])
        return {p: data["vals"][i][0]["val"] for i, p in enumerate(data["params"])}

    def get(self, params: list[str] | None = None) -> dict:
        return self._act("get", params or DEFAULT_PARAMS, [])

    def set(self, values: dict[str, int]) -> dict:
        params = list(values)
        vals = [[{"idx": 1, "val": values[p]}] for p in params]
        return self._act("set", params, vals)

    # convenience
    def set_power(self, on: bool) -> dict:
        return self.set({P_POWER: 1 if on else 0})

    def set_temperature(self, celsius: float) -> dict:
        return self.set({P_TARGET: int(round(celsius * 10))})

    def set_mode(self, mode: str) -> dict:
        return self.set({P_MODE: MODES[mode]})


def describe(state: dict) -> str:
    bits = [f"power={'ON' if state.get(P_POWER) else 'off'}"]
    if P_MODE in state:
        bits.append(f"mode={MODE_NAMES.get(state[P_MODE], state[P_MODE])}")
    if P_TARGET in state:
        bits.append(f"target={state[P_TARGET] / 10:.1f}C")
    if P_AMBIENT in state:
        bits.append(f"room={state[P_AMBIENT] / 10:.1f}C")
    if P_FAN in state:
        bits.append(f"fan={FAN_NAMES.get(state[P_FAN], state[P_FAN])}")
    return "  ".join(bits)


def query_online(cloud: AuxCloud, did: str, dev_session: str) -> int | None:
    """Ask the cloud whether the device is currently connected (1 = online)."""
    import requests
    ts = int(time.time())
    body = {"directive": {
        "header": {"namespace": "DNA.QueryState", "name": "queryState",
                   "interfaceVersion": "2", "senderId": "sdk",
                   "messageType": "controlgw.batch",
                   "messageId": f"{cloud.userid}-{ts}", "timstamp": f"{ts}"},
        "payload": {"studata": [{"did": did, "devSession": dev_session}],
                    "msgtype": "batch"}}}
    r = requests.post(f"{cloud.base}/device/control/v2/querystate",
                      headers=cloud.headers(),
                      data=json.dumps(body, separators=(",", ":")).encode(),
                      timeout=20, verify=cloud.verify_tls)
    data = r.json().get("event", {}).get("payload", {}).get("data") or []
    return data[0].get("state") if data else None
