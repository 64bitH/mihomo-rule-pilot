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

## Architecture & Reference Setup

```text
[ LAN Client: Chrome / Edge Extension ]
              │  HTTP POST /api/rule (port 9091, optional Bearer Token)
              ▼
[ Side Router: Mihomo Rule Pilot Backend ]
              ├── 1. Update /etc/mihomo/custom-rules.yaml (prepended rules)
              ├── 2. Merge base config & validate via `mihomo -t` (auto-rollback on error)
              ├── 3. Hot-reload via Mihomo External Controller API (port 9090)
              └── 4. Close stale connections for the domain & auto-refresh the active tab
```

### Compatible Platforms & Reference Side-Router Stack
This project is hardware- and distro-agnostic—**any transparent gateway running Mihomo (Clash.Meta) works**, including:
* Debian / Ubuntu Linux gateways (bare metal, Proxmox VE / ESXi VMs, macOS UTM VMs, etc.)
* OpenWrt, Raspberry Pi, N100 mini PCs, or Docker hosts

> **Author's Tested Reference Setup**
> * **Host**: macOS (Mac mini)
> * **Virtualization**: [UTM](https://mac.getutm.app/) (Bridged networking with a dedicated LAN IP)
> * **Guest OS**: Debian Linux (ARM64)
> * **Proxy Core**: [Mihomo (Clash.Meta)](https://github.com/MetaCubeX/mihomo) (transparent gateway)
> * **Web Dashboard**: [Zashboard](https://github.com/Zephyruso/zashboard) (served via Mihomo `external-ui`)

---

## Prerequisites & Companion Tools

### 1. Side Router
* **[Mihomo (Clash.Meta)](https://github.com/MetaCubeX/mihomo)** running with `external-controller` enabled (e.g., `127.0.0.1:9090` or `0.0.0.0:9090`). If `secret` is configured in Mihomo, set the same value in `mihomo_secret` inside `config.yaml`.
* **Runtime** (choose one):
  * **Linux `systemd`**: `python3` (3.8+ recommended), `PyYAML` (auto-installed by `install.sh`), `git`, and `curl` (required if you use one-click subscription updates).
  * **Docker**: `Docker` and `Docker Compose` (Python 3, PyYAML, and `curl` are bundled in the image).
* **Firewall**: Allow LAN access to the backend API port (default `9091/tcp`) if a firewall is enabled.
* **Web Dashboard (Optional)**: The extension includes a quick link to your Mihomo dashboard (defaults to `http://<router-ip>:9090/ui`), compatible with **Zashboard**, **MetaCubeXD**, **Yacd**, etc., and customizable in extension settings.

### 2. Browser
* **Standalone—no other proxy extensions required** (such as SwitchyOmega / ZeroOmega).
* Compatible with **Chrome**, **Edge**, **Brave**, **Arc**, and other Chromium-based browsers (Manifest V3).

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
