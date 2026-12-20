const DEFAULT_API = "http://192.168.1.2:9091";

const MULTI_TLDS = new Set([
  "com.cn", "net.cn", "org.cn", "gov.cn", "edu.cn",
  "co.uk", "org.uk", "ac.uk",
  "co.jp", "ne.jp", "or.jp",
  "com.hk", "com.tw", "com.au", "com.sg", "co.kr"
]);

let apiBase = DEFAULT_API;
let apiToken = "";
let dashboardUrl = "";
let currentTabId = null;
let exactHost = "";
let rootDomain = "";
let currentScope = "root";

const $ = (id) => document.getElementById(id);

function extractRootDomain(host) {
  if (!host) return "";
  if (/^\d+\.\d+\.\d+\.\d+$/.test(host) || !host.includes(".")) return host;
  const parts = host.toLowerCase().split(".");
  if (parts.length <= 2) return host.toLowerCase();
  const last2 = parts.slice(-2).join(".");
  if (MULTI_TLDS.has(last2) && parts.length >= 3) {
    return parts.slice(-3).join(".");
  }
  return last2;
}

function authHeaders(extra = {}) {
  const h = { ...extra };
  if (apiToken) h["Authorization"] = `Bearer ${apiToken}`;
  return h;
}

function showToast(msg, isErr = false) {
  const el = $("toast");
  el.textContent = msg;
  el.className = "toast " + (isErr ? "err" : "ok");
  clearTimeout(showToast._t);
  showToast._t = setTimeout(() => el.classList.add("hidden"), 3500);
}

function setLoading(loading) {
  document.querySelectorAll(".actions .btn, #deleteBtn, #applySelectBtn, #updateSubBtn").forEach((b) => {
    b.disabled = loading;
  });
}

function updateDashboardLink() {
  if (dashboardUrl) {
    $("dashboardLink").href = dashboardUrl;
    return;
  }
  try {
    const u = new URL(apiBase);
    $("dashboardLink").href = `http://${u.hostname}:9090/ui`;
  } catch (_) {
    $("dashboardLink").href = "http://192.168.1.2:9090/ui";
  }
}

function renderGroups(groups) {
  const container = $("quickActions");
  const moreRow = $("moreGroupsRow");
  const select = $("groupSelect");

  const nonDirect = (groups || []).filter((g) => g !== "DIRECT");
  const primaryProxy = nonDirect[0] || "PROXY";
  const secondary = nonDirect[1] || null;

  const quickButtons = [
    { target: primaryProxy, label: primaryProxy, icon: "🌐", cls: "btn-proxy" },
    { target: "DIRECT", label: "直连", icon: "⚡", cls: "btn-direct" }
  ];
  if (secondary) {
    quickButtons.push({ target: secondary, label: secondary, icon: "✨", cls: "btn-accent" });
  }

  container.style.gridTemplateColumns = `repeat(${quickButtons.length}, 1fr)`;
  container.innerHTML = "";
  for (const item of quickButtons) {
    const btn = document.createElement("button");
    btn.className = `btn ${item.cls}`;
    btn.title = `将当前域名指向 ${item.target}`;
    btn.innerHTML = `<span class="btn-icon">${item.icon}</span><span class="btn-label"></span>`;
    btn.querySelector(".btn-label").textContent = item.label;
    btn.addEventListener("click", () => applyRule($("domainInput").value, item.target, true));
    container.appendChild(btn);
  }

  const remaining = nonDirect.slice(2);
  if (remaining.length > 0) {
    select.innerHTML = "";
    for (const g of remaining) {
      const opt = document.createElement("option");
      opt.value = g;
      opt.textContent = g;
      select.appendChild(opt);
    }
    moreRow.classList.remove("hidden");
  } else {
    moreRow.classList.add("hidden");
  }
}

function renderBadge(matchedAction, matchedRule) {
  const el = $("ruleBadge");
  const delBtn = $("deleteBtn");
  if (!matchedAction) {
    el.textContent = "未自定义（按默认规则分流）";
    el.className = "badge neutral";
    delBtn.classList.add("hidden");
    return;
  }
  delBtn.classList.remove("hidden");
  el.textContent = `当前规则：${matchedAction}（${matchedRule}）`;
  if (matchedAction === "DIRECT") {
    el.className = "badge direct";
  } else if (/proxy/i.test(matchedAction)) {
    el.className = "badge proxy";
  } else {
    el.className = "badge other";
  }
}

function renderMode(mode) {
  document.querySelectorAll(".mode-btn").forEach((b) => {
    b.classList.toggle("active", b.dataset.mode === mode);
  });
}

function renderRuleList(rules) {
  const listEl = $("ruleList");
  const domainRules = (rules || []).filter((r) => r.type === "DOMAIN-SUFFIX" || r.type === "DOMAIN");
  $("ruleCount").textContent = String(domainRules.length);

  if (!domainRules.length) {
    listEl.innerHTML = '<div class="empty">暂无自定义域名规则</div>';
    return;
  }

  listEl.innerHTML = "";
  for (const item of domainRules) {
    const row = document.createElement("div");
    row.className = "rule-item";

    const dom = document.createElement("span");
    dom.className = "rule-domain";
    dom.textContent = item.domain;
    dom.title = item.rule;

    const right = document.createElement("div");
    right.className = "rule-right";

    const tag = document.createElement("span");
    const cls = item.target === "DIRECT" ? "direct" : /proxy/i.test(item.target) ? "proxy" : "other";
    tag.className = `tag ${cls}`;
    tag.textContent = item.target;
    tag.title = item.target;

    const del = document.createElement("button");
    del.className = "del-x";
    del.textContent = "×";
    del.title = "删除规则";
    del.addEventListener("click", () => applyRule(item.domain, "DELETE", false));

    right.appendChild(tag);
    right.appendChild(del);
    row.appendChild(dom);
    row.appendChild(right);
    listEl.appendChild(row);
  }
}

async function fetchStatus() {
  const domain = $("domainInput").value.trim().toLowerCase();
  try {
    const url = `${apiBase}/api/rules?domain=${encodeURIComponent(domain)}`;
    const resp = await fetch(url, { headers: authHeaders(), cache: "no-store" });
    if (resp.status === 401) {
      $("statusDot").className = "dot offline";
      $("ruleBadge").textContent = "认证失败，请在设置中填写 API Token";
      $("settingsBox").classList.remove("hidden");
      return;
    }
    if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
    const data = await resp.json();
    $("statusDot").className = "dot online";
    renderMode(data.mode);
    renderGroups(data.groups);
    renderBadge(data.matched_action, data.matched_rule);
    renderRuleList(data.rules);
    $("updateSubBtn").classList.toggle("hidden", !data.has_subscription);
  } catch (e) {
    $("statusDot").className = "dot offline";
    $("ruleBadge").textContent = `无法连接旁路由 (${apiBase})`;
    $("ruleBadge").className = "badge neutral";
    $("ruleList").innerHTML = '<div class="empty">请点击右下角「设置」核对旁路由 API 地址</div>';
    renderGroups(["DIRECT", "PROXY"]);
  }
}

async function applyRule(domain, action, allowAutoReload = true) {
  const cleanDomain = (domain || "").trim().toLowerCase();
  if (!cleanDomain || !cleanDomain.includes(".")) {
    showToast("请输入有效域名，例如 example.com", true);
    return;
  }

  setLoading(true);
  try {
    const resp = await fetch(`${apiBase}/api/rule`, {
      method: "POST",
      headers: authHeaders({ "Content-Type": "application/json" }),
      body: JSON.stringify({ domain: cleanDomain, action, match_type: "DOMAIN-SUFFIX" })
    });
    const data = await resp.json();
    if (!resp.ok || !data.ok) throw new Error(data.error || `HTTP ${resp.status}`);

    const label = action === "DELETE" ? "已恢复默认规则" : `已设为 ${action}`;
    showToast(`${cleanDomain} ${label}`);
    await fetchStatus();

    if (allowAutoReload && $("autoReload").checked && currentTabId) {
      chrome.tabs.reload(currentTabId);
    }
  } catch (e) {
    showToast("操作失败: " + e.message, true);
  } finally {
    setLoading(false);
  }
}

async function switchMode(mode) {
  try {
    const resp = await fetch(`${apiBase}/api/mode`, {
      method: "POST",
      headers: authHeaders({ "Content-Type": "application/json" }),
      body: JSON.stringify({ mode })
    });
    const data = await resp.json();
    if (!resp.ok || !data.ok) throw new Error(data.error || "切换失败");
    renderMode(mode);
    showToast(`旁路由已切换为 ${mode === "global" ? "全局模式" : "规则模式"}`);
  } catch (e) {
    showToast("模式切换失败: " + e.message, true);
  }
}

async function updateSubscription() {
  setLoading(true);
  showToast("正在拉取最新订阅...");
  try {
    const resp = await fetch(`${apiBase}/api/update-sub`, {
      method: "POST",
      headers: authHeaders({ "Content-Type": "application/json" }),
      body: "{}"
    });
    const data = await resp.json();
    if (!resp.ok || !data.ok) throw new Error(data.error || `HTTP ${resp.status}`);
    showToast(`订阅已更新（共 ${data.proxies_count} 个节点）`);
    await fetchStatus();
  } catch (e) {
    showToast("订阅更新失败: " + e.message, true);
  } finally {
    setLoading(false);
  }
}

async function init() {
  const stored = await chrome.storage.local.get(["apiBase", "apiToken", "dashboardUrl", "autoReload"]);
  apiBase = stored.apiBase || DEFAULT_API;
  apiToken = stored.apiToken || "";
  dashboardUrl = stored.dashboardUrl || "";

  $("apiUrlInput").value = apiBase;
  $("apiTokenInput").value = apiToken;
  $("dashboardUrlInput").value = dashboardUrl;
  if (typeof stored.autoReload === "boolean") {
    $("autoReload").checked = stored.autoReload;
  }
  updateDashboardLink();

  const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
  if (tab && tab.url && /^https?:\/\//i.test(tab.url)) {
    currentTabId = tab.id;
    exactHost = new URL(tab.url).hostname.toLowerCase();
    rootDomain = extractRootDomain(exactHost);
    $("domainInput").value = rootDomain;
    if (exactHost === rootDomain) $("scopeTabs").classList.add("hidden");
  } else {
    $("domainInput").value = "";
    $("scopeTabs").classList.add("hidden");
  }

  document.querySelectorAll(".scope-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      currentScope = btn.dataset.scope;
      document.querySelectorAll(".scope-btn").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      $("domainInput").value = currentScope === "root" ? rootDomain : exactHost;
      fetchStatus();
    });
  });

  $("applySelectBtn").addEventListener("click", () => {
    const target = $("groupSelect").value;
    if (target) applyRule($("domainInput").value, target, true);
  });

  $("deleteBtn").addEventListener("click", () => applyRule($("domainInput").value, "DELETE", true));
  $("updateSubBtn").addEventListener("click", updateSubscription);

  $("autoReload").addEventListener("change", (e) => {
    chrome.storage.local.set({ autoReload: e.target.checked });
  });
  $("domainInput").addEventListener("change", fetchStatus);

  document.querySelectorAll(".mode-btn").forEach((btn) => {
    btn.addEventListener("click", () => switchMode(btn.dataset.mode));
  });

  $("settingsToggle").addEventListener("click", () => {
    $("settingsBox").classList.toggle("hidden");
  });

  $("saveSettingsBtn").addEventListener("click", async () => {
    apiBase = ($("apiUrlInput").value.trim() || DEFAULT_API).replace(/\/+$/, "");
    apiToken = $("apiTokenInput").value.trim();
    dashboardUrl = $("dashboardUrlInput").value.trim();
    await chrome.storage.local.set({ apiBase, apiToken, dashboardUrl });
    updateDashboardLink();
    $("settingsBox").classList.add("hidden");
    showToast("设置已保存");
    fetchStatus();
  });

  await fetchStatus();
}

init();
