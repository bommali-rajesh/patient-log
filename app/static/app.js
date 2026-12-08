"use strict";

const state = {
  activePatientId: "PAT-001",
  logs: [],
  trends: null,
  lastHighlightedLogId: null,
};

const dom = {
  activePatientInput: document.getElementById("active-patient-input"),
  knownPatientsList: document.getElementById("known-patients-list"),
  switchPatientBtn: document.getElementById("switch-patient-btn"),
  seedDemoBtn: document.getElementById("seed-demo-btn"),
  exportCsvBtn: document.getElementById("export-csv-btn"),

  statusBanner: document.getElementById("status-banner"),
  bannerTitle: document.getElementById("banner-title"),
  bannerMessage: document.getElementById("banner-message"),
  bannerRetryBtn: document.getElementById("banner-retry-btn"),
  bannerCloseBtn: document.getElementById("banner-close-btn"),

  symptomForm: document.getElementById("symptom-form"),
  patientIdInput: document.getElementById("patient-id-input"),
  descriptionInput: document.getElementById("symptom-description-input"),
  descCharCount: document.getElementById("desc-char-count"),
  severityButtons: document.getElementById("severity-buttons"),
  severityRange: document.getElementById("severity-range"),
  severityBadge: document.getElementById("severity-badge"),
  customTimestampToggle: document.getElementById("custom-timestamp-toggle"),
  customTimestampWrapper: document.getElementById("custom-timestamp-wrapper"),
  customTimestampInput: document.getElementById("custom-timestamp-input"),
  submitBtn: document.getElementById("submit-btn"),

  kpiTotalLogs: document.getElementById("kpi-total-logs"),
  kpiAvgSeverity: document.getElementById("kpi-avg-severity"),
  kpiPeakSeverity: document.getElementById("kpi-peak-severity"),
  kpiTrend: document.getElementById("kpi-trend"),

  chartSvg: document.getElementById("severity-chart"),
  chartTooltip: document.getElementById("chart-tooltip"),
  chartEmptyState: document.getElementById("chart-empty-state"),
  chartSubtitle: document.getElementById("chart-subtitle"),

  tableBody: document.getElementById("symptom-table-body"),
  tableScroll: document.getElementById("table-scroll"),
  tableEmptyState: document.getElementById("table-empty-state"),
  tableCountBadge: document.getElementById("table-count-badge"),
};

let retryAction = null;

function severityMeta(severity) {
  if (severity <= 3) {
    return { label: "Mild", cssClass: "severity-mild", stepClass: "mild", color: "#10b981" };
  }
  if (severity <= 6) {
    return { label: "Moderate", cssClass: "severity-moderate", stepClass: "moderate", color: "#f59e0b" };
  }
  return { label: "Severe", cssClass: "severity-severe", stepClass: "severe", color: "#ef4444" };
}

function showBanner(type, title, message, onRetry = null) {
  dom.statusBanner.classList.remove("hidden", "banner-error", "banner-success");
  dom.statusBanner.classList.add(type === "error" ? "banner-error" : "banner-success");
  dom.bannerTitle.textContent = title;
  dom.bannerMessage.textContent = message;

  retryAction = onRetry;
  if (typeof onRetry === "function") {
    dom.bannerRetryBtn.classList.remove("hidden");
  } else {
    dom.bannerRetryBtn.classList.add("hidden");
  }
}

function hideBanner() {
  dom.statusBanner.classList.add("hidden");
  retryAction = null;
}

async function apiRequest(url, options = {}) {
  let response;
  try {
    response = await fetch(url, {
      headers: { "Content-Type": "application/json", ...(options.headers || {}) },
      ...options,
    });
  } catch (networkErr) {
    const err = new Error(
      "Network error: unable to reach the HealthTrack server. Check your connection and try again."
    );
    err.isNetworkError = true;
    throw err;
  }

  let data = null;
  try {
    data = await response.json();
  } catch (_parseErr) {
    if (!response.ok) {
      throw new Error(`Server returned HTTP ${response.status} with an unreadable response.`);
    }
    throw new Error("Server returned an unexpected response format.");
  }

  if (!response.ok) {
    const msg = (data && data.error) || `Request failed with status ${response.status}.`;
    const err = new Error(msg);
    err.status = response.status;
    throw err;
  }

  return data;
}

function initSeveritySelector() {
  const fragment = document.createDocumentFragment();
  for (let i = 1; i <= 10; i += 1) {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "severity-step-btn";
    btn.dataset.value = String(i);
    btn.textContent = String(i);
    btn.setAttribute("aria-label", `Severity ${i}`);
    btn.addEventListener("click", () => updateSeverityControl(i));
    fragment.appendChild(btn);
  }
  dom.severityButtons.appendChild(fragment);
  updateSeverityControl(5);
}

function updateSeverityControl(value) {
  const numeric = Math.min(10, Math.max(1, Number(value) || 5));
  const meta = severityMeta(numeric);

  dom.severityRange.value = String(numeric);
  dom.severityBadge.className = `severity-pill ${meta.cssClass}`;
  dom.severityBadge.textContent = `${numeric} / 10 \u00b7 ${meta.label}`;

  const buttons = dom.severityButtons.querySelectorAll(".severity-step-btn");
  buttons.forEach((btn) => {
    const btnVal = Number(btn.dataset.value);
    btn.classList.remove("active", "mild", "moderate", "severe");
    if (btnVal === numeric) {
      btn.classList.add("active", meta.stepClass);
    }
  });
}

function formatTimestamps(isoUtc) {
  const dateObj = new Date(isoUtc);
  if (Number.isNaN(dateObj.getTime())) {
    return { local: isoUtc, utc: isoUtc };
  }
  const local = dateObj.toLocaleString(undefined, {
    year: "numeric",
    month: "short",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
  });
  const utc = `${isoUtc.slice(0, 19).replace("T", " ")} UTC`;
  return { local, utc };
}

function renderTable(logs) {
  dom.tableBody.innerHTML = "";
  dom.tableCountBadge.textContent = `${logs.length} ${logs.length === 1 ? "entry" : "entries"}`;

  if (logs.length === 0) {
    dom.tableEmptyState.classList.remove("hidden");
    return;
  }

  dom.tableEmptyState.classList.add("hidden");
  const fragment = document.createDocumentFragment();
  let highlightedRow = null;

  logs.forEach((entry, index) => {
    const tr = document.createElement("tr");
    if (entry.id === state.lastHighlightedLogId) {
      tr.classList.add("row-highlight");
      highlightedRow = tr;
    }

    const indexCell = document.createElement("td");
    indexCell.textContent = String(index + 1);

    const timeCell = document.createElement("td");
    timeCell.className = "timestamp-cell";
    const formatted = formatTimestamps(entry.timestamp);
    const localSpan = document.createElement("span");
    localSpan.textContent = formatted.local;
    const utcSpan = document.createElement("span");
    utcSpan.className = "timestamp-utc";
    utcSpan.textContent = formatted.utc;
    timeCell.appendChild(localSpan);
    timeCell.appendChild(utcSpan);

    const descCell = document.createElement("td");
    descCell.textContent = entry.symptom_description;

    const severityCell = document.createElement("td");
    severityCell.textContent = `${entry.severity} / 10`;

    const levelCell = document.createElement("td");
    const meta = severityMeta(entry.severity);
    const pill = document.createElement("span");
    pill.className = `severity-pill ${meta.cssClass}`;
    pill.textContent = meta.label;
    levelCell.appendChild(pill);

    tr.appendChild(indexCell);
    tr.appendChild(timeCell);
    tr.appendChild(descCell);
    tr.appendChild(severityCell);
    tr.appendChild(levelCell);
    fragment.appendChild(tr);
  });

  dom.tableBody.appendChild(fragment);

  if (highlightedRow) {
    highlightedRow.scrollIntoView({ behavior: "smooth", block: "nearest" });
    state.lastHighlightedLogId = null;
  }
}

function renderKpis(trends) {
  const summary = trends && trends.summary ? trends.summary : null;
  if (!summary) {
    dom.kpiTotalLogs.textContent = "0";
    dom.kpiAvgSeverity.textContent = "\u2014";
    dom.kpiPeakSeverity.textContent = "\u2014";
    dom.kpiTrend.textContent = "\u2014";
    dom.kpiTrend.className = "kpi-value kpi-trend-text";
    return;
  }

  dom.kpiTotalLogs.textContent = String(summary.total_logs);
  dom.kpiAvgSeverity.textContent =
    summary.average_severity_30d !== null ? `${summary.average_severity_30d} / 10` : "\u2014";
  dom.kpiPeakSeverity.textContent =
    summary.peak_severity_30d !== null ? `${summary.peak_severity_30d} / 10` : "\u2014";

  const trendMap = {
    improving: { text: "Improving", cls: "trend-improving" },
    worsening: { text: "Worsening", cls: "trend-worsening" },
    stable: { text: "Stable", cls: "trend-stable" },
    insufficient_data: { text: "Needs 2+ logs", cls: "" },
  };
  const trendInfo = trendMap[summary.trend] || { text: "\u2014", cls: "" };
  dom.kpiTrend.textContent = trendInfo.text;
  dom.kpiTrend.className = `kpi-value kpi-trend-text ${trendInfo.cls}`.trim();
}

function createSvgElement(tag, attrs = {}) {
  const el = document.createElementNS("http://www.w3.org/2000/svg", tag);
  Object.entries(attrs).forEach(([key, val]) => {
    el.setAttribute(key, String(val));
  });
  return el;
}

function renderTrendChart(trends) {
  const svg = dom.chartSvg;
  svg.innerHTML = "";
  dom.chartTooltip.classList.add("hidden");

  if (!trends || !Array.isArray(trends.daily_series)) {
    dom.chartEmptyState.classList.remove("hidden");
    return;
  }

  const activeDays = trends.daily_series.filter((d) => d.average_severity !== null);
  dom.chartSubtitle.textContent = `Daily average severity (${trends.start_date} to ${trends.end_date}, UTC)`;

  if (activeDays.length === 0) {
    dom.chartEmptyState.classList.remove("hidden");
    svg.classList.add("hidden");
    return;
  }

  dom.chartEmptyState.classList.add("hidden");
  svg.classList.remove("hidden");

  const width = 720;
  const height = 280;
  const pad = { top: 18, right: 20, bottom: 38, left: 42 };
  const plotW = width - pad.left - pad.right;
  const plotH = height - pad.top - pad.bottom;

  const series = trends.daily_series;
  const xForIndex = (idx) =>
    series.length <= 1 ? pad.left + plotW / 2 : pad.left + (idx / (series.length - 1)) * plotW;
  const yForSeverity = (sev) => pad.top + ((10 - sev) / 9) * plotH;

  // Clinical severity bands (Severe 7-10, Moderate 4-7, Mild 1-4)
  svg.appendChild(
    createSvgElement("rect", {
      x: pad.left,
      y: yForSeverity(10),
      width: plotW,
      height: yForSeverity(7) - yForSeverity(10),
      fill: "#fef2f2",
      opacity: 0.7,
    })
  );
  svg.appendChild(
    createSvgElement("rect", {
      x: pad.left,
      y: yForSeverity(7),
      width: plotW,
      height: yForSeverity(4) - yForSeverity(7),
      fill: "#fffbeb",
      opacity: 0.7,
    })
  );
  svg.appendChild(
    createSvgElement("rect", {
      x: pad.left,
      y: yForSeverity(4),
      width: plotW,
      height: yForSeverity(1) - yForSeverity(4),
      fill: "#f0fdf4",
      opacity: 0.7,
    })
  );

  // Horizontal grid lines & Y axis labels
  [1, 3, 5, 7, 10].forEach((tick) => {
    const y = yForSeverity(tick);
    svg.appendChild(
      createSvgElement("line", {
        x1: pad.left,
        y1: y,
        x2: width - pad.right,
        y2: y,
        stroke: "#cbd5e1",
        "stroke-dasharray": tick === 1 ? "none" : "4 4",
        "stroke-width": 1,
      })
    );
    const label = createSvgElement("text", {
      x: pad.left - 10,
      y: y + 4,
      "text-anchor": "end",
      fill: "#64748b",
      "font-size": 11,
    });
    label.textContent = String(tick);
    svg.appendChild(label);
  });

  // X axis labels every 5 days + last day
  series.forEach((day, idx) => {
    if (idx % 5 === 0 || idx === series.length - 1) {
      const x = xForIndex(idx);
      const label = createSvgElement("text", {
        x,
        y: height - 12,
        "text-anchor": "middle",
        fill: "#64748b",
        "font-size": 10.5,
      });
      label.textContent = day.date.slice(5);
      svg.appendChild(label);
    }
  });

  // Plot line connecting days that have recorded entries
  const points = series
    .map((day, idx) => ({
      ...day,
      idx,
      x: xForIndex(idx),
      y: day.average_severity !== null ? yForSeverity(day.average_severity) : null,
    }))
    .filter((pt) => pt.y !== null);

  if (points.length >= 2) {
    const pathD = points
      .map((pt, i) => `${i === 0 ? "M" : "L"} ${pt.x.toFixed(1)} ${pt.y.toFixed(1)}`)
      .join(" ");

    svg.appendChild(
      createSvgElement("path", {
        d: pathD,
        fill: "none",
        stroke: "#0d9488",
        "stroke-width": 2.75,
        "stroke-linecap": "round",
        "stroke-linejoin": "round",
      })
    );
  }

  // Interactive data points
  points.forEach((pt) => {
    const meta = severityMeta(pt.average_severity);
    const circle = createSvgElement("circle", {
      cx: pt.x,
      cy: pt.y,
      r: 5.5,
      fill: meta.color,
      stroke: "#ffffff",
      "stroke-width": 2,
      tabindex: 0,
      style: "cursor: pointer;",
    });

    const showTooltip = () => {
      dom.chartTooltip.textContent = `${pt.date}: Avg ${pt.average_severity}/10 (${pt.log_count} ${
        pt.log_count === 1 ? "log" : "logs"
      })`;
      dom.chartTooltip.style.left = `${Math.min(78, Math.max(8, (pt.x / width) * 100))}%`;
      dom.chartTooltip.style.top = `${Math.max(4, (pt.y / height) * 100 - 16)}%`;
      dom.chartTooltip.style.transform = "translate(-50%, -100%)";
      dom.chartTooltip.classList.remove("hidden");
    };

    const hideTooltip = () => {
      dom.chartTooltip.classList.add("hidden");
    };

    circle.addEventListener("mouseenter", showTooltip);
    circle.addEventListener("focus", showTooltip);
    circle.addEventListener("mouseleave", hideTooltip);
    circle.addEventListener("blur", hideTooltip);

    svg.appendChild(circle);
  });
}

async function refreshPatientDirectory() {
  try {
    const data = await apiRequest("/api/patients");
    dom.knownPatientsList.innerHTML = "";
    (data.patients || []).forEach((item) => {
      const opt = document.createElement("option");
      opt.value = item.patient_id;
      opt.label = `${item.patient_id} (${item.log_count} logs)`;
      dom.knownPatientsList.appendChild(opt);
    });
  } catch (_err) {
    // Directory autocomplete is non-critical; ignore quietly.
  }
}

async function loadPatientData(patientId) {
  const cleaned = patientId.trim();
  if (!cleaned) {
    showBanner("error", "Invalid Patient ID", "Please enter a non-empty Patient ID to load.");
    return;
  }

  state.activePatientId = cleaned;
  dom.activePatientInput.value = cleaned;
  dom.patientIdInput.value = cleaned;

  try {
    const [logsResp, trendsResp] = await Promise.all([
      apiRequest(`/api/patients/${encodeURIComponent(cleaned)}/symptoms`),
      apiRequest(`/api/patients/${encodeURIComponent(cleaned)}/trends`),
    ]);

    state.logs = logsResp.logs || [];
    state.trends = trendsResp;
    renderTable(state.logs);
    renderKpis(state.trends);
    renderTrendChart(state.trends);
    await refreshPatientDirectory();
  } catch (err) {
    showBanner(
      "error",
      "Failed to Load Patient Data",
      err.message,
      () => loadPatientData(cleaned)
    );
  }
}

async function handleSymptomSubmit(event) {
  event.preventDefault();
  hideBanner();

  const patientId = dom.patientIdInput.value.trim();
  const description = dom.descriptionInput.value.trim();
  const severity = Number(dom.severityRange.value);

  if (!patientId) {
    showBanner("error", "Validation Error", "Patient ID cannot be empty.");
    dom.patientIdInput.focus();
    return;
  }

  if (!description) {
    showBanner("error", "Validation Error", "Symptom description cannot be empty.");
    dom.descriptionInput.focus();
    return;
  }

  const payload = {
    patient_id: patientId,
    symptom_description: description,
    severity,
  };

  if (dom.customTimestampToggle.checked) {
    const rawLocalDt = dom.customTimestampInput.value;
    if (!rawLocalDt) {
      showBanner(
        "error",
        "Validation Error",
        "Please select a custom date & time or uncheck the custom timestamp option."
      );
      dom.customTimestampInput.focus();
      return;
    }
    const parsed = new Date(rawLocalDt);
    if (Number.isNaN(parsed.getTime())) {
      showBanner("error", "Validation Error", "The specified custom timestamp is invalid.");
      return;
    }
    payload.timestamp = parsed.toISOString();
  }

  dom.submitBtn.disabled = true;
  dom.submitBtn.textContent = "Recording...";

  try {
    const result = await apiRequest("/api/symptoms", {
      method: "POST",
      body: JSON.stringify(payload),
    });

    state.lastHighlightedLogId = result.data ? result.data.id : null;
    dom.descriptionInput.value = "";
    dom.descCharCount.textContent = "0 / 500";
    dom.customTimestampToggle.checked = false;
    dom.customTimestampWrapper.classList.add("hidden");
    dom.customTimestampInput.value = "";

    showBanner("success", "Recorded", result.message || "Symptom log recorded successfully.");
    await loadPatientData(patientId);
  } catch (err) {
    showBanner(
      "error",
      "Submission Failed",
      err.message,
      () => dom.symptomForm.requestSubmit()
    );
  } finally {
    dom.submitBtn.disabled = false;
    dom.submitBtn.textContent = "Record Symptom Entry";
  }
}

async function handleSeedDemo() {
  hideBanner();
  dom.seedDemoBtn.disabled = true;
  try {
    const result = await apiRequest("/api/demo/seed", {
      method: "POST",
      body: JSON.stringify({ patient_id: "PAT-DEMO-01" }),
    });
    showBanner("success", "Sample Data Ready", result.message);
    await loadPatientData(result.patient_id);
  } catch (err) {
    showBanner("error", "Could Not Load Sample Data", err.message, handleSeedDemo);
  } finally {
    dom.seedDemoBtn.disabled = false;
  }
}

function escapeCsvCell(value) {
  const str = String(value ?? "");
  if (/[",\n\r]/.test(str)) {
    return `"${str.replace(/"/g, '""')}"`;
  }
  return str;
}

function handleExportCsv() {
  if (!state.logs.length) {
    showBanner("error", "Nothing to Export", "No symptom logs are loaded for the current patient.");
    return;
  }

  const header = ["id", "patient_id", "timestamp_utc", "severity", "symptom_description"];
  const rows = state.logs.map((item) =>
    [
      item.id,
      item.patient_id,
      item.timestamp,
      item.severity,
      item.symptom_description,
    ]
      .map(escapeCsvCell)
      .join(",")
  );
  const csv = [header.join(","), ...rows].join("\n");
  const blob = new Blob([csv], { type: "text/csv;charset=utf-8;" });
  const url = URL.createObjectURL(blob);

  const link = document.createElement("a");
  link.href = url;
  link.download = `healthtrack-${state.activePatientId}-symptoms.csv`;
  document.body.appendChild(link);
  link.click();
  document.body.removeChild(link);
  URL.revokeObjectURL(url);
}

function bindEvents() {
  dom.severityRange.addEventListener("input", (e) => {
    updateSeverityControl(e.target.value);
  });

  dom.descriptionInput.addEventListener("input", (e) => {
    dom.descCharCount.textContent = `${e.target.value.length} / 500`;
  });

  dom.customTimestampToggle.addEventListener("change", (e) => {
    dom.customTimestampWrapper.classList.toggle("hidden", !e.target.checked);
  });

  dom.symptomForm.addEventListener("submit", handleSymptomSubmit);

  dom.switchPatientBtn.addEventListener("click", () => {
    hideBanner();
    loadPatientData(dom.activePatientInput.value);
  });

  dom.activePatientInput.addEventListener("keydown", (e) => {
    if (e.key === "Enter") {
      e.preventDefault();
      hideBanner();
      loadPatientData(dom.activePatientInput.value);
    }
  });

  dom.patientIdInput.addEventListener("change", (e) => {
    const val = e.target.value.trim();
    if (val) {
      dom.activePatientInput.value = val;
    }
  });

  dom.seedDemoBtn.addEventListener("click", handleSeedDemo);
  dom.exportCsvBtn.addEventListener("click", handleExportCsv);

  dom.bannerCloseBtn.addEventListener("click", hideBanner);
  dom.bannerRetryBtn.addEventListener("click", () => {
    if (typeof retryAction === "function") {
      const fn = retryAction;
      hideBanner();
      fn();
    }
  });
}

function init() {
  initSeveritySelector();
  bindEvents();
  loadPatientData(state.activePatientId);
}

init();
