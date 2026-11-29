import { getPapers, getPaper } from "./api.js";
import { text, showToast } from "./utils.js";
import {evidence,sourceLink,pct} from "./ui.js";
function view(p){return {...p,authors:p.authors.join(", "),venue:p.source,year:p.published_at?new Date(p.published_at).getFullYear():null,score:p.relevance_score==null?null:Math.round(p.relevance_score*100),status:p.full_text_status==="available"?"Full text":"Abstract",tags:[p.full_text_status,p.mode]};}

const el = (tag, value, cls) => text(tag, value, cls);
const metadata = paper => [paper.authors || 'Authors not listed', paper.source === 'arxiv' ? 'arXiv' : paper.source, Number.isFinite(paper.year) ? String(paper.year) : 'Date not supplied'].filter(Boolean).join(' · ');
function paperDetail(paper, dialog) {
  dialog.replaceChildren();
  const close = el("button", "Close", "button dialog-close"); close.type = "button"; close.addEventListener("click", () => dialog.close());
  const content = el("div", "", "dialog-content");
  content.append(el("div", "PAPER RECORD", "eyebrow"), el("h2", paper.title, "dialog-title"), el("p", metadata(paper), "dialog-meta"));
  const score = el("div", "", "detail-score"); score.append(el("strong", paper.score==null?"—":`${paper.score}%`), el("span", "RELEVANCE SIGNAL")); content.append(score);
  content.append(el("h3", "Abstract preview", "detail-heading"), el("p", paper.abstract, "detail-copy"), el("h3", "Evidence preview", "detail-heading"), sourceLink(paper.source_url,"Open source ↗"));
  for(const e of paper.evidence)content.append(evidence(e,false));
  const tags = el("div", "", "tag-list"); paper.tags.forEach(tag => tags.append(el("span", tag, "tag"))); content.append(tags);
  const note = el("p", "Quotation verification establishes source fidelity, not scientific truth. Fixture records are synthetic. Original PDFs are not retained for local download.", "notice-copy"); content.append(note);
  dialog.append(close, content);
}
export async function renderLibrary(root) {
  const papers = (await getPapers()).map(view);
  const page = el("div", "", "page-wrap screen-page");
  const intro = el("header", "", "screen-intro"); intro.append(el("div", "03 / FOLLOW THE EVIDENCE", "eyebrow"), el("h1", "A library with a point of view.", "screen-title"), el("p", "Search and sort published paper records, then inspect their evidence and relevance signal.", "screen-copy"));
  const tools = el("section", "", "library-tools");
  const searchLabel = el("label", "Search records", "control-label"); searchLabel.htmlFor = "paper-search";
  const search = el("input", "", "control-input"); search.id = "paper-search"; search.type = "search"; search.placeholder = "Title, author, topic…"; search.autocomplete = "off";
  const statusLabel = el("label", "Signal", "control-label"); statusLabel.htmlFor = "paper-filter";
  const filter = el("select", "", "control-input"); filter.id = "paper-filter"; [["all", "All records"], ["Full text", "Full text"], ["Abstract", "Abstract"]].forEach(([v, label]) => { const option = el("option", label); option.value = v; filter.append(option); });
  const sortLabel = el("label", "Sort", "control-label"); sortLabel.htmlFor = "paper-sort";
  const sort = el("select", "", "control-input"); sort.id = "paper-sort"; [["score", "Relevance · high to low"], ["year", "Year · newest first"], ["title", "Title · A to Z"]].forEach(([v, label]) => { const option = el("option", label); option.value = v; sort.append(option); });
  const searchField = el("div", "", "control-field search-field"); searchField.append(searchLabel, search); const filterField = el("div", "", "control-field"); filterField.append(statusLabel, filter); const sortField = el("div", "", "control-field"); sortField.append(sortLabel, sort); tools.append(searchField, filterField, sortField);
  const count = el("div", "", "result-count"); const rows = el("div", "", "library-list");
  const dialog = el("dialog", "", "paper-dialog"); dialog.setAttribute("aria-label", "Paper details"); dialog.addEventListener("click", event => { if (event.target === dialog) dialog.close(); });
  const renderRows = () => {
    const term = search.value.trim().toLowerCase();
    const filtered = papers.filter(paper => (filter.value === "all" || paper.status === filter.value) && `${paper.title} ${paper.authors} ${paper.abstract || ""} ${paper.tags.join(" ")}`.toLowerCase().includes(term));
    filtered.sort((a, b) => sort.value === "year" ? ((b.year ?? -1) - (a.year ?? -1)) : sort.value === "title" ? a.title.localeCompare(b.title) : b.score - a.score);
    count.textContent = `${String(filtered.length).padStart(2, "0")} PUBLISHED RECORD${filtered.length === 1 ? "" : "S"}`;
    rows.replaceChildren();
    if (!filtered.length) { const empty = el("div", "", "empty-state"); empty.append(el("div", "NO MATCHES", "data-label"), el("p", "Try a different search or signal filter.")); rows.append(empty); return; }
    filtered.forEach((paper, index) => {
      const button = el("button", "", "library-row"); button.type = "button"; button.setAttribute("aria-label", `Open paper: ${paper.title}`);
      const number = el("span", String(index + 1).padStart(2, "0"), "paper-no");
      const detail = el("span", "", "library-row-main"); detail.append(el("strong", paper.title, "paper-title"), el("span", metadata(paper), "paper-authors"));
      const score = el("span", "", "library-score"); score.append(el("strong", paper.score==null?"—":`${paper.score}`, "score-value"), el("span", "SIGNAL", "score-caption"));
      const badge = el("span", paper.status, `status-badge status-${paper.status.toLowerCase().replaceAll(" ", "-")}`); button.append(number, detail, score, badge, el("span", "↗", "row-arrow"));
      button.addEventListener("click", async () => { try { const record = await getPaper(paper.id); if (record) { paperDetail(view(record), dialog); if (!dialog.open) dialog.showModal(); } } catch(e) { showToast("Paper unavailable",e.message); } }); rows.append(button);
    });
  };
  [search, filter, sort].forEach(control => control.addEventListener("input", renderRows));
  const note = el("p", "Records are returned by the backend. Fixture records are synthetic; live citations are source-linked and require expert review.", "notice-copy");
  page.append(intro, tools, count, rows, note, dialog); root.replaceChildren(page); renderRows();
}
