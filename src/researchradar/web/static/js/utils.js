export function text(tag, value, className) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  node.textContent = String(value ?? "");
  return node;
}

export function showToast(message, detail = "") {
  const region = document.querySelector("#toast-region");
  const toast = text("div", "", "toast");
  toast.append(text("div", message));
  if (detail) toast.append(text("small", detail));
  region.append(toast);
  window.setTimeout(() => toast.remove(), 3600);
}
