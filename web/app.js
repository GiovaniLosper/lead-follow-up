const $ = (id) => document.getElementById(id);
const FILTERS = [["open", "Open"], ["hot", "Hot"], ["warm", "Warm"], ["cool", "Cool"], ["done", "Done"]];
let leads = [], filter = "open", selected = null, busy = false, toastTimer;
const edits = {};

const el = (tag, props = {}, ...children) => {
  const node = Object.assign(document.createElement(tag), props);
  node.append(...children);
  return node;
};
const matches = (lead, key) => key === "done" ? lead.status !== "new"
  : lead.status === "new" && (key === "open" || lead.priority === key);
// A lead just handled stays on screen so it can be reopened.
const visible = () => leads.filter((l) => matches(l, filter) || l.id === selected);
const current = () => leads.find((l) => l.id === selected);
const span = (minutes) => {
  const m = Math.abs(minutes);
  return m < 60 ? `${m}m` : `${Math.floor(m / 60)}h ${m % 60}m`;
};
const timing = (l) => l.status === "contacted" ? "✓ Contacted" : l.status === "closed" ? "Closed"
  : l.overdue ? `${span(l.minutesLeft)} overdue` : `${span(l.minutesLeft)} left`;

function toast(text) {
  $("toast").textContent = text;
  $("toast").classList.add("show");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => $("toast").classList.remove("show"), 2600);
}

function renderSummary() {
  const count = leads.filter((l) => l.overdue).length;
  $("overdue").textContent = count;
  $("overdue").className = count ? "alert" : "";
  $("filters").replaceChildren(...FILTERS.map(([key, label]) => {
    const button = el("button", { type: "button", className: key, onclick: () => setFilter(key) },
      el("span", { className: "dot" }), `${label} · ${leads.filter((l) => matches(l, key)).length}`);
    button.setAttribute("aria-pressed", filter === key);
    return button;
  }));
}

function renderList() {
  $("list").replaceChildren(...visible().map((l) => {
    const button = el("button", { type: "button", className: l.status === "new" ? l.priority : `${l.priority} done`, onclick: () => select(l.id) },
      el("span", { className: "dot" }), el("b", { textContent: l.name }),
      el("span", { className: "sum", textContent: l.label }),
      el("small", { textContent: `${l.id} · ${l.source}` }),
      el("small", { className: `state ${l.overdue ? "late" : l.status}`, textContent: timing(l) }));
    button.setAttribute("aria-current", l.id === selected);
    return el("li", {}, button);
  }));
}

function renderDetail() {
  const l = current();
  $("detail").hidden = !l;
  $("empty").hidden = !!l;
  if (!l) return;
  const open = l.status === "new";
  const text = (open && edits[l.id]) || l;
  $("detail").className = l.priority;
  $("badge").className = `badge ${l.priority}`;
  $("badge").textContent = `${l.label} lead`;
  $("name").textContent = l.name;
  $("meta").textContent = `${l.id} · via ${l.source} · received ${l.received.replace("T", " ")}`;
  $("timer").textContent = timing(l);
  $("timer").className = l.overdue ? "late" : "";
  $("due").textContent = `Follow-up due ${l.due.replace("T", " ")}`;
  $("enquiry").textContent = l.message;
  $("to").textContent = l.email;
  if ($("subject").value !== text.subject) $("subject").value = text.subject;
  if ($("body").value !== text.body) $("body").value = text.body;
  $("subject").readOnly = $("body").readOnly = !open;
  $("letter").hidden = l.status === "closed";
  $("send").hidden = $("close").hidden = !open;
  $("reopen").hidden = open;
  $("status").textContent = l.status === "contacted" ? `Saved to outbox/${l.id}-follow-up.eml`
    : l.status === "closed" ? "Closed without a follow-up."
    : l.reminded ? "Sales reminder written to the outbox." : "Edit the reply before approving.";
}

function render() { renderSummary(); renderList(); renderDetail(); }
function select(id) { selected = id; renderList(); renderDetail(); }
function setFilter(key) {
  filter = key;
  selected = leads.find((l) => matches(l, key))?.id ?? null;
  render();
}

async function request(url, payload) {
  const response = await fetch(url, payload && { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload) });
  const data = await response.json();
  if (!response.ok) throw new Error(data.error);
  return data;
}

function apply(data) {
  leads = data.leads;
  $("now").textContent = data.now;
  render();
}

async function act(action) {
  const l = current();
  if (!l || busy || (action === "reopen") === (l.status === "new")) return;
  busy = true;
  try {
    apply(await request(`/api/${action}`, { id: l.id, subject: $("subject").value, body: $("body").value }));
    if (action !== "reopen") delete edits[l.id];
    toast(action === "follow" ? `Follow-up to ${l.name} saved to outbox` : action === "close" ? `Closed ${l.name}` : "Lead reopened");
  } catch (error) {
    toast(error.message || "Could not reach the server");
  } finally {
    busy = false;
  }
}

function openIntake() { $("error").textContent = ""; $("modal").showModal(); }
$("new").onclick = openIntake;
$("cancel").onclick = () => $("modal").close();
$("intake").addEventListener("submit", async (event) => {
  event.preventDefault();
  if (busy) return;
  busy = true;
  try {
    const known = new Set(leads.map((l) => l.id));
    const data = await request("/api/lead", Object.fromEntries(new FormData($("intake"))));
    const added = data.leads.find((l) => !known.has(l.id));
    filter = "open";
    selected = added.id;
    apply(data);
    $("modal").close();
    $("intake").reset();
    toast("Logged, acknowledged and flagged to sales");
  } catch (error) {
    $("error").textContent = error.message || "Could not reach the server";
  } finally {
    busy = false;
  }
});

$("letter").addEventListener("input", () => { edits[selected] = { subject: $("subject").value, body: $("body").value }; });
$("letter").addEventListener("submit", (event) => { event.preventDefault(); act("follow"); });
$("close").onclick = () => act("close");
$("reopen").onclick = () => act("reopen");
document.addEventListener("keydown", (event) => {
  if (event.metaKey || event.ctrlKey || event.altKey || event.repeat || $("modal").open || event.target.matches("input, textarea, select")) return;
  const key = event.key.toLowerCase();
  if (key === "n") { event.preventDefault(); openIntake(); }
  if (key === "a") act("follow");
  if (key === "c") act("close");
  if (key === "j" || key === "k") {
    const list = visible();
    const at = list.findIndex((l) => l.id === selected) + (key === "j" ? 1 : -1);
    if (list[at]) select(list[at].id);
  }
});

const refresh = () => request("/api/state").then((data) => {
  if (busy) return;
  leads = data.leads;
  selected ??= leads[0]?.id ?? null;
  apply(data);
}).catch(() => toast("Could not reach the server"));
refresh();
setInterval(refresh, 30000);
