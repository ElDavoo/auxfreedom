---
name: auxfreedom
description: >-
  Use whenever someone is trying to identify, control, script, or automate a WiFi air
  conditioner that standard tools and integrations can't reach — or wants to bind/register
  an AC to a cloud account by MAC without the vendor app. Any one of these signs is enough
  to invoke it: python-broadlink or the Home Assistant Broadlink integration times out even
  though the unit pings and has a Broadlink MAC; it was paired through AC Freedom or an AUX
  app; it's a rebadged AUX (Ballu, Zanussi, Rovex, Royal Clima); it talks to
  smarthomecs/ibroadlink; or its LAN traffic is a5a5-framed UDP on 12414/12416/2415.
  Explains what that protocol is and gives working code to log in, list devices, read state,
  set power/mode/temperature, schedule, and bind or recover devices the app refuses to pair.
  Not for non-AC Broadlink gear (RM IR blasters, SP plugs) or Tuya-based ACs.
---

# auxfreedom

A cloud-side client for **AUX air conditioners** — the units set up through the *AC Freedom*
app (and AUX-branded apps) that run on a Broadlink WiFi module but on AUX's own `smarthomecs`
cloud. Use it to log into an account, list devices, read and control them, and add a device
to an account without the vendor app.

## When this applies (identify the hardware first)

These units look like Broadlink hardware — the MAC resolves to Hangzhou BroadLink — so people
reach for `python-broadlink` and it never responds. That's the tell. **This AC firmware
ignores the classic Broadlink `0x4E2A` UDP protocol entirely.** If any of these are true,
use auxfreedom, not a Broadlink tool:

- the unit was set up with the **AC Freedom** app or an AUX app;
- discovery/auth on UDP/80 times out even though the device pings;
- the only open TCP port is **12416**, or you see UDP **2415** broadcasts;
- the device's cloud is `*.smarthomecs.de` / `.com` / `ibroadlink.com`.

## Setup

```bash
pip install -r requirements.txt          # requests, cryptography
cp config.example.json config.json       # then edit
```

`config.json` (git-ignored — never commit it):

```json
{"email": "you@example.com", "password": "your-password", "region": "eu"}
```

Regions: `eu`, `us`, `cn`, `ru`. The region is the cloud the account lives on, set when the
app was first used; EU covers most of Europe.

## Using it

CLI (`cli.py`), acting on the first device in the first family:

```bash
./cli.py list                 # families + devices, with online state
./cli.py state                # live power/mode/setpoint/room-temp
./cli.py on            ./cli.py off
./cli.py temp 22              # Celsius
./cli.py mode cool           # cool | heat | auto | dry | fan
./cli.py bind   --mac AA:BB:CC:DD:EE:FF --name "Bedroom" --aeskey <32hex>
./cli.py unbind --did 00000000000000000000aabbccddeeff
```

Library, when you need more than one device or custom logic:

```python
from auxfreedom import AuxCloud
from auxfreedom.control import AuxDevice, describe

cloud = AuxCloud(region="eu")
cloud.login("you@example.com", "password")
fam = cloud.families()[0]
for ep in cloud.devices(fam["familyid"]):
    dev = AuxDevice(cloud, ep)
    print(ep["friendlyName"], describe(dev.get()))
    dev.set_power(True); dev.set_mode("cool"); dev.set_temperature(22)
```

## The two things worth understanding

These are what make this device family confusing; knowing them saves a lot of dead ends.

**1. Control needs the device's real `aeskey`, and that only comes from a LAN pairing.**
Every command is end-to-end encrypted between the cloud and the unit with a per-device AES
key. You can `bind` a device with a *placeholder* key and it will show up in the account and
even report `state: 1` (online) — but `get`/`set` will return `-49002 "server busy"`, because
the unit can't decrypt the payload. To actually control it, pair the unit once with any
working app (that uploads the real `aeskey`/`terminalid` to the account), after which this
client controls it indefinitely. See `docs/cloud-api.md` and `docs/bind-api.md`.

**2. The AC Freedom app has a pairing timing bug.** The device announces itself on UDP/2415
for only ~32 seconds after joining WiFi, and the app's scan starts ~30 seconds *after* that
window closes (a `withTimeout(30000)` in `ApConfigViewModel` plus a WiFi reconnect). So the
app reports "pairing device timeout" for a perfectly healthy unit. An older/classic BroadLink
app scans fast enough to succeed. Full analysis with the measured timeline in
`docs/pairing-timing-bug.md`.

## Adding a device without the app (the novel part)

The app can only add a device through its pairing UI, which first has to discover the unit on
the LAN — so a unit the app can't discover can never be added that way. The cloud call
underneath has no such requirement:

```
POST /appsync/group/dev/manage?operation=add    header: familyid
{"endpoints": [ endpoint-with-base64-cookie ]}
```

`auxfreedom.bind` implements `add_endpoint` / `delete_endpoint` and builds the `cookie` the
server insists on. Use it to recover an endpoint the app dropped, rename a device, or script
registration once you hold the real key. This call and its cookie format were reversed for
this project and appear in no other public implementation — details and the exact field
validation are in `docs/bind-api.md`.

## Reference material

Read these when you need the protocol details rather than just to drive a device:

- `docs/cloud-api.md` — auth (AES body + MD5 token), endpoints, the control directive, the
  `cookie` structure, and credits to prior community work.
- `docs/bind-api.md` — the device add/remove cloud call, cookie fields, server validation.
- `docs/ap-provisioning.md` — the local `a5a5` protocol: framing (uint16-LE length,
  CRC16-CCITT/0xFFFF big-endian), ports 12414/12416/2415, the provisioning sequence.
- `docs/pairing-timing-bug.md` — why the AC Freedom app fails to pair some units, with the
  timeline reconstruction.

## Safety notes

`config.json`, packet captures (`*.pcap`), and the app's `config_log*.txt` all contain
secrets — WiFi passwords, account credentials, device MACs. The repo `.gitignore` blocks
them; keep it that way, and never paste those values into shared output.
