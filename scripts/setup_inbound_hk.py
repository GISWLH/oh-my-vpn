#!/usr/bin/env python3
import json
import os
import re
import secrets
import subprocess
import urllib.request
import uuid

# All values below are read from the environment so this script can be reused
# as a template. Do NOT hardcode real IPs / panel paths / secrets here.
HOST = os.environ.get("OMV_HOST_A", "203.0.113.10")              # public IP of this VPS
SUBID = os.environ.get("OMV_SUBID", "omvmain01")
EMAIL = os.environ.get("OMV_EMAIL", "main")
PANEL_PORT = os.environ.get("OMV_PANEL_PORT", "2096")
PANEL_PATH = os.environ.get("OMV_PANEL_PATH", "CHANGE_ME_PANEL_PATH")
BASE = f"http://127.0.0.1:{PANEL_PORT}/{PANEL_PATH}"
ENV_FILE = os.environ.get("XUI_INSTALL_ENV", "/etc/x-ui/install-result.env")
XRAY_BIN = os.environ.get("XRAY_BIN", "/usr/local/x-ui/bin/xray-linux-amd64")

env = open(ENV_FILE, encoding="utf-8").read()
token = re.search(r"XUI_API_TOKEN=([^\n]+)", env).group(1).strip().strip("'\"")

out = subprocess.check_output([XRAY_BIN, "x25519"], text=True)
priv = pub = None
for line in out.splitlines():
    if "Private" in line:
        priv = line.split(":", 1)[1].strip()
    if "Password" in line or "Public" in line:
        pub = line.split(":", 1)[1].strip()

short_id = secrets.token_hex(4)
client_id = str(uuid.uuid4())
print("keys", priv, pub)
print("uuid", client_id, "short", short_id)


def api(method, path, data=None):
    url = BASE + path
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


print("list", api("GET", "/panel/api/inbounds/list"))

inbound = {
    "up": 0,
    "down": 0,
    "total": 0,
    "remark": "HK-VLESS-Reality",
    "enable": True,
    "expiryTime": 0,
    "listen": "",
    "port": 443,
    "protocol": "vless",
    "settings": {
        "clients": [
            {
                "id": client_id,
                "email": EMAIL,
                "flow": "xtls-rprx-vision",
                "limitIp": 0,
                "totalGB": 0,
                "expiryTime": 0,
                "enable": True,
                "tgId": "",
                "subId": SUBID,
                "comment": "main",
                "reset": 0,
            }
        ],
        "decryption": "none",
        "encryption": "none",
        "fallbacks": [],
    },
    "streamSettings": {
        "network": "tcp",
        "security": "reality",
        "externalProxy": [],
        "realitySettings": {
            "show": False,
            "xver": 0,
            "target": "www.microsoft.com:443",
            "serverNames": ["www.microsoft.com", "microsoft.com"],
            "privateKey": priv,
            "minClientVer": "",
            "maxClientVer": "",
            "maxTimediff": 0,
            "shortIds": [short_id, ""],
            "settings": {
                "publicKey": pub,
                "fingerprint": "chrome",
                "serverName": "",
                "spiderX": "/",
            },
        },
        "tcpSettings": {"acceptProxyProtocol": False, "header": {"type": "none"}},
    },
    "sniffing": {
        "enabled": True,
        "destOverride": ["http", "tls", "quic"],
        "metadataOnly": False,
        "routeOnly": False,
    },
}

add = api("POST", "/panel/api/inbounds/add", inbound)
print("add_success", add.get("success"), add.get("msg"))
links = api("GET", f"/panel/api/clients/subLinks/{SUBID}")
print("links", links)

meta = {
    "host": HOST,
    "uuid": client_id,
    "publicKey": pub,
    "privateKey": priv,
    "shortId": short_id,
    "subId": SUBID,
    "email": EMAIL,
    "panel": f"http://{HOST}:{PANEL_PORT}/{PANEL_PATH}",
    "subUrl": f"http://{HOST}:2097/sub/{SUBID}",
    "clashSubUrl": f"http://{HOST}:2097/clash/{SUBID}",
    "add": add,
    "links": links,
}
open("/root/omv-proxy-hk.json", "w", encoding="utf-8").write(
    json.dumps(meta, indent=2, ensure_ascii=False)
)
print("saved /root/omv-proxy-hk.json")
