import { getBriefings, getBriefing, getPaper } from "./api.js";
import { text } from "./utils.js";

const el = (tag, value, cls) => text(tag, value, cls);
export async function renderBriefings(root) {
  const briefings = await getBriefings();
  const page = el("div", "", "page-wrap screen-page briefing-screen");
  const intro = el("header", "", "screen-intro"); intro.append(el("div", "04 / SYNTHESIZE WITH SOURCES", "eyebrow"), el("h1", "Briefings, built around evidence.", "screen-title"), el("p", "A structured reading view for findings, tensions, open questions, and their cited records. This content is illustrative.", "screen-copy"));
  const layout = el("section", "", "briefing-layout");
  const list = el("nav", "", "briefing-list"); list.setAttribute("aria-label", "Briefing list"); list.append(el("div", "SAMPLE BRIEFINGS", "data-label"));
  const article = el("article", "", "briefing-article");
  const renderDetail = async id => {
    const briefing = await getBriefing(id); if (!briefing) return;
    article.replaceChildren();
    const top = el("div", "", "briefing-article-top"); top.append(el("div", `${briefing.date} · ${briefing.papers} SAMPLE RECORDS`, "data-label"));
    const print = el("button", "Print briefing", "button print-button"); print.type = "button"; print.addEventListener("click", () => window.print()); top.append(print);
    article.append(top, el("h2", briefing.title, "briefing-title"), el("span", "ILLUSTRATIVE SYNTHESIS", "status-badge"), el("p", briefing.summary, "briefing-summary"));
    const contents = el("div", "", "briefing-sections");
    briefing.sections.forEach((section, index) => { const block = el("section", "", "briefing-section"); block.append(el("div", `0${index + 1}`, "section-number"), el("h3", section.heading), el("p", section.text)); contents.append(block); }); article.append(contents);
    const citations = el("section", "", "citation-section"); citations.append(el("h3", "Records referenced", "detail-heading"));
    for (const citationId of briefing.citations) {
      const paper = await getPaper(citationId); if (!paper) continue;
      const citation = el("div", "", "citation-row"); citation.append(el("span", paper.source, "citation-id"), el("span", paper.title, "citation-title"), el("span", "SAMPLE", "status-badge")); citations.append(citation);
    }
    article.append(citations, el("p", "This briefing is fabricated example content. Its claims and citations are not verified research.", "notice-copy"));
    list.querySelectorAll(".briefing-choice").forEach(item => { const selected = item.dataset.id === id; item.classList.toggle("active", selected); if (selected) item.setAttribute("aria-current", "page"); else item.removeAttribute("aria-current"); });
  };
  briefings.forEach((briefing, index) => { const choice = el("button", "", "briefing-choice"); choice.type = "button"; choice.dataset.id = briefing.id; choice.append(el("span", `0${index + 1} / ${briefing.date}`, "data-label"), el("strong", briefing.title), el("span", `${briefing.papers} sample records · ${briefing.status}`, "briefing-choice-meta")); choice.addEventListener("click", () => renderDetail(briefing.id)); list.append(choice); });
  layout.append(list, article); page.append(intro, layout); root.replaceChildren(page);
  if (briefings.length) await renderDetail(briefings[0].id);
}
