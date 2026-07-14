#!/usr/bin/env python3
import json
import os
import re
import secrets
import subprocess
import urllib.request
import uuid

# Read host from env so this stays a reusable template (no hardcoded real IP).
HOST = os.environ.get("OMV_HOST_B", "203.0.113.20")            # public IP of this VPS
SUBID = os.environ.get("OMV_SUBID", "omvmain01")
EMAIL = os.environ.get("OMV_EMAIL", "main")
ENV_FILE = os.environ.get("XUI_INSTALL_ENV", "/etc/x-ui/install-result.env")
XRAY_BIN = os.environ.get("XRAY_BIN", "/usr/local/x-ui/bin/xray-linux-amd64")

env = open(ENV_FILE, encoding="utf-8").read()
token = re.search(r"XUI_API_TOKEN=([^\n]+)", env).group(1).strip().strip("'\"")
path = re.search(r"XUI_WEB_BASE_PATH=([^\n]+)", env).group(1).strip().strip("'\"")
port = re.search(r"XUI_PANEL_PORT=([^\n]+)", env).group(1).strip().strip("'\"")
base_path = path.strip("/")
BASE = f"http://127.0.0.1:{port}/{base_path}"

out = subprocess.check_output([XRAY_BIN, "x25519"], text=True)
priv = pub = None
for line in out.splitlines():
    if "Private" in line:
        priv = line.split(":", 1)[1].strip()
    if "Password" in line or "Public" in line:
        pub = line.split(":", 1)[1].strip()

short_id = secrets.token_hex(4)
client_id = str(uuid.uuid4())
print("BASE", BASE)
print("keys", priv, pub)
print("uuid", client_id, "short", short_id)


def api(method, path_, data=None):
    url = BASE + path_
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
    "remark": "CA-VLESS-Reality",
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
print("vless", add.get("success"), add.get("msg"))

# Optional Hysteria2
hy_auth = secrets.token_urlsafe(18)
hy_port = 36712
subprocess.check_call(
    "openssl req -x509 -newkey rsa:2048 -keyout /etc/x-ui/hy2.key "
    "-out /etc/x-ui/hy2.crt -days 3650 -nodes -subj /CN=bing.com "
    ">/dev/null 2>&1",
    shell=True,
)

hy_inbound = {
    "up": 0,
    "down": 0,
    "total": 0,
    "remark": "CA-Hysteria2",
    "enable": True,
    "expiryTime": 0,
    "listen": "",
    "port": hy_port,
    "protocol": "hysteria",
    "settings": {
        "version": 2,
        "clients": [
            {
                "password": hy_auth,
                "email": EMAIL + "-hy2",
                "limitIp": 0,
                "totalGB": 0,
                "expiryTime": 0,
                "enable": True,
                "tgId": "",
                "subId": SUBID,
                "comment": "hy2",
                "reset": 0,
            }
        ],
    },
    "streamSettings": {
        "network": "udp",
        "security": "tls",
        "tlsSettings": {
            "serverName": "bing.com",
            "certificates": [
                {
                    "certificateFile": "/etc/x-ui/hy2.crt",
                    "keyFile": "/etc/x-ui/hy2.key",
                }
            ],
            "alpn": ["h3"],
        },
    },
    "sniffing": {
        "enabled": True,
        "destOverride": ["http", "tls", "quic"],
        "metadataOnly": False,
        "routeOnly": False,
    },
}
try:
    hy = api("POST", "/panel/api/inbounds/add", hy_inbound)
    print("hy", hy.get("success"), hy.get("msg"))
except Exception as e:
    hy = {"success": False, "msg": str(e)}
    print("hy exception", e)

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
    "hy_auth": hy_auth,
    "hy_port": hy_port,
    "panel": f"http://{HOST}:{port}/{base_path}",
    "subUrl": f"http://{HOST}:2097/sub/{SUBID}",
    "clashSubUrl": f"http://{HOST}:2097/clash/{SUBID}",
    "vless_add": add,
    "hy_add": hy,
    "links": links,
}
open("/home/ubuntu/omv-proxy-ca.json", "w", encoding="utf-8").write(
    json.dumps(meta, indent=2, ensure_ascii=False)
)
print("saved /home/ubuntu/omv-proxy-ca.json")
