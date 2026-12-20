#!/usr/bin/env python3
"""
Mihomo Rule Pilot - Side-Router Rule Manager API

A lightweight HTTP API server for Linux/OpenWrt Mihomo (Clash.Meta) side routers.
Works with the companion Chrome/Edge Manifest V3 extension to:
  - Dynamically list Selector proxy groups from the running Mihomo core
  - Add / update / delete high-priority prepend domain rules
  - Safely merge rules into Mihomo config, validate with `mihomo -t`, and hot-reload
  - Close active stale connections for the modified domain so browser refreshes apply immediately
  - Optionally fetch & update the remote subscription while preserving all custom rules
"""

import http.server
import json
import os
import re
import subprocess
import threading
import urllib.parse
import urllib.request
import yaml

CONFIG_PATH = os.environ.get("MRP_CONFIG", "/etc/mihomo-rule-pilot/config.yaml")
DOMAIN_RE = re.compile(
    r"^[a-zA-Z0-9]([a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?(\.[a-zA-Z0-9]([a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?)+$"
)
LOCK = threading.Lock()


def load_app_config():
    defaults = {
        "listen_host": "0.0.0.0",
        "listen_port": 9091,
        "api_token": "",
        "mihomo_api": "http://127.0.0.1:9090",
        "mihomo_secret": "",
        "mihomo_bin": "/usr/local/bin/mihomo",
        "mihomo_dir": "/etc/mihomo",
        "mihomo_config": "/etc/mihomo/config.yaml",
        "custom_rules_file": "/etc/mihomo/custom-rules.yaml",
        "base_config_file": "/etc/mihomo/subscription.yaml",
        "subscription_url": "",
        "subscription_proxy": "http://127.0.0.1:7890",
        "extension_zip": "",
        "reload_command": "",
    }
    if os.path.exists(CONFIG_PATH):
        with open(CONFIG_PATH, "r", encoding="utf-8") as f:
            user_cfg = yaml.safe_load(f) or {}
        defaults.update({k: v for k, v in user_cfg.items() if v is not None})
    return defaults


CFG = load_app_config()


def mihomo_headers():
    h = {"Content-Type": "application/json"}
    if CFG.get("mihomo_secret"):
        h["Authorization"] = f"Bearer {CFG['mihomo_secret']}"
    return h


def mihomo_request(path, method="GET", payload=None, timeout=5):
    url = CFG["mihomo_api"].rstrip("/") + path
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    req = urllib.request.Request(url, data=data, headers=mihomo_headers(), method=method)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read()
        return resp.status, (json.loads(raw.decode("utf-8")) if raw else {})


def get_selector_groups():
    """Dynamically fetch Selector proxy groups from Mihomo so no group names are hardcoded."""
    groups = ["DIRECT"]
    try:
        _, data = mihomo_request("/proxies")
        proxies = data.get("proxies") or {}
        for name, info in proxies.items():
            if name in ("GLOBAL", "DIRECT", "REJECT"):
                continue
            if info.get("type") == "Selector":
                groups.append(name)
    except Exception:
        groups.append("PROXY")
    return groups


def get_mihomo_mode():
    try:
        _, data = mihomo_request("/configs")
        return data.get("mode", "rule")
    except Exception:
        return "unknown"


def load_prepend_rules():
    path = CFG["custom_rules_file"]
    if not os.path.exists(path):
        return []
    with open(path, "r", encoding="utf-8") as f:
        data = yaml.safe_load(f) or {}
    return list(data.get("prepend") or [])


def save_prepend_rules(rules):
    path = CFG["custom_rules_file"]
    os.makedirs(os.path.dirname(path), exist_ok=True)
    header = "# Custom prepend rules managed by Mihomo Rule Pilot\n\n"
    content = header + yaml.safe_dump({"prepend": rules}, allow_unicode=True, sort_keys=False)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(content)
    os.replace(tmp, path)


def parse_rule(rule_str):
    parts = [p.strip() for p in str(rule_str).split(",")]
    if len(parts) >= 3:
        return parts[0], parts[1].lower(), parts[2]
    return None, None, None


def merge_and_reload():
    """Merge custom prepend rules into Mihomo config, validate with `mihomo -t`, and hot-reload."""
    if CFG.get("reload_command"):
        res = subprocess.run(CFG["reload_command"], shell=True, capture_output=True, text=True)
        if res.returncode != 0:
            raise RuntimeError((res.stderr or res.stdout).strip() or "reload_command failed")
        return

    base_file = CFG["base_config_file"] if os.path.exists(CFG["base_config_file"]) else CFG["mihomo_config"]
    with open(base_file, "r", encoding="utf-8") as f:
        mcfg = yaml.safe_load(f) or {}

    prepend_rules = load_prepend_rules()
    prepend_set = set(prepend_rules)
    existing_rules = [r for r in (mcfg.get("rules") or []) if r not in prepend_set]
    mcfg["rules"] = prepend_rules + existing_rules

    target = CFG["mihomo_config"]
    target_new = target + ".new"
    with open(target_new, "w", encoding="utf-8") as f:
        yaml.safe_dump(mcfg, f, allow_unicode=True, sort_keys=False)

    check = subprocess.run(
        [CFG["mihomo_bin"], "-d", CFG["mihomo_dir"], "-t", "-f", target_new],
        capture_output=True,
        text=True,
    )
    if check.returncode != 0:
        if os.path.exists(target_new):
            os.remove(target_new)
        raise RuntimeError((check.stderr or check.stdout).strip())

    os.replace(target_new, target)
    mihomo_request("/configs?force=true", method="PUT", payload={"path": target})


def fetch_subscription():
    sub_url = CFG.get("subscription_url", "").strip()
    if not sub_url:
        raise RuntimeError("subscription_url is not configured in config.yaml")

    base_file = CFG["base_config_file"]
    tmp = base_file + ".tmp"
    proxies_to_try = [CFG.get("subscription_proxy") or None, None]
    last_err = ""
    for proxy in proxies_to_try:
        cmd = ["curl", "-fsSL", "--max-time", "30", "-A", "clash-verge/v2.0", "-o", tmp, sub_url]
        if proxy:
            cmd[1:1] = ["-x", proxy]
        res = subprocess.run(cmd, capture_output=True, text=True)
        if res.returncode == 0 and os.path.exists(tmp) and os.path.getsize(tmp) > 512:
            with open(tmp, "r", encoding="utf-8") as f:
                data = yaml.safe_load(f)
            if isinstance(data, dict) and data.get("proxies"):
                os.replace(tmp, base_file)
                return len(data["proxies"])
        last_err = (res.stderr or res.stdout).strip()
    if os.path.exists(tmp):
        os.remove(tmp)
    raise RuntimeError(f"Failed to fetch subscription: {last_err}")


def close_domain_connections(domain):
    closed = 0
    try:
        _, data = mihomo_request("/connections")
        for conn in data.get("connections") or []:
            host = (conn.get("metadata") or {}).get("host", "").lower()
            if host == domain or host.endswith("." + domain):
                cid = conn.get("id")
                if cid:
                    try:
                        mihomo_request(f"/connections/{cid}", method="DELETE", timeout=2)
                        closed += 1
                    except Exception:
                        pass
    except Exception:
        pass
    return closed


class Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass

    def _send_cors(self):
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, Authorization")

    def _send_json(self, code, obj):
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self._send_cors()
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _check_auth(self):
        expected = CFG.get("api_token", "").strip()
        if not expected:
            return True
        auth = self.headers.get("Authorization", "")
        if auth == f"Bearer {expected}":
            return True
        self._send_json(401, {"ok": False, "error": "Unauthorized: invalid or missing API token"})
        return False

    def do_OPTIONS(self):
        self.send_response(204)
        self._send_cors()
        self.end_headers()

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)

        if parsed.path == "/download/extension.zip":
            zip_path = CFG.get("extension_zip", "")
            if not zip_path or not os.path.exists(zip_path):
                return self._send_json(404, {"ok": False, "error": "extension.zip not configured"})
            with open(zip_path, "rb") as f:
                data = f.read()
            self.send_response(200)
            self._send_cors()
            self.send_header("Content-Type", "application/zip")
            self.send_header("Content-Disposition", 'attachment; filename="mihomo-rule-pilot-ext.zip"')
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return

        if parsed.path == "/api/health":
            return self._send_json(200, {"ok": True, "mode": get_mihomo_mode()})

        if not self._check_auth():
            return

        if parsed.path == "/api/rules":
            qs = urllib.parse.parse_qs(parsed.query)
            query_domain = (qs.get("domain") or [""])[0].strip().lower()
            rules = load_prepend_rules()
            matched_action = None
            matched_rule = None
            custom_items = []
            for r in rules:
                rtype, payload, target = parse_rule(r)
                if not rtype:
                    continue
                custom_items.append({"rule": r, "type": rtype, "domain": payload, "target": target})
                if query_domain and matched_action is None:
                    if rtype == "DOMAIN" and query_domain == payload:
                        matched_action = target
                        matched_rule = r
                    elif rtype == "DOMAIN-SUFFIX" and (query_domain == payload or query_domain.endswith("." + payload)):
                        matched_action = target
                        matched_rule = r
            return self._send_json(200, {
                "ok": True,
                "mode": get_mihomo_mode(),
                "groups": get_selector_groups(),
                "has_subscription": bool(CFG.get("subscription_url")),
                "query_domain": query_domain,
                "matched_action": matched_action,
                "matched_rule": matched_rule,
                "rules": custom_items,
            })

        self._send_json(404, {"ok": False, "error": "not found"})

    def do_POST(self):
        if not self._check_auth():
            return

        parsed = urllib.parse.urlparse(self.path)
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length) if length > 0 else b"{}"
        try:
            body = json.loads(raw.decode("utf-8"))
        except Exception:
            return self._send_json(400, {"ok": False, "error": "invalid json"})

        if parsed.path == "/api/mode":
            mode = (body.get("mode") or "").lower()
            if mode not in ("rule", "global", "direct"):
                return self._send_json(400, {"ok": False, "error": "invalid mode"})
            try:
                mihomo_request("/configs", method="PATCH", payload={"mode": mode})
                return self._send_json(200, {"ok": True, "mode": mode})
            except Exception as e:
                return self._send_json(500, {"ok": False, "error": str(e)})

        if parsed.path == "/api/update-sub":
            with LOCK:
                try:
                    count = fetch_subscription()
                    merge_and_reload()
                    return self._send_json(200, {"ok": True, "proxies_count": count})
                except Exception as e:
                    return self._send_json(500, {"ok": False, "error": str(e)})

        if parsed.path == "/api/rule":
            domain = (body.get("domain") or "").strip().lower().lstrip(".")
            action = (body.get("action") or "").strip()
            match_type = (body.get("match_type") or "DOMAIN-SUFFIX").strip().upper()
            if match_type not in ("DOMAIN-SUFFIX", "DOMAIN"):
                match_type = "DOMAIN-SUFFIX"

            if not domain or not DOMAIN_RE.match(domain):
                return self._send_json(400, {"ok": False, "error": f"Invalid domain: {domain}"})

            valid_groups = set(get_selector_groups()) | {"REJECT"}
            if action != "DELETE" and action not in valid_groups:
                return self._send_json(400, {"ok": False, "error": f"Unknown proxy group: {action}"})

            with LOCK:
                old_rules = load_prepend_rules()
                new_rules = []
                for r in old_rules:
                    rtype, payload, _ = parse_rule(r)
                    if rtype in ("DOMAIN", "DOMAIN-SUFFIX") and payload == domain:
                        continue
                    new_rules.append(r)

                added_rule = None
                if action != "DELETE":
                    added_rule = f"{match_type},{domain},{action}"
                    new_rules.insert(0, added_rule)

                save_prepend_rules(new_rules)
                try:
                    merge_and_reload()
                except Exception as e:
                    save_prepend_rules(old_rules)
                    return self._send_json(500, {"ok": False, "error": f"Validation failed (rolled back): {e}"})

            closed = close_domain_connections(domain)
            return self._send_json(200, {
                "ok": True,
                "domain": domain,
                "action": action,
                "rule": added_rule,
                "closed_connections": closed,
            })

        self._send_json(404, {"ok": False, "error": "not found"})


if __name__ == "__main__":
    srv = http.server.ThreadingHTTPServer((CFG["listen_host"], int(CFG["listen_port"])), Handler)
    print(f"Mihomo Rule Pilot API listening on http://{CFG['listen_host']}:{CFG['listen_port']}")
    srv.serve_forever()
