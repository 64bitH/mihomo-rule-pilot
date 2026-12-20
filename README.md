# Mihomo Rule Pilot

[English](./README_EN.md) | 简体中文

面向 **Mihomo（Clash.Meta）透明旁路由** 用户的极简 Chrome / Edge 插件与轻量规则管理后端。

当你使用 Linux / OpenWrt / PVE / Mac 虚拟机作为透明旁路由时，局域网里的 Windows / macOS 浏览器通常**不开启本机代理**（因此 SwitchyOmega / ZeroOmega 等本地代理切换插件无法直接控制旁路由分流）。**Mihomo Rule Pilot** 让你在浏览器工具栏点一下，就能直接把当前网站添加到旁路由的置顶自定义规则中，自动完成：

1. 写入高优先级前置规则（`custom-rules.yaml`，订阅更新不丢失）
2. 合并配置并用 `mihomo -t` 校验合法性（失败自动回滚，绝不弄坏网络）
3. 调用 Mihomo API 热重载（不断网）
4. 自动断开该域名的旧连接并刷新当前标签页，**1 秒切换生效**

---

## 核心特性

* **动态读取策略组**：自动从 Mihomo `/proxies` 获取你自己的 `Selector` 策略组，无需硬编码节点组名，适配任意机场或自建配置。
* **智能主域名识别**：自动提取当前标签页主域名（兼容 `.com.cn`、`.co.jp`、`.co.uk` 等双后缀），支持一键切换「主域名 / 当前子域名」。
* **一键模式切换与订阅更新**：支持在弹窗内快速切换 `规则 / 全局` 模式；配置订阅地址后支持一键更新订阅。
* **极简零负担**：前端为纯原生 Chrome Manifest V3（无需构建步骤），后端为单文件 Python（仅依赖标准库 + `PyYAML`），支持可选 `Bearer Token` 鉴权。

---

## 工作原理与旁路由架构

```text
[ 局域网设备：Chrome / Edge 插件 ]
              │  HTTP POST /api/rule (端口 9091，可选 Bearer Token)
              ▼
[ 旁路由：Mihomo Rule Pilot 后端 ]
              ├── 1. 写入 /etc/mihomo/custom-rules.yaml（置顶自定义规则）
              ├── 2. 合并基础配置并用 `mihomo -t` 校验（失败自动回滚）
              ├── 3. 调用 Mihomo External Controller API (端口 9090) 热重载
              └── 4. 断开该域名现有连接，通知浏览器自动刷新当前标签页
```

### 适用平台与参考旁路由组成
本项目不绑定特定硬件或发行版，**只要旁路由运行 Mihomo（Clash.Meta）内核即可使用**，适用于：
* Debian / Ubuntu 等 Linux 旁路由（实体机、PVE / ESXi 虚拟机、macOS UTM 虚拟机等）
* OpenWrt 软路由 / 树莓派 / N100 等局域网透明网关

> **作者实测参考环境（Reference Setup）**
> * **宿主机**：macOS（Mac mini）
> * **虚拟化**：[UTM](https://mac.getutm.app/)（桥接网络模式，获取独立局域网 IP）
> * **旁路由系统**：Debian Linux（ARM64）
> * **代理内核**：[Mihomo (Clash.Meta)](https://github.com/MetaCubeX/mihomo)（透明代理网关 + 规则分流）
> * **Web 管理面板**：[Zashboard](https://github.com/Zephyruso/zashboard)（托管在 Mihomo `external-ui`，用于查看连接与切换节点）

---

## 前置条件与依赖工具

### 1. 旁路由侧
* **[Mihomo (Clash.Meta)](https://github.com/MetaCubeX/mihomo)**：需已正常运行，并在 Mihomo 配置中开启 `external-controller`（例如 `127.0.0.1:9090` 或 `0.0.0.0:9090`）；若配置了 `secret`，请同步填入 `config.yaml` 的 `mihomo_secret`。
* **运行环境**（二选一）：
  * **Linux `systemd` 部署**：需 `python3`（建议 3.8+）、`PyYAML`（`install.sh` 会自动安装）、`git`；若启用“一键更新订阅”功能，还需安装 `curl`。
  * **Docker 部署**：需 `Docker` 与 `Docker Compose`（镜像已内置 Python 3、PyYAML 与 `curl`）。
* **防火墙端口**：若旁路由开启了防火墙（`ufw` / `firewalld` / `nftables`），请对局域网放行后端端口（默认 `9091/tcp`）。
* **Web 管理面板（可选）**：插件底部提供“打开旁路由面板”快捷入口（默认跳转 `http://<旁路由IP>:9090/ui`），兼容 **Zashboard**、**MetaCubeXD**、**Yacd** 等面板，也可在插件设置中自定义面板地址。

### 2. 浏览器侧
* **独立运行，无需安装其他代理插件**（如 SwitchyOmega / ZeroOmega）。
* 兼容 **Chrome**、**Edge**、**Brave**、**Arc** 等所有基于 Chromium 的浏览器（Manifest V3）。

---

## 项目结构

```text
mihomo-rule-pilot/
├── backend/
│   ├── mihomo_rule_api.py          # 旁路由规则管理 HTTP API 服务
│   ├── config.example.yaml         # 配置文件模板（不含任何隐私信息）
│   ├── install.sh                  # Linux systemd 一键安装脚本
│   ├── Dockerfile                  # Docker 镜像构建文件
│   └── docker-compose.example.yml  # Docker Compose 示例
├── extension/                      # Chrome / Edge Manifest V3 插件（直接加载）
│   ├── manifest.json
│   ├── popup.html
│   ├── popup.css
│   ├── popup.js
│   ├── icon48.png
│   └── icon128.png
├── LICENSE
├── README.md
└── README_EN.md
```

---

## 快速开始

### 1. 在旁路由部署后端（支持 systemd 或 Docker）

#### 方式 A：Linux systemd 安装（推荐）
```bash
git clone https://github.com/64bitH/mihomo-rule-pilot.git
cd mihomo-rule-pilot/backend
sudo bash install.sh
```
按实际环境编辑 `/etc/mihomo-rule-pilot/config.yaml`（参考 `config.example.yaml`），然后重启服务：
```bash
sudo systemctl restart mihomo-rule-pilot
curl http://127.0.0.1:9091/api/health
```

#### 方式 B：Docker Compose
```bash
cd mihomo-rule-pilot/backend
cp config.example.yaml config.yaml
cp docker-compose.example.yml docker-compose.yml
# 编辑 config.yaml 后启动
docker compose up -d
```

### 2. 在 Chrome / Edge 安装插件
1. 打开 `chrome://extensions`（Edge 打开 `edge://extensions`）。
2. 打开右上角 **开发者模式**。
3. 点击 **加载已解压的扩展程序**，选择本项目的 `extension/` 目录。
4. 点击工具栏的 **Mihomo Rule Pilot** 图标 → 右下角 **设置** → 填入旁路由 API 地址（例如 `http://192.168.1.2:9091`）和可选的 `API Token`，保存即可使用。

---

## API 接口一览

| 方法与路径 | 说明 |
| --- | --- |
| `GET /api/health` | 健康检查与当前运行模式 |
| `GET /api/rules?domain=example.com` | 获取动态策略组、当前域名命中状态与自定义规则列表 |
| `POST /api/rule` | 添加/修改/删除域名规则（`{"domain":"example.com","action":"PROXY"}` 或 `"DELETE"`） |
| `POST /api/mode` | 切换 Mihomo 运行模式（`rule` / `global` / `direct`） |
| `POST /api/update-sub` | 拉取远程订阅并合并自定义规则后热重载 |
| `GET /download/extension.zip` | 若配置了 `extension_zip`，可供局域网其他设备直接下载插件包 |

---

## 安全提示
* 默认建议仅在受信任的家庭局域网内使用；如需更高安全性，请在 `config.yaml` 中设置 `api_token`，并在插件设置中填写相同 Token。
* 请勿将包含个人订阅链接或 Token 的 `config.yaml` 提交到公开仓库（`.gitignore` 已默认忽略 `backend/config.yaml`）。

## License
[MIT](./LICENSE)
