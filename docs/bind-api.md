# Adding a device without the app

This is the part no other public implementation had when this was written.

## Why it's needed

The vendor app can only add a device through its pairing flow, which first **discovers the
unit on the LAN** and then binds it. If a unit is provisioned but the app can't discover it
in time (see [pairing-timing-bug.md](pairing-timing-bug.md)), the app can never add it —
even though the unit is on WiFi and reachable. The cloud call underneath has no discovery
requirement.

## The call

Reversed from the app's `IEndpointService`:

```
POST /appsync/group/dev/manage?operation=add        header: familyid
{"endpoints": [ endpoint ]}
```

The endpoint object (from `ParamAddEndpoint` / `BLEndpointInfo`):

```json
{
  "endpointId":   "<did>",        // 20 zero nibbles + MAC; did[20:32] IS the MAC
  "gatewayId":    "",
  "friendlyName": "Bedroom",
  "mac":          "aabbccddeeff",
  "productId":    "0000000000000000000000002a4e0000",
  "cookie":       "<base64 json>"
}
```

`operation=del` with `{"endpoints":[{"endpointId":"<did>"}]}` removes it. Re-adding the
same `endpointId` **upserts** rather than duplicating.

## The cookie

Without a `cookie` the server answers `-2040 设备信息不完整` ("device information
incomplete"). The cookie is base64 (NO_WRAP) of:

```json
{"password": 0, "devtype": 20010, "devname": "Bedroom", "lock": false,
 "aeskey": "<32 hex>", "terminalid": 1, "extend": ""}
```

Reversed from `EndpointUtils.device2EndpointInfo`. Observed server validation:

- `devtype: 0` → rejected; `20010` (0x4E2A) and `0xC062` accepted.
- `productId` may be `…2a4e0000` or `…c0620000` for a generic AUX AC.
- The cookie must be present and parseable.

## The catch

`aeskey` / `terminalid` normally come from a real LAN pairing. If you bind with a
**synthesised** key, the endpoint appears in the account and even reports `state: 1`
(online) via `querystate` — but control returns `-49002 "server busy"`, because commands
are encrypted with that key and the unit can't decrypt them. To actually control the unit
you need the real values from a successful pairing. Binding is genuinely useful for
recovering an endpoint the app dropped, for renaming, or for scripting once you have the
real key.
