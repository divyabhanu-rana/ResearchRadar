import { getDashboard, startRun } from "./api.js";
import { text, showToast } from "./utils.js";

const el = (tag, value, cls) => text(tag, value, cls);
function sectionHead(number, title, linkLabel, page) {
  const head = el("div", "", "section-head");
  const label = el("div", "", "section-heading");
  label.append(el("span", number, "section-number"), el("span", title)); head.append(label);
  if (linkLabel) { const link = el("a", linkLabel, "text-link"); link.href = `#${page}`; link.dataset.page = page; head.append(link); }
  return head;
}

export async function renderDashboard(root) {
  const data = await getDashboard();
  const page = el("div", "", "page-wrap");
  const hero = el("section", "", "hero-grid");
  const lead = el("div");
  const eyebrow = el("div", "", "eyebrow"); eyebrow.append(el("span", "01", "section-number"), el("span", "RESEARCH, IN MOTION"), el("span", "", "eyebrow-rule"));
  lead.append(eyebrow, el("h1", "Research, without the noise.", "hero-title")); lead.querySelector("h1").replaceChildren("Research, without the noise".split("without the noise")[0], el("em", "without the noise."));
  lead.append(el("p", "A focused view of what your research agent is finding, filtering, and connecting. Clear signals, with the evidence close at hand.", "hero-copy"));
  const actions = el("div", "", "hero-actions");
  const start = el("button", "", "button button-primary"); start.type = "button"; start.append(el("span", "Start a demo run"), el("span", "↗", "button-arrow"));
  start.addEventListener("click", async () => { const result = await startRun(); showToast("Demo interaction", result.message); });
  const monitor = el("a", "View agent monitor ↗", "button"); monitor.href = "#monitor"; monitor.dataset.page = "monitor";
  actions.append(start, monitor); lead.append(actions);
  const aside = el("aside", "", "hero-aside"); aside.append(el("div", "ACTIVE RESEARCH THREAD", "data-label"), el("div", data.topic.name, "topic-name"));
  const topicDetail = el("div", "", "topic-detail"); topicDetail.append(el("span", "", "tiny-dot"), el("span", data.topic.focus)); aside.append(topicDetail);
  hero.append(lead, aside); page.append(hero);

  page.append(sectionHead("02", "A quick read on the work", null, null));
  const metrics = el("section", "", "metrics-section");
  const grid = el("div", "", "metrics-grid");
  [["PAPERS DISCOVERED", data.metrics.discovered, "+18 this week"], ["RELEVANT SIGNALS", data.metrics.relevant, "26.5% of library"], ["BRIEFINGS READY", data.metrics.briefings, "2 this month"], ["AGENT RUNS", data.metrics.runs, "Last run · 09:42"]].forEach((item, i) => {
    const card = el("article", "", "metric"); const label = el("div", "", "metric-label"); label.append(el("span", item[0]), el("span", `0${i + 1}`, "metric-index"));
    card.append(label, el("div", String(item[1]).padStart(2, "0"), "metric-value"), el("div", item[2], "metric-note")); grid.append(card);
  }); metrics.append(grid); page.append(metrics);

  const body = el("section", "", "overview-grid"); const papers = el("div");
  papers.append(sectionHead("03", "Fresh on the radar", "Explore library ↗", "library")); const list = el("div", "", "paper-list");
  data.papers.forEach((paper, i) => {
    const row = el("article", "", "paper-row"); row.append(el("div", String(i + 1).padStart(2, "0"), "paper-no"));
    const details = el("div"); details.append(el("div", paper.title, "paper-title"), el("div", paper.authors, "paper-authors"), el("div", `${paper.venue}  /  ${paper.source}`, "paper-meta")); row.append(details);
    const score = el("div", "", "relevance"); score.append(el("strong", paper.score), el("span", "SIGNAL")); row.append(score); list.append(row);
  }); papers.append(list); body.append(papers);

  const right = el("div", "", "right-column"); const agent = el("section", "", "agent-panel");
  const agentTop = el("div", "", "agent-top"); const status = el("div", "", "agent-status"); status.append(el("span", "", "pulse-dot"), el("span", "Agent standing by")); agentTop.append(status, el("span", "IDLE", "agent-state"));
  agent.append(agentTop, el("p", "No live run is active. The figures on this page are sample data for the UI preview.", "agent-description"));
  const progress = el("div", "", "agent-progress"); progress.append(el("span", "")); agent.append(progress);
  const foot = el("div", "", "agent-foot"); foot.append(el("span", "LAST DEMO SNAPSHOT"), el("span", "09:42 UTC")); agent.append(foot); right.append(agent);
  const activity = el("section"); activity.append(sectionHead("04", "Recent activity", "Open monitor ↗", "monitor")); const activityList = el("div", "", "activity-list");
  data.activity.forEach(item => { const row = el("div", "", "activity-item"); row.append(el("span", "", "activity-marker")); const content = el("div", "", "activity-text"); content.append(el("span", item.text), document.createTextNode(` ${item.detail}`)); row.append(content, el("span", item.time, "activity-time")); activityList.append(row); });
  activity.append(activityList); right.append(activity); body.append(right); page.append(body);

  const signal = el("section", "", "signal-section");
  const next = el("div", "", "signal-block"); const nextText = el("div"); nextText.append(el("div", "Next scheduled scan", "signal-title"), el("div", "Schedule is illustrative in mock mode", "signal-subtitle")); next.append(nextText, el("span", "NOT CONNECTED", "signal-value"));
  const trend = el("div", "", "signal-block"); const trendText = el("div"); trendText.append(el("div", "Research pulse", "signal-title"), el("div", "Weekly discovery volume · sample", "signal-subtitle")); trend.append(trendText);
  const bars = el("div", "", "sparkline"); [7,12,9,17,11,21,15,24,18,14,22,26,19,27].forEach((height,i)=>{const bar=el("i");bar.style.height=`${height}px`;bar.setAttribute("aria-hidden","true");bars.append(bar)}); trend.append(bars); signal.append(next, trend); page.append(signal);
  root.replaceChildren(page);
}
