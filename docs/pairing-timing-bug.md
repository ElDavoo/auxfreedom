# The AC Freedom pairing timing bug

A specific, reproducible reason the *AC Freedom* app (v4.x) fails to pair some AUX units,
established by aligning the app's own diagnostic log against a packet capture taken at the
network's DNS resolver.

## What the device does

After the app sends it credentials over the AP, the unit:

1. joins the target WiFi (~8 s),
2. resolves both cloud hostnames,
3. connects to the cloud, and
4. **broadcasts an announcement on UDP/2415 for ~32 seconds, then goes silent.**

Measured window in one run: first announcement `T+0.0s`, last `T+32s`, last packet of any
kind from the device `T+31s`.

## What the app does

`ApConfigViewModel` runs the AP-config exchange inside a Kotlin coroutine
`withTimeout(30000L) { … }` (decompiled as `a0.D(30000L, …)`), whose body polls the device
for its DID once per second. Only after that block returns does the app:

- disconnect from the AP,
- reconnect to the home WiFi,
- **then** start step 2 — the LAN scan that looks for the unit to pair with.

In the same run, the app's step-2 scan started `~30 seconds after the device's
announcement window had already closed`, and then searched an empty network for 58 seconds
before logging:

```
code 5  "AP配网第二步配对设备超时"  (AP provisioning step 2: pairing device timeout)
        discovered MACs: none   prepared: none   paired: none
```

## The mismatch

```
device:  |== announcing, 32s ==|
app:                              |== reconnect WiFi ==|== scan 58s ==| timeout
                                  ^ starts after the window is already gone
```

The unit is healthy and was on the network the whole time; the app simply looks after it
has stopped advertising.

## Consequences and workarounds

- An **older app** (the classic BroadLink app) pairs the same unit successfully — it scans
  quickly enough to land inside the window.
- Patching the `30000L` constant in `ApConfigViewModel` to something small is feasible
  (edit the smali, rebuild, re-sign) but unnecessary given the older app works.
- Once *any* app pairs the unit once, the real `aeskey`/`terminalid` are uploaded to the
  account and cloud control works from then on. The [bind API](bind-api.md) can recover the
  endpoint later without re-pairing, as long as you keep those values.

## How it was diagnosed

- The app writes a JSON provisioning log to
  `/data/data/com.broadlink.acfreedom/files/config_log/` on each attempt (root needed to
  read it) — this gave step names and timestamps.
- A `tcpdump` at the LAN's DNS resolver captured the device's DNS queries and UDP/2415
  announcements with absolute timestamps.
- Overlaying the two timelines showed the scan starting after the announcement window.
