# Mihomo Rule Pilot

English | [简体中文](./README.md)

A lightweight **Chrome / Edge (Manifest V3) extension + single-file Python backend** for **Mihomo (Clash.Meta) transparent side routers**.

When running Mihomo on a Linux / OpenWrt / Proxmox / macOS VM transparent gateway, LAN clients do not run local proxy clients—so browser-side proxy switchers (like SwitchyOmega) cannot change router-level routing rules. **Mihomo Rule Pilot** lets you re-route any website directly from your browser toolbar in one click:

1. Prepends a high-priority `DOMAIN-SUFFIX` / `DOMAIN` rule to `custom-rules.yaml` (preserved across subscription updates)
2. Merges & validates the config using `mihomo -t` (automatic rollback on error)
3. Hot-reloads Mihomo via its External Controller API with zero downtime
4. Closes active stale connections for that domain and refreshes the current tab

---

## Features

* **Dynamic Proxy Groups**: Automatically fetches all `Selector` groups from Mihomo `/proxies`—works with any subscription or custom config out of the box.
* **Smart Root Domain Detection**: Automatically extracts the registrable root domain (including multi-part TLDs like `.co.uk`, `.co.jp`, `.com.cn`) with one-click toggle between root domain and exact subdomain.
* **Mode Switch & Subscription Refresh**: Toggle `Rule / Global` mode directly from the popup, and optionally trigger one-click remote subscription updates.
* **Minimal & Transparent**: Pure Manifest V3 (zero build step) + single-file Python 3 backend (stdlib + `PyYAML`), with optional Bearer Token authentication.

---

## Quick Start

### 1. Deploy the Backend on Your Side Router

#### Option A: Linux `systemd`
```bash
git clone https://github.com/64bitH/mihomo-rule-pilot.git
cd mihomo-rule-pilot/backend
sudo bash install.sh
```
Edit `/etc/mihomo-rule-pilot/config.yaml` as needed, then restart:
```bash
sudo systemctl restart mihomo-rule-pilot
curl http://127.0.0.1:9091/api/health
```

#### Option B: Docker Compose
```bash
cd mihomo-rule-pilot/backend
cp config.example.yaml config.yaml
cp docker-compose.example.yml docker-compose.yml
docker compose up -d
```

### 2. Load the Chrome / Edge Extension
1. Navigate to `chrome://extensions` (or `edge://extensions`).
2. Enable **Developer mode**.
3. Click **Load unpacked** and select the `extension/` folder.
4. Click the **Mihomo Rule Pilot** icon → **Settings** → enter your side-router API URL (e.g., `http://192.168.1.2:9091`) and optional Bearer Token.

---

## Security Notes
* Intended for trusted LAN environments; set `api_token` in `config.yaml` if you want Bearer token authentication.
* Never commit your personal `backend/config.yaml` containing subscription URLs or tokens (already excluded in `.gitignore`).

## License
[MIT](./LICENSE)
