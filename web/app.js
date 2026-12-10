/* Call console: queue -> call -> live brief/order/events.
   Live voice = Gemini Live speech-to-speech over a websocket (the product). Text = typed retailer turns, same agent
   and rules (the demo backup). Voice = browser STT + neural TTS: the cascaded fallback, kept off the main screen and
   reachable with ?cascade=1 because Chrome's Hindi recognition and the free-tier latency make it a weak demo. */
const $ = (s) => document.querySelector(s);
const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const inr = (n) => "₹" + Number(n || 0).toLocaleString("en-IN");
const DEV = /[ऀ-ॿ]/;

const CASCADE = new URLSearchParams(location.search).has("cascade");
const S = { queue: [], selected: null, retailer: null, brief: null, call: null, mode: "text",
            busy: false, speaking: false, listening: false, rec: null, audioQ: [], lastAgentText: "",
            sttFails: 0 };

async function api(path, opts = {}) {
  const r = await fetch(path, { headers: { "Content-Type": "application/json" }, ...opts });
  if (!r.ok) { let d; try { d = (await r.json()).detail; } catch { d = r.statusText; } throw new Error(d); }
  return r.json();
}

/* ---------------- header ---------------- */
async function loadMeta() {
  const m = await api("/api/meta");
  $("#meta-line").textContent = `Data snapshot ${m.as_of} · ${m.counts.retailers} retailers · ${m.counts.skus} SKUs · ${m.counts.history_rows} purchase rows`;
  $("#meta-line").title = `LLM failover: ${m.models.join(" → ")} · voices: ${m.voices.join(", ")}`;
}
async function loadOutputs() {
  const o = await api("/api/outputs");
  const k = o.kpis;
  $("#kpis").innerHTML = [["Calls", k.calls], ["Orders", k.orders], ["Conversion", Math.round(k.conversion * 100) + "%"],
    ["Order value", inr(k.order_value_inr)], ["Avg order", inr(k.avg_order_value_inr)], ["Callbacks", k.callbacks],
    ["Escalations", k.escalations]].map(([l, v]) => `<div class="kpi"><b>${v}</b><span>${l}</span></div>`).join("");
  $("#tab-outputs").innerHTML = `<h3>Calls handled (integration feed)</h3>` + (o.calls.length ? `<table class="t">
    <tr><th>Call</th><th>Outcome</th><th class="n">Value</th></tr>` + o.calls.map((c) => `<tr data-call="${esc(c.call_id)}" style="cursor:pointer" title="Open replay">
    <td><b>${esc(c.retailer_name)}</b> <span class="muted">${c.retailer_id}</span><div class="why">${esc(c.summary || "")}</div></td>
    <td>${outcomePill(c.outcome)}<div class="why">${c.events.map(esc).join(", ")}</div></td>
    <td class="n">${c.order_value_inr ? inr(c.order_value_inr) : "–"}</td></tr>`).join("") + "</table>"
    : `<div class="empty-hint">No calls yet.</div>`) +
    `<p class="why">Each call is saved as JSON in <code>outputs/calls/</code>; confirmed orders in <code>outputs/orders/</code> for the distributor's order system.</p>` +
    (o.calls.length ? `<button class="btn small" id="reset-demo" title="Moves saved calls to outputs/archive/ - nothing is deleted. The agent forgets those calls.">Start a clean demo</button>` : "");
  const rb = $("#reset-demo");
  if (rb) rb.onclick = resetDemo;
}
async function resetDemo() {
  if (S.call && !S.call.ended) return flash("Hang up the current call first.", "bad");
  if (!confirm("Archive all saved calls and orders so the counters start at zero?\nThey are moved to outputs/archive/, not deleted, and the agent forgets them.")) return;
  try {
    const d = await api("/api/reset", { method: "POST" });
    flash(`Archived ${d.archived_calls} calls to ${d.archive}. Counters start at zero.`, "ok");
    await Promise.all([loadOutputs(), loadQueue(), refreshBrief()]);
  } catch (e) { flash(e.message, "bad"); }
}
function outcomePill(o) {
  const cls = { order_placed: "ok", callback_scheduled: "info", escalated: "warn", do_not_call: "bad", wrong_person: "bad" }[o] || "";
  return `<span class="pill ${cls}">${esc((o || "in progress").replace(/_/g, " "))}</span>`;
}

/* ---------------- queue ---------------- */
async function loadQueue() {
  S.queue = await api("/api/queue");
  const langs = [...new Set(S.queue.map((q) => q.language))].sort();
  $("#queue-lang").innerHTML = `<option value="">All languages</option>` + langs.map((l) => `<option>${l}</option>`).join("");
  renderQueue();
}
function renderQueue() {
  const term = $("#queue-search").value.toLowerCase(), lang = $("#queue-lang").value;
  const rows = S.queue.filter((q) => (!lang || q.language === lang) &&
    (!term || `${q.retailer_name} ${q.retailer_id} ${q.city}`.toLowerCase().includes(term)));
  const calls = S.queue.filter((q) => q.action === "call").length;
  const dnc = S.queue.filter((q) => q.badge === "DNC").length, rest = S.queue.length - calls - dnc;
  $("#queue-count").textContent = `${calls} to call · ${dnc} do-not-call` + (rest ? ` · ${rest} nothing due` : "");
  $("#queue").innerHTML = rows.map((q, i) => `<li data-id="${q.retailer_id}" class="${q.action === "skip" ? "skip" : ""} ${S.selected === q.retailer_id ? "sel" : ""}" title="${esc(q.reason)}">
      <div class="q-name">${esc(q.retailer_name)} <span class="muted small">${q.retailer_id}</span></div>
      <div class="q-val">${q.action === "skip" ? badge(q.badge) : inr(q.core_value)}</div>
      <div class="q-meta">${esc(q.city)} · ${q.language} · ${q.calling_window}</div>
      <div class="q-meta" style="grid-column:2;text-align:right">${q.action === "call" ? (q.badge ? badge(q.badge) + " " : "") + q.due_skus + " due" : ""}</div></li>`).join("");
}

// Queue badge: DNC, or what earlier calls with the shop left (Ordered, Callback Mon 17:30, Complaint, ...)
function badge(b) {
  const cls = b === "DNC" || b === "Opted out" ? "bad" : b === "Ordered" ? "ok" : b.startsWith("Callback") ? "info" :
    b === "Complaint" || b === "Call dropped" ? "warn" : "";
  return b ? `<span class="pill ${cls}">${esc(b)}</span>` : "";
}

/* ---------------- retailer + brief ---------------- */
async function selectRetailer(rid) {
  if (S.call && !S.call.ended) return flash("Finish or hang up the current call first.", "bad");
  S.selected = rid; renderQueue();
  const d = await api(`/api/retailers/${rid}`);
  S.retailer = d.retailer; S.brief = d.brief; S.call = null;
  $("#transcript").innerHTML = ""; $("#banner").classList.add("hidden");
  renderRetailer(); renderBrief(); renderOrder(); renderEvents(); setInputs(false);
}
function renderRetailer() {
  const r = S.retailer, b = S.brief;
  const live = S.call && !S.call.ended;
  $("#retailer-card").innerHTML = `<div class="rc-top">
      <div><div class="rc-name">${esc(r.name)} <span class="muted small">${r.retailer_id}</span></div>
      <div class="muted small">${esc(r.city)}, ${esc(r.state)} · ${b.salutation ? "address as “" + esc(b.salutation) + "”" : "no owner name in data"}</div></div>
      <div class="rc-actions">
        <input id="clock" placeholder="HH:MM" title="Simulated time of day (blank = now)" ${live ? "disabled" : ""}>
        <button class="btn primary" id="call-live" title="Speech-to-speech (Gemini Live): lowest latency, barge-in" ${live || r.do_not_call ? "disabled" : ""}>📞 Live voice</button>
        <button class="btn" id="call-phone" title="Rings the mobile that has /phone open: whoever holds it is the shopkeeper (same live voice, agent and rules)" ${live || r.do_not_call ? "disabled" : ""}>📱 Ring phone</button>
        ${CASCADE ? `<button class="btn" id="call-voice" title="Cascaded fallback: browser speech recognition + neural TTS" ${live || r.do_not_call ? "disabled" : ""}>Voice (STT+TTS)</button>` : ""}
        <button class="btn" id="call-text" ${live || r.do_not_call ? "disabled" : ""}>Text call</button>
      </div></div>
    <div class="rc-grid">
      <span class="pill info">${r.language}</span><span class="pill">${esc(r.outlet_type)}</span>
      <span class="pill">Segment: ${esc(r.segment)}</span><span class="pill">Distributor ${r.distributor_id}</span>
      <span class="pill">Window ${r.calling_window}</span><span class="pill">Usual order ${inr(r.typical_order_value)}</span>
      <span class="pill">Every ~${r.purchase_frequency_days} days</span><span class="pill">${r.contact_id}</span>
      ${r.do_not_call ? '<span class="pill bad">DO NOT CALL</span>' : ""}</div>`;
  $("#call-live").onclick = () => startCall("live");
  $("#call-phone").onclick = ringPhone;
  if (CASCADE) $("#call-voice").onclick = () => startCall("voice");
  $("#call-text").onclick = () => startCall("text");
  if (r.do_not_call) flash(`${r.name} is on the Do-Not-Call list - the dialler never places this call.`, "bad");
}
function renderBrief() {
  const b = S.brief; if (!b) return;
  const unlocked = S.call && S.call.identity_verified === true;
  const recRow = (x) => `<tr title="${esc(x.reason)}"><td><b>${esc(x.product)}</b> ${esc(x.pack_size)}<div class="why">${esc(x.reason)}</div></td>
      <td class="n">${x.last_qty}</td><td class="n">${x.avg_monthly_qty}</td><td class="n"><b>${x.suggested_qty}</b></td>
      <td class="n">${x.stock_available}${x.stock_status !== "Available" ? ` <span class="pill warn">${esc(x.stock_status)}</span>` : ""}</td></tr>`;
  const cs = b.cross_sell;
  $("#tab-brief").innerHTML = `
    <div class="lock ${unlocked ? "unlocked" : "locked"}">${unlocked ? "🔓 Identity verified - the agent can see this brief." :
      "🔒 Planner view. The agent receives this only after the person on the line confirms the shop."}</div>
    <h3>Why call now</h3><div class="why">${esc(b.priority_reason)}. Priority score ${b.priority_score}.</div>
    ${(b.earlier_calls || []).length ? `<h3>Earlier calls with this shop (the agent remembers these)</h3>` +
      b.earlier_calls.map(memoryCard).join("") + (b.already_ordered.length ? `<div class="why">Already ordered this cycle, not pitched again: ${
      b.already_ordered.map((o) => `${esc(o.product)} × ${o.qty}`).join(", ")}</div>` : "") : ""}
    <h3>Lead with (core basket ${inr(b.core_value)} vs usual ${inr(b.typical_order_value)})</h3>
    <table class="t"><tr><th>SKU</th><th class="n">Last</th><th class="n">Avg/mo</th><th class="n">Suggest</th><th class="n">Dist. stock</th></tr>
      ${b.core.map(recRow).join("")}</table>
    ${b.also_due.length ? `<h3>Also due - only if the retailer wants more</h3><table class="t">
      <tr><th>SKU</th><th class="n">Last</th><th class="n">Avg/mo</th><th class="n">Suggest</th><th class="n">Dist. stock</th></tr>${b.also_due.map(recRow).join("")}</table>` : ""}
    ${b.unavailable_usuals.length ? `<h3>Usual items out of stock at distributor</h3>` + b.unavailable_usuals.map((u) =>
      `<div class="card"><div class="h"><span class="pill bad">OOS</span>${esc(u.product)}</div><div class="b">Last bought ${u.last_qty}. Never offered; alternative only if asked.</div></div>`).join("") : ""}
    <h3>One cross-sell</h3>
    ${cs ? `<div class="card xsell"><div class="h">${esc(cs.product)} ${esc(cs.pack_size)} <span class="pill ok">trial ${cs.suggested_qty}</span>
      <span class="pill">${esc(cs.source)}</span></div><div class="b">${esc(cs.reason)}. ${esc(cs.pitch_hint)}</div></div>` : `<div class="why">None in stock that fits.</div>`}
    <div class="why"><b>Label “${esc(b.cross_sell_label)}”:</b> ${esc(b.cross_sell_label_check)}</div>`;
}

function memoryCard(c) {
  const items = (xs) => xs.map((i) => `${esc(i.product)} × ${i.qty}`).join(", ");
  const bits = [];
  if (c.reached_wrong_person) bits.push("Reached someone who said this is not the shop.");
  if (c.order_placed) bits.push(`<b>Order ${esc(c.order_placed.order_id)}:</b> ${items(c.order_placed.items)} · ${inr(c.order_placed.value_inr)}`);
  if (c.left_unconfirmed) bits.push(`<b>Dropped before confirming:</b> ${items(c.left_unconfirmed)}`);
  (c.complaints || []).forEach((k) => bits.push(`<b>Complaint ${esc(k.ticket_id)}:</b> ${esc(k.issue)}`));
  if (c.callback_requested_for) bits.push(`<b>Asked to be called back:</b> ${esc(c.callback_requested_for)}`);
  (c.upsell_declined || []).forEach((u) => bits.push(`<b>Declined upsell:</b> ${esc(u.product)} ${u.asked} → ${u.suggested} (not offered again)`));
  (c.escalated || []).forEach((e) => bits.push(`<b>Escalated:</b> ${esc(e)}`));
  (c.notes || []).forEach((n) => bits.push(esc(n)));
  if (c.asked_not_to_be_called) bits.push("<b>Asked not to be called again.</b>");
  if (c.agent_summary) bits.push(`<span class="muted">${esc(c.agent_summary)}</span>`);
  return `<div class="card"><div class="h">${outcomePill(c.outcome)}<span class="muted small">${esc(c.when)}</span></div>
    <div class="b">${bits.join("<br>")}</div></div>`;
}

/* ---------------- right panels ---------------- */
function renderOrder() {
  const c = S.call;
  if (!c || !c.cart.lines.length) { $("#tab-order").innerHTML = `<div class="empty-hint">No order yet.</div>`; $("#order-badge").classList.add("hidden"); return; }
  const st = { draft: ["warn", "Draft - not confirmed"], awaiting_confirmation: ["info", "Read back - awaiting yes"],
               confirmed: ["ok", "Confirmed"], abandoned: ["bad", "Abandoned - not sent"] }[c.order_status] || ["", c.order_status];
  $("#order-badge").textContent = c.cart.lines.length; $("#order-badge").classList.remove("hidden");
  $("#tab-order").innerHTML = `<h3>Live order <span class="pill ${st[0]}">${st[1]}</span></h3>
    <table class="t"><tr><th>SKU</th><th class="n">Qty</th><th class="n">Price</th><th class="n">Value</th></tr>
    ${c.cart.lines.map((l) => `<tr><td><b>${esc(l.product_name)}</b> ${esc(l.pack_size)}<div class="why">${l.sku_id}${l.spoken_as ? " · “" + esc(l.spoken_as) + "”" : ""}</div></td>
      <td class="n">${l.quantity_units}</td><td class="n">${inr(l.unit_price_inr)}</td><td class="n">${inr(l.line_value_inr)}</td></tr>`).join("")}
    <tr class="total"><td>Total (billing price)</td><td class="n">${c.cart.lines.reduce((a, l) => a + l.quantity_units, 0)}</td><td></td><td class="n">${inr(c.cart.order_value_inr)}</td></tr></table>
    ${c.order ? `<h3>Structured order record → distributor order system</h3><pre class="json">${esc(JSON.stringify(c.order, null, 2))}</pre>
      <button class="btn" id="dl-order">Download JSON</button>` : ""}`;
  if (c.order) $("#dl-order").onclick = () => download(`${c.order.order_id}.json`, c.order);
}
function renderEvents() {
  const c = S.call;
  if (!c || !c.events.length) { $("#tab-events").innerHTML = `<div class="empty-hint">Callbacks, complaints, escalations and notes appear here.</div>`; $("#events-badge").classList.add("hidden"); return; }
  $("#events-badge").textContent = c.events.length; $("#events-badge").classList.remove("hidden");
  const cls = { callback: "info", complaint: "bad", escalation: "warn", do_not_call: "bad", note: "", wrong_person: "bad", upsell_offered: "info", upsell_accepted: "ok" };
  $("#tab-events").innerHTML = `<h3>Recorded in this call</h3>` + c.events.map((e) => `<div class="card"><div class="h">
      <span class="pill ${cls[e.type] || ""}">${e.type.replace(/_/g, " ")}</span><span class="muted small">${e.at.slice(11, 16)}</span></div>
      <div class="b">${Object.entries(e.data).map(([k, v]) => `<b>${esc(k.replace(/_/g, " "))}:</b> ${esc(v)}`).join("<br>")}</div></div>`).join("") +
    (c.ended ? `<h3>Call outcome</h3><div class="card"><div class="h">${outcomePill(c.outcome)}</div><div class="b">${esc(c.summary)}</div></div>` : "");
}
async function loadHealth() {
  const h = await api("/api/data-health");
  const cls = { high: "bad", medium: "warn", low: "", info: "info" };
  $("#tab-health").innerHTML = `<h3>What we found in the data, and how the agent handles it</h3>` + h.map((x) => `<div class="card">
    <div class="h"><span class="pill ${cls[x.severity]} sev">${x.severity}</span>${esc(x.title)}</div>
    <div class="b">${esc(x.detail)}<br><b>Handling:</b> ${esc(x.handling)}</div></div>`).join("");
}

/* ---------------- call flow ---------------- */
async function startCall(mode) {
  S.mode = mode;
  try {
    const clock = $("#clock")?.value.trim() || null;
    const d = await api("/api/calls", { method: "POST", body: JSON.stringify({ retailer_id: S.retailer.retailer_id, mode, clock }) });
    S.call = d; S.sttFails = 0;
    $("#transcript").innerHTML = "";
    S.header = `Call ${d.call_id} · ${{ live: "live voice (Gemini Live)", voice: "voice (STT+TTS)", text: "text" }[mode]} mode · simulated time ${d.clock}`;
    addSystem(`Call ${d.call_id} · ${{ live: "live voice (Gemini Live)", voice: "voice (STT+TTS)", text: "text" }[mode]} mode · simulated time ${d.clock}`);
    if (d.window_warning) flash(d.window_warning, "warn"); else $("#banner").classList.add("hidden");
    renderRetailer(); setInputs(true);
    if (mode === "live") return startLive(d);
    addAgent(d.opening, []);
    await speakThenListen(d.opening);
  } catch (e) { flash(e.message, "bad"); }
}
async function sendText(text) {
  text = (text || "").trim();
  if (!text || !S.call || S.call.ended || S.busy) return;
  if (S.mode === "live") return liveSendText(text);
  stopListening(); stopSpeaking();
  removeInterim(); addRetailer(text); $("#say").value = "";
  S.busy = true; setStatus("thinking", "Agent is thinking…");
  try {
    const d = await api(`/api/calls/${S.call.call_id}/say`, { method: "POST", body: JSON.stringify({ text }) });
    S.call = d;
    const t = d.last_turn;
    addAgent(t.text, t.tools);
    $("#latency").textContent = `${t.latency_s}s · ${t.model}`;
    renderBrief(); renderOrder(); renderEvents();
    autoTab(t.tools);
    S.busy = false;
    if (d.ended) { await speak(t.text); endUi(); return; }
    await speakThenListen(t.text);
  } catch (e) { S.busy = false; setStatus("", "Error"); flash(e.message, "bad"); }
}
async function hangup() {
  stopListening(); stopSpeaking();
  if (!S.call) return;
  if (S.mode === "live") liveStop(true);
  S.phonePoll = null;
  S.call = await api(`/api/calls/${S.call.call_id}/hangup`, { method: "POST" });
  endUi();
}
function endUi() {
  S.phonePoll = null;
  setInputs(false); setStatus("", "Call ended");
  addSystem(`Call ended · ${(S.call.outcome || "").replace(/_/g, " ")}`);
  renderRetailer(); renderOrder(); renderEvents(); loadOutputs(); loadQueue(); refreshBrief();
}
async function refreshBrief() {   // the call just saved is now part of the shop's memory
  const rid = S.retailer?.retailer_id;
  if (!rid) return;
  const d = await api(`/api/retailers/${rid}`);
  if (S.retailer?.retailer_id === rid) { S.brief = d.brief; renderBrief(); }
}

/* ---------------- transcript rendering ---------------- */
function addAgent(text, tools) {
  const el = document.createElement("div"); el.className = "msg agent";
  el.innerHTML = `<div class="who">AI agent (Arjun)</div><div class="bubble">${esc(text || "…")}</div>` +
    (tools && tools.length ? `<div class="tools">${tools.map((t, i) => toolChip(t, i)).join("")}</div>` : "");
  el.querySelectorAll(".tool").forEach((chip, i) => chip.onclick = () => toggleToolDetail(chip, tools, i));
  pushMsg(el);
}
function toggleToolDetail(chip, tools, i) {
  const nx = chip.parentElement.nextElementSibling;
  if (nx && nx.classList.contains("tool-detail") && nx.dataset.i == i) return nx.remove();
  if (nx && nx.classList.contains("tool-detail")) nx.remove();
  const d = document.createElement("div"); d.className = "tool-detail"; d.dataset.i = i;
  d.textContent = JSON.stringify({ args: tools[i].args, result: tools[i].result }, null, 2);
  chip.parentElement.after(d);
}
function autoTab(tools) {
  if (tools.some((x) => ["set_order_item", "read_back_order", "confirm_order"].includes(x.tool))) showTab("order");
  else if (tools.some((x) => ["schedule_callback", "log_complaint", "escalate_to_human", "record_do_not_call", "log_note"].includes(x.tool))) showTab("events");
}
function toolChip(t) {
  const r = t.result || {}, a = t.args || {};
  let label = t.tool, cls = r.error ? "err" : "ok";
  if (t.tool === "set_order_item") label = `${a.sku_id} × ${a.quantity} ${a.unit || ""}`.trim();
  if (t.tool === "search_products") label = `search “${a.query}” → ${r.status}`;
  if (t.tool === "check_stock") label = `stock ${a.sku_id}: ${r.available_units ?? "?"}`;
  if (t.tool === "verify_identity") label = r.verified ? "identity ✓" : "identity ✗";
  if (r.error) label += " · " + r.error.split(":")[0];
  if (t.tool === "search_products" && r.status === "ambiguous") cls = "err";
  return `<span class="tool ${cls}" title="click for details">${esc(label)}</span>`;
}
function addRetailer(text) {
  const el = document.createElement("div"); el.className = "msg retailer";
  el.innerHTML = `<div class="who">Retailer</div><div class="bubble">${esc(text)}</div>`; pushMsg(el);
}
function showInterim(text) {
  let el = $("#transcript .msg.interim");
  if (!el) { el = document.createElement("div"); el.className = "msg retailer interim"; el.innerHTML = `<div class="who">Retailer (listening…)</div><div class="bubble"></div>`; pushMsg(el); }
  el.querySelector(".bubble").textContent = text;
  $("#transcript").scrollTop = 1e9;
}
function removeInterim() { const el = $("#transcript .msg.interim"); if (el) el.remove(); }
function addSystem(text) { const el = document.createElement("div"); el.className = "msg system"; el.innerHTML = `<div class="bubble">${esc(text)}</div>`; pushMsg(el); }
function pushMsg(el) { $("#transcript").appendChild(el); $("#transcript").scrollTop = 1e9; }

/* ---------------- voice: TTS (streamed, sentence-pipelined) ---------------- */
function sentences(text) {
  return (text.match(/[^।!?.]+[।!?.]?/g) || [text]).map((s) => s.trim()).filter((s) => s.length > 1)
    .reduce((acc, s) => { if (acc.length && acc[acc.length - 1].length < 18) acc[acc.length - 1] += " " + s; else acc.push(s); return acc; }, []);
}
function speak(text) {
  if (S.mode !== "voice" || !text) return Promise.resolve();
  S.lastAgentText = text;
  const parts = sentences(text);
  const audios = parts.map((p) => { const a = new Audio(`/api/tts?text=${encodeURIComponent(p)}`); a.preload = "auto"; return a; });
  S.audioQ = audios; S.speaking = true; setStatus("speaking", "Agent is speaking…");
  return new Promise((resolve) => {
    let i = 0;
    const next = () => {
      if (!S.speaking || i >= audios.length) { S.speaking = false; return resolve(); }
      const a = audios[i++];
      a.onended = next;
      a.onerror = () => fallbackSpeak(parts[i - 1]).then(next);
      a.play().catch(() => fallbackSpeak(parts[i - 1]).then(next));
    };
    next();
  });
}
function fallbackSpeak(text) {
  return new Promise((res) => {
    const u = new SpeechSynthesisUtterance(text); u.lang = DEV.test(text) ? "hi-IN" : "en-IN"; u.rate = 1.05;
    u.onend = res; u.onerror = res; speechSynthesis.speak(u);
  });
}
function stopSpeaking() { S.speaking = false; S.audioQ.forEach((a) => { a.pause(); a.src = ""; }); S.audioQ = []; speechSynthesis.cancel(); }
async function speakThenListen(text) {
  await speak(text);
  if (S.mode === "voice" && $("#handsfree").checked && S.call && !S.call.ended) startListening();
  else setStatus("", S.mode === "voice" ? "Your turn - type or press the mic" : "Your turn - type what the retailer says");
}

/* ---------------- voice: STT (Chrome Web Speech API) ---------------- */
const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
function sttLang() {
  const v = $("#stt-lang").value;
  if (v !== "auto") return v;
  if (!S.lastAgentText) return S.retailer && S.retailer.language === "Hindi" ? "hi-IN" : "en-IN";
  return DEV.test(S.lastAgentText) ? "hi-IN" : "en-IN";   // follow the language the conversation is in
}
function startListening() {
  if (!SR) { flash("Speech recognition needs Google Chrome. Use the text box instead.", "warn"); return; }
  if (S.listening || S.busy || !S.call || S.call.ended) return;
  const rec = new SR(); S.rec = rec;
  rec.lang = sttLang(); rec.interimResults = true; rec.continuous = false; rec.maxAlternatives = 1;
  let finalText = "", conf = 1;
  rec.onresult = (ev) => {
    let interim = "";
    for (let i = ev.resultIndex; i < ev.results.length; i++) {
      const r = ev.results[i];
      if (r.isFinal) { finalText += r[0].transcript; conf = r[0].confidence; } else interim += r[0].transcript;
    }
    showInterim((finalText + " " + interim).trim());
  };
  rec.onend = () => {
    S.listening = false; $("#mic").classList.remove("on");
    if (finalText.trim()) {
      S.sttFails = 0;
      // Chrome reports 0 when it has no score; only flag genuinely low confidence.
      const text = conf > 0 && conf < 0.45 ? `[unclear] ${finalText.trim()}` : finalText.trim();
      sendText(text);
    } else {
      removeInterim();
      if ($("#handsfree").checked && S.call && !S.call.ended && !S.busy && ++S.sttFails < 4) setTimeout(startListening, 250);
      else setStatus("", "Not listening - press the mic");
    }
  };
  rec.onerror = (e) => { if (e.error === "not-allowed") flash("Microphone permission denied.", "bad"); };
  try { rec.start(); S.listening = true; $("#mic").classList.add("on"); setStatus("listening", `Listening (${rec.lang})…`); }
  catch { S.listening = false; }
}
function stopListening() { if (S.rec) { try { S.rec.abort(); } catch {} } S.listening = false; $("#mic").classList.remove("on"); }


/* ---------------- live voice: Gemini Live speech-to-speech via /ws/calls/{id}/live ---------------- */
const L = { ws: null, inCtx: null, outCtx: null, stream: null, node: null, nextT: 0, sources: [], muted: false,
            bubble: { agent: null, retailer: null }, ending: false };

async function startLive(d) {
  try {
    L.outCtx = new AudioContext({ sampleRate: 24000 }); L.nextT = 0; L.sources = []; L.ending = false; L.muted = false;
    L.lat = []; L.userSpoke = false; L.lastVoice = 0; L.heard = false;
    L.stream = await navigator.mediaDevices.getUserMedia({ audio: { channelCount: 1, echoCancellation: true, noiseSuppression: true, autoGainControl: true } });
    L.inCtx = new AudioContext();
    await L.inCtx.audioWorklet.addModule("/static/pcm-worklet.js");
    L.node = new AudioWorkletNode(L.inCtx, "pcm16-downsampler");
    L.inCtx.createMediaStreamSource(L.stream).connect(L.node);
  } catch (e) {
    flash("Microphone unavailable (" + e.message + "). Use Voice (STT+TTS) or Text call.", "bad");
    return liveStop(true).then(hangup);
  }
  const ws = new WebSocket(`${location.protocol === "https:" ? "wss" : "ws"}://${location.host}/ws/calls/${d.call_id}/live`);
  ws.binaryType = "arraybuffer"; L.ws = ws;
  L.node.port.onmessage = (e) => {
    if (ws.readyState === 1 && !L.muted) ws.send(e.data.pcm);
    if (!L.muted && !L.sources.length && e.data.level > 0.03) { L.lastVoice = performance.now(); L.userSpoke = true; }
    $("#mic").style.boxShadow = L.muted ? "" : `0 0 0 ${Math.min(10, e.data.level * 40).toFixed(1)}px rgba(16,185,129,.35)`;
  };
  ws.onopen = () => { $("#mic").classList.add("on"); setStatus("thinking", "Connecting the call…"); };
  ws.onmessage = (ev) => typeof ev.data === "string" ? liveEvent(JSON.parse(ev.data)) : livePlay(ev.data);
  ws.onclose = () => { if (S.call && !S.call.ended && !L.ending) { flash("Live connection closed.", "warn"); liveStop(false).then(hangup); } };
}
function liveEvent(d) {
  if (d.type === "transcript") { L.heard = true; return liveText(d.role, d.delta); }
  if (d.type === "tools") {
    S.call = d.state;
    const el = liveBubble("agent");
    let box = el.querySelector(".tools");
    if (!box) { box = document.createElement("div"); box.className = "tools"; el.appendChild(box); el._tools = []; }
    el._tools.push(...d.tools);
    box.innerHTML = el._tools.map((t, i) => toolChip(t, i)).join("");
    box.querySelectorAll(".tool").forEach((chip, i) => chip.onclick = () => toggleToolDetail(chip, el._tools, i));
    renderBrief(); renderOrder(); renderEvents(); autoTab(d.tools);
    return;
  }
  if (d.type === "latency") return;   // server-side estimate is stored in the call record; the UI shows what the user hears
  if (d.type === "flush_audio") return liveFlushAudio();   // server dropped a repeated agent turn
  if (d.type === "interrupted") { liveFlushAudio(); liveCloseBubbles(); return setStatus("listening", "Listening…"); }
  if (d.type === "turn_complete") { S.call = d.state; liveRerender(); renderBrief(); renderOrder(); renderEvents(); return; }
  if (d.type === "ended") {
    S.call = d.state; L.ending = true; liveRerender();
    const left = Math.max(0, (L.nextT - (L.outCtx?.currentTime || 0)) * 1000);
    setTimeout(() => liveStop(false).then(endUi), left + 300);    // let the goodbye finish playing
    return;
  }
  if (d.type === "error") {
    if (!L.heard) {             // never connected: continue the same call as text (same agent, same rules)
      const msg = d.message + " - Live voice is unavailable, continuing as a text call (same agent, same rules).";
      L.ending = true;
      return liveStop(false).then(async () => { S.call = null; renderRetailer(); await startCall("text"); flash(msg, "warn"); });
    }
    flash(d.message, "bad");
  }
}
function liveBubble(role) {
  if (!L.bubble[role]) {
    if (role === "agent") addAgent("", []); else addRetailer("");
    L.bubble[role] = $("#transcript").lastElementChild;
    if (role === "retailer") L.bubble.agent = null;
  }
  return L.bubble[role];
}
function liveText(role, delta) {
  if (role === "retailer" && L.bubble.agent && L.bubble.agent._spoke) liveCloseBubbles();
  const el = liveBubble(role), b = el.querySelector(".bubble");
  if (role === "agent") { el._spoke = true; if (b.textContent === "…") b.textContent = ""; }
  b.textContent += delta;
  $("#transcript").scrollTop = 1e9;
  if (role === "agent") S.lastAgentText = b.textContent;
}
function liveCloseBubbles() { L.bubble = { agent: null, retailer: null }; }
function liveRerender() {      // the server's record is turn-ordered; streaming bubbles can arrive out of order
  liveCloseBubbles(); $("#transcript").innerHTML = ""; addSystem(S.header || "");
  S.call.transcript.forEach((m) => m.role === "agent" ? addAgent(m.text, m.tools || []) : addRetailer(m.text));
}
function livePlay(buf) {
  const ctx = L.outCtx; if (!ctx || buf.byteLength < 2) return;
  if (L.userSpoke) {             // perceived latency: retailer stops talking -> agent's voice starts
    L.userSpoke = false; const s = (performance.now() - L.lastVoice) / 1000; L.lat.push(s);
    $("#latency").textContent = `${s.toFixed(2)}s response · avg ${(L.lat.reduce((a, b) => a + b, 0) / L.lat.length).toFixed(2)}s · Gemini Live`;
  }
  const i16 = new Int16Array(buf.byteLength % 2 ? buf.slice(0, -1) : buf), f = new Float32Array(i16.length);
  for (let i = 0; i < i16.length; i++) f[i] = i16[i] / 32768;
  const ab = ctx.createBuffer(1, f.length, 24000); ab.copyToChannel(f, 0);
  const src = ctx.createBufferSource(); src.buffer = ab; src.connect(ctx.destination);
  const t = Math.max(ctx.currentTime + 0.02, L.nextT); src.start(t); L.nextT = t + ab.duration;
  L.sources.push(src);
  src.onended = () => { L.sources = L.sources.filter((x) => x !== src); if (!L.sources.length && !L.ending) setStatus("listening", L.muted ? "Muted" : "Listening…"); };
  setStatus("speaking", "Agent is speaking… (talk to interrupt)");
}
function liveFlushAudio() { L.sources.forEach((s) => { try { s.stop(); } catch {} }); L.sources = []; L.nextT = 0; }
function liveSendText(text) {
  if (!L.ws || L.ws.readyState !== 1) return;
  liveFlushAudio(); liveCloseBubbles(); addRetailer(text); $("#say").value = "";
  L.ws.send(JSON.stringify({ type: "text", text }));
}
function liveToggleMute() {
  L.muted = !L.muted; $("#mic").classList.toggle("on", !L.muted);
  setStatus(L.muted ? "" : "listening", L.muted ? "Muted - the agent cannot hear you" : "Listening…");
}
async function liveStop(sendHangup) {
  L.ending = true;
  try { if (sendHangup && L.ws && L.ws.readyState === 1) L.ws.send(JSON.stringify({ type: "hangup" })); } catch {}
  try { L.ws && L.ws.close(); } catch {}
  liveFlushAudio();
  try { L.stream && L.stream.getTracks().forEach((t) => t.stop()); } catch {}
  try { L.inCtx && await L.inCtx.close(); } catch {}
  try { L.outCtx && await L.outCtx.close(); } catch {}
  Object.assign(L, { ws: null, inCtx: null, outCtx: null, stream: null, node: null });
  $("#mic").classList.remove("on"); $("#mic").style.boxShadow = "";
}

/* ---------------- phone mode: a mobile on /phone is the shop's handset ---------------- */
/* The console rings it; the phone runs the live-voice call itself, and this screen follows the call from the server. */
async function ringPhone() {
  S.mode = "phone";
  try {
    const clock = $("#clock")?.value.trim() || null;
    const d = await api("/api/phone/ring", { method: "POST", body: JSON.stringify({ retailer_id: S.retailer.retailer_id, clock }) });
    S.call = d; S.phone = "ringing";
    $("#transcript").innerHTML = "";
    S.header = `Call ${d.call_id} · live voice on the retailer's phone (Gemini Live) · simulated time ${d.clock}`;
    addSystem(S.header);
    if (d.window_warning) flash(d.window_warning, "warn"); else $("#banner").classList.add("hidden");
    renderRetailer(); setInputs(true);
    setStatus("thinking", "Ringing the phone… (it needs /phone open and “Ready to take calls” pressed)");
    followPhone(d.call_id);
  } catch (e) { flash(e.message, "bad"); }
}
async function followPhone(id) {
  S.phonePoll = id;
  let seen = 0, last = "", endedAt = 0;
  while (S.phonePoll === id) {
    await new Promise((r) => setTimeout(r, 700));
    let d;
    try { d = await api(`/api/calls/${id}`); } catch { continue; }
    if (S.phonePoll !== id) return;
    const was = S.call; S.call = d;
    if (d.phone !== S.phone) {
      S.phone = d.phone;
      if (d.phone === "answered") setStatus("speaking", "On the phone · the shopkeeper is talking to Arjun");
    }
    if (["declined", "cancelled"].includes(d.phone) || (d.phone === "failed" && !d.transcript.length)) {
      S.phonePoll = null; setInputs(false); setStatus("", "Not connected");
      addSystem(d.phone === "failed" ? "The phone could not reach the voice service. Try again, or use 📞 Live voice here." :
        `The shopkeeper ${d.phone === "declined" ? "declined" : "did not answer"} the call. Nothing was recorded.`);
      return renderRetailer();
    }
    if (d.transcript.length !== seen || (d.transcript.at(-1)?.text || "") !== (was?.transcript?.at(-1)?.text || "")) {
      seen = d.transcript.length; liveRerender();
    }
    const now = JSON.stringify([d.cart, d.events.length, d.order_status, d.identity_verified]);
    if (now !== last) {
      if (d.events.length !== (was?.events || []).length) showTab("events");
      else if (JSON.stringify([d.cart, d.order_status]) !== JSON.stringify([was?.cart, was?.order_status])) showTab("order");
      last = now; renderBrief(); renderOrder(); renderEvents();
    }
    if (d.ended) {     // the goodbye and the last turns are saved when the phone's voice line closes
      if (!endedAt) { endedAt = Date.now(); setStatus("", "Ending the call…"); }
      if (!d.line_open || Date.now() - endedAt > 15000) return endUi();
    }
  }
}

/* ---------------- misc UI ---------------- */
function setStatus(kind, text) { $("#status-dot").className = "status-dot " + (kind || ""); $("#status-text").textContent = text; }
function setInputs(on) {
  ["#say", "#send", "#hangup", "#mic"].forEach((s) => $(s).disabled = !on); if (on) $("#say").focus();
  const live = S.mode === "live", stt = S.mode === "voice";   // browser-STT controls exist only in the cascaded mode
  $("#handsfree").parentElement.classList.toggle("hidden", !stt); $("#stt-lang").classList.toggle("hidden", !stt);
  $("#mic").classList.toggle("hidden", !live && !stt);
  $("#mic").title = live ? "Mute / unmute your microphone" : "Speak (click to talk / interrupt)";
  if (S.mode === "phone") { $("#say").disabled = $("#send").disabled = true; }
  $("#say").placeholder = S.mode === "phone" && on ? "The shopkeeper is talking on the phone…" : "Type what the retailer says…";
}
function flash(msg, kind = "warn") { const b = $("#banner"); b.className = "banner " + kind; b.textContent = msg; }
function showTab(name) {
  document.querySelectorAll("#tabs button").forEach((b) => b.classList.toggle("active", b.dataset.tab === name));
  document.querySelectorAll(".tab-body").forEach((t) => t.classList.toggle("hidden", t.id !== "tab-" + name));
}
function download(name, obj) {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([JSON.stringify(obj, null, 2)], { type: "application/json" }));
  a.download = name; a.click();
}

/* ---------------- wiring ---------------- */
$("#queue").onclick = (e) => { const li = e.target.closest("li"); if (li) selectRetailer(li.dataset.id); };
$("#queue-search").oninput = renderQueue; $("#queue-lang").onchange = renderQueue;
$("#send").onclick = () => sendText($("#say").value);
$("#say").onkeydown = (e) => { if (e.key === "Enter") sendText($("#say").value); };
$("#hangup").onclick = hangup;
$("#mic").onclick = () => {
  if (S.mode === "live") return liveToggleMute();
  if (S.listening) { stopListening(); setStatus("", "Mic off"); } else { stopSpeaking(); startListening(); }
};
$("#tabs").onclick = (e) => { const b = e.target.closest("button"); if (b) showTab(b.dataset.tab); };

/* replay a finished (or live) call: ?call=CALL-... ; preselect a retailer: ?r=R023 */
async function openCall(id) {
  const c = await api(`/api/calls/${encodeURIComponent(id)}`);
  await selectRetailer(c.retailer_id);
  S.call = c; S.mode = "text";
  $("#transcript").innerHTML = "";
  addSystem(`Replay of ${c.call_id} · simulated time ${c.clock}`);
  c.transcript.forEach((m) => m.role === "agent" ? addAgent(m.text, m.tools || []) : addRetailer(m.text));
  if (c.ended) addSystem(`Call ended · ${(c.outcome || "").replace(/_/g, " ")}`);
  renderRetailer(); renderBrief(); renderOrder(); renderEvents(); setInputs(!c.ended);
  showTab(c.order ? "order" : c.events.length ? "events" : "brief");
}
$("#tab-outputs").onclick = (e) => { const tr = e.target.closest("tr[data-call]"); if (tr) openCall(tr.dataset.call); };

(async () => {
  await Promise.all([loadMeta(), loadQueue(), loadOutputs(), loadHealth()]);
  const q = new URLSearchParams(location.search);
  if (q.get("call")) openCall(q.get("call"));
  else if (q.get("r")) { await selectRetailer(q.get("r")); if (q.get("start")) startCall(q.get("start")); }   // ?r=R023&start=live
})();
