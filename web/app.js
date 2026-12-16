let settings = null;
let currentStatus = "disconnected";
let scannedApps = [];
let selectedBypass = new Set();
const speedHistoryDown = new Array(40).fill(0);
const speedHistoryUp = new Array(40).fill(0);

function t(key) {
  const lang = (settings && settings.language) || "fa";
  return (window.I18N[lang] && window.I18N[lang][key]) || window.I18N.en[key] || key;
}

function showToast(msg) {
  const el = document.getElementById("toast");
  el.textContent = msg;
  el.classList.remove("hidden");
  clearTimeout(window._toastTimer);
  window._toastTimer = setTimeout(() => el.classList.add("hidden"), 3200);
}

function formatBytes(bytes) {
  if (!bytes || bytes <= 0) return "0 B";
  const units = ["B", "KB", "MB", "GB"];
  let idx = 0;
  let val = bytes;
  while (val >= 1024 && idx < units.length - 1) {
    val /= 1024;
    idx++;
  }
  return `${val.toFixed(idx === 0 ? 0 : 1)} ${units[idx]}`;
}

function formatUptime(sec) {
  const h = String(Math.floor(sec / 3600)).padStart(2, "0");
  const m = String(Math.floor((sec % 3600) / 60)).padStart(2, "0");
  const s = String(sec % 60).padStart(2, "0");
  return `${h}:${m}:${s}`;
}

function applyI18n() {
  const lang = (settings && settings.language) || "fa";
  const dict = window.I18N[lang] || window.I18N.fa;
  document.documentElement.lang = lang;
  document.documentElement.dir = dict.dir;
  document.getElementById("langSelect").value = lang;

  document.querySelectorAll("[data-i18n]").forEach((el) => {
    const key = el.getAttribute("data-i18n");
    if (dict[key]) el.textContent = dict[key];
  });
  document.querySelectorAll("[data-i18n-placeholder]").forEach((el) => {
    const key = el.getAttribute("data-i18n-placeholder");
    if (dict[key]) el.placeholder = dict[key];
  });

  // UI Mode button label
  const isSimple = (settings && settings.ui_mode) !== "advanced";
  document.body.classList.toggle("simple-mode", isSimple);
  document.getElementById("btnUiMode").textContent = isSimple
    ? `⚙️ ${t("mode_advanced")}`
    : `✨ ${t("mode_simple")}`;

  renderQuickToggles();
  renderGuide();
  updateStatusUI({ status: currentStatus, error: "" });
}

function renderGuide() {
  const lang = (settings && settings.language) || "fa";
  const sections = (window.I18N[lang] && window.I18N[lang].guide_sections) || [];
  const box = document.getElementById("guideContainer");
  box.innerHTML = sections
    .map(
      (s) => `
      <div class="guide-card">
        <h4>${s.title}</h4>
        <p>${s.body}</p>
      </div>`
    )
    .join("");
}

function renderQuickToggles() {
  if (!settings) return;
  const f = settings.features || {};
  const items = [
    { key: "kill_switch", label: "feat_kill_switch", tip: "feat_kill_switch_tip" },
    { key: "dns_leak_protection", label: "feat_dns_leak", tip: "feat_dns_leak_tip" },
    { key: "ad_blocker", label: "feat_ad_blocker", tip: "feat_ad_blocker_tip" },
    { key: "direct_iran", label: "feat_direct_iran", tip: "feat_direct_iran_tip" },
    { key: "lan_bypass", label: "feat_lan_bypass", tip: "feat_lan_bypass_tip" },
    { key: "block_quic_on_http", label: "feat_block_quic", tip: "feat_block_quic_tip" },
  ];

  const grid = document.getElementById("quickTogglesGrid");
  grid.innerHTML = items
    .map(
      (item) => `
      <div class="toggle-row">
        <div class="toggle-info">
          <span>${t(item.label)}</span>
          <span class="tip-badge" title="${t(item.tip)}" onclick="showToast('${t(item.tip).replace(/'/g, "")}')">?</span>
        </div>
        <label class="switch">
          <input type="checkbox" data-feature="${item.key}" ${f[item.key] ? "checked" : ""} />
          <span class="slider"></span>
        </label>
      </div>`
    )
    .join("");

  grid.querySelectorAll("input[data-feature]").forEach((cb) => {
    cb.addEventListener("change", async () => {
      const k = cb.getAttribute("data-feature");
      settings.features[k] = cb.checked;
      settings = await window.pywebview.api.save_settings(settings);
      showToast(t("btn_save") + " ✓");
    });
  });
}

function renderPresets() {
  if (!settings) return;
  const sel = document.getElementById("quickPresetSelect");
  sel.innerHTML = settings.presets
    .map(
      (p) =>
        `<option value="${p.id}" ${p.id === settings.active_preset_id ? "selected" : ""}>${p.name} — ${p.protocol.toUpperCase()}://${p.host}:${p.port}</option>`
    )
    .join("");

  const list = document.getElementById("presetsList");
  list.innerHTML = settings.presets
    .map((p) => {
      const active = p.id === settings.active_preset_id;
      return `
      <div class="preset-item ${active ? "selected" : ""}">
        <div>
          <div style="font-weight:700;font-size:13.5px;">
            ${p.name}
            <span class="badge">${p.protocol.toUpperCase()}</span>
            ${p.tag ? `<span class="badge badge-green">${p.tag}</span>` : ""}
          </div>
          <div class="mono" style="font-size:12px;color:var(--text-muted);margin-top:3px;">
            ${p.host}:${p.port}
          </div>
        </div>
        <div style="display:flex;gap:6px;flex-wrap:wrap;">
          <button class="btn btn-sm" onclick="testSinglePreset('${p.id}')">${t("btn_test_proxy")}</button>
          <button class="btn btn-sm ${active ? "btn-primary" : ""}" onclick="selectPreset('${p.id}')">${t("btn_use")}</button>
          <button class="btn btn-sm" onclick="editPreset('${p.id}')">✏️</button>
          ${!p.builtin ? `<button class="btn btn-sm btn-danger" onclick="removePreset('${p.id}')">${t("btn_delete")}</button>` : ""}
        </div>
      </div>`;
    })
    .join("");
}

window.selectPreset = async function (id) {
  settings = await window.pywebview.api.set_active_preset(id);
  renderPresets();
  showToast(t("active_proxy") + " ✓");
};

window.editPreset = function (id) {
  const p = settings.presets.find((x) => x.id === id);
  if (!p) return;
  document.getElementById("editPresetId").value = p.id;
  document.getElementById("presetName").value = p.name;
  document.getElementById("presetProtocol").value = p.protocol;
  document.getElementById("presetHost").value = p.host;
  document.getElementById("presetPort").value = p.port;
  document.getElementById("presetUser").value = p.username || "";
  document.getElementById("presetPass").value = p.password || "";
  document.getElementById("presetFormCard").classList.remove("hidden");
};

window.removePreset = async function (id) {
  settings = await window.pywebview.api.delete_preset(id);
  renderPresets();
};

window.testSinglePreset = async function (id) {
  const p = settings.presets.find((x) => x.id === id);
  if (!p) return;
  showToast(t("testing"));
  const res = await window.pywebview.api.test_preset(p);
  if (res.ok) {
    showToast(`${p.name}: ${res.latency_ms} ms | ${res.ip} (${res.country}) | UDP: ${res.udp_supported ? t("yes") : t("no")}`);
  } else {
    showToast(`Error: ${res.error}`);
  }
};

function renderAppsGrid() {
  const filter = (document.getElementById("appSearchInput").value || "").toLowerCase();
  const mergedMap = new Map();
  scannedApps.forEach((a) => mergedMap.set(a.name.toLowerCase(), a));
  selectedBypass.forEach((name) => {
    if (!mergedMap.has(name.toLowerCase())) {
      mergedMap.set(name.toLowerCase(), { name, label: name.replace(".exe", ""), running: false });
    }
  });

  const items = Array.from(mergedMap.values()).filter(
    (a) => a.name.toLowerCase().includes(filter) || a.label.toLowerCase().includes(filter)
  );

  const grid = document.getElementById("appsGrid");
  grid.innerHTML = items
    .map((a) => {
      const checked = selectedBypass.has(a.name);
      return `
      <label class="app-chip">
        <div>
          <div style="font-size:13px;font-weight:700;">${a.label} ${a.running ? `<span class="badge badge-green">${t("running_badge")}</span>` : ""}</div>
          <div class="mono" style="font-size:11.5px;color:var(--text-muted);">${a.name}</div>
        </div>
        <input type="checkbox" data-exe="${a.name}" ${checked ? "checked" : ""} />
      </label>`;
    })
    .join("");

  grid.querySelectorAll("input[data-exe]").forEach((cb) => {
    cb.addEventListener("change", () => {
      const exe = cb.getAttribute("data-exe");
      if (cb.checked) selectedBypass.add(exe);
      else selectedBypass.delete(exe);
    });
  });
}

function updateStatusUI(st) {
  currentStatus = st.status || "disconnected";
  const pill = document.getElementById("statusPill");
  const statusText = document.getElementById("statusText");
  const btnPower = document.getElementById("btnPower");
  const powerLabel = document.getElementById("powerLabel");
  const errBanner = document.getElementById("errorBanner");

  pill.className = `status-pill ${currentStatus}`;
  btnPower.className = `power-btn ${currentStatus}`;

  const map = {
    disconnected: t("status_disconnected"),
    connecting: t("status_connecting"),
    connected: t("status_connected"),
    killswitch_triggered: t("status_killswitch"),
    error: t("status_error"),
  };
  statusText.textContent = map[currentStatus] || currentStatus;

  if (currentStatus === "connected" || currentStatus === "killswitch_triggered") {
    powerLabel.textContent = t("btn_disconnect");
  } else {
    powerLabel.textContent = t("btn_connect");
  }

  if (st.error) {
    errBanner.textContent = st.error;
    errBanner.classList.remove("hidden");
  } else {
    errBanner.classList.add("hidden");
  }
}

function drawSpeedChart() {
  const canvas = document.getElementById("speedChart");
  if (!canvas) return;
  const ctx = canvas.getContext("2d");
  const w = (canvas.width = canvas.clientWidth || 600);
  const h = (canvas.height = 120);
  ctx.clearRect(0, 0, w, h);

  const maxVal = Math.max(10240, ...speedHistoryDown, ...speedHistoryUp);

  function drawLine(arr, color, fill) {
    ctx.beginPath();
    arr.forEach((v, i) => {
      const x = (i / (arr.length - 1)) * w;
      const y = h - 10 - (v / maxVal) * (h - 22);
      if (i === 0) ctx.moveTo(x, y);
      else ctx.lineTo(x, y);
    });
    ctx.strokeStyle = color;
    ctx.lineWidth = 2.2;
    ctx.stroke();

    ctx.lineTo(w, h);
    ctx.lineTo(0, h);
    ctx.closePath();
    ctx.fillStyle = fill;
    ctx.fill();
  }

  drawLine(speedHistoryDown, "#38bdf8", "rgba(56,189,248,0.14)");
  drawLine(speedHistoryUp, "#22c55e", "rgba(34,197,94,0.10)");
}

async function pollLiveStatus() {
  if (!window.pywebview || !window.pywebview.api) return;
  try {
    const st = await window.pywebview.api.get_status();
    updateStatusUI(st);
    const stats = st.stats || {};
    const downBps = stats.down_bps || 0;
    const upBps = stats.up_bps || 0;

    document.getElementById("statDownSpeed").textContent = `${formatBytes(downBps)}/s`;
    document.getElementById("statUpSpeed").textContent = `${formatBytes(upBps)}/s`;
    document.getElementById("statTotalDown").textContent = formatBytes(stats.total_down || 0);
    document.getElementById("statUptime").textContent = formatUptime(st.uptime_sec || 0);

    speedHistoryDown.push(downBps);
    speedHistoryDown.shift();
    speedHistoryUp.push(upBps);
    speedHistoryUp.shift();
    drawSpeedChart();

    // Update connections table if monitor tab is visible
    if (document.getElementById("page-monitor").classList.contains("active")) {
      const filter = (document.getElementById("connFilter").value || "").toLowerCase();
      const rows = (stats.connections || []).filter(
        (c) =>
          c.process.toLowerCase().includes(filter) ||
          c.target.toLowerCase().includes(filter) ||
          c.outbound.toLowerCase().includes(filter)
      );
      document.getElementById("connsTableBody").innerHTML = rows
        .map(
          (c) => `
          <tr>
            <td class="mono">${c.process}</td>
            <td class="mono">${c.target}</td>
            <td>${c.network}</td>
            <td><span class="badge">${c.outbound}</span></td>
            <td class="mono">↓${formatBytes(c.down)} ↑${formatBytes(c.up)}</td>
          </tr>`
        )
        .join("");

      const logs = await window.pywebview.api.get_logs();
      const box = document.getElementById("logsBox");
      box.textContent = logs.join("\n");
      box.scrollTop = box.scrollHeight;
    }
  } catch (e) {
    // ignore polling error
  }
}

async function initApp() {
  settings = await window.pywebview.api.get_settings();
  document.documentElement.setAttribute("data-theme", settings.theme || "dark");
  selectedBypass = new Set(settings.bypass_apps || []);

  document.getElementById("customDirectDomains").value = (settings.custom_direct_domains || []).join("\n");
  document.getElementById("customBlockDomains").value = (settings.custom_block_domains || []).join("\n");

  applyI18n();
  renderPresets();

  scannedApps = await window.pywebview.api.scan_apps();
  renderAppsGrid();

  setInterval(pollLiveStatus, 1000);
}

// Navigation
document.querySelectorAll(".nav-btn").forEach((btn) => {
  btn.addEventListener("click", () => {
    document.querySelectorAll(".nav-btn").forEach((b) => b.classList.remove("active"));
    document.querySelectorAll(".page").forEach((p) => p.classList.remove("active"));
    btn.classList.add("active");
    document.getElementById("page-" + btn.getAttribute("data-page")).classList.add("active");
  });
});

// Power toggle
document.getElementById("btnPower").addEventListener("click", async () => {
  if (currentStatus === "connected" || currentStatus === "killswitch_triggered") {
    const st = await window.pywebview.api.disconnect();
    updateStatusUI(st);
  } else {
    updateStatusUI({ status: "connecting", error: "" });
    const st = await window.pywebview.api.connect();
    updateStatusUI(st);
  }
});

// Quick preset switch
document.getElementById("quickPresetSelect").addEventListener("change", async (e) => {
  settings = await window.pywebview.api.set_active_preset(e.target.value);
  renderPresets();
});

// Quick test
document.getElementById("btnQuickTest").addEventListener("click", async () => {
  const id = document.getElementById("quickPresetSelect").value;
  const preset = settings.presets.find((p) => p.id === id);
  const box = document.getElementById("quickTestResult");
  box.classList.remove("hidden");
  box.textContent = t("testing");

  const res = await window.pywebview.api.test_preset(preset);
  if (res.ok) {
    box.innerHTML = `
      <span><b>${t("ping")}:</b> <span class="mono" style="color:var(--success)">${res.latency_ms} ms</span></span>
      <span><b>${t("exit_ip")}:</b> <span class="mono">${res.ip}</span></span>
      <span><b>${t("country")}:</b> ${res.country} (${res.country_code || "-"})</span>
      <span><b>${t("udp_support")}:</b> ${res.udp_supported ? "✅ " + t("yes") : "❌ " + t("no")}</span>
    `;
  } else {
    box.innerHTML = `<span style="color:var(--danger)">❌ ${res.error}</span>`;
  }
});

// Language & Theme & Mode
document.getElementById("langSelect").addEventListener("change", async (e) => {
  settings.language = e.target.value;
  settings = await window.pywebview.api.save_settings(settings);
  applyI18n();
  renderPresets();
  renderAppsGrid();
});

document.getElementById("btnTheme").addEventListener("click", async () => {
  settings.theme = settings.theme === "dark" ? "light" : "dark";
  document.documentElement.setAttribute("data-theme", settings.theme);
  settings = await window.pywebview.api.save_settings(settings);
});

document.getElementById("btnUiMode").addEventListener("click", async () => {
  settings.ui_mode = settings.ui_mode === "advanced" ? "simple" : "advanced";
  settings = await window.pywebview.api.save_settings(settings);
  applyI18n();
});

// Add / Save Preset
document.getElementById("btnShowAddPreset").addEventListener("click", () => {
  document.getElementById("editPresetId").value = "";
  document.getElementById("presetName").value = "";
  document.getElementById("presetHost").value = "";
  document.getElementById("presetPort").value = "8080";
  document.getElementById("presetUser").value = "";
  document.getElementById("presetPass").value = "";
  document.getElementById("presetFormCard").classList.remove("hidden");
});

document.getElementById("btnCancelPreset").addEventListener("click", () => {
  document.getElementById("presetFormCard").classList.add("hidden");
});

document.getElementById("btnSavePreset").addEventListener("click", async () => {
  const payload = {
    id: document.getElementById("editPresetId").value || undefined,
    name: document.getElementById("presetName").value,
    protocol: document.getElementById("presetProtocol").value,
    host: document.getElementById("presetHost").value,
    port: parseInt(document.getElementById("presetPort").value, 10) || 8080,
    username: document.getElementById("presetUser").value,
    password: document.getElementById("presetPass").value,
  };
  if (!payload.host) {
    showToast("Host/IP is required!");
    return;
  }
  settings = await window.pywebview.api.save_preset(payload);
  document.getElementById("presetFormCard").classList.add("hidden");
  renderPresets();
  showToast(t("btn_save") + " ✓");
});

// Bypass Apps
document.getElementById("appSearchInput").addEventListener("input", renderAppsGrid);
document.getElementById("btnRescanApps").addEventListener("click", async () => {
  scannedApps = await window.pywebview.api.scan_apps();
  renderAppsGrid();
  showToast("✓");
});
document.getElementById("btnAddCustomExe").addEventListener("click", () => {
  let val = document.getElementById("customExeInput").value.trim();
  if (!val) return;
  if (!val.toLowerCase().endsWith(".exe")) val += ".exe";
  selectedBypass.add(val);
  document.getElementById("customExeInput").value = "";
  renderAppsGrid();
});
document.getElementById("btnSaveBypass").addEventListener("click", async () => {
  settings = await window.pywebview.api.save_bypass_apps(Array.from(selectedBypass));
  showToast(t("btn_save") + " ✓");
});

// Rules & GeoIP Update
document.getElementById("btnUpdateRules").addEventListener("click", async () => {
  showToast(t("updating_rules"));
  const res = await window.pywebview.api.update_rules();
  if (res.ok) showToast(`Updated: ${res.updated.join(", ")}`);
  else showToast(`Errors: ${res.errors.join(" | ")}`);
});

document.getElementById("btnSaveRules").addEventListener("click", async () => {
  settings.custom_direct_domains = document.getElementById("customDirectDomains").value
    .split("\n").map((s) => s.trim()).filter(Boolean);
  settings.custom_block_domains = document.getElementById("customBlockDomains").value
    .split("\n").map((s) => s.trim()).filter(Boolean);
  settings = await window.pywebview.api.save_settings(settings);
  showToast(t("btn_save") + " ✓");
});

// Encrypted Backup
document.getElementById("btnExportBackup").addEventListener("click", async () => {
  const pwd = document.getElementById("backupPassword").value;
  const res = await window.pywebview.api.export_encrypted_backup(pwd);
  if (res.ok) showToast("Backup saved ✓");
  else if (!res.cancelled) showToast("Error: " + res.error);
});

document.getElementById("btnImportBackup").addEventListener("click", async () => {
  const pwd = document.getElementById("backupPassword").value;
  const res = await window.pywebview.api.import_encrypted_backup(pwd);
  if (res.ok) {
    settings = res.settings;
    selectedBypass = new Set(settings.bypass_apps || []);
    applyI18n();
    renderPresets();
    renderAppsGrid();
    showToast("Backup restored ✓");
  } else if (!res.cancelled) {
    showToast("Error: " + res.error);
  }
});

window.addEventListener("pywebviewready", initApp);
