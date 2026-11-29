import { getSettings, saveSettings } from "./api.js";
import { text, showToast } from "./utils.js";

const el = (tag, value, cls) => text(tag, value, cls);
function field(labelText, id, control) { const wrap = el("div", "", "form-field"); const label = el("label", labelText, "control-label"); label.htmlFor = id; control.id = id; wrap.append(label, control); return wrap; }
export async function renderSettings(root) {
  const current = await getSettings(); const page = el("div", "", "page-wrap screen-page");
  const intro = el("header", "", "screen-intro"); intro.append(el("div", "06 / SHAPE THE RESEARCH", "eyebrow"), el("h1", "Set the question.", "screen-title"), el("p", "Adjust a local preview of the research configuration. Saving stores these values in this browser only; no backend settings are changed.", "screen-copy"));
  const form = el("form", "", "settings-form");
  const topic = el("input", "", "control-input"); topic.type = "text"; topic.value = current.topic; topic.required = true; topic.maxLength = 140;
  const keywords = el("textarea", "", "control-input"); keywords.value = current.keywords; keywords.rows = 3; keywords.maxLength = 500;
  const threshold = el("input", "", "control-input range-input"); threshold.type = "range"; threshold.min = "0"; threshold.max = "100"; threshold.step = "5"; threshold.value = String(current.threshold);
  const thresholdReadout = el("output", `${current.threshold}%`, "range-value"); thresholdReadout.htmlFor = "relevance-threshold"; threshold.addEventListener("input", () => { thresholdReadout.value = `${threshold.value}%`; thresholdReadout.textContent = `${threshold.value}%`; });
  const thresholdField = field("Minimum relevance signal", "relevance-threshold", threshold); thresholdField.append(thresholdReadout);
  const interval = el("select", "", "control-input"); [["daily", "Daily"], ["weekly", "Weekly"], ["manual", "Manual only"]].forEach(([value, name]) => { const option = el("option", name); option.value = value; interval.append(option); }); interval.value = current.interval;
  const sourceGroup = el("fieldset", "", "source-fieldset"); sourceGroup.append(el("legend", "Preferred source types", "control-label"));
  [["arxiv", "arXiv"], ["semantic-scholar", "Semantic Scholar"]].forEach(([value, label]) => { const wrapper = el("label", "", "check-option"); const input = el("input"); input.type = "checkbox"; input.name = "source"; input.value = value; input.checked = current.sources.includes(value); wrapper.append(input, el("span", label)); sourceGroup.append(wrapper); });
  form.append(field("Research topic", "research-topic", topic), field("Keywords · comma separated", "research-keywords", keywords), thresholdField, field("Monitoring cadence", "monitoring-cadence", interval), sourceGroup);
  const footer = el("div", "", "form-actions"); const save = el("button", "Save local preview", "button button-primary"); save.type = "submit"; footer.append(save, el("span", "BROWSER ONLY · MOCK SETTINGS", "data-label")); form.append(footer);
  const notice = el("div", "These preferences are not sent to a server. Live configuration requires an agreed backend settings endpoint.", "notice-copy");
  form.addEventListener("submit", async event => { event.preventDefault(); const selectedSources = [...form.querySelectorAll('input[name="source"]:checked')].map(input => input.value); const result = await saveSettings({ topic: topic.value.trim(), keywords: keywords.value.trim(), threshold: Number(threshold.value), interval: interval.value, sources: selectedSources }); showToast("Saved in this browser", `${result.settings.topic} · mock settings only`); });
  page.append(intro, form, notice); root.replaceChildren(page);
}
