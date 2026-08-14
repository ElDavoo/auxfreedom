"""AUX / AC Freedom cloud client.

The AUX air-conditioner ecosystem (sold as AUX, and white-labelled through the
``smarthomecs`` cloud that also powers the *AC Freedom* app) exposes an HTTP API behind an
obfuscation layer: an AES-encrypted body plus an MD5 "token". The scheme, the fixed keys
and the regional endpoints below were established by earlier community work — see the
project README for attribution. This module reimplements the pieces needed to log in and
enumerate an account using only ``cryptography`` and ``requests``.
"""

from __future__ import annotations

import hashlib
import json
import time

import requests
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

# Regional API hosts. The tenant id in the hostname identifies the white-label operator;
# ``f0e9ebbb`` is the European AC Freedom tenant.
API_SERVERS = {
    "eu": "https://app-service-deu-f0e9ebbb.smarthomecs.de",
    "us": "https://app-service-usa-fd7cc04c.smarthomecs.com",
    "cn": "https://app-service-chn-31a93883.ibroadlink.com",
    "ru": "https://app-service-rus-b8bbc3be.smarthomecs.com",
}

# Obfuscation constants baked into the app. Public; reproduced from prior community work.
TIMESTAMP_TOKEN_ENCRYPT_KEY = "kdixkdqp54545^#*"
PASSWORD_ENCRYPT_KEY = "4969fj#k23#"
BODY_ENCRYPT_KEY = "xgx3d*fe3478$ukx"
LICENSE_ID = "3c015b249dd66ef0f11f9bef59ecd737"
COMPANY_ID = "48eb1b36cf0202ab2ef07b880ecda60d"
APP_VERSION = "2.2.10.456537160"
USER_AGENT = "Dalvik/2.1.0 (Linux; U; Android 12; SM-G991B Build/SP1A.210812.016)"

AES_IV = bytes((b + 256) % 256 for b in
               [-22, -86, -86, 58, -69, 88, 98, -94, 25, 24, -75, 119, 29, 22, 21, -86])


def _aes_cbc_zero_pad(iv: bytes, key: bytes, data: bytes) -> bytes:
    if len(data) % 16:
        data = data + b"\x00" * (16 - len(data) % 16)
    enc = Cipher(algorithms.AES(key), modes.CBC(iv)).encryptor()
    return enc.update(data) + enc.finalize()


class AuxCloudError(RuntimeError):
    """A cloud request returned a non-zero status."""


class AuxCloud:
    """A logged-in session against one regional AUX cloud."""

    def __init__(self, region: str = "eu", verify_tls: bool = False) -> None:
        self.base = API_SERVERS.get(region, API_SERVERS["eu"])
        self.verify_tls = verify_tls
        self.loginsession: str | None = None
        self.userid: str | None = None
        if not verify_tls:
            requests.packages.urllib3.disable_warnings()  # type: ignore[attr-defined]

    # -- transport --------------------------------------------------------------

    def headers(self, **extra: str) -> dict:
        return {
            "Content-Type": "application/x-java-serialized-object",
            "licenseId": LICENSE_ID,
            "lid": LICENSE_ID,
            "language": "en",
            "appVersion": APP_VERSION,
            "User-Agent": USER_AGENT,
            "system": "android",
            "appPlatform": "android",
            "loginsession": self.loginsession or "",
            "userid": self.userid or "",
            **extra,
        }

    def post(self, endpoint: str, headers: dict, body: bytes = b"") -> dict:
        response = requests.post(f"{self.base}/{endpoint}", headers=headers,
                                 data=body, timeout=20, verify=self.verify_tls)
        try:
            return response.json()
        except ValueError:
            return {"_http": response.status_code, "_raw": response.text[:300]}

    def post_json(self, endpoint: str, payload: dict, **header_extra: str) -> dict:
        body = json.dumps(payload, separators=(",", ":")).encode()
        return self.post(endpoint, self.headers(**header_extra), body)

    # -- session ----------------------------------------------------------------

    def login(self, email: str, password: str) -> dict:
        now = time.time()
        payload = {
            "email": email,
            "password": hashlib.sha1(f"{password}{PASSWORD_ENCRYPT_KEY}".encode()).hexdigest(),
            "companyid": COMPANY_ID,
            "lid": LICENSE_ID,
        }
        body = json.dumps(payload, separators=(",", ":"))
        token = hashlib.md5(f"{body}{BODY_ENCRYPT_KEY}".encode()).hexdigest()
        key = hashlib.md5(f"{now}{TIMESTAMP_TOKEN_ENCRYPT_KEY}".encode()).digest()
        data = self.post("account/login",
                         self.headers(timestamp=f"{now}", token=token),
                         _aes_cbc_zero_pad(AES_IV, key, body.encode()))
        if data.get("status") != 0:
            raise AuxCloudError(f"login failed: {data}")
        self.loginsession = data["loginsession"]
        self.userid = data["userid"]
        return data

    # -- enumeration ------------------------------------------------------------

    def families(self) -> list[dict]:
        data = self.post_json("appsync/group/member/getfamilylist", {})
        return (data.get("data") or {}).get("familyList", [])

    def devices(self, family_id: str) -> list[dict]:
        data = self.post_json("appsync/group/dev/query?action=select",
                              {"pids": []}, familyid=family_id)
        return (data.get("data") or {}).get("endpoints") or []

    def rooms(self, family_id: str) -> list[dict]:
        data = self.post_json("appsync/group/room/query", {}, familyid=family_id)
        return (data.get("data") or {}).get("roomList", [])
