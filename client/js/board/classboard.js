// Character board overlay, laid out like the printed boards ("Character boards design"): emblem + name +
// primary elements, then passives / prepare / invoke on the left; resource track, units, VP track and removal
// cost track on the right. Opened by clicking a class name. Texts come from the locale (classes.json); numbers
// from the view (player.board, tier_rules, resource, vp).
import { raw, t } from "../i18n.js";
import { icon } from "../icons.js";
import { esc, resourceName } from "./util.js";

// Look per class (presentation only); unknown classes get the default.
const THEMES = {
  mage: { bg: "#23264f", emblem: "sparkle" },
  monarch: { bg: "#561b27", emblem: "crown" },
  robot: { bg: "#25272e", emblem: "robot" },
  highroller: { bg: "#173a2c", emblem: "dice" },
  default: { bg: "#2d2f36", emblem: "diamond" },
};
const ELEMENT_COLOURS = { fire: "#d9532c", water: "#2f6fb3", wind: "#3f9c7a", lightning: "#c99a12", shadow: "#5b4a8a" };
// Start / end of turn labels in the current language (keywords.sot / keywords.eot names).
const isPill = (text) => [t("keywords.sot.name"), t("keywords.eot.name")].some((k) => k.toLowerCase() === text.toLowerCase());

// **Start of turn** / **End of turn** become black pills (as printed); other **bold** stays bold.
const rich = (text) =>
  esc(text || "").replace(/\*\*(.+?)\*\*/g, (_, inner) =>
    isPill(inner) ? `<span class="cb-pill">${inner}</span>` : `<b>${inner}</b>`,
  );

const cell = (value, cls = "") => `<div class="cb-cell ${cls}">${value}</div>`;

// A die face 1-6 drawn with pips (no font needed).
const PIPS = { 1: [[2, 2]], 2: [[1, 1], [3, 3]], 3: [[1, 1], [2, 2], [3, 3]], 4: [[1, 1], [3, 1], [1, 3], [3, 3]],
  5: [[1, 1], [3, 1], [2, 2], [1, 3], [3, 3]], 6: [[1, 1], [3, 1], [1, 2], [3, 2], [1, 3], [3, 3]] };
export function dieFace(n, cls = "") {
  const dots = (PIPS[n] || []).map(([x, y]) => `<circle cx="${x * 6}" cy="${y * 6}" r="1.9"/>`).join("");
  return `<svg class="die ${cls}" viewBox="0 0 24 24" aria-label="${n}"><rect x="1" y="1" width="22" height="22" rx="4"/>${dots}</svg>`;
}

function resourcePanel(p) {
  const res = p.resource;
  const board = p.board;
  const top = res.max ?? res.limit ?? Math.max(res.value, 7);
  const name = esc(t(`ui.resource_titles.${res.key}`)); // heading form (e.g. Polish nominative)
  const mark = (v) => (v === res.value ? "here" : "");
  let body;
  let note;
  if (board.dice_chart) {
    // Highroller: the six faces with their value, VP on 1 / 6, the die left on your last result; rerolls below.
    const faces = board.dice_chart.map((v, i) => {
      const face = i + 1;
      const vp = board.dice_vp?.[String(face)];
      const vpTag = vp ? `<span class="cb-band ${vp > 0 ? "cool" : "hot"}">${icon("star")}${t("ui.board.vp_amount", { n: vp > 0 ? `+${vp}` : `−${-vp}` })}</span>` : "";
      return `<div class="cb-heat-col">${dieFace(face, p.last_roll === face ? "here" : "")}<small class="cb-inv">${icon("diamond")}${v}</small>${vpTag}</div>`;
    }).join("");
    const rerolls = [];
    for (let v = 0; v <= top; v += 1) rerolls.push(cell(v, mark(v)));
    body = `
      <div class="cb-heat cb-dice" style="--n:6">${faces}</div>
      <div class="cb-panel-head cb-sub-head"><h4>${t("ui.board.rerolls")}</h4><span>${t("ui.board.kept_between_rounds")}</span></div>
      <div class="cb-cells">${rerolls.join("")}</div>`;
    note = t("ui.board.leave_last_roll");
  } else if (board.invoke_chart) {
    // Robot: heat cells shading from cool to hot, the invoke value under each cell, price bands below, and the
    // "above 7 → back to 0" arrow.
    const cells = [];
    for (let v = 0; v <= top; v += 1) {
      cells.push(`<div class="cb-heat-col">${cell(v, `heat ${mark(v)}`)}<small class="cb-inv">${icon("diamond")}${board.invoke_chart[Math.min(v, board.invoke_chart.length - 1)]}</small></div>`);
    }
    const bands = (board.price_bands || []).map((b) => {
      const from = b.min ?? 0;
      const to = b.max ?? top;
      const label = t(b.amount < 0 ? "ui.board.cards_cheaper" : "ui.board.cards_dearer", { n: Math.abs(b.amount) });
      return `<span class="cb-band ${b.amount < 0 ? "cool" : "hot"}" style="grid-column:${from + 1} / ${to + 2}">${label}</span>`;
    }).join("");
    body = `
      ${board.overflow === "reset" ? `<div class="cb-wrap-arrow" style="--n:${top + 1}"><span>${t("ui.board.wraps", { n: top })}</span></div>` : ""}
      <div class="cb-heat" style="--n:${top + 1}">${cells.join("")}</div>
      <div class="cb-bands" style="--n:${top + 1}">${bands}</div>`;
    note = t("ui.board.start_at", { n: board.resource_start });
  } else if (board.tax_per) {
    // Monarch: groups of `per` cells, each labelled with the tax you pay at that amount.
    const groups = [];
    for (let start = 0; start <= top; start += board.tax_per) {
      const tax = start / board.tax_per;
      const cells = [];
      for (let v = start; v < start + board.tax_per && v <= top; v += 1) cells.push(cell(v, mark(v)));
      groups.push(`<div class="cb-group"><div class="cb-cells">${cells.join("")}</div>
        <small>${tax ? t("ui.board.tax_label", { n: tax }) : t("ui.board.no_tax_label")}</small></div>`);
    }
    body = `<div class="cb-groups">${groups.join("")}</div>`;
    note = t("ui.board.tax_header", { resource_name: name });
  } else {
    // A limit (Mage): cells above it are hatched ("card effects only").
    const below = [];
    const above = [];
    for (let v = 0; v <= top; v += 1) {
      const over = res.limit !== null && res.limit !== undefined && v > res.limit;
      (over ? above : below).push(cell(v, `${over ? "over" : ""} ${mark(v)}`));
    }
    body = `<div class="cb-track-row">
        <div><div class="cb-cells">${below.join("")}</div><small>${t("ui.board.limit_label")}</small></div>
        ${above.length ? `<span class="cb-divider"></span><div><div class="cb-cells">${above.join("")}</div><small>${t("ui.board.above_label")}</small></div>` : ""}
      </div>`;
    note = res.limit !== null && res.limit !== undefined ? t("ui.board.limit_header", { resource_name: name, n: res.limit }) : "";
  }
  return `
    <section class="cb-panel">
      <div class="cb-panel-head"><h4>${icon(board.dice_chart ? "dice" : board.tax_per ? "coins" : board.invoke_chart ? "thermometer" : "cube")} ${board.dice_chart ? t("ui.board.dice") : name}</h4><span>${note}</span></div>
      ${body}
    </section>`;
}

function unitsPanel(p, players) {
  const rows = [1, 2, 3, 4]
    .map((tier) => {
      const r = p.tier_rules[String(tier)] || {};
      const spots =
        tier === 4 ? t("ui.board.players_minus_one", { n: players - 1 }) : t(r.spots === 1 ? "ui.board.spot_one" : "ui.board.spots", { n: r.spots });
      const how =
        tier === 1
          ? t("ui.board.enters")
          : `${t(tier === 4 ? "ui.board.develop_shared" : "ui.board.develop_here")} <span class="cb-coin">${r.develop_cost}</span>`;
      const vp = r.vp ? `${icon("star")} ${t("ui.board.vp_amount", { n: `+${r.vp}` })}` : t("ui.board.no_vp");
      return `<tr><th>${t("ui.board.tier", { n: tier })}</th><td><b>${spots}</b></td><td>${how}</td><td class="cb-vp">${vp}</td></tr>`;
    })
    .join("");
  return `
    <section class="cb-panel">
      <div class="cb-panel-head"><h4>${icon("shieldOutline")} ${t("ui.board.units")}</h4><span>${t("ui.board.vp_header")}</span></div>
      <table class="cb-units">${rows}</table>
    </section>`;
}

function vpTrack(p) {
  const vp = Math.max(0, p.vp);
  const tens = Math.min(30, Math.floor(vp / 10) * 10);
  const ones = vp >= 30 ? null : vp % 10;
  const tensCells = [0, 10, 20, 30].map((n) =>
    cell(n === 30 ? `30<small>${t("ui.board.goal")}</small>` : n, `${n === 30 ? "goal" : ""} ${n === tens ? "here" : ""}`),
  );
  const onesCells = Array.from({ length: 10 }, (_, n) => cell(n, n === ones ? "here" : ""));
  return `
    <section class="cb-strip">
      <h5>${icon("star")} ${t("ui.board.vp")} <span>${t("ui.board.vp_now", { n: p.vp })}</span></h5>
      <div class="cb-cells">${tensCells.join("")}</div>
      <div class="cb-cells">${onesCells.join("")}</div>
    </section>`;
}

function removalTrack(p) {
  const { removal_costs: costs, removal_index: used } = p.board;
  const cells = costs.map((cost, i) => cell(cost, `small ${i < used ? "used" : ""} ${i === used ? "here" : ""}`)).join("");
  return `
    <section class="cb-strip">
      <h5><span class="cb-coin dot"></span> ${t("ui.board.removal")} <span>${t("ui.board.removal_header")}</span></h5>
      <div class="cb-cells">${cells}</div>
    </section>`;
}

export function classBoardOverlay(view, store) {
  if (store.boardSeat === null || store.boardSeat === undefined) return "";
  const p = view.players[store.boardSeat];
  if (!p || !p.board) return "";
  const cls = p.class_id;
  const theme = THEMES[cls] || THEMES.default;
  const passives = raw(`classes.${cls}.passives`) || [];
  const elements = p.board.primary_elements
    .map((e) => `<span class="cb-element"><span class="cb-el-icon" style="background:${ELEMENT_COLOURS[e] || "#666"}">${icon(e)}</span>${t(`ui.elements.${e}`)}</span>`)
    .join("");
  return `
    <div class="remove-overlay" data-action="close-board-backdrop">
      <div class="cb" data-stop style="--cb-bg:${theme.bg}">
        <button class="cb-close" data-action="close-board" title="${t("ui.seat.close")}">${icon("cancel")}</button>
        <div class="cb-left">
          <header class="cb-head">
            <div class="cb-emblem">${icon(theme.emblem)}</div>
            <div>
              <h2>${t(`classes.${cls}.name`)}</h2>
              <div class="cb-sub">${esc(p.name)}</div>
              <div class="cb-label">${t("ui.board.primary")}</div>
              <div class="cb-elements">${elements}</div>
            </div>
          </header>
          <section class="cb-panel cb-rules">
            <h3>${t("ui.board.passives")}</h3>
            <ul>${passives.map((x) => `<li>${rich(x)}</li>`).join("")}</ul>
            <h3>${t("ui.board.prepare")}</h3>
            <p>${rich(raw(`classes.${cls}.prepare`))}</p>
            <h3>${icon("diamond")} ${t("ui.board.invoke")}</h3>
            <p>${rich(raw(`classes.${cls}.invoke`))}</p>
          </section>
        </div>
        <div class="cb-right">
          ${resourcePanel(p)}
          ${unitsPanel(p, view.players.length)}
          <div class="cb-spacer"></div>
          ${vpTrack(p)}
          ${removalTrack(p)}
        </div>
      </div>
    </div>`;
}

// Highroller strip note: the die on your last result (its value) and "next result ±N" (310).
function diceNote(p, board) {
  const parts = [];
  if (p.last_roll) parts.push(`${t("ui.board.last_roll")} ${dieFace(p.last_roll, "mini")} (${icon("diamond")}${board.dice_chart[p.last_roll - 1]})`);
  if (board.adjust_next_roll) parts.push(t("ui.board.adjust_next", { n: board.adjust_next_roll }));
  return parts.length ? `· ${parts.join(" · ")}` : "";
}

// Robot strip note: the invoke value right now, the current price change and "heat locked" (238).
function robotNote(p, board) {
  const heat = p.resource.value;
  const parts = [t("ui.board.strip_invoke", { n: board.invoke_chart[Math.min(heat, board.invoke_chart.length - 1)] })];
  const value = board.price_as ?? heat;
  const change = (board.price_bands || []).reduce((sum, b) => sum + ((b.min ?? value) <= value && value <= (b.max ?? value) ? b.amount : 0), 0);
  if (change) parts.push(t(change < 0 ? "ui.board.cards_cheaper" : "ui.board.cards_dearer", { n: Math.abs(change) }));
  if (board.resource_locked) parts.push(t("ui.board.locked"));
  return `· ${parts.join(" · ")}`;
}

// Your own board as a strip in the bottom panel (replaces the plain stats row): emblem + name + VP, the resource
// track, inf, the removal-cost track and the elements played this turn. Click the emblem / name for the full board.
const ELEMENT_ORDER = ["fire", "water", "wind", "lightning", "shadow"];

// The class colour behind your player mat (panel: board strip + actions + hand).
export const classTheme = (classId) => THEMES[classId] || THEMES.default;

export function boardStrip(view, p) {
  const theme = THEMES[p.class_id] || THEMES.default;
  const res = p.resource;
  const board = p.board;
  const top = res.max ?? res.limit ?? Math.max(res.value, 7);
  const name = esc(t(`ui.resource_titles.${res.key}`)); // heading form (e.g. Polish nominative)
  const cells = [];
  for (let v = 0; v <= top; v += 1) {
    const over = res.limit !== null && res.limit !== undefined && v > res.limit && !board.tax_per;
    // Equal spacing; tax groups (Monarch) are told apart by alternating shades.
    const band = board.tax_per && Math.floor(v / board.tax_per) % 2 ? "band" : "";
    const heat = board.invoke_chart ? `heat h${v}` : "";
    cells.push(cell(v, `mini ${over ? "over" : ""} ${v === res.value ? "here" : ""} ${band} ${heat}`));
  }
  const resNote = board.dice_chart ? diceNote(p, board) : board.invoke_chart ? robotNote(p, board) : board.tax_per
    ? t("ui.board.strip_tax", { n: p.tax ?? 0, resource_name: name })
    : res.limit !== null && res.limit !== undefined ? t("ui.board.strip_limit", { n: res.limit }) : "";
  const { removal_costs: costs, removal_index: used } = board;
  const removal = costs.map((c, i) => cell(c, `mini ${i < used ? "used" : ""} ${i === used ? "here" : ""}`)).join("");
  const els = ELEMENT_ORDER.map(
    (e) => `<span class="cbs-el ${p.played_elements[e] ? "has" : ""}" title="${t(`ui.elements.${e}`)}">${icon(e)}${p.played_elements[e]}</span>`,
  ).join("");
  const devInf = (p.develop_inf ? `<small class="dev-inf" title="${t("ui.panel.develop_inf_hint")}">${t("ui.panel.develop_inf", { amount: p.develop_inf })}</small>` : "")
    + (p.buy_inf ? `<small class="dev-inf" title="${t("ui.panel.buy_inf_hint")}">${t("ui.panel.buy_inf", { amount: p.buy_inf })}</small>` : "");
  const removed = p.removed_count
    ? `<button class="mini-link removed-btn" data-action="view-pile" data-seat="${p.seat}" data-which="removed" title="${t("ui.seat.removed_hint", { count: p.removed_count })}">${icon("trash")}${p.removed_count}</button>`
    : "";
  return `
    <div class="cbs" style="--cb-bg:${theme.bg}">
      <button class="cbs-id" data-action="class-board" data-seat="${p.seat}" title="${t("ui.board.open_hint")}">
        <span class="cb-emblem small">${icon(theme.emblem)}</span>
        <span><b class="cbs-class">${t(`classes.${p.class_id}.name`)}</b><span class="cbs-name">${esc(p.name)}</span>
          <span class="cbs-vp">${icon("star")}${t("ui.board.vp_amount", { n: p.vp })}</span></span>
      </button>
      <div class="cb-panel cbs-box cbs-inf"><h6>${t("ui.panel.inf")}</h6><div class="cbs-big">${p.inf}</div>${devInf}</div>
      <div class="cb-panel cbs-box cbs-res"><h6>${icon(board.dice_chart ? "dice" : board.tax_per ? "coins" : board.invoke_chart ? "thermometer" : "cube")} ${name} <span>${resNote}</span></h6>
        <div class="cb-cells row" style="--n:${cells.length}">${cells.join("")}</div></div>
      <div class="cb-panel cbs-box cbs-rem"><h6>${t("ui.board.removal")} <span>${t("ui.board.strip_removal", { n: p.removal_cost ?? "–" })}</span> ${removed}</h6>
        <div class="cb-cells row" style="--n:${costs.length}">${removal}</div></div>
      <div class="cb-panel cbs-box cbs-elsbox"><h6>${t("ui.panel.played_elements")}</h6><div class="cbs-els">${els}</div></div>
    </div>`;
}
