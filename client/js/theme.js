// Light / dark mode. The choice is remembered in this browser (default: the system setting). Switch it with the
// button in the top bar (game) or the round button bottom right (start screen and lobby).
import { t } from "./i18n.js";
import { icon } from "./icons.js";

const KEY = "vaporize.theme";

export const currentTheme = () => document.documentElement.dataset.theme || "light";

// Icon + label of the switch: it shows the mode you'd switch to.
export const themeButtonInner = () =>
  currentTheme() === "dark" ? `${icon("sun")}${t("ui.app.light_mode")}` : `${icon("shadow")}${t("ui.app.dark_mode")}`;

function apply(theme) {
  document.documentElement.dataset.theme = theme;
  for (const el of document.querySelectorAll("[data-theme-toggle]")) el.innerHTML = themeButtonInner();
}

export function toggleTheme() {
  const next = currentTheme() === "dark" ? "light" : "dark";
  try {
    localStorage.setItem(KEY, next);
  } catch {
    /* storage unavailable */
  }
  apply(next);
}

export function initTheme() {
  let saved = null;
  try {
    saved = localStorage.getItem(KEY);
  } catch {
    /* storage unavailable */
  }
  apply(saved || (window.matchMedia?.("(prefers-color-scheme: dark)").matches ? "dark" : "light"));
  document.getElementById("theme-toggle").onclick = toggleTheme;
}
