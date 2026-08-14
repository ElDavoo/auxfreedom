# The AUX / AC Freedom cloud API

AUX air conditioners with a built-in WiFi module talk to a cloud operated under the
`smarthomecs` domains (the *AC Freedom* app is one front end; AUX-branded apps are others).
The hardware is a Broadlink module, but the ecosystem — app, cloud, provisioning — is AUX's,
and it does **not** speak the classic Broadlink `0x4E2A` UDP protocol that public
`python-broadlink`-style tools implement.

## Regional endpoints

The tenant id embedded in the hostname identifies the white-label operator.

| Region | Base URL |
|---|---|
| EU | `https://app-service-deu-f0e9ebbb.smarthomecs.de` |
| US | `https://app-service-usa-fd7cc04c.smarthomecs.com` |
| CN | `https://app-service-chn-31a93883.ibroadlink.com` |
| RU | `https://app-service-rus-b8bbc3be.smarthomecs.com` |

## Authentication

`POST account/login` with an AES-encrypted body and two obfuscation values in the headers:

- `password` is `sha1(password + "4969fj#k23#")`.
- The JSON body `{email, password, companyid, lid}` is AES-128-CBC (zero-padded)
  encrypted with key `md5(timestamp + "kdixkdqp54545^#*")` and a fixed IV.
- Header `token = md5(body + "xgx3d*fe3478$ukx")`, header `timestamp` the same float used
  for the key.

The response returns `loginsession` and `userid`, sent on every later request.

## Enumeration

| Call | Purpose |
|---|---|
| `POST appsync/group/member/getfamilylist` | families (homes) on the account |
| `POST appsync/group/dev/query?action=select` (header `familyid`) | devices in a family |
| `POST appsync/group/room/query` (header `familyid`) | rooms |

A device (`endpoint`) carries `endpointId` (the DID), `mac`, `productId`, `friendlyName`,
a `devSession` blob, and a base64 `cookie` — see below.

## Live state and control

- `POST device/control/v2/querystate` — `DNA.QueryState` directive; returns
  `{did, state}` where `state == 1` means the unit is currently connected to the cloud.
- `POST device/control/v2/sdkcontrol` — `DNA.KeyValueControl` directive with
  `payload.act` = `get` / `set` and `params` / `vals` arrays.

Air-conditioner parameter keys (temperatures are value ×10):

| Key | Meaning |
|---|---|
| `pwr` | power 0/1 |
| `ac_mode` | 0 auto, 1 cool, 2 dry, 4 heat, 6 fan |
| `temp` | target setpoint ×10 |
| `envtemp` | room temperature ×10 |
| `ac_mark` | fan: 0 auto, 1 low, 2 med, 3 high, 4 turbo, 5 mute |
| `ac_vdir` / `ac_hdir` | vertical / horizontal swing |
| `ac_slp`, `scrdisp`, `ac_health`, `childlock`, `err_flag` | sleep, display, health, lock, error |

Each control command is **end-to-end encrypted with the device's `aeskey`**. A bound
endpoint whose cookie holds a placeholder key will list and report online but return
`-49002 "server busy"` on control, because the unit cannot decrypt the payload.

## The `cookie` field

The "device information" the account stores for each endpoint is a base64 blob — plain
base64 despite the SDK helper being named `encryptBase64`:

```json
{"password": 0, "devtype": 20010, "devname": "…", "lock": false,
 "aeskey": "<32 hex>", "terminalid": 1, "extend": ""}
```

`aeskey`, `terminalid` and `password` come from a successful LAN pairing handshake
(`BLPairResult { int id; String key }` in the SDK — `id` → `terminalid`, `key` → `aeskey`;
for AUX ACs `terminalid` is `1`).

## Attribution

The login/obfuscation scheme, the fixed keys and the parameter tables were established by
earlier community projects — notably
[maeek/ha-aux-cloud](https://github.com/maeek/ha-aux-cloud) and
[azadaydinli/ac_freedom](https://github.com/azadaydinli/ac_freedom) — and the official
Broadlink SDK docs at the [`ibroadlink`](https://github.com/ibroadlink) org and
`docs.ibroadlink.com`. The device **bind** call and cookie format
([bind-api.md](bind-api.md)) were reversed for this project and, as far as I can tell,
appear in no prior public implementation.
