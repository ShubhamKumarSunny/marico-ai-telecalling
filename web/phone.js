/* Retailer phone (/phone): a mobile browser plays the shop's handset.
   The call console rings it (POST /api/phone/ring); this page polls GET /api/phone/ring, shows an incoming call with a
   ringtone, and on Answer streams the microphone into the same live-voice websocket the console uses
   (/ws/calls/{id}/live: PCM16 16 kHz up, PCM16 24 kHz agent audio down). The console shows the transcript, order and
   events as the call runs. A microphone needs a secure page: open this over HTTPS (see docs/demo_runbook.md). */
const $ = (s) => document.querySelector(s);
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const P = { ctx: null, ring: null, ws: null, stream: null, src: null, node: null, sink: null, worklet: false,
            sources: [], nextT: 0, muted: false, ending: false, heard: false, state: null, t0: 0, timer: null,
            ringer: null, ringGain: null, cap: null, done: false, busy: false };

function show(id) { document.querySelectorAll(".screen").forEach((s) => s.classList.toggle("on", s.id === id)); }
function status(t) { $("#status-text").textContent = t; }
const mmss = (s) => `${String(Math.floor(s / 60)).padStart(2, "0")}:${String(Math.floor(s % 60)).padStart(2, "0")}`;

/* ---------- 1. one tap to unlock sound and the microphone (browsers require a tap) ---------- */
async function arm() {
  const note = $("#arm-note");
  if (!window.isSecureContext || !navigator.mediaDevices?.getUserMedia) {
    note.innerHTML = '<span class="err">The microphone needs a secure (https://) link. Open the https link from the laptop, not an http:// address.</span>';
    return;
  }
  try {
    P.ctx = new (window.AudioContext || window.webkitAudioContext)();
    await P.ctx.resume();
    const st = await navigator.mediaDevices.getUserMedia({ audio: true });
    st.getTracks().forEach((t) => t.stop());
  } catch (e) {
    note.innerHTML = `<span class="err">Microphone blocked (${e.message}). Allow the microphone for this site, then reload.</span>`;
    return;
  }
  try { await navigator.wakeLock?.request("screen"); } catch {}
  show("idle");
  poll();
}

/* ---------- 2. wait for the console to ring this phone ---------- */
async function poll() {
  for (;;) {
    if (!P.ws && !P.busy) {
      try {
        const d = await (await fetch("/api/phone/ring", { cache: "no-store" })).json();
        $("#idle-net").textContent = "";
        if (d.ring && !P.ring) incoming(d.ring);
        else if (P.ring && (!d.ring || d.ring.call_id !== P.ring.call_id)) {   // the console cancelled it
          stopRinging(); P.ring = null; show("idle");
        }
      } catch { $("#idle-net").textContent = "Reconnecting to the call console…"; }
    }
    await sleep(800);
  }
}

function incoming(ring) {
  P.ring = ring;
  $("#role").innerHTML = `You are the shopkeeper at <b>${esc(ring.retailer)}</b>, ${esc(ring.city)}. ` +
    `The shop prefers <b>${esc(ring.language)}</b>; answer in any language you like.`;
  show("ringing");
  startRinging();
}
const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));

function startRinging() {
  const ctx = P.ctx; if (!ctx) return;
  ctx.resume();
  const g = ctx.createGain(); g.gain.value = 0.3; g.connect(ctx.destination); P.ringGain = g;
  const notes = [659.25, 783.99, 1046.5, 783.99];
  const ring = () => {
    let t = ctx.currentTime + 0.05;
    for (let r = 0; r < 2; r++) {
      for (const f of notes) {
        const o = ctx.createOscillator(), e = ctx.createGain();
        o.type = "sine"; o.frequency.value = f;
        e.gain.setValueAtTime(0.0001, t); e.gain.exponentialRampToValueAtTime(1, t + 0.02);
        e.gain.exponentialRampToValueAtTime(0.0001, t + 0.22);
        o.connect(e); e.connect(g); o.start(t); o.stop(t + 0.25); t += 0.16;
      }
      t += 0.3;
    }
    try { navigator.vibrate?.([700, 300, 700]); } catch {}
  };
  ring(); P.ringer = setInterval(ring, 3000);
}
function stopRinging() {
  clearInterval(P.ringer); P.ringer = null;
  try { navigator.vibrate?.(0); } catch {}
  try { P.ringGain?.disconnect(); } catch {}
  P.ringGain = null;
}

async function decline() {
  const ring = P.ring; stopRinging(); P.ring = null; show("idle");
  if (ring) try { await fetch(`/api/phone/${ring.call_id}/decline`, { method: "POST" }); } catch {}
}

/* ---------- 3. answer: microphone -> websocket -> Gemini Live, agent audio -> speaker ---------- */
async function answer() {
  const ring = P.ring; if (!ring || P.busy) return;
  P.busy = true;                                     // the poll must not treat the answered ring as cancelled
  stopRinging();
  const r = await fetch(`/api/phone/${ring.call_id}/answer`, { method: "POST" }).catch(() => null);
  if (!r || !r.ok) { P.ring = null; P.busy = false; show("idle"); return; }
  Object.assign(P, { sources: [], nextT: 0, muted: false, ending: false, heard: false, state: null, done: false, cap: null });
  $("#mute").classList.remove("on"); $("#mute-label").textContent = "Mute";
  $("#cap-who").innerHTML = "&nbsp;"; $("#cap-txt").textContent = ""; $("#timer").textContent = "00:00";
  status("Connecting…"); show("incall");
  try {
    await P.ctx.resume();
    P.stream = await navigator.mediaDevices.getUserMedia({ audio: { channelCount: 1, echoCancellation: true, noiseSuppression: true, autoGainControl: true } });
    if (!P.worklet) { await P.ctx.audioWorklet.addModule("/static/pcm-worklet.js"); P.worklet = true; }
    P.node = new AudioWorkletNode(P.ctx, "pcm16-downsampler");
    P.src = P.ctx.createMediaStreamSource(P.stream); P.src.connect(P.node);
    P.sink = P.ctx.createGain(); P.sink.gain.value = 0; P.node.connect(P.sink); P.sink.connect(P.ctx.destination);  // keeps the worklet running
  } catch (e) { return fail(`Microphone unavailable: ${e.message}`); }

  const ws = new WebSocket(`${location.protocol === "https:" ? "wss" : "ws"}://${location.host}/ws/calls/${ring.call_id}/live`);
  ws.binaryType = "arraybuffer"; P.ws = ws;
  P.node.port.onmessage = (e) => { if (ws.readyState === 1 && !P.muted) ws.send(e.data.pcm); };
  ws.onopen = () => { P.t0 = Date.now(); P.timer = setInterval(() => $("#timer").textContent = mmss((Date.now() - P.t0) / 1000), 500); };
  ws.onmessage = (ev) => (typeof ev.data === "string" ? onEvent(JSON.parse(ev.data)) : play(ev.data));
  ws.onclose = () => { if (!P.ending) finish("The line dropped."); };
}

function onEvent(d) {
  if (d.type === "transcript") { P.heard = true; return caption(d.role, d.delta); }
  if (d.type === "interrupted") { flushAudio(); P.cap = null; return status("Listening…"); }
  if (d.type === "flush_audio") return flushAudio();
  if (d.type === "tools" || d.type === "turn_complete") { P.state = d.state; return; }
  if (d.type === "ended") {
    P.state = d.state; P.ending = true;
    const left = Math.max(0, (P.nextT - P.ctx.currentTime) * 1000);
    setTimeout(() => finish(), left + 400);          // let the goodbye finish playing
    return;
  }
  if (d.type === "error") { if (!P.heard) return fail(d.message); status(d.message); }
}

function caption(role, delta) {
  if (P.cap !== role) { P.cap = role; $("#cap-who").textContent = role === "agent" ? "Arjun" : "You"; $("#cap-txt").textContent = ""; }
  $("#cap-txt").textContent += delta;
}

function play(buf) {
  const ctx = P.ctx; if (!ctx || buf.byteLength < 2 || P.done) return;
  const i16 = new Int16Array(buf.byteLength % 2 ? buf.slice(0, -1) : buf), f = new Float32Array(i16.length);
  for (let i = 0; i < i16.length; i++) f[i] = i16[i] / 32768;
  const ab = ctx.createBuffer(1, f.length, 24000); ab.copyToChannel(f, 0);   // resampled to the device rate on playback
  const src = ctx.createBufferSource(); src.buffer = ab; src.connect(ctx.destination);
  const t = Math.max(ctx.currentTime + 0.03, P.nextT); src.start(t); P.nextT = t + ab.duration;
  P.sources.push(src);
  src.onended = () => { P.sources = P.sources.filter((x) => x !== src); if (!P.sources.length && !P.ending) status(P.muted ? "Muted" : "Listening…"); };
  status("Arjun is speaking…");
}
function flushAudio() { P.sources.forEach((s) => { try { s.stop(); } catch {} }); P.sources = []; P.nextT = 0; }

function toggleMute() {
  P.muted = !P.muted;
  $("#mute").classList.toggle("on", P.muted); $("#mute-label").textContent = P.muted ? "Unmute" : "Mute";
  status(P.muted ? "Muted: Arjun cannot hear you" : "Listening…");
}

async function hangUp() {
  P.ending = true;
  try { if (P.ws?.readyState === 1) P.ws.send(JSON.stringify({ type: "hangup" })); } catch {}
  const id = P.ring?.call_id;
  teardown();
  await sleep(900);                                  // the server saves the call; show how it ended
  try { if (id) P.state = await (await fetch(`/api/calls/${id}`, { cache: "no-store" })).json(); } catch {}
  finish();
}

function teardown() {
  P.done = true;
  clearInterval(P.timer); P.timer = null;
  try { P.ws?.close(); } catch {}
  flushAudio();
  try { P.stream?.getTracks().forEach((t) => t.stop()); } catch {}
  try { P.src?.disconnect(); P.node?.disconnect(); P.sink?.disconnect(); } catch {}
  Object.assign(P, { ws: null, stream: null, src: null, node: null, sink: null });
}

const OUTCOME = { order_placed: "Order placed", callback_scheduled: "Callback scheduled", escalated: "Passed to the sales team",
                  do_not_call: "Will not be called again", wrong_person: "Wrong number", no_order: "No order this time" };
function finish(note) {
  if (P.ws || P.stream) teardown();
  P.ending = true;
  const secs = P.t0 ? (Date.now() - P.t0) / 1000 : 0;
  const s = P.state || {};
  const value = s.order && s.order.order_value_inr;
  $("#ended-time").textContent = secs ? mmss(secs) : "";
  $("#ended-outcome").textContent = (OUTCOME[s.outcome] || (s.outcome ? s.outcome.replace(/_/g, " ") : "")) +
    (s.outcome === "order_placed" && value ? ` · ₹${Number(value).toLocaleString("en-IN")}` : "");
  $("#ended-note").textContent = note || "";
  show("ended");
  P.ring = null; P.t0 = 0; P.busy = false;
  setTimeout(() => { if (!P.ring && !P.ws) show("idle"); }, 7000);
}

async function fail(msg) {
  const id = P.ring?.call_id;
  teardown();
  if (id) try { await fetch(`/api/phone/${id}/failed`, { method: "POST" }); } catch {}
  P.state = null;
  finish(`Could not connect: ${msg}`);
  $("#ended-note").classList.add("err");
  setTimeout(() => $("#ended-note").classList.remove("err"), 7000);
}

$("#arm-btn").onclick = arm;
$("#answer").onclick = answer;
$("#decline").onclick = decline;
$("#mute").onclick = toggleMute;
$("#end").onclick = hangUp;
