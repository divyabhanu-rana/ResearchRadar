import { getPapers, getPaper } from "./api.js";
import { text } from "./utils.js";

const el = (tag, value, cls) => text(tag, value, cls);
function paperDetail(paper, dialog) {
  dialog.replaceChildren();
  const close = el("button", "Close", "button dialog-close"); close.type = "button"; close.addEventListener("click", () => dialog.close());
  const content = el("div", "", "dialog-content");
  content.append(el("div", "PAPER RECORD · MOCK DATA", "eyebrow"), el("h2", paper.title, "dialog-title"), el("p", paper.authors, "dialog-meta"), el("p", `${paper.venue} · ${paper.year} · ${paper.source}`, "dialog-meta"));
  const score = el("div", "", "detail-score"); score.append(el("strong", `${paper.score}%`), el("span", "ILLUSTRATIVE RELEVANCE SIGNAL")); content.append(score);
  content.append(el("h3", "Abstract preview", "detail-heading"), el("p", paper.abstract, "detail-copy"), el("h3", "Evidence preview", "detail-heading"), el("blockquote", paper.evidence, "evidence-quote"));
  const tags = el("div", "", "tag-list"); paper.tags.forEach(tag => tags.append(el("span", tag, "tag"))); content.append(tags);
  const note = el("p", "This is fabricated sample content for the UI. It has not been retrieved, verified, or reviewed as research.", "notice-copy"); content.append(note);
  dialog.append(close, content);
}
export async function renderLibrary(root) {
  const papers = await getPapers();
  const page = el("div", "", "page-wrap screen-page");
  const intro = el("header", "", "screen-intro"); intro.append(el("div", "03 / FOLLOW THE EVIDENCE", "eyebrow"), el("h1", "A library with a point of view.", "screen-title"), el("p", "Search and sort the sample paper records, then open a record to inspect its mock evidence and relevance signal.", "screen-copy"));
  const tools = el("section", "", "library-tools");
  const searchLabel = el("label", "Search records", "control-label"); searchLabel.htmlFor = "paper-search";
  const search = el("input", "", "control-input"); search.id = "paper-search"; search.type = "search"; search.placeholder = "Title, author, topic…"; search.autocomplete = "off";
  const statusLabel = el("label", "Signal", "control-label"); statusLabel.htmlFor = "paper-filter";
  const filter = el("select", "", "control-input"); filter.id = "paper-filter"; [["all", "All records"], ["Relevant", "Relevant"], ["Review", "Needs review"], ["Low signal", "Low signal"]].forEach(([v, label]) => { const option = el("option", label); option.value = v; filter.append(option); });
  const sortLabel = el("label", "Sort", "control-label"); sortLabel.htmlFor = "paper-sort";
  const sort = el("select", "", "control-input"); sort.id = "paper-sort"; [["score", "Relevance · high to low"], ["year", "Year · newest first"], ["title", "Title · A to Z"]].forEach(([v, label]) => { const option = el("option", label); option.value = v; sort.append(option); });
  const searchField = el("div", "", "control-field search-field"); searchField.append(searchLabel, search); const filterField = el("div", "", "control-field"); filterField.append(statusLabel, filter); const sortField = el("div", "", "control-field"); sortField.append(sortLabel, sort); tools.append(searchField, filterField, sortField);
  const count = el("div", "", "result-count"); const rows = el("div", "", "library-list");
  const dialog = el("dialog", "", "paper-dialog"); dialog.setAttribute("aria-label", "Paper details"); dialog.addEventListener("click", event => { if (event.target === dialog) dialog.close(); });
  const renderRows = () => {
    const term = search.value.trim().toLowerCase();
    const filtered = papers.filter(paper => (filter.value === "all" || paper.status === filter.value) && `${paper.title} ${paper.authors} ${paper.tags.join(" ")}`.toLowerCase().includes(term));
    filtered.sort((a, b) => sort.value === "year" ? b.year - a.year : sort.value === "title" ? a.title.localeCompare(b.title) : b.score - a.score);
    count.textContent = `${String(filtered.length).padStart(2, "0")} SAMPLE RECORD${filtered.length === 1 ? "" : "S"}`;
    rows.replaceChildren();
    if (!filtered.length) { const empty = el("div", "", "empty-state"); empty.append(el("div", "NO MATCHES", "data-label"), el("p", "Try a different search or signal filter.")); rows.append(empty); return; }
    filtered.forEach((paper, index) => {
      const button = el("button", "", "library-row"); button.type = "button"; button.setAttribute("aria-label", `Open sample record: ${paper.title}`);
      const number = el("span", String(index + 1).padStart(2, "0"), "paper-no");
      const detail = el("span", "", "library-row-main"); detail.append(el("strong", paper.title, "paper-title"), el("span", `${paper.authors} · ${paper.venue} · ${paper.year}`, "paper-authors"));
      const score = el("span", "", "library-score"); score.append(el("strong", `${paper.score}`, "score-value"), el("span", "SIGNAL", "score-caption"));
      const badge = el("span", paper.status, `status-badge status-${paper.status.toLowerCase().replaceAll(" ", "-")}`); button.append(number, detail, score, badge, el("span", "↗", "row-arrow"));
      button.addEventListener("click", async () => { const record = await getPaper(paper.id); if (record) { paperDetail(record, dialog); dialog.showModal(); } }); rows.append(button);
    });
  };
  [search, filter, sort].forEach(control => control.addEventListener("input", renderRows));
  const note = el("p", "All titles, scores, abstracts, and evidence shown here are sample UI data and must not be cited.", "notice-copy");
  page.append(intro, tools, count, rows, note, dialog); root.replaceChildren(page); renderRows();
}
