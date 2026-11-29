import { getMonitor, startRun, stopRun } from "./api.js";
import { text, showToast } from "./utils.js";

const el = (tag, value, cls) => text(tag, value, cls);
export async function renderMonitor(root) {
  const data = await getMonitor();
  const page = el("div", "", "page-wrap screen-page");
  const intro = el("header", "", "screen-intro");
  intro.append(el("div", "02 / OBSERVE THE PROCESS", "eyebrow"), el("h1", "The work, in the open.", "screen-title"), el("p", "A transparent view of run activity, tool steps, and decisions. The timeline below is sample activity for this mock interface.", "screen-copy"));
  const summary = el("div", "", "monitor-summary");
  const summaryTop = el("div", "", "monitor-summary-top");
  const state = el("span", "IDLE · MOCK", "state-chip"); state.id = "monitor-state";
  const controls = el("div", "", "button-row");
  const start = el("button", "Start simulated run", "button button-primary"); start.type = "button";
  const stop = el("button", "Pause simulation", "button"); stop.type = "button"; stop.disabled = true;
  controls.append(start, stop); summaryTop.append(el("span", "AGENT STATUS", "data-label"), state, controls); summary.append(summaryTop);
  const callout = el("p", "Starting this demo adds local sample events only. It does not contact a source or start a backend agent.", "notice-copy"); summary.append(callout);
  const head = el("div", "", "section-head"); head.append(el("div", "Run timeline", "section-heading"), el("span", "LATEST FIRST · ILLUSTRATIVE", "data-label"));
  const timeline = el("ol", "", "timeline"); timeline.id = "run-timeline";
  const addEvent = (event, prepend = false) => {
    const row = el("li", "", `timeline-item timeline-${event.kind}`);
    const time = el("time", event.time, "timeline-time"); const marker = el("span", "", "timeline-marker");
    const body = el("div", "", "timeline-body"); body.append(el("h2", event.title), el("p", event.detail)); row.append(time, marker, body);
    prepend ? timeline.prepend(row) : timeline.append(row);
  };
  data.events.forEach(event => addEvent(event));
  let active = false;
  const pendingTimers = new Set();
  start.addEventListener("click", async () => {
    if (active) return;
    const result = await startRun(); active = true; stop.disabled = false; start.disabled = true;
    state.textContent = "RUNNING · SIMULATED"; state.classList.add("state-active");
    addEvent({ time: new Date().toLocaleTimeString([], { hour12: false }), kind: "run", title: "Simulation started", detail: result.message }, true);
    showToast("Mock run started", "Local demonstration only; no backend agent is running.");
    const steps = [
      { kind: "source", title: "Checking sample source list", detail: "Showing a simulated source event; no network request was made." },
      { kind: "analysis", title: "Reviewing illustrative records", detail: "Sample relevance steps were added for the interface demo." },
      { kind: "complete", title: "Simulation complete", detail: "The mock run finished locally. No papers were retrieved." }
    ];
    steps.forEach((step, index) => { const timer = window.setTimeout(() => {
      pendingTimers.delete(timer);
      if (!active) return;
      addEvent({ ...step, time: new Date().toLocaleTimeString([], { hour12: false }) }, true);
      if (index === steps.length - 1 && active) { active = false; state.textContent = "IDLE · MOCK"; state.classList.remove("state-active"); stop.disabled = true; start.disabled = false; }
    }, (index + 1) * 1500); pendingTimers.add(timer); });
  });
  stop.addEventListener("click", async () => {
    const result = await stopRun(); active = false; state.textContent = "PAUSED · MOCK"; state.classList.remove("state-active"); stop.disabled = true; start.disabled = false;
    pendingTimers.forEach(timer => window.clearTimeout(timer)); pendingTimers.clear();
    addEvent({ time: new Date().toLocaleTimeString([], { hour12: false }), kind: "warning", title: "Simulation paused", detail: result.message }, true);
    showToast("Mock simulation paused", "This does not control a backend agent.");
  });
  page.append(intro, summary, head, timeline); root.replaceChildren(page);
}
