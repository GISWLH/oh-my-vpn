#!/usr/bin/env python3
"""Serve a merged Clash + generic subscription with HK + CA nodes."""
from __future__ import annotations

import base64
import json
import os
import threading
import time
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

PORT = 2098
BIND = "0.0.0.0"
REFRESH_SECONDS = 300
DATA_DIR = Path("/var/lib/omv-sub")
SUBID = os.environ.get("OMV_SUBID", "omvmain01")
SUB_PORT = os.environ.get("OMV_SUB_PORT", "2097")
# Merge server runs on server A, so it fetches server A via localhost and
# server B via its public host. Read server B's host from the environment
# (example placeholder) — do not hardcode real IPs.
HOST_A = os.environ.get("OMV_HOST_A", "127.0.0.1")
HOST_B = os.environ.get("OMV_HOST_B", "203.0.113.20")

SOURCES = {
    "hk_clash": f"http://{HOST_A}:{SUB_PORT}/clash/{SUBID}",
    "hk_sub": f"http://{HOST_A}:{SUB_PORT}/sub/{SUBID}",
    "ca_clash": f"http://{HOST_B}:{SUB_PORT}/clash/{SUBID}",
    "ca_sub": f"http://{HOST_B}:{SUB_PORT}/sub/{SUBID}",
}

state_lock = threading.Lock()
state = {
    "clash": b"",
    "sub": b"",
    "updated_at": 0,
    "error": "",
}


def fetch(url: str, timeout: int = 15) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "omv-merged-sub/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def decode_sub_body(raw: bytes) -> list[str]:
    text = raw.decode("utf-8", errors="replace").strip()
    if not text:
        return []
    # 3x-ui may return plain links or base64
    if "://" in text:
        return [line.strip() for line in text.splitlines() if line.strip()]
    try:
        decoded = base64.b64decode(text).decode("utf-8", errors="replace")
        return [line.strip() for line in decoded.splitlines() if line.strip()]
    except Exception:
        return [text]


def extract_proxy_blocks(clash_yaml: str) -> list[str]:
    """Extract top-level proxy list items under proxies:.

    3x-ui clash export looks like:
      proxies:
      - type: vless
        name: ...
      proxy-groups:
      - name: PROXY
    """
    lines = clash_yaml.splitlines()
    blocks: list[str] = []
    i = 0
    while i < len(lines) and lines[i].strip() != "proxies:":
        i += 1
    if i >= len(lines):
        return blocks
    i += 1  # skip proxies:

    current: list[str] = []
    while i < len(lines):
        line = lines[i]
        # next top-level section (proxy-groups:/rules:)
        if line and not line[0].isspace() and not line.startswith("-"):
            break
        # new list item at indent 0: "- key:"
        if line.startswith("- "):
            if current:
                blocks.append("\n".join(current))
            current = [line]
        elif current and (line.startswith("  ") or line.startswith("\t") or line.strip() == ""):
            current.append(line)
        else:
            # unexpected; stop proxies section
            break
        i += 1
    if current:
        blocks.append("\n".join(current))
    return blocks


def normalize_proxy_block(block: str) -> str:
    """Preserve nested indentation under the proxy list item."""
    lines = block.splitlines()
    if not lines:
        return block
    out = []
    for idx, line in enumerate(lines):
        if idx == 0:
            s = line.lstrip()
            if s.startswith("-"):
                out.append("- " + s[1:].lstrip())
            else:
                out.append("- " + s)
            continue
        if not line.strip():
            out.append("")
            continue
        # 3x-ui uses 2 spaces for first-level keys and 4 for nested maps.
        # Keep relative depth from original leading spaces.
        leading = len(line) - len(line.lstrip(" "))
        depth = max(leading, 2)
        out.append((" " * depth) + line.lstrip())
    return "\n".join(out)


def build_clash(proxy_blocks: list[str]) -> str:
    names = []
    for block in proxy_blocks:
        for line in block.splitlines():
            if "name:" in line:
                name = line.split("name:", 1)[1].strip().strip("'\"")
                names.append(name)
                break

    # Prefer readable group aliases
    hk_names = [n for n in names if n.upper().startswith("HK") or "HK-" in n]
    ca_names = [n for n in names if n.upper().startswith("CA") or "CA-" in n]
    if not hk_names:
        hk_names = names[:1]
    if not ca_names:
        ca_names = names[1:2] if len(names) > 1 else names[:1]

    all_nodes = names[:]
    proxies_yaml = "\n".join(normalize_proxy_block(b) for b in proxy_blocks)

    def list_yaml(items: list[str], indent: int = 4) -> str:
        sp = " " * indent
        return "\n".join(f"{sp}- {x}" for x in items)

    return f"""# oh-my-vpn merged subscription (HK + CA)
# auto-generated, do not edit
proxies:
{proxies_yaml}

proxy-groups:
  - name: PROXY
    type: select
    proxies:
      - 自动选择
      - 香港
      - 加拿大
{list_yaml(all_nodes, 6)}
      - DIRECT

  - name: 自动选择
    type: url-test
    url: https://www.gstatic.com/generate_204
    interval: 300
    tolerance: 50
    proxies:
{list_yaml(all_nodes, 6)}

  - name: 香港
    type: select
    proxies:
{list_yaml(hk_names or all_nodes, 6)}

  - name: 加拿大
    type: select
    proxies:
{list_yaml(ca_names or all_nodes, 6)}

rules:
  - GEOIP,CN,DIRECT
  - MATCH,PROXY
"""


def refresh_once() -> None:
    errors = []
    proxy_blocks: list[str] = []
    links: list[str] = []

    for key in ("hk_clash", "ca_clash"):
        try:
            raw = fetch(SOURCES[key]).decode("utf-8", errors="replace")
            blocks = extract_proxy_blocks(raw)
            if not blocks:
                errors.append(f"{key}: no proxies")
            proxy_blocks.extend(blocks)
        except Exception as e:
            errors.append(f"{key}: {e}")

    for key in ("hk_sub", "ca_sub"):
        try:
            raw = fetch(SOURCES[key])
            links.extend(decode_sub_body(raw))
        except Exception as e:
            errors.append(f"{key}: {e}")

    # de-dupe links preserve order
    seen = set()
    uniq_links = []
    for link in links:
        if link not in seen:
            seen.add(link)
            uniq_links.append(link)

    clash_text = build_clash(proxy_blocks) if proxy_blocks else "# empty\nproxies: []\n"
    sub_text = "\n".join(uniq_links) + ("\n" if uniq_links else "")
    sub_b64 = base64.b64encode(sub_text.encode("utf-8"))

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    (DATA_DIR / "clash.yaml").write_text(clash_text, encoding="utf-8")
    (DATA_DIR / "sub.txt").write_bytes(sub_b64)
    (DATA_DIR / "status.json").write_text(
        json.dumps(
            {
                "updated_at": int(time.time()),
                "proxy_count": len(proxy_blocks),
                "link_count": len(uniq_links),
                "errors": errors,
            },
            indent=2,
        ),
        encoding="utf-8",
    )

    with state_lock:
        state["clash"] = clash_text.encode("utf-8")
        state["sub"] = sub_b64
        state["updated_at"] = int(time.time())
        state["error"] = "; ".join(errors)


def refresher() -> None:
    while True:
        try:
            refresh_once()
        except Exception as e:
            with state_lock:
                state["error"] = str(e)
        time.sleep(REFRESH_SECONDS)


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt: str, *args) -> None:
        return

    def _send(self, code: int, body: bytes, content_type: str) -> None:
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:  # noqa: N802
        path = self.path.split("?", 1)[0].rstrip("/") or "/"
        with state_lock:
            clash = state["clash"]
            sub = state["sub"]
            updated = state["updated_at"]
            err = state["error"]

        if path in ("/clash", "/clash.yaml", "/mihomo"):
            if not clash:
                self._send(503, b"subscription not ready\n", "text/plain; charset=utf-8")
                return
            self._send(200, clash, "application/yaml; charset=utf-8")
            return
        if path in ("/sub", "/subscription"):
            if not sub:
                self._send(503, b"subscription not ready\n", "text/plain; charset=utf-8")
                return
            self._send(200, sub, "text/plain; charset=utf-8")
            return
        if path in ("/status", "/health"):
            body = json.dumps(
                {
                    "ok": bool(clash and sub),
                    "updated_at": updated,
                    "error": err,
                    "endpoints": {
                        "clash": f"http://HOST:{PORT}/clash",
                        "sub": f"http://HOST:{PORT}/sub",
                    },
                },
                indent=2,
            ).encode()
            self._send(200, body, "application/json; charset=utf-8")
            return
        body = (
            "oh-my-vpn merged subscription\n\n"
            f"Clash:  http://HOST:{PORT}/clash\n"
            f"Generic: http://HOST:{PORT}/sub\n"
            f"Status: http://HOST:{PORT}/status\n"
        ).encode()
        self._send(200, body, "text/plain; charset=utf-8")


def main() -> None:
    refresh_once()
    t = threading.Thread(target=refresher, daemon=True)
    t.start()
    server = ThreadingHTTPServer((BIND, PORT), Handler)
    print(f"merged sub server on {BIND}:{PORT}", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
