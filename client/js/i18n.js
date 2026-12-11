// Translation lookup. Keys are "<namespace>.<path>", e.g. "ui.panel.end_turn", "cards.MAG-S001.name".
const NAMESPACES = ["ui", "cards", "classes", "keywords", "log", "error", "prompt"];
const FALLBACK_LANG = "en";

let dict = {};
let fallback = {};

async function fetchLocale(lang) {
  const out = {};
  await Promise.all(
    NAMESPACES.map(async (ns) => {
      const res = await fetch(`/locales/${lang}/${ns}.json`, { cache: "no-cache" }); // always revalidate: card data changes often
      out[ns] = res.ok ? await res.json() : {};
    }),
  );
  return out;
}

let current = FALLBACK_LANG;
let available = [{ code: FALLBACK_LANG, name: "English" }];
const LANG_KEY = "vaporize.lang";

export async function loadLocale(lang = FALLBACK_LANG) {
  fallback = await fetchLocale(FALLBACK_LANG);
  dict = lang === FALLBACK_LANG ? fallback : await fetchLocale(lang);
  current = lang;
  document.documentElement.lang = lang;
}

// Languages = the folders in data/locales (GET /api/languages). The choice is kept in this browser; the default
// is the browser's language when the game has it, else English.
export async function initLanguage() {
  try {
    const res = await fetch("/api/languages", { cache: "no-cache" });
    if (res.ok) available = (await res.json()).languages;
  } catch {
    /* offline: English only */
  }
  const codes = available.map((l) => l.code);
  let saved = null;
  try {
    saved = localStorage.getItem(LANG_KEY);
  } catch {
    /* storage unavailable */
  }
  const browser = (navigator.languages || [navigator.language || ""]).map((l) => l.slice(0, 2).toLowerCase());
  const lang = codes.includes(saved) ? saved : browser.find((l) => codes.includes(l)) || FALLBACK_LANG;
  await loadLocale(lang);
  document.addEventListener("change", (event) => {
    if (event.target.matches?.("[data-lang-select]")) setLanguage(event.target.value);
  });
  for (const el of document.querySelectorAll("[data-lang-select]")) el.outerHTML = languagePicker();
}

export const currentLanguage = () => current;

// A select with every language (in its own name). Changing it reloads the page in that language; the game, the
// room and your seat are kept (URL + browser storage).
export function languagePicker() {
  if (available.length < 2) return "";
  const options = available
    .map((l) => `<option value="${l.code}" ${l.code === current ? "selected" : ""}>${l.name}</option>`)
    .join("");
  return `<select class="lang-select" data-lang-select title="${t("ui.language.label")}" aria-label="${t("ui.language.label")}">${options}</select>`;
}

export function setLanguage(lang) {
  try {
    localStorage.setItem(LANG_KEY, lang);
  } catch {
    /* storage unavailable */
  }
  location.reload();
}

function lookup(obj, key) {
  return key.split(".").reduce((node, part) => (node && typeof node === "object" ? node[part] : undefined), obj);
}

export function raw(key) {
  const value = lookup(dict, key);
  return value !== undefined ? value : lookup(fallback, key);
}

export function t(key, params = {}) {
  const value = raw(key);
  if (typeof value !== "string") return key;
  return value.replace(/\{(\w+)\}/g, (match, name) => (name in params ? String(params[name]) : match));
}
