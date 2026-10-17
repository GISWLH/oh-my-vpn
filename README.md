<!-- readme-visual-refresh:banner -->
![oh-my-vpn — hand-drawn project banner](assets/readme/banner.svg)
<!-- /readme-visual-refresh:banner -->

<div align="center">

<img src="docs/images/header.png" alt="oh-my-vpn header" width="720">

# oh-my-vpn

**One server → one subscription link. A lightweight, self-hosted proxy distribution channel built on 3x‑ui + Xray VLESS‑Reality.**

[![Made with Python](https://img.shields.io/badge/made%20with-Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Core: Xray](https://img.shields.io/badge/core-Xray-1F70C1?logo=x&logoColor=white)](https://github.com/XTLS/Xray-core)
[![Panel: 3x‑ui](https://img.shields.io/badge/panel-3x--ui-00b894)](https://github.com/MHSanaei/3x-ui)
[![Protocol: VLESS+Reality](https://img.shields.io/badge/protocol-VLESS%2BReality-blueviolet)](https://www.v2ray.com/)
[![Client: mihomo](https://img.shields.io/badge/client-mihomo%2FClash.Meta-ffa116)](https://github.com/MetaCubeX/mihomo)
[![Platform: Linux](https://img.shields.io/badge/platform-Linux-FCC624?logo=linux&logoColor=black)]()
[![License: MIT](https://img.shields.io/badge/license-MIT-0078D4)](LICENSE)
[![Status: Self‑hosted](https://img.shields.io/badge/status-self--hosted-2ecc71)]()
[![PRs Welcome](https://img.shields.io/badge/PRs-welcome-8A2BE2)]()

<sub>Not a commercial airport backend — a small personal / small‑team self‑hosted proxy distribution link.</sub>

</div>

---

## ✨ Features

- 🛡️ **VLESS + Reality + Vision** — mainstream anti‑censorship protocol, no domain or TLS certificate needed.
- 🧩 **One subscription link, multiple exits** — a merge server aggregates HK + CA nodes into a single Clash/mihomo subscription.
- 🧠 **Smart proxy groups** — `自动选择` (url‑test), `香港`, `加拿大`, `PROXY` out of the box.
- 🖥️ **3x‑ui panel** for visual inbound / subscription / API management.
- 🔄 **Auto‑refresh** merge server pulls node params from upstream panels every ~5 min.
- 📦 **Minimal moving parts** — pure Python stdlib merge server, one systemd unit, zero extra runtime deps.
- 🔌 **Drop‑in** for any Clash Meta / mihomo client (Clash Verge Rev, FlClash, …).

---

## 🧭 Concept Flow — turn one server into a subscription channel

> The whole repo, distilled: how to most simply use **one server** to publish a **subscription** consumed by your devices.

<img src="docs/images/flow.png" alt="oh-my-vpn concept flow diagram" width="760">

```text
            ┌─────────────────────┐                ┌─────────────────────┐
            │  VPS A (e.g. HK)     │                │  VPS B (e.g. CA)    │
            │  3x-ui + Xray       │                │  3x-ui + Xray       │
            │  VLESS-Reality :443 │                │  VLESS-Reality :443 │
            │  panel sub :2097    │                │  panel sub :2097    │
            └─────────┬───────────┘                └─────────┬───────────┘
                      │  node params (clash/sub)            │
                      ▼                                     ▼
            ┌─────────────────────────────────────────────────────┐
            │   Merge Subscription Server  (runs on VPS A, :2098) │
            │   omv-merged-sub.py  · refresh every ~5 min          │
            │   exposes ONE link →  http://<server-A>:2098/clash  │
            └─────────────────────────────┬───────────────────────┘
                                          │  one subscription URL
                                          ▼
            ┌─────────────────────────────────────────────────────┐
            │   Your devices — Clash Verge Rev / FlClash (mihomo)  │
            │   import the single URL, then switch HK / CA / Auto  │
            └─────────────────────────────────────────────────────┘
```

**TL;DR — the 3 steps that make a server into a subscription:**

1. Run **3x‑ui + Xray** on your VPS to create a VLESS‑Reality inbound on `:443`, and enable its built‑in subscription on `:2097`.
2. Run the tiny **`omv-merged-sub.py`** merge server (one systemd unit) that fetches node params from one or more panels and republishes them as **one** Clash/mihomo subscription on `:2098`.
3. Point any mihomo client at **`http://<your-server>:2098/clash`** and switch between exits.

---

## 🏗️ Architecture Overview

### Machine roles

| Machine | Role | Example IP |
|---------|------|------------|
| VPS A (low latency, e.g. HK) | Proxy exit **and** merge‑subscription distributor | `203.0.113.10` |
| VPS B (e.g. CA / overseas) | Proxy exit (second region) | `203.0.113.20` |
| Your laptop / phone | Clash (mihomo) client | — |

> IPs above are documentation placeholders (`TEST-NET-3`). Replace with your own server IPs at deploy time.

### Software stack

| Layer | Component | Notes |
|-------|-----------|-------|
| Panel | **3x‑ui** | Web UI, inbounds, subscriptions, API |
| Core | **Xray** | Actual traffic forwarding |
| Main protocol | **VLESS + Reality + Vision** | Anti‑censorship, no domain cert needed |
| Distribution | **`omv-merged-sub`** (this repo) | Merges HK + CA into one Clash subscription |
| Client | Clash Verge Rev / FlClash | Must use mihomo / Clash Meta core |

### Port plan

| Port | Where | Purpose |
|------|-------|---------|
| `443/tcp` | every VPS | VLESS Reality entry (what clients connect to) |
| `2096` | VPS A panel | 3x‑ui web (use SSH tunnel) |
| `40802` | VPS B panel | 3x‑ui web (use SSH tunnel) |
| `2097` | every VPS | single‑panel 3x‑ui subscription |
| `2098` | **VPS A only** | **merged subscription (recommended distribution entry)** |

### Where things live

| Content | Location |
|---------|----------|
| Xray / 3x‑ui / Reality private key | **on the VPS (server‑side only)** |
| UUID, Reality public key, port | generated on server, delivered via subscription |
| Merge subscription server | on VPS A |
| Clash client / system proxy / TUN | on your local machine |
| Routing rules (e.g. CN direct) | inside the subscription YAML (+ tunable locally) |

> **One‑liner:** node capability lives on the overseas servers; node selection & routing happen on your local Clash.

---

## 🚀 Quick Start (user side)

### Recommended — one link

| Type | URL |
|------|-----|
| **Clash / mihomo merged subscription** | `http://<server-A>:2098/clash` |
| Generic merged subscription (base64 node list) | `http://<server-A>:2098/sub` |
| Health check | `http://<server-A>:2098/status` |

Local steps:

1. Install **Clash Verge Rev** or **FlClash** (select the mihomo core).
2. Add the subscription: `http://<server-A>:2098/clash`.
3. Update the subscription.
4. Switch proxy groups:
   - `自动选择` — url‑test across HK / CA
   - `香港` — pin HK
   - `加拿大` — pin CA
   - `PROXY` — overall entry

Built‑in rules (merged subscription):

- `GEOIP,CN → DIRECT`
- `MATCH → PROXY`

### Fallback — per‑server subscription

| Node | Clash | Generic |
|------|-------|---------|
| A | `http://<server-A>:2097/clash/omvmain01` | `http://<server-A>:2097/sub/omvmain01` |
| B | `http://<server-B>:2097/clash/omvmain01` | `http://<server-B>:2097/sub/omvmain01` |

---

## 🛠️ Admin & Operations

### Panel entry (HTTP — prefer SSH tunnels)

| | Server A | Server B |
|---|----------|----------|
| URL | `http://<server-A>:2096/<panel-path>` | `http://<server-B>:40802/<panel-path>` |
| User | `<set-on-server>` | `<set-on-server>` |
| Password | `<set-on-server>` | `<set-on-server>` |

> Panels are currently **HTTP**. Do not log in over the public internet raw — use an SSH tunnel:

```bash
ssh -L 2096:127.0.0.1:2096 <server-A>
# browser: http://127.0.0.1:2096/<panel-path>

ssh -L 40802:127.0.0.1:40802 <server-B>
# browser: http://127.0.0.1:40802/<panel-path>
```

Server‑side credentials file: `/etc/x-ui/install-result.env`

### Key services

```bash
# Server A
ssh <server-A> "systemctl status x-ui omv-merged-sub --no-pager"
ssh <server-A> "journalctl -u x-ui -n 50 --no-pager"
ssh <server-A> "journalctl -u omv-merged-sub -n 50 --no-pager"

# Server B
ssh <server-B> "sudo systemctl status x-ui --no-pager"
```

Restart:

```bash
ssh <server-A> "systemctl restart x-ui"
ssh <server-B> "sudo systemctl restart x-ui"
ssh <server-A> "systemctl restart omv-merged-sub"
```

### Merge subscription service

| Item | Value |
|------|-------|
| Service | `omv-merged-sub.service` |
| Script | `/usr/local/bin/omv-merged-sub.py` (local copy: `scripts/merged_sub_server.py`) |
| Unit | `scripts/omv-merged-sub.service` |
| Cache dir | `/var/lib/omv-sub/` |
| Refresh cycle | ~5 minutes |
| Data sources | each server's `:2097` clash / sub |

### Deploying the merge server

```bash
# on server A
sudo cp scripts/merged_sub_server.py /usr/local/bin/omv-merged-sub.py
sudo cp scripts/omv-merged-sub.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now omv-merged-sub
curl -sS http://127.0.0.1:2098/status
```

---

## 📂 Repository Layout

```text
oh-my-vpn/
├── README.md                    # this file
├── ACCEPTANCE.md                # acceptance checklist & URLs
├── docs/
│   └── images/
│       ├── header.png           # AI-generated header (white-bg 简笔画)
│       └── flow.png             # AI-generated concept flow diagram
└── scripts/
    ├── setup_inbound_hk.py      # create Reality inbound on VPS A (via 3x-ui API)
    ├── setup_inbound_ca.py      # create Reality inbound on VPS B (via 3x-ui API)
    ├── fix_share_and_verify.py  # fix share address + verify subscription URLs
    ├── merged_sub_server.py     # merge subscription server source
    └── omv-merged-sub.service   # systemd unit
```

---

## 🧱 Node Parameters (template — fill at deploy time)

> Real UUIDs / public keys are generated on the server with `xray x25519` and stored in `/etc/x-ui/install-result.env`. The values below are templates.

### VPS A (low latency region)

| Item | Value |
|------|-------|
| Address | `<server-A>:443` |
| Protocol | VLESS + Reality + Vision |
| UUID | `<generate-on-server>` |
| Public Key | `<output of xray x25519>` |
| Short ID | `<random 4 bytes hex>` |
| SNI | `www.cloudflare.com` |
| Client fingerprint | `chrome` |
| subId | `omvmain01` |
| Node name | `HK-VLESS-Reality-main` |

### VPS B (second region)

| Item | Value |
|------|-------|
| Address | `<server-B>:443` |
| Protocol | VLESS + Reality + Vision |
| UUID | `<generate-on-server>` |
| Public Key | `<output of xray x25519>` |
| Short ID | `<random 4 bytes hex>` |
| SNI | `www.cloudflare.com` |
| Client fingerprint | `chrome` |
| subId | `omvmain01` |
| Node name | `CA-VLESS-Reality-main` |

---

## 🧯 Lessons Learned & Troubleshooting

### Pitfalls already hit

| Problem | Symptom | Fix |
|---------|---------|-----|
| Sub port defaults to `2096`, clashes with panel | x‑ui on VPS A crashes | set `subPort` to `2097` |
| Panel has inbound but Xray config not loaded | Clash all timeout; TCP ok but handshake EOF | `restartXrayService` / `systemctl restart x-ui` |
| Key/SNI mismatch or stale | timeout | regenerate Reality keys, set SNI to cloudflare, refresh sub |
| Subscription `address=localhost` | client connects to wrong host | `shareAddrStrategy=custom` + public IP |
| Vanilla Clash | no Reality support | switch to mihomo / Clash Meta client |

### Connectivity acceptance method

```bash
# 1) subscription reachable
curl -sS http://<server-A>:2098/clash | head
curl -sS http://<server-A>:2098/status

# 2) ports reachable: 443 / 2097 / 2098

# 3) test with an xray client from the server or cross-server
# success => the exit IP returned matches the chosen region
```

### Client still timing out — checklist

1. Did you **update the subscription** (avoid stale public key)?
2. Are you on the **mihomo core**?
3. Is the node SNI `www.cloudflare.com`?
4. Are both `x-ui` services active on A/B and is `:443` being listened on by `xray`?
5. If the panel DB shows the inbound, confirm `/usr/local/x-ui/bin/config.json` actually contains a `vless` inbound on `443`.

---

## 🔐 Security & Compliance

1. **Don't expose the panel over raw HTTP on the public internet** — prefer SSH tunnels; add a TLS reverse proxy later.
2. Rotate panel passwords / API tokens periodically.
3. The subscription URL is effectively a secret — do not share it publicly.
4. Keep Reality private keys only on the server; never commit them to git.
5. Personal / lawful use only; comply with local laws and your VPS provider's ToS.

---

## 🗺️ Roadmap

| Direction | Notes |
|-----------|-------|
| TLS + domain for the merge subscription | avoid plaintext HTTP subscription |
| Hysteria2 as a backup engine | weak‑network acceleration |
| Multi‑user subId | per‑user independent subscriptions via 3x‑ui |
| Monitoring & alerting | detect xray inbound not loaded, empty sub, latency spikes |
| Subscription auth | path token / Basic Auth to stop link‑leak scanning |

---

## ⚖️ License

[MIT](LICENSE) — provided as personal documentation / a reproducible template. Use responsibly and legally.

---

<div align="center">

**`oh-my-vpn = overseas dual‑exit (HK + CA) Xray Reality nodes + a merge‑subscription distributor on server A + local Clash consumption.`**

For users, the whole thing is just **one** link:

`http://<server-A>:2098/clash`

</div>

<!-- readme-visual-refresh:artwork-source -->
[Editable banner artwork · Excalidraw](assets/readme/banner.excalidraw)
<!-- /readme-visual-refresh:artwork-source -->


<!-- readme-visual-refresh:execution -->
## Demonstration captured on EHPC · 17 October 2026

![Original subscription-merge function executed on two explicit synthetic configuration blocks using reserved example addresses. No proxy connection, provider request or subscription update was made.](assets/readme/execution-result.png)

Original subscription-merge function executed on two explicit synthetic configuration blocks using reserved example addresses. No proxy connection, provider request or subscription update was made.

[Execution record and checksums](assets/readme/execution-record.json).
<!-- /readme-visual-refresh:execution -->
