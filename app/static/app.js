// ConnectWave Retention: front-end logic.
// The browser only talks to our own API. The Anthropic key never leaves the server.

const $ = (id) => document.getElementById(id);
const money = (n) => "$" + Number(n).toLocaleString("en-US", { maximumFractionDigits: 0 });
const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

let queue = [];                       // the call list from the API
let currentId = null;

// Text from the API is never inserted as raw HTML (protects against script injection, XSS).
function escapeHtml(text) {
  return String(text).replace(/[&<>"']/g, (c) =>
    ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}

// Light formatting for model text: **bold**, bullet lines and [RET-001 §2] citation tags.
function formatText(text) {
  const lines = escapeHtml(text).split("\n");
  let html = "", inList = false;
  for (const raw of lines) {
    const line = raw.trim();
    if (/^[-*•]\s+/.test(line)) {
      if (!inList) { html += "<ul>"; inList = true; }
      html += `<li>${line.replace(/^[-*•]\s+/, "")}</li>`;
      continue;
    }
    if (inList) { html += "</ul>"; inList = false; }
    if (line) html += `<p>${line}</p>`;
  }
  if (inList) html += "</ul>";
  return html
    .replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>")
    .replace(/\[([^\]]*RET-\d{3}[^\]]*)\]/g, '<span class="cite">$1</span>');
}

// Risk colours come from the theme: high, medium, low. "Strong" versions are for the dark risk tile.
const riskColour = (score) => score >= 0.6 ? "var(--risk-high)" : score >= 0.3 ? "var(--risk-mid)" : "var(--risk-low)";
const riskColourDark = (score) => score >= 0.6 ? "var(--risk-high)" : score >= 0.3 ? "var(--risk-mid-strong)" : "var(--risk-low-strong)";

// Preview another theme without editing files: add ?theme=midnight (or cobalt, plum, ocean, atelier) to the address.
const themeParam = new URLSearchParams(location.search).get("theme");
if (themeParam) document.documentElement.dataset.theme = themeParam;

const barsLit = (score) => Math.max(1, Math.ceil(score * 5));
const signalBars = (score) =>
  `<div class="signal" aria-hidden="true">${[1, 2, 3, 4, 5]
    .map((i) => `<span class="${i <= barsLit(score) ? "on" : ""}"></span>`).join("")}</div>`;

async function api(path, options = {}) {
  const response = await fetch(path, { headers: { "Content-Type": "application/json" }, ...options });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    const detail = Array.isArray(data.detail) ? "Customer IDs look like 1400-MMYXY. Check the ID and try again." : data.detail;
    throw new Error(detail || `Something went wrong (error ${response.status}). Try again.`);
  }
  return data;
}

// ---------- Simple page routing: #/ is the queue, #/customer/ID is one customer ----------
function route() {
  const match = location.hash.match(/^#\/customer\/([\w-]+)$/);
  $("search-error").textContent = "";
  if (match) {
    showCustomer(match[1].toUpperCase());
  } else {
    $("view-customer").hidden = true;
    $("view-list").hidden = false;
    $("nav-queue").setAttribute("aria-current", "page");
    document.title = "Call queue | ConnectWave Retention";
  }
}
window.addEventListener("hashchange", route);

// ---------- Call queue grid ----------
async function loadQueue() {
  try {
    queue = await api("/api/call-list?limit=60");
    const total = queue.reduce((sum, r) => sum + r.expected_profit, 0);
    const avgRisk = queue.reduce((sum, r) => sum + r.churn_score, 0) / queue.length;
    $("stat-count").textContent = queue.length;
    $("stat-value").textContent = money(total);
    $("stat-risk").textContent = `${Math.round(avgRisk * 100)}%`;
    renderGrid();
  } catch (error) {
    $("list-note").textContent = "The call queue couldn't load. Check the server is running, then refresh the page.";
  }
}

function renderGrid() {
  const filter = document.querySelector("#filters [aria-pressed='true']").dataset.filter;
  const sortBy = $("sort").value;
  let rows = queue.filter((r) => filter === "all" || String(r.reason_1).startsWith(filter) ||
                                 (filter === "Month-to-month" && String(r.reason_1).includes("month-to-month")));
  rows = [...rows].sort((a, b) => sortBy === "risk" ? b.churn_score - a.churn_score : b.expected_profit - a.expected_profit);

  $("list-note").textContent = `${rows.length} customers, ranked by ${sortBy === "risk" ? "chance of leaving" : "expected value of a call"}`;
  $("grid").innerHTML = rows.length ? rows.map((r, i) => `
    <li><a class="card" href="#/customer/${escapeHtml(r.customer_id)}">
      <div class="card-tile" style="--level:${riskColour(r.churn_score)}">
        ${i === 0 && sortBy === "value" && filter === "all" ? '<span class="card-tag">Call first</span>' : ""}
        ${signalBars(r.churn_score)}
        <p class="card-score">${Math.round(r.churn_score * 100)}%<small>chance of leaving</small></p>
      </div>
      <div class="card-meta">
        <p class="card-id">${escapeHtml(r.customer_id)}</p>
        <p class="card-reason">${escapeHtml(r.reason_1 || "")}</p>
        <p class="card-value">${money(r.expected_profit)} expected value</p>
      </div>
    </a></li>`).join("")
    : `<li class="empty-grid">No customers in the queue match this filter. Choose All to see everyone.</li>`;
}

$("filters").addEventListener("click", (event) => {
  const button = event.target.closest("button");
  if (!button) return;
  document.querySelectorAll("#filters button").forEach((b) => b.setAttribute("aria-pressed", String(b === button)));
  renderGrid();
});
$("sort").addEventListener("change", renderGrid);

$("search-form").addEventListener("submit", (event) => {
  event.preventDefault();
  const id = $("search-input").value.trim().toUpperCase();
  if (id) location.hash = `#/customer/${id}`;
});

// ---------- Customer page ----------
async function showCustomer(id) {
  let profile;
  try {
    profile = await api(`/api/customers/${encodeURIComponent(id)}`);
  } catch (error) {
    $("search-error").textContent = error.message;
    // Put the address back to the page still on screen
    history.replaceState(null, "", $("view-list").hidden ? `#/customer/${currentId}` : "#/");
    return;
  }
  currentId = profile.customer_id;
  $("view-list").hidden = true;
  $("view-customer").hidden = false;
  $("nav-queue").removeAttribute("aria-current");
  document.title = `${currentId} | ConnectWave Retention`;
  window.scrollTo(0, 0);
  renderCustomer(profile);
}

function renderCustomer(p) {
  const colour = riskColour(p.churn_score);
  const visual = $("c-visual");
  visual.style.setProperty("--level", colour);
  visual.style.setProperty("--level-dark", riskColourDark(p.churn_score));
  const bars = visual.querySelectorAll(".signal span");
  bars.forEach((b) => b.classList.remove("on"));
  bars.forEach((b, i) => {
    if (i < barsLit(p.churn_score)) setTimeout(() => b.classList.add("on"), reduceMotion ? 0 : 110 * i);
  });
  $("c-score").textContent = `${Math.round(p.churn_score * 100)}%`;

  $("c-id").textContent = p.customer_id;
  $("c-value").textContent = money(p.expected_profit);
  $("c-verdict").textContent = p.worth_calling ? "Worth calling" : "Not worth an offer";
  $("c-verdict").classList.toggle("no", !p.worth_calling);

  const months = p.tenure_months === 1 ? "1 month" : `${p.tenure_months} months`;
  $("c-facts").innerHTML = [`${months} with us`, p.contract, `$${p.monthly_charges.toFixed(2)} a month`]
    .map((f) => `<li>${escapeHtml(f)}</li>`).join("");

  const maxShap = Math.max(...p.reasons.map((r) => r.shap), 0.01);
  $("c-reasons").innerHTML = p.reasons.length
    ? p.reasons.map((r) => `<li>
        <div class="reason-label">${escapeHtml(r.reason)}<span>+${r.shap.toFixed(2)}</span></div>
        <div class="reason-bar"><i style="width:${(r.shap / maxShap) * 100}%"></i></div>
      </li>`).join("")
    : `<li class="offers-none">Nothing in this customer's account raises their risk.</li>`;

  const tick = '<svg viewBox="0 0 12 12"><path d="M2 6.5 5 9l5-6"/></svg>';
  $("c-offers").innerHTML = p.recommended_offers.length
    ? p.recommended_offers.map((o) => `<li class="offer">
        <span class="offer-check" aria-hidden="true">${tick}</span>
        <span class="offer-name">${escapeHtml(o.name)}<span class="offer-code">${escapeHtml(o.code)}</span></span>
        <span class="offer-cost">${money(o.cost)}</span>
        <span class="offer-gets">${escapeHtml(o.customer_gets)}</span>
      </li>`).join("")
    : `<li class="offers-none">No catalogue offer matches this customer's reasons. Check with a team supervisor.</li>`;
  $("c-budget-fill").style.width = `${Math.min(100, (p.offer_total / p.offer_cap) * 100)}%`;
  $("c-budget-text").textContent = `${money(p.offer_total)} of the ${money(p.offer_cap)} budget for this customer`;

  $("script-section").hidden = true;
  $("write-script").textContent = "Write call script";
}

// ---------- Call script ----------
async function writeScript(refresh) {
  const button = refresh ? $("rewrite-script") : $("write-script");
  const label = button.textContent;
  button.disabled = true;
  button.textContent = refresh ? "Rewriting…" : "Writing script…";
  try {
    const result = await api(`/api/customers/${currentId}/script?refresh=${refresh}`, { method: "POST" });
    showScript(result);
  } catch (error) {
    $("script-section").hidden = false;
    $("script-status").className = "script-status fail";
    $("script-status").textContent = error.message;
    $("script-body").innerHTML = "";
  } finally {
    button.disabled = false;
    button.textContent = label;
  }
}
$("write-script").addEventListener("click", () => writeScript(false));
$("rewrite-script").addEventListener("click", () => writeScript(true));

function showScript(result) {
  const [body, offersLine] = result.script.split(/OFFERS USED:/i);
  $("script-section").hidden = false;
  $("script-body").innerHTML = formatText(body) +
    (offersLine ? `<p class="script-offers">Offers used: ${escapeHtml(offersLine.trim())}</p>` : "");
  const status = $("script-status");
  if (result.passed) {
    status.className = "script-status pass";
    status.textContent = result.attempts === 1
      ? "Passed the policy check on the first attempt."
      : `Passed the policy check on attempt ${result.attempts}, after the first draft was rejected.`;
  } else {
    status.className = "script-status fail";
    status.textContent = `Didn't pass the policy check: ${result.problems.join("; ")}. Don't use this script; ask a supervisor.`;
  }
  $("copy-script").hidden = !result.passed;
  $("copy-script").dataset.text = body.trim();
  $("write-script").textContent = "View call script";
  $("script-section").scrollIntoView({ behavior: reduceMotion ? "auto" : "smooth" });
}

$("copy-script").addEventListener("click", async () => {
  await navigator.clipboard.writeText($("copy-script").dataset.text);
  $("copy-script").textContent = "Copied";
  setTimeout(() => ($("copy-script").textContent = "Copy script"), 1500);
});

// ---------- Policy help drawer ----------
let lastFocus = null;
function openDrawer() {
  lastFocus = document.activeElement;
  $("policy-drawer").hidden = false;
  document.body.style.overflow = "hidden";
  $("ask-input").focus();
}
function closeDrawer() {
  $("policy-drawer").hidden = true;
  document.body.style.overflow = "";
  if (lastFocus) lastFocus.focus();
}
$("open-policy").addEventListener("click", openDrawer);
$("policy-drawer").addEventListener("click", (event) => { if (event.target.closest("[data-close]")) closeDrawer(); });
document.addEventListener("keydown", (event) => {
  if (event.key === "Escape" && !$("policy-drawer").hidden) closeDrawer();
});

$("ask-form").addEventListener("submit", (event) => {
  event.preventDefault();
  const question = $("ask-input").value.trim();
  if (question.length >= 3) askPolicy(question);
});
$("suggestions").addEventListener("click", (event) => {
  if (event.target.tagName === "BUTTON") askPolicy(event.target.textContent);
});

async function askPolicy(question) {
  $("ask-input").value = "";
  $("ask-button").disabled = true;
  const item = document.createElement("li");
  item.className = "answer loading";
  item.innerHTML = `<p class="answer-q">${escapeHtml(question)}</p><div class="answer-a">Checking the policies…</div>`;
  $("answers").prepend(item);
  try {
    const r = await api("/api/policy/ask", { method: "POST", body: JSON.stringify({ question }) });
    item.className = "answer" + (r.covered ? "" : " not-covered");
    item.querySelector(".answer-a").innerHTML = formatText(r.answer);
    if (r.unsupported_citations.length) {
      item.insertAdjacentHTML("beforeend",
        `<p class="answer-warn">Check this answer: it cites ${escapeHtml(r.unsupported_citations.join(", "))}, which wasn't in the sections it was given.</p>`);
    }
  } catch (error) {
    item.className = "answer";
    item.querySelector(".answer-a").textContent = error.message;
  } finally {
    $("ask-button").disabled = false;
  }
}

loadQueue();
route();
