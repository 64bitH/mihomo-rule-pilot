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
