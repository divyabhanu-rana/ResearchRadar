import { getSafety } from "./api.js";
import { text } from "./utils.js";

const el = (tag, value, cls) => text(tag, value, cls);
export async function renderSafety(root) {
  const data = await getSafety(); const page = el("div", "", "page-wrap screen-page");
  const intro = el("header", "", "screen-intro"); intro.append(el("div", "05 / UNDERSTAND THE BOUNDARIES", "eyebrow"), el("h1", "Trust needs visible controls.", "screen-title"), el("p", "A clear view of what is enforced, what is planned, and what the interface can only demonstrate.", "screen-copy"));
  const alert = el("section", "", "safety-alert"); alert.append(el("span", "!", "safety-alert-mark")); const alertText = el("div"); alertText.append(el("strong", "Backend safety is not connected", "safety-alert-title"), el("p", "This UI cannot enforce source restrictions, budgets, or agent cancellation. The statuses below are illustrative and are not proof of a running safety system.")); alert.append(alertText);
  const head = el("div", "", "section-head"); head.append(el("div", "Control surface", "section-heading"), el("span", data.mode.toUpperCase(), "data-label"));
  const controls = el("div", "", "safety-grid"); data.checks.forEach((item, index) => { const card = el("article", "", "safety-card"); card.append(el("span", `0${index + 1}`, "section-number"), el("h2", item.name), el("span", item.state, "status-badge status-planned")); controls.append(card); });
  const logHead = el("div", "", "section-head"); logHead.append(el("div", "Audit preview", "section-heading"), el("span", "SAMPLE EVENTS", "data-label"));
  const log = el("div", "", "audit-list"); data.audit.forEach(item => { const row = el("div", "", "audit-row"); row.append(el("time", item.time, "activity-time"), el("strong", item.event), el("span", item.detail)); log.append(row); });
  page.append(intro, alert, head, controls, logHead, log, el("p", "Audit entries are local demonstration content. No user activity is being recorded by a backend.", "notice-copy")); root.replaceChildren(page);
}
