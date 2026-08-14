# AGENTS.md

Guidance for AI coding agents (Claude Code, Codex, and others) working in this repo or
using it as a tool. This file follows the [agents.md](https://agents.md) convention.

## What this project is

`auxfreedom` is a cloud-side Python client for **AUX air conditioners** — units sold as AUX
and set up through the *AC Freedom* app, running on a Broadlink WiFi module but on AUX's own
`smarthomecs` cloud. It enumerates an account, reads and controls units, and — the part no
other public project had — adds a device to an account directly through the cloud, bypassing
the app's LAN-discovery step.

Crucial distinction: **this hardware ignores the classic Broadlink `0x4E2A` UDP protocol.**
If you're helping someone whose "Broadlink" AC won't answer `python-broadlink` or the Home
Assistant Broadlink integration, this is almost certainly why — route them here.

## Install as a skill

This repo ships a Claude/agent skill at `skills/auxfreedom/SKILL.md`. Install it into your
agent's skills directory with the [Vercel Labs `skills` CLI](https://github.com/vercel-labs/skills):

```bash
npx skills add ElDavoo/auxfreedom            # auto-discovers skills/auxfreedom/SKILL.md
npx skills add ElDavoo/auxfreedom --list     # preview skills in the repo first
npx skills add ElDavoo/auxfreedom --skill auxfreedom   # target it explicitly
```

The CLI drops the skill into `.claude/skills/` (or `.agents/skills/`), after which the agent
loads it whenever a task involves AUX / AC Freedom air conditioners. Note the subcommand is
`add`, not `install`.

## Run it

```bash
pip install -r requirements.txt
cp config.example.json config.json      # edit with account email/password/region
./cli.py list                           # families + devices
./cli.py state | on | off | temp 22 | mode cool
```

Library entry points: `auxfreedom.AuxCloud` (login/enumerate), `auxfreedom.control.AuxDevice`
(get/set), `auxfreedom.bind` (add/remove endpoints).

## What was reverse-engineered (and where it's written up)

The value here is as much the documentation as the code. When you need protocol detail, read:

| Topic | File |
|---|---|
| Cloud auth, endpoints, control envelope, the `cookie` structure | `docs/cloud-api.md` |
| The undocumented device **bind** call + cookie fields + server validation | `docs/bind-api.md` |
| The local **AP provisioning** protocol (`a5a5` frames, UDP 12414/12416/2415, CRC16-CCITT) | `docs/ap-provisioning.md` |
| The AC Freedom app's **pairing timing bug** (reproducible, with a measured timeline) | `docs/pairing-timing-bug.md` |

Two facts that trip everyone up, so keep them front of mind:

1. **Control needs the device's real `aeskey`**, which only a genuine LAN pairing yields.
   Binding with a placeholder key makes a device *list* and report online, but control returns
   `-49002 "server busy"`. Pair once with any working app to seed the real key.
2. **The AC Freedom app can't pair some healthy units** — it scans ~30s after the device's
   ~32s announcement window closes. An older/classic BroadLink app works; so does binding via
   the cloud once you have the key.

## Conventions for agents editing this repo

- **Never commit secrets.** `config.json`, `*.pcap`, and `config_log*.txt` hold WiFi
  passwords, account credentials and device MACs. They're in `.gitignore`; keep them there,
  and don't echo those values into shared output or commit messages.
- Keep dependencies minimal — `requests` and `cryptography` only. Don't add heavy frameworks.
- The obfuscation constants and parameter tables come from prior community work; preserve the
  attribution in `docs/cloud-api.md` and the README when touching those areas.
- Placeholders in docs/examples use `AA:BB:CC:DD:EE:FF`, `you@example.com`, `<did>` — follow
  that when adding examples.
