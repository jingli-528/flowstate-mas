// FlowState Tier 2 point-in-time replay review. Renders only what /api/tier2 returns
// for the chosen option and as-of time; no scenario logic and no future data here.
"use strict";

const $ = (id) => document.getElementById(id);
const START_MIN = 9 * 60;
const STATE = {  // label (never colour alone) and pill style per state
  unknown: ["Unknown: not yet confirmed", "unknown"], confirmed: ["Confirmed", "bad"],
  pending: ["Pending", "info"], done: ["Done", "ok"], met: ["Met", "ok"], short: ["Short", "bad"],
  none: ["None: nothing moves", "stale"], missed: ["Pickup window missed", "bad"],
  no_notice: ["No supplier notice yet", "unknown"],
  loading: ["Loading…", "unknown"], unavailable: ["Not available: view did not load", "unknown"],
};
const PILLS = ["impact-state", "c-local-state", "c-donor-state", "s-received-state", "s-available-state"];
const PANELS = ["impact-kv", "c-local", "c-donor", "plan-kv", "s-received", "s-available", "timeline"];
let reqSeq = 0;

const hhmm = (m) => `${String(Math.floor(m / 60)).padStart(2, "0")}:${String(m % 60).padStart(2, "0")}`;
const asOf = () => hhmm(START_MIN + Number($("as-of").value));

function el(tag, txt) {
  const n = document.createElement(tag);
  if (txt !== undefined) n.textContent = String(txt);
  return n;
}

function pill(id, state) {
  const [label, kind] = STATE[state] || [String(state), "unknown"];
  const p = $(id);
  p.textContent = label;
  p.className = `pill pill-${kind}`;
}

function kv(id, pairs) {
  const dl = $(id);
  dl.replaceChildren();
  for (const [k, v] of pairs) {
    if (v === undefined || v === null) continue;
    const d = el("div");
    d.append(el("dt", k), el("dd", v));
    dl.append(d);
  }
}

// Drop every fact of the previous view at once, so a view for one time is never
// shown while another time loads or after its load failed. Sections, headings and
// pill elements stay in place (each pill keeps a text label) for assistive tech.
function clearProjection(t, state) {
  $("as-of-big").textContent = t;
  for (const id of PILLS) pill(id, state);
  for (const id of PANELS) $(id).replaceChildren();
}

function render(v) {
  $("as-of-big").textContent = v.as_of;
  const imp = v.impact;
  const noticeSeen = v.events.some((e) => e.type === "tier2_hold_notice");
  pill("impact-state", imp.state === "unknown" && !noticeSeen ? "no_notice" : imp.state);
  kv("impact-kv", imp.state === "unknown"
    ? [["Status", noticeSeen
        ? "Tier 2 hold seen; no Tier 1 confirmation linking it to a local lot yet"
        : "No Tier 2 supplier notice ingested yet"]]
    : [["Shortage", imp.shortage], ["Held qty", imp.held_qty], ["Inbound lot", imp.inbound_lot], ["ASN", imp.asn],
       ["Shipment", imp.shipment], ["Need by", imp.need_by], ["Derivation", imp.derivation],
       ["Evidence seqs", (imp.evidence_seqs || []).join(", ")], ["Confirmed at", imp.at]]);

  for (const side of ["local", "donor"]) {
    const c = v.commitments[side];
    pill(`c-${side}-state`, c.state);
    kv(`c-${side}`, [["Site", c.site], ["Shipment", c.shipment], ["Demand", c.demand], ["Commitment", c.commitment],
                     ["Need by", c.need_by], ["Short", c.short], ["Available", c.available],
                     ["Transferred", c.transferred], ["Remaining", c.remaining], ["Note", c.note]]);
  }
  const plan = v.plan || {};
  const win = plan.pickup_window;
  kv("plan-kv", [["Approval deadline", plan.approval_deadline],
                 ["Pickup window", win ? `${win.opens}–${win.closes}` : undefined],
                 ["Cost status", v.outcome && v.outcome.cost_state === "pending"
                   ? "Pending: not charged until pickup is observed" : undefined],
                 ["Cost (USD, synthetic)", v.outcome ? v.outcome.cost_usd : undefined],
                 ["Cost basis", v.outcome ? v.outcome.cost_note : undefined]]);

  for (const st of ["received", "available"]) {
    const s = v.stages[st];
    pill(`s-${st}-state`, s.state);
    kv(`s-${st}`, [["At", s.at], ["Qty", s.qty]]);
  }

  const tb = $("timeline");
  tb.replaceChildren();
  for (const e of v.events) {
    const tr = el("tr");
    const pre = el("pre", JSON.stringify(e.payload, null, 1));
    const td = el("td");
    td.append(pre);
    tr.append(el("td", e.seq), el("td", e.t), el("td", e.ingest_t), el("td", e.type), el("td", e.source), td);
    tb.append(tr);
  }
}

async function load() {
  const seq = ++reqSeq;
  const t = asOf();
  $("as-of-out").textContent = t;
  $("as-of").setAttribute("aria-valuetext", t);
  const q = new URLSearchParams({ option: $("option").value, as_of: t });
  $("msg").textContent = "";
  clearProjection(t, "loading");
  $("main").setAttribute("aria-busy", "true");
  $("load").textContent = `Loading view as of ${t}…`;
  $("load").className = "pill pill-unknown";
  try {
    const r = await fetch(`/api/tier2?${q}`, { headers: { Accept: "application/json" } });
    const body = await r.json();
    if (seq !== reqSeq) return;  // a newer request superseded this one
    if (!r.ok) throw new Error(body.error || `HTTP ${r.status}`);
    render(body);
    $("load").textContent = `Replay view as of ${t}`;
    $("load").className = "pill pill-info";
  } catch (err) {
    if (seq !== reqSeq) return;  // a stale failure never touches a newer view
    clearProjection(t, "unavailable");
    $("msg").textContent = `Could not load view: ${err.message}`;
    $("load").textContent = "Error";
    $("load").className = "pill pill-bad";
  }
  $("main").setAttribute("aria-busy", "false");
}

function step(d) {
  const r = $("as-of");
  r.value = String(Math.min(Number(r.max), Math.max(Number(r.min), Number(r.value) + d)));
  load();
}

$("option").addEventListener("change", load);
$("as-of").addEventListener("input", load);
$("prev").addEventListener("click", () => step(-1));
$("next").addEventListener("click", () => step(1));
$("jump").addEventListener("change", (ev) => {
  const v = ev.target.value;
  if (!v) return;
  const [h, m] = v.split(":").map(Number);
  $("as-of").value = String(h * 60 + m - START_MIN);
  ev.target.value = "";
  load();
});
load();
