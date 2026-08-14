# auxfreedom

A cloud-side Python client for **AUX air conditioners** — the ones set up through the
*AC Freedom* app and AUX-branded apps, running on a Broadlink WiFi module but on AUX's own
`smarthomecs` cloud. No Home Assistant, no MQTT broker. Dependencies: `requests` and
`cryptography`.

It does three things, the middle one of which no other public project did when this was
written:

- **enumerate** an account — families, rooms, devices, online state;
- **bind / unbind** a device to the account directly through the cloud, bypassing the app's
  LAN-discovery step ([docs/bind-api.md](docs/bind-api.md));
- **read and control** a unit — power, mode, setpoint, fan ([docs/cloud-api.md](docs/cloud-api.md)).

It also documents the local **AP provisioning protocol**
([docs/ap-provisioning.md](docs/ap-provisioning.md)) and a reproducible **pairing timing
bug** in the AC Freedom app that makes it fail to adopt some units
([docs/pairing-timing-bug.md](docs/pairing-timing-bug.md)).

## Use it as an agent skill

This repo ships a Claude / agent skill at [`skills/auxfreedom/SKILL.md`](skills/auxfreedom/SKILL.md)
that teaches an AI coding agent to drive these tools and carries the reverse-engineering
findings. Install it with the [Vercel Labs `skills` CLI](https://github.com/vercel-labs/skills):

```bash
npx skills add ElDavoo/auxfreedom            # auto-discovers skills/auxfreedom/SKILL.md
npx skills add ElDavoo/auxfreedom --list     # preview first
npx skills add ElDavoo/auxfreedom --skill auxfreedom   # target it explicitly
```

It lands in your `.claude/skills/` (or `.agents/skills/`) and loads whenever a task involves
AUX / AC Freedom air conditioners. (The subcommand is `add` — the tool has no `install` verb.)
Agents working *in* this repo should also read [AGENTS.md](AGENTS.md).

## Why this exists

The hardware is Broadlink, so people reach for `python-broadlink` — but these units ignore
the classic Broadlink `0x4E2A` UDP protocol entirely. They speak AUX's cloud API and a
different LAN protocol (`a5a5` frames on UDP 12414/12416/2415). Several projects had mapped
the cloud *read/control* side; the gap this fills is **adding a device to an account
without the app**, which matters when the app can't discover a unit it just provisioned.

## Install

```bash
pip install -r requirements.txt
cp config.example.json config.json      # then edit with your account
```

`config.json` (git-ignored):

```json
{"email": "you@example.com", "password": "your-password", "region": "eu"}
```

Regions: `eu`, `us`, `cn`, `ru`.

## Use

```bash
./cli.py list                 # families and devices, with online state
./cli.py state                # live state of the first device
./cli.py on | off
./cli.py temp 22
./cli.py mode cool            # cool | heat | auto | dry | fan

# recover / add an endpoint (needs the real device key from a pairing)
./cli.py bind   --mac AA:BB:CC:DD:EE:FF --name "Bedroom" --aeskey <32hex>
./cli.py unbind --did 00000000000000000000aabbccddeeff
```

As a library:

```python
from auxfreedom import AuxCloud
from auxfreedom.control import AuxDevice, describe

cloud = AuxCloud(region="eu")
cloud.login("you@example.com", "password")
fam = cloud.families()[0]
dev = AuxDevice(cloud, cloud.devices(fam["familyid"])[0])
print(describe(dev.get()))     # power=ON  mode=cool  target=22.0C  room=27.4C
dev.set_power(False)
```

## The one honest caveat

Cloud **control** encrypts each command with the device's `aeskey`, which only a real LAN
**pairing** produces. If you bind a device with a placeholder key, it will list and even
report online, but control returns `-49002 "server busy"`. Get the real
`aeskey`/`terminalid` by pairing once (any working app), after which this client controls it
indefinitely and can re-bind it without the app.

## Credits

Built on prior community reverse-engineering of the AUX cloud —
[maeek/ha-aux-cloud](https://github.com/maeek/ha-aux-cloud),
[azadaydinli/ac_freedom](https://github.com/azadaydinli/ac_freedom) — and Broadlink's own
published SDK ([`ibroadlink`](https://github.com/ibroadlink), `docs.ibroadlink.com`). The
device-bind cloud call and cookie format were reversed for this project.

## Legal

Independent, unofficial. Not affiliated with AUX or Broadlink. For interoperability with
hardware you own. No warranty. Trademarks belong to their owners.

## License

MIT — see [LICENSE](LICENSE).
