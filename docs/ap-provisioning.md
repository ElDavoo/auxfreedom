# The AP provisioning protocol (LAN)

How an AUX AC gets its WiFi credentials and announces itself — reversed from packet
captures and from `libNetworkAPI.so` in the app. This is separate from the cloud API; it is
what happens on the local network during setup.

## Frame format

The LAN protocol is **not** the classic Broadlink `0x4E2A` UDP format. Frames are:

```
a5 a5 | length (uint16 LE) | payload | CRC16-CCITT/0xFFFF (uint16 BE)
```

The CRC is computed over the whole frame except the trailing two bytes (`0xFFFF` init,
polynomial `0x1021`, big-endian output). Confirmed against both a request and a reply, and
against the validator in `libNetworkAPI.so` (which checks the reply's magic is `0xa5a5` and
a status halfword is `0x1001`).

The constants `12414` / `12416` / `0xa5a5` all live in `libNetworkAPI.so` (not
`libBLNetwork.so`), which is where the provisioning and pairing native code sits.

## Ports

| Port | Role |
|---|---|
| UDP **12414** | provisioning: the app sends SSID + passphrase + cloud hostnames, the device replies with its id |
| TCP/UDP **12416** | control channel |
| UDP **2415** (broadcast) | the device announces itself after joining WiFi |

The device does **not** answer the classic Broadlink UDP/80 discovery.

## Sequence

1. The device boots into an open AP named `AC-XXXX` (last 4 hex of its MAC) on
   `192.168.10.1/24`.
2. The app joins that AP and sends a UDP/12414 frame containing the target SSID, the
   passphrase (**in clear** — the AP is open), and the cloud gateway/heartbeat hostnames.
3. The device acknowledges with a frame carrying its MAC and a per-session id, applies the
   config, leaves the AP, and joins the target WiFi.
4. Once on the LAN it resolves its cloud hostnames, connects, and **broadcasts an
   announcement on UDP/2415 for ~30 seconds**, then goes quiet.

## Pairing

Discovery/announcement is not the same as pairing. Pairing is a separate handshake
(`devicePair` / `DevicePair` in the SDK) done while the unit is up, which returns
`BLPairResult { int id; String key }` — the `terminalid` and `aeskey` that cloud control
needs. For AUX-type ACs the SDK special-cases this (`isAuxAc()` covers device types
25119/25157/25280/25128/43715/44118/44927/44930/25004), setting `terminalid = 1` and taking
the key from the pairing exchange.

The important practical consequence is the **timing** of when this handshake can happen —
see [pairing-timing-bug.md](pairing-timing-bug.md).
