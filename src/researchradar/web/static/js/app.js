import { isMockMode } from "./api.js";
import { renderDashboard } from "./dashboard.js";
import { renderMonitor } from "./monitor.js";
import { renderLibrary } from "./library.js";
import { renderBriefings } from "./briefings.js";
import { renderSafety } from "./safety.js";
import { renderSettings } from "./settings.js";
import { text } from "./utils.js";

const content = document.querySelector("#page-content");
const renderers = { overview: renderDashboard, monitor: renderMonitor, library: renderLibrary, briefings: renderBriefings, safety: renderSafety, settings: renderSettings };
let navigationToken = 0;

async function navigate(name, updateHistory = true) {
  if (!renderers[name]) name = "overview";
  const token = ++navigationToken;
  document.querySelectorAll(".nav-link").forEach(link => {
    const active = link.dataset.page === name;
    link.classList.toggle("active", active);
    if (active) link.setAttribute("aria-current", "page"); else link.removeAttribute("aria-current");
  });
  document.querySelector("#breadcrumb-page").textContent = name.toUpperCase();
  document.title = `ResearchRadar — ${name[0].toUpperCase()}${name.slice(1)}`;
  if (updateHistory && location.hash !== `#${name}`) history.pushState({ page: name }, "", `#${name}`);
  content.setAttribute("aria-busy", "true");
  const loading = text("div", "", "screen-loading");
  loading.append(text("span", `LOADING ${name.toUpperCase()}`, "data-label"), text("span", "Preparing this view…"));
  content.replaceChildren(loading);
  try {
    await renderers[name](content);
  } catch {
    const error = text("section", "", "empty-state error-state");
    error.append(text("div", "SCREEN UNAVAILABLE", "data-label"), text("h1", "This view could not load."), text("p", "The interface could not prepare this screen. Retry by choosing it again from navigation."));
    content.replaceChildren(error);
  } finally {
    if (token === navigationToken) { content.removeAttribute("aria-busy"); content.focus({ preventScroll: true }); }
  }
}

document.addEventListener("click", event => {
  const link = event.target.closest("[data-page]");
  if (!link) return;
  event.preventDefault(); navigate(link.dataset.page);
});
window.addEventListener("popstate", () => navigate(location.hash.slice(1) || "overview", false));
if (!isMockMode()) {
  const indicator = document.querySelector("#mode-indicator");
  indicator.replaceChildren(text("span", "LIVE MODE"));
}
navigate(location.hash.slice(1) || "overview", false);
