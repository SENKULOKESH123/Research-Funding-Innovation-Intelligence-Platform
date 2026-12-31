/* Research Funding and Innovation Intelligence Platform - dashboard client.
   Plain JavaScript on purpose: the whole app is one HTML file, one stylesheet
   and this script, served by FastAPI. No build step. */

const state = {
  token: null,
  user: null,
  mode: "login",
  panel: "overview",
  scores: {
    research_novelty: 70,
    patent_strength: 45,
    technology_maturity: 60,
    market_potential: 55,
    funding_relevance: 60,
  },
};

const WEIGHTS = {
  research_novelty: [0.3, "Research novelty"],
  patent_strength: [0.2, "Patent strength"],
  technology_maturity: [0.15, "Technology maturity"],
  market_potential: [0.2, "Market potential"],
  funding_relevance: [0.15, "Funding relevance"],
};

const $ = (id) => document.getElementById(id);

async function api(path, options = {}) {
  const headers = Object.assign({ "Content-Type": "application/json" }, options.headers || {});
  if (state.token) headers.Authorization = "Bearer " + state.token;
  const response = await fetch(path, Object.assign({}, options, { headers }));
  const type = response.headers.get("content-type") || "";
  const body = type.includes("application/json") ? await response.json() : await response.text();
  if (!response.ok) {
    const detail = body && body.detail ? body.detail : "request failed (" + response.status + ")";
    throw new Error(typeof detail === "string" ? detail : JSON.stringify(detail));
  }
  return body;
}

function escapeHtml(value) {
  return String(value === null || value === undefined ? "" : value)
    .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
}

function scoreClass(score) {
  if (score >= 70) return "high";
  if (score >= 45) return "mid";
  return "low";
}

function table(columns, rows, emptyText) {
  if (!rows || !rows.length) return '<p class="empty">' + escapeHtml(emptyText) + "</p>";
  const head = columns.map((c) => "<th>" + escapeHtml(c.label) + "</th>").join("");
  const body = rows.map((row) => "<tr>" + columns
    .map((c) => "<td>" + (c.render ? c.render(row) : escapeHtml(row[c.key])) + "</td>")
    .join("") + "</tr>").join("");
  return "<table><thead><tr>" + head + "</tr></thead><tbody>" + body + "</tbody></table>";
}

function bars(container, labels, values) {
  const max = Math.max(1, ...values);
  container.innerHTML = labels.map((label, index) => {
    const height = Math.round((values[index] / max) * 100);
    return '<div class="bar"><i style="height:' + height + '%"></i>' +
      "<span>" + escapeHtml(label) + "</span></div>";
  }).join("") || '<p class="empty">No data yet.</p>';
}

/* ---------- authentication ---------- */

function showAuth(message, isError) {
  $("auth-view").hidden = false;
  $("app-view").hidden = true;
  $("tabs").hidden = true;
  $("account").hidden = true;
  $("auth-message").textContent = message || "";
  $("auth-message").className = "message" + (isError ? " error" : "");
}

function showApp() {
  $("auth-view").hidden = true;
  $("app-view").hidden = false;
  $("tabs").hidden = false;
  $("account").hidden = false;
  $("who").textContent = state.user ? state.user.email + " · " + state.user.role : "";
}

function setMode(mode) {
  state.mode = mode;
  document.querySelectorAll(".switch button").forEach((button) => {
    button.classList.toggle("active", button.dataset.mode === mode);
  });
  $("name-field").hidden = mode !== "register";
  $("institution-field").hidden = mode !== "register";
  $("auth-submit").textContent = mode === "register" ? "Create account" : "Sign in";
}

async function submitAuth(event) {
  event.preventDefault();
  const payload = {
    email: $("auth-email").value.trim(),
    password: $("auth-password").value,
  };
  try {
    let body;
    if (state.mode === "register") {
      body = await api("/api/auth/register", {
        method: "POST",
        body: JSON.stringify(Object.assign(payload, {
          full_name: $("auth-name").value.trim() || "Researcher",
          institution: $("auth-institution").value.trim() || null,
        })),
      });
    } else {
      body = await api("/api/auth/login", { method: "POST", body: JSON.stringify(payload) });
    }
    state.token = body.token;
    window.localStorage.setItem("rf_token", body.token);
    await loadAccount();
  } catch (error) {
    showAuth(error.message, true);
  }
}

async function loadAccount() {
  state.user = await api("/api/auth/me");
  showApp();
  await loadOverview();
}

function signOut() {
  state.token = null;
  state.user = null;
  window.localStorage.removeItem("rf_token");
  showAuth("You have been signed out.");
}

/* ---------- panels ---------- */

function switchPanel(name) {
  state.panel = name;
  document.querySelectorAll(".tabs button").forEach((button) => {
    button.classList.toggle("active", button.dataset.panel === name);
  });
  document.querySelectorAll(".panel").forEach((panel) => {
    panel.hidden = panel.dataset.panel !== name;
  });
  const loaders = {
    overview: loadOverview,
    funding: loadFunding,
    patents: loadPatents,
    scoring: renderScore,
    alerts: loadAlerts,
    reports: previewReport,
  };
  const loader = loaders[name];
  if (loader) loader().catch((error) => console.error(error));
}

async function loadOverview() {
  const dashboard = await api("/api/dashboard");
  const counts = dashboard.counts;
  $("stat-cards").innerHTML = [
    ["papers", "Papers"], ["patents", "Patents"], ["grants", "Funding calls"],
    ["technologies", "Technologies"], ["users", "Users"], ["analysis_runs", "Analyses"],
  ].map(([key, label]) =>
    '<div class="stat"><b>' + escapeHtml(counts[key]) + "</b><span>" + label + "</span></div>"
  ).join("");

  bars($("trend-bars"), dashboard.trend.years.map(String), dashboard.trend.counts);
  const trl = dashboard.trl.distribution || {};
  bars($("trl-bars"), Object.keys(trl).map((level) => "TRL " + level),
       Object.keys(trl).map((level) => trl[level]));

  $("top-grants").innerHTML = table([
    { label: "Title", key: "title" },
    { label: "Funder", key: "funder" },
    { label: "Score", render: (row) =>
        '<span class="score-pill ' + scoreClass(row.score) + '">' + row.score + "</span>" },
    { label: "Why", render: (row) => escapeHtml((row.reasons || []).join("; ")) },
  ], dashboard.top_grants, "Add funding calls to see matches.");

  const profile = await api("/api/profile");
  $("profile-domains").value = (profile.profile.domains || []).join(", ");
  $("profile-keywords").value = (profile.profile.keywords || []).join(", ");
  $("profile-org").value = profile.profile.organization || "";
}

async function saveProfile(event) {
  event.preventDefault();
  const split = (value) => value.split(",").map((s) => s.trim()).filter(Boolean);
  try {
    await api("/api/profile", {
      method: "PUT",
      body: JSON.stringify({
        domains: split($("profile-domains").value),
        keywords: split($("profile-keywords").value),
        organization: $("profile-org").value.trim() || null,
      }),
    });
    $("profile-message").textContent = "Profile saved. Recommendations will use these themes.";
    $("profile-message").className = "message";
    await loadOverview();
  } catch (error) {
    $("profile-message").textContent = error.message;
    $("profile-message").className = "message error";
  }
}

async function loadFunding(ranked) {
  let rows;
  let note;
  if (ranked) {
    const profile = await api("/api/profile");
    const body = await api("/api/funding/match", {
      method: "POST",
      body: JSON.stringify({
        themes: (profile.profile.keywords || []).concat(profile.profile.domains || []),
      }),
    });
    rows = body.matches.map((row) => Object.assign({}, row, {
      amount_inr: null, deadline: null,
    }));
    note = rows.length ? "Ranked against your profile themes." : "No calls to rank yet.";
  } else {
    const query = new URLSearchParams();
    if ($("funding-q").value.trim()) query.set("q", $("funding-q").value.trim());
    if ($("funding-theme").value.trim()) query.set("theme", $("funding-theme").value.trim());
    const body = await api("/api/funding?" + query.toString());
    rows = body.grants;
    note = body.total + " funding call(s).";
  }
  const columns = [
    { label: "Title", key: "title" },
    { label: "Funder", key: "funder" },
    { label: "Amount", render: (row) => row.amount_inr
        ? "₹" + Number(row.amount_inr).toLocaleString("en-IN") : "-" },
    { label: "Deadline", render: (row) => escapeHtml(row.deadline || "-") },
    { label: "Score", render: (row) => row.score !== undefined
        ? '<span class="score-pill ' + scoreClass(row.score) + '">' + row.score + "</span>" : "-" },
  ];
  $("funding-table").innerHTML = '<p class="muted">' + escapeHtml(note) + "</p>" +
    table(columns, rows, "No funding calls match that search.");
}

async function loadPatents() {
  const body = await api("/api/patents?limit=50");
  $("patent-table").innerHTML = table([
    { label: "Title", key: "title" },
    { label: "Assignee", key: "assignee" },
    { label: "Domain", key: "technology_domain" },
    { label: "Year", key: "year" },
    { label: "Cluster", render: (row) => row.cluster_id === null ? "-" : row.cluster_id },
  ], body.patents, "No patents yet.");
  $("patent-clusters").innerHTML = "";
}

async function runClustering() {
  const body = await api("/api/patents/clusters?threshold=0.18", { method: "POST" });
  $("patent-clusters").innerHTML = "<h2>Clusters</h2>" + table([
    { label: "Cluster", key: "cluster_id" },
    { label: "Patents", key: "size" },
    { label: "Keywords", render: (row) => escapeHtml((row.keywords || []).join(", ")) },
  ], body.clusters, "Nothing to cluster.");
  await loadPatents();
}

async function loadCompetitors() {
  const body = await api("/api/patents/competitors");
  $("patent-table").innerHTML = table([
    { label: "Assignee", key: "assignee" },
    { label: "Patents", key: "patents" },
    { label: "Citations", key: "citations" },
    { label: "Latest filing", render: (row) => escapeHtml(row.latest_filing || "-") },
    { label: "Domains", render: (row) => escapeHtml((row.domains || []).map((d) => d.domain).join(", ")) },
  ], body.holders, "No patent holders yet.");
}

/* ---------- innovation scoring ---------- */

function renderScore() {
  const container = $("score-sliders");
  if (!container.dataset.ready) {
    container.innerHTML = Object.keys(WEIGHTS).map((key) =>
      '<div class="slider-row"><label for="slider-' + key + '">' +
      WEIGHTS[key][1] + " (" + WEIGHTS[key][0] * 100 + '%)</label>' +
      '<input id="slider-' + key + '" data-score="' + key + '" type="range" min="0" max="100" ' +
      'step="5" value="' + state.scores[key] + '" /><output id="out-' + key + '">' +
      state.scores[key] + "</output></div>"
    ).join("");
    container.dataset.ready = "1";
    container.addEventListener("input", (event) => {
      const key = event.target.dataset.score;
      if (!key) return;
      state.scores[key] = Number(event.target.value);
      $("out-" + key).textContent = event.target.value;
      updateScoreSummary();
    });
  }
  updateScoreSummary();
}

function totalScore() {
  return Object.keys(WEIGHTS).reduce((sum, key) => sum + state.scores[key] * WEIGHTS[key][0], 0);
}

function updateScoreSummary() {
  const total = Math.round(totalScore() * 10) / 10;
  $("score-value").textContent = total;
  let label = "needs development";
  if (total >= 80) label = "high potential";
  else if (total >= 65) label = "promising";
  else if (total >= 50) label = "early stage";
  $("score-band").textContent = label;
  $("score-breakdown").innerHTML = table([
    { label: "Component", render: (row) => row.label },
    { label: "Input", key: "input" },
    { label: "Weight %", key: "weight_percent" },
    { label: "Contribution", key: "contribution" },
  ], Object.keys(WEIGHTS).map((key) => ({
    label: WEIGHTS[key][1],
    input: state.scores[key],
    weight_percent: WEIGHTS[key][0] * 100,
    contribution: Math.round(state.scores[key] * WEIGHTS[key][0] * 100) / 100,
  })).sort((a, b) => b.contribution - a.contribution), "No components.");
}

async function requestRecommendation() {
  try {
    const body = await api("/api/commercialization?trl=6", {
      method: "POST",
      body: JSON.stringify(state.scores),
    });
    $("recommendation").innerHTML = "<h2>Commercialization route</h2>" +
      '<p><strong>' + escapeHtml(body.recommended_route) + "</strong> — " +
      escapeHtml(body.advice) + "</p><ul>" +
      (body.actions || []).map((action) => "<li>" + escapeHtml(action) + "</li>").join("") +
      "</ul>" + '<p class="muted">' + escapeHtml((body.signals || []).join("; ")) + "</p>";
  } catch (error) {
    $("recommendation").innerHTML = '<p class="message error">' + escapeHtml(error.message) + "</p>";
  }
}

/* ---------- alerts ---------- */

async function loadAlerts() {
  const subscriptions = await api("/api/notifications/subscriptions");
  $("alert-list").innerHTML = table([
    { label: "Kind", key: "kind" },
    { label: "Label", key: "label" },
    { label: "Keywords", render: (row) => escapeHtml((row.keywords || []).join(", ")) },
  ], subscriptions.subscriptions, "No subscriptions yet.");
  const notifications = await api("/api/notifications");
  $("notif-list").innerHTML = '<p class="muted">' + notifications.unread +
    " unread of " + notifications.total + "</p>" + table([
      { label: "Kind", key: "kind" },
      { label: "Title", key: "title" },
      { label: "Detail", key: "body" },
      { label: "Read", render: (row) => row.is_read ? "yes" : "no" },
    ], notifications.notifications, "No notifications yet.");
}

async function createAlert(event) {
  event.preventDefault();
  await api("/api/notifications/subscriptions", {
    method: "POST",
    body: JSON.stringify({
      kind: $("alert-kind").value,
      label: $("alert-label").value.trim(),
      keywords: $("alert-keywords").value.split(",").map((s) => s.trim()).filter(Boolean),
    }),
  });
  $("alert-label").value = "";
  $("alert-keywords").value = "";
  await loadAlerts();
}

async function runAlerts() {
  await api("/api/notifications/run", { method: "POST" });
  await loadAlerts();
}

async function readAllAlerts() {
  await api("/api/notifications/read-all", { method: "POST" });
  await loadAlerts();
}

/* ---------- reports ---------- */

async function previewReport() {
  const kind = $("report-kind").value;
  const body = await api("/api/reports?kind=" + encodeURIComponent(kind));
  $("report-preview").textContent = JSON.stringify(body, null, 2);
}

async function downloadReport(format) {
  const kind = $("report-kind").value;
  const headers = { Authorization: "Bearer " + state.token };
  const response = await fetch("/api/reports/" + kind + "?format=" + format, { headers });
  if (!response.ok) {
    $("report-preview").textContent = "Export failed (" + response.status + ")";
    return;
  }
  const blob = await response.blob();
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = kind + "." + (format === "excel" ? "xlsx" : format);
  link.click();
  URL.revokeObjectURL(url);
}

/* ---------- wiring ---------- */

function attach() {
  $("auth-form").addEventListener("submit", submitAuth);
  document.querySelectorAll(".switch button").forEach((button) => {
    button.addEventListener("click", () => setMode(button.dataset.mode));
  });
  document.querySelectorAll(".tabs button").forEach((button) => {
    button.addEventListener("click", () => switchPanel(button.dataset.panel));
  });
  $("signout").addEventListener("click", signOut);
  $("profile-form").addEventListener("submit", saveProfile);
  $("funding-search").addEventListener("click", () => loadFunding(false));
  $("funding-match").addEventListener("click", () => loadFunding(true));
  $("patent-search").addEventListener("click", loadPatents);
  $("patent-cluster").addEventListener("click", runClustering);
  $("patent-competitors").addEventListener("click", loadCompetitors);
  $("score-save").addEventListener("click", requestRecommendation);
  $("alert-form").addEventListener("submit", createAlert);
  $("alert-run").addEventListener("click", runAlerts);
  $("notif-read-all").addEventListener("click", readAllAlerts);
  $("report-kind").addEventListener("change", previewReport);
  document.querySelectorAll("[data-format]").forEach((button) => {
    button.addEventListener("click", () => downloadReport(button.dataset.format));
  });
}

async function boot() {
  attach();
  setMode("login");
  const saved = window.localStorage.getItem("rf_token");
  if (saved) {
    state.token = saved;
    try {
      await loadAccount();
      return;
    } catch (error) {
      window.localStorage.removeItem("rf_token");
      state.token = null;
    }
  }
  showAuth("Sign in, or create the first account to become the administrator.");
}

document.addEventListener("DOMContentLoaded", boot);

window.RF = { state, api, totalScore, escapeHtml, scoreClass, table, bars };
