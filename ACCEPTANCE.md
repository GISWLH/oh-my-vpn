# oh-my-vpn Acceptance

Deployed: 2026-07-12
Method: dual‑exit 3x‑ui + VLESS Reality (Xray) + merge‑subscription distribution on server A.

> All IPs, UUIDs, public keys, and passwords below are **placeholders**. Real
> values are generated / stored only on the servers (see
> `/etc/x-ui/install-result.env`). Never commit real secrets.

## Final subscription URLs (acceptance items)

### Merged (recommended — switch HK / CA from one link)

| Type | URL |
|------|-----|
| **Clash / mihomo merged subscription** | `http://<server-A>:2098/clash` |
| Generic merged subscription (base64 node list) | `http://<server-A>:2098/sub` |
| Health check | `http://<server-A>:2098/status` |

Merged subscription built‑in proxy groups:

- `PROXY` — manual select
- `自动选择` — url‑test HK/CA
- `香港` / `加拿大` — region groups
- Rules: `GEOIP,CN,DIRECT`, then `MATCH,PROXY`

Service: `omv-merged-sub` (runs on server A, refreshes from both panels every 5 min)

### Single‑node subscription (fallback)

#### Server A (low latency region)

| Type | URL |
|------|-----|
| Generic | `http://<server-A>:2097/sub/omvmain01` |
| Clash | `http://<server-A>:2097/clash/omvmain01` |

#### Server B (second region)

| Type | URL |
|------|-----|
| Generic | `http://<server-B>:2097/sub/omvmain01` |
| Clash | `http://<server-B>:2097/clash/omvmain01` |

## Local Clash usage

1. Install **Clash Verge Rev** or **FlClash** (needs mihomo / Clash Meta core)
2. Add **only** the merged subscription: `http://<server-A>:2098/clash`
3. After updating: switch `自动选择` / `香港` / `加拿大`
4. If timeout: update subscription first, confirm SNI is `www.cloudflare.com`

## Panel (admin, HTTP — prefer SSH tunnel)

### Server A

- URL: `http://<server-A>:2096/<panel-path>`
- User: `<set-on-server>`
- Password: `<set-on-server>`
- Subscription port: `2097`
- Merge subscription port: `2098`

### Server B

- URL: `http://<server-B>:40802/<panel-path>`
- User: `<set-on-server>`
- Password: `<set-on-server>`
- Subscription port: `2097`

```bash
ssh -L 2096:127.0.0.1:2096 <server-A>
ssh -L 40802:127.0.0.1:40802 <server-B>
```

## Node parameter summary (template — fill at deploy time)

### VPS A Reality

- Address: `<server-A>:443`
- UUID: `<generate-on-server>`
- Public Key: `<output of xray x25519>`
- Short ID: `<random 4 bytes hex>`
- SNI: `www.cloudflare.com`
- Flow: `xtls-rprx-vision`

### VPS B Reality

- Address: `<server-B>:443`
- UUID: `<generate-on-server>`
- Public Key: `<output of xray x25519>`
- Short ID: `<random 4 bytes hex>`
- SNI: `www.cloudflare.com`
- Flow: `xtls-rprx-vision`

## Acceptance checklist

- [x] Both `x-ui` services running on A/B
- [x] `:443` VLESS Reality written into Xray config and listening on both
- [x] `:2097` subscription reachable on both
- [x] `:2098` merged subscription reachable on A, contains only HK+CA + proxy groups
- [x] Server‑side handshake test succeeded (after fixing "Xray inbound not loaded")
- [x] Continental‑mainland‑node configs/scripts/docs removed
- [ ] Local Clash latency / browsing confirmed after subscription update (user‑side confirm)

## Related docs

- Overview & distribution channel: `README.md`
- Scripts: `scripts/`