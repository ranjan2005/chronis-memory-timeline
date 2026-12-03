const PAGE_SIZE = 5;

const state = {
  offset: 0,
  total: 0,
  selectedType: "",
  order: "asc",
};

const els = {
  permissionsList: document.getElementById("permissions-list"),
  timelineList: document.getElementById("timeline-list"),
  timelineBanner: document.getElementById("timeline-banner"),
  filterType: document.getElementById("filter-type"),
  sortOrder: document.getElementById("sort-order"),
  prevPageBtn: document.getElementById("prev-page-btn"),
  nextPageBtn: document.getElementById("next-page-btn"),
  pageInfo: document.getElementById("page-info"),
  refreshTimelineBtn: document.getElementById("refresh-timeline-btn"),
  refreshAuditBtn: document.getElementById("refresh-audit-btn"),
  auditLogBody: document.getElementById("audit-log-body"),
  createForm: document.getElementById("create-event-form"),
  eventType: document.getElementById("event-type"),
  eventTitle: document.getElementById("event-title"),
  eventContent: document.getElementById("event-content"),
  eventTimestamp: document.getElementById("event-timestamp"),
  createStatus: document.getElementById("create-status"),
};

function formatUtc(isoString) {
  const dt = new Date(isoString);
  if (Number.isNaN(dt.getTime())) return isoString;
  return dt.toISOString().replace("T", " ").replace(".000Z", " UTC");
}

function showBanner(message) {
  if (!message) {
    els.timelineBanner.textContent = "";
    els.timelineBanner.classList.add("hidden");
    return;
  }
  els.timelineBanner.textContent = message;
  els.timelineBanner.classList.remove("hidden");
}

async function fetchPermissions() {
  const res = await fetch("/permissions");
  if (!res.ok) {
    els.permissionsList.textContent = "Failed to load permissions.";
    return;
  }
  const permissions = await res.json();
  els.permissionsList.replaceChildren();

  permissions.forEach((perm) => {
    const row = document.createElement("div");
    row.className = "permission-row";

    const label = document.createElement("span");
    label.className = "permission-name";
    label.textContent = perm.event_type;

    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = `toggle-btn ${perm.enabled ? "on" : "off"}`;
    btn.textContent = perm.enabled ? "ON" : "OFF";
    btn.addEventListener("click", () => togglePermission(perm.event_type, !perm.enabled));

    row.appendChild(label);
    row.appendChild(btn);
    els.permissionsList.appendChild(row);
  });
}

async function togglePermission(eventType, enabled) {
  const res = await fetch(`/permissions/${encodeURIComponent(eventType)}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ enabled }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    showBanner(err.detail || "Failed to update permission.");
    return;
  }
  state.offset = 0;
  await fetchPermissions();
  await fetchTimeline();
  await fetchAuditLogs();
}

async function fetchTimeline() {
  const params = new URLSearchParams({
    limit: String(PAGE_SIZE),
    offset: String(state.offset),
    order: state.order,
  });
  if (state.selectedType) {
    params.set("type", state.selectedType);
  }

  const res = await fetch(`/events?${params.toString()}`);
  const body = await res.json().catch(() => ({}));

  if (!res.ok) {
    showBanner(`HTTP ${res.status}: ${body.detail || "Unable to fetch events."}`);
    els.timelineList.replaceChildren();
    state.total = 0;
    updatePagination(false);
    await fetchAuditLogs();
    return;
  }

  showBanner("");
  state.total = body.total;
  renderEvents(body.items || []);
  updatePagination(Boolean(body.has_more));
}

function renderEvents(items) {
  els.timelineList.replaceChildren();

  if (items.length === 0) {
    const empty = document.createElement("p");
    empty.className = "muted";
    empty.textContent = "No permitted events match the current filter.";
    els.timelineList.appendChild(empty);
    return;
  }

  items.forEach((ev) => {
    const card = document.createElement("article");
    card.className = "event-card";

    const meta = document.createElement("div");
    meta.className = "event-meta";

    const leftMeta = document.createElement("div");
    const badge = document.createElement("span");
    badge.className = `badge badge-${ev.type}`;
    badge.textContent = ev.type;

    const timeSpan = document.createElement("span");
    timeSpan.textContent = ` #${ev.id} · ${formatUtc(ev.timestamp)}`;

    leftMeta.appendChild(badge);
    leftMeta.appendChild(timeSpan);

    const delBtn = document.createElement("button");
    delBtn.type = "button";
    delBtn.className = "btn-danger";
    delBtn.textContent = "Delete";
    delBtn.addEventListener("click", () => deleteEvent(ev.id));

    meta.appendChild(leftMeta);
    meta.appendChild(delBtn);

    const title = document.createElement("h3");
    title.className = "event-title";
    title.textContent = ev.title;

    const content = document.createElement("p");
    content.className = "event-content";
    content.textContent = ev.content;

    card.appendChild(meta);
    card.appendChild(title);
    card.appendChild(content);
    els.timelineList.appendChild(card);
  });
}

function updatePagination(hasMore) {
  const currentPage = Math.floor(state.offset / PAGE_SIZE) + 1;
  const totalPages = Math.max(1, Math.ceil(state.total / PAGE_SIZE));
  els.pageInfo.textContent = `Page ${currentPage} of ${totalPages} (${state.total} permitted events)`;
  els.prevPageBtn.disabled = state.offset <= 0;
  els.nextPageBtn.disabled = !hasMore;
}

async function deleteEvent(eventId) {
  const res = await fetch(`/events/${eventId}`, { method: "DELETE" });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    showBanner(err.detail || `Failed to delete event #${eventId}.`);
    return;
  }
  if (state.offset > 0 && state.offset >= state.total - 1) {
    state.offset = Math.max(0, state.offset - PAGE_SIZE);
  }
  await fetchTimeline();
  await fetchAuditLogs();
}

async function fetchAuditLogs() {
  const res = await fetch("/audit-log?limit=25&offset=0");
  if (!res.ok) {
    els.auditLogBody.replaceChildren();
    return;
  }
  const data = await res.json();
  const rows = data.items || [];
  els.auditLogBody.replaceChildren();

  if (rows.length === 0) {
    const tr = document.createElement("tr");
    const td = document.createElement("td");
    td.colSpan = 6;
    td.className = "muted";
    td.textContent = "No audit entries recorded yet.";
    tr.appendChild(td);
    els.auditLogBody.appendChild(tr);
    return;
  }

  rows.forEach((entry) => {
    const tr = document.createElement("tr");
    const values = [
      formatUtc(entry.timestamp),
      String(entry.user_id),
      entry.action,
      entry.event_type,
      entry.result,
      entry.details || "",
    ];
    values.forEach((val) => {
      const td = document.createElement("td");
      td.textContent = val;
      tr.appendChild(td);
    });
    els.auditLogBody.appendChild(tr);
  });
}

els.filterType.addEventListener("change", async (e) => {
  state.selectedType = e.target.value;
  state.offset = 0;
  await fetchTimeline();
  await fetchAuditLogs();
});

els.sortOrder.addEventListener("change", async (e) => {
  state.order = e.target.value;
  state.offset = 0;
  await fetchTimeline();
  await fetchAuditLogs();
});

els.prevPageBtn.addEventListener("click", async () => {
  state.offset = Math.max(0, state.offset - PAGE_SIZE);
  await fetchTimeline();
  await fetchAuditLogs();
});

els.nextPageBtn.addEventListener("click", async () => {
  state.offset += PAGE_SIZE;
  await fetchTimeline();
  await fetchAuditLogs();
});

els.refreshTimelineBtn.addEventListener("click", async () => {
  await fetchTimeline();
  await fetchAuditLogs();
});

els.refreshAuditBtn.addEventListener("click", fetchAuditLogs);

els.createForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  els.createStatus.textContent = "Saving...";

  const payload = {
    type: els.eventType.value,
    title: els.eventTitle.value,
    content: els.eventContent.value,
  };
  if (els.eventTimestamp.value) {
    payload.timestamp = new Date(els.eventTimestamp.value).toISOString();
  }

  const res = await fetch("/events", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  const body = await res.json().catch(() => ({}));

  if (!res.ok) {
    els.createStatus.textContent = body.detail || "Validation error.";
    return;
  }

  els.createForm.reset();
  els.createStatus.textContent = `Created event #${body.id}.`;
  await fetchTimeline();
  await fetchAuditLogs();
});

async function init() {
  await fetchPermissions();
  await fetchTimeline();
  await fetchAuditLogs();
}

init();
