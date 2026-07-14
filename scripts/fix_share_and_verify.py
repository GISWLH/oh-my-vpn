#!/usr/bin/env python3
"""Fix share address + verify subscription URLs on a local 3x-ui panel.

Hosts / panel paths are read from environment variables (with example
placeholders) so the script stays a reusable template. Do not hardcode real
IPs or the secret panel path here. Relevant env vars:
    OMV_HOST_A, OMV_HOST_B  OMV_PANEL_PORT  OMV_PANEL_PATH  XUI_INSTALL_ENV
"""
import json
import os
import re
import sys
import urllib.request

role = sys.argv[1]  # hk | ca
HOST_A = os.environ.get("OMV_HOST_A", "203.0.113.10")
HOST_B = os.environ.get("OMV_HOST_B", "203.0.113.20")
PANEL_PORT = os.environ.get("OMV_PANEL_PORT", "2096")
PANEL_PATH = os.environ.get("OMV_PANEL_PATH", "CHANGE_ME_PANEL_PATH")
ENV_FILE = os.environ.get("XUI_INSTALL_ENV", "/etc/x-ui/install-result.env")

if role == "hk":
    host = HOST_A
    base = f"http://127.0.0.1:{PANEL_PORT}/{PANEL_PATH}"
    env_path = ENV_FILE
    meta_path = "/root/omv-proxy-hk.json"
else:
    host = HOST_B
    env = open(ENV_FILE, encoding="utf-8").read()
    path = re.search(r"XUI_WEB_BASE_PATH=([^\n]+)", env).group(1).strip().strip("'\"")
    port = re.search(r"XUI_PANEL_PORT=([^\n]+)", env).group(1).strip().strip("'\"")
    base = f"http://127.0.0.1:{port}/{path.strip('/')}"
    env_path = ENV_FILE
    meta_path = "/home/ubuntu/omv-proxy-ca.json"

env = open(env_path, encoding="utf-8").read()
token = re.search(r"XUI_API_TOKEN=([^\n]+)", env).group(1).strip().strip("'\"")


def api(method, path, data=None):
    url = base + path
    body = None
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {token}",
    }
    if data is not None:
        body = json.dumps(data).encode()
    req = urllib.request.Request(url, data=body, headers=headers, method=method)
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode())


lst = api("GET", "/panel/api/inbounds/list")
inbounds = lst.get("obj") or []
print("inbounds", [(i["id"], i["remark"], i["port"], i.get("shareAddrStrategy"), i.get("shareAddr")) for i in inbounds])

for ib in inbounds:
    full = api("GET", f"/panel/api/inbounds/get/{ib['id']}")["obj"]
    # settings/streamSettings may already be objects
    payload = {
        "id": full["id"],
        "up": full.get("up", 0),
        "down": full.get("down", 0),
        "total": full.get("total", 0),
        "remark": full["remark"],
        "enable": full["enable"],
        "expiryTime": full.get("expiryTime", 0),
        "listen": full.get("listen", ""),
        "port": full["port"],
        "protocol": full["protocol"],
        "settings": full["settings"],
        "streamSettings": full["streamSettings"],
        "sniffing": full["sniffing"],
        "shareAddrStrategy": "custom",
        "shareAddr": host,
    }
    upd = api("POST", f"/panel/api/inbounds/update/{ib['id']}", payload)
    print("update", ib["id"], upd.get("success"), upd.get("msg"))

# also create host entries as backup
for ib in inbounds:
    try:
        h = api(
            "POST",
            "/panel/api/hosts/add",
            {
                "inboundIds": [ib["id"]],
                "remark": f"{role}-public",
                "hosts": [host],
                "port": ib["port"],
                "security": "same",
                "tags": [role.upper()],
            },
        )
        print("host_add", ib["id"], h.get("success"), h.get("msg"))
    except Exception as e:
        print("host_add_err", ib["id"], e)

SUBID = os.environ.get("OMV_SUBID", "omvmain01")

links = api("GET", f"/panel/api/clients/subLinks/{SUBID}")
print("links", links)

sub_url = f"http://{host}:2097/sub/{SUBID}"
clash_url = f"http://{host}:2097/clash/{SUBID}"
print("sub_url", sub_url)
print("clash_url", clash_url)

# fetch subscription from local sub server
import urllib.error

for name, url in [("sub", f"http://127.0.0.1:2097/sub/{SUBID}"), ("clash", f"http://127.0.0.1:2097/clash/{SUBID}")]:
    try:
        with urllib.request.urlopen(url, timeout=15) as r:
            body = r.read()
            print(name, "status", r.status, "len", len(body), "ctype", r.headers.get("content-type"))
            if name == "sub":
                import base64

                try:
                    decoded = base64.b64decode(body).decode("utf-8", errors="replace")
                except Exception:
                    decoded = body.decode("utf-8", errors="replace")
                print(name, "body:\n", decoded[:1000])
            else:
                print(name, "body:\n", body[:1000].decode("utf-8", errors="replace"))
    except Exception as e:
        print(name, "fetch_err", e)

meta = json.load(open(meta_path, encoding="utf-8"))
meta["subUrl"] = sub_url
meta["clashSubUrl"] = clash_url
meta["fixedLinks"] = links
open(meta_path, "w", encoding="utf-8").write(json.dumps(meta, indent=2, ensure_ascii=False))
print("meta updated", meta_path)