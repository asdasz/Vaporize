// Card renderers: mini unit (tier table), market card, hand card.
import { t } from "../i18n.js";
import { icon } from "../icons.js";
import { cardName, esc, rulesText, seatColor } from "./util.js";
import { cardArt } from "./art.js";
import { classTheme } from "./classboard.js";

// Class of every seat (set on each render), so a unit card can take its owner's hero colour.
let seatClasses = [];
export function setSeatClasses(view) {
  seatClasses = view.players.map((p) => p.class_id);
}

// Unit stats can be value expressions before the unit enters, e.g. {invoke: 1} → "INV+1",
// {invoke: -1} with min_health 1 → "INV−1 (min 1)", {max: [{invoke: -1}, 1]} → "INV−1 (min 1)".
function formatValue(v) {
  if (typeof v === "number") return String(v);
  if (!v || typeof v !== "object") return String(v ?? 0);
  if ("invoke" in v) {
    if (!v.invoke) return t("ui.card.invoke_stat0");
    return v.invoke > 0 ? t("ui.card.invoke_stat", { n: v.invoke }) : t("ui.card.invoke_stat_minus", { n: -v.invoke });
  }
  for (const [kind, key] of [["max", "ui.card.min_stat"], ["min", "ui.card.max_stat"]]) {
    if (Array.isArray(v[kind])) {
      const literals = v[kind].filter((x) => typeof x === "number");
      const rest = v[kind].filter((x) => typeof x !== "number");
      if (literals.length && rest.length === 1) {
        const bound = kind === "max" ? Math.max(...literals) : Math.min(...literals);
        return `${formatValue(rest[0])} ${t(key, { n: bound })}`;
      }
    }
  }
  if (Array.isArray(v.sum)) return v.sum.map(formatValue).join(" + ");
  return "?";
}

export function statText(value, minHealth = null) {
  const text = formatValue(value);
  return minHealth && typeof value === "object" ? `${text} ${t("ui.card.min_stat", { n: minHealth })}` : text;
}

// Element icons, each in a circle of its element colour (white icon), sized by the surrounding font size.
export function elementIcons(elements) {
  return `<span class="els">${elements.map((e) => `<span class="el-dot" style="--el:var(--el-${e})">${icon(e, t(`ui.elements.${e}`))}</span>`).join("")}</span>`;
}

function statusBadges(status = {}) {
  const items = Object.entries(status).filter(([, n]) => n > 0);
  if (!items.length) return "";
  return `<div class="statuses">${items.map(([k, n]) => `<span title="${t(`ui.status.${k}`)}">${icon(k)}${n}</span>`).join("")}</div>`;
}

function tooltip(card) {
  return esc(`${cardName(card.id)} · ${t(`ui.card.types.${card.type}`)}`);
}

// Name, type and full rules text as plain text (title attribute).
export function fullTooltip(card) {
  const text = rulesText(card.id).replace(/<br>/g, "&#10;").replace(/<[^>]+>/g, "");
  return `${tooltip(card)}${text ? `&#10;${text}` : ""}`;
}

// opts.target: valid target of the pending prompt (clickable, red tint); opts.assigned: split damage so far;
// opts.develop: {cost, to} when the viewer can develop this unit right now (green button)
// opts.canAttack: own unit with legal attacks (green, click to select); opts.selected: chosen attacker (blue);
// opts.attackTarget: enemy the selected attacker can hit (red, click to attack)
// opts.developResource: {cost, to, resource} when it can also be developed paying the class resource (145);
// opts.bank: {put, take, resource} for your units that keep resource (143): shows a button opening the bank panel
export function miniUnit(
  card,
  { target = false, assigned = 0, develop = null, developResource = null, bank = null, canAttack = false, selected = false, attackTarget = false } = {},
) {
  const classes = [
    "unit", card.tapped ? "tapped" : "", target || attackTarget ? "target" : "",
    develop || developResource || canAttack || (bank && (bank.put || bank.take)) ? "can-develop" : "",
    selected ? "selected" : "",
  ].join(" ");
  let action = `data-uid="${card.uid}"`;
  if (target) action = `data-action="target" data-uid="${card.uid}"`;
  else if (attackTarget) action = `data-action="attack-target" data-uid="${card.uid}"`;
  else if (canAttack) action = `data-action="select-attacker" data-uid="${card.uid}"`;
  let badge = assigned ? `<span class="assigned">−${assigned}</span>` : "";
  const devButtons = [];
  if (develop && !target) {
    const hint = t("ui.tiers.develop_hint", { tier: develop.to, cost: develop.cost });
    devButtons.push(`<button class="dev-btn" data-action="develop" data-uid="${card.uid}" title="${hint}">${icon("arrowUp")}${t("ui.tiers.develop_button", { tier: develop.to, cost: develop.cost })}</button>`);
  }
  if (developResource && !target) {
    const params = { tier: developResource.to, cost: developResource.cost, resource_name: t(`ui.resources.${developResource.resource}`) };
    devButtons.push(`<button class="dev-btn gold" data-action="develop-resource" data-uid="${card.uid}" title="${t("ui.tiers.develop_hint_resource", params)}">${icon("arrowUp")}${t("ui.tiers.develop_button_resource", params)}</button>`);
  }
  if (devButtons.length) badge += `<span class="dev-btns">${devButtons.join("")}</span>`;
  if (card.stored || bank) {
    const resource = bank?.resource || "gold";
    const title = t("ui.card.stored", { amount: card.stored || 0, resource_name: t(`ui.resources.${resource}`) });
    badge += bank && !target
      ? `<button class="stored-badge" data-action="bank-open" data-uid="${card.uid}" title="${title}">${icon("coin")}${card.stored || 0}</button>`
      : `<span class="stored-badge" title="${title}">${icon("coin")}${card.stored}</span>`;
  }
  return `
    <div class="${classes}" style="border-color:${seatColor(card.owner)}" ${action}>
      ${statusBadges(card.status)}${badge}
      <div class="name">${elementIcons(card.elements)}<span>${esc(cardName(card.id))}</span></div>
      <div class="ability">${rulesText(card.id)}</div>
      <div class="stats">
        <span title="${t("ui.card.attack")}">${icon("attack")}${statText(card.attack)}</span>
        <span title="${t("ui.card.health")}">${icon("health")}${statText(card.hp)}</span>
      </div>
    </div>`;
}

export const emptySlot = (label = "") => `<div class="slot">${esc(label)}</div>`;

// Full market card (name, type, price, whole rules text) for the vertical market columns.
// opts.buy: {market, slot} when the viewer can buy this card now (click to buy);
// opts.altBuy: {market, slot, vp} when it can be bought by losing VP instead
export function marketCard(entry, { affordable = null, showModifier = false, ownerSeat = null, buy = null, altBuy = null, slot = null } = {}) {
  if (!entry) return `<div class="mcard empty">${t("ui.market.empty")}</div>`;
  const { card, price, modifier } = entry;
  const priceClass = affordable === true ? "ok" : "";
  const dim = affordable === false ? "dim" : "";
  const border = ownerSeat !== null ? `style="border-left:3px solid ${seatColor(ownerSeat)}"` : "";
  // Printed cost stays on the badge; the modifier (shared slot, Robot heat) is shown next to it, e.g. "5 (−1)".
  // Affordability (green badge) uses the real price.
  const mod = (showModifier || modifier) && modifier ? `<span class="mod">(${modifier > 0 ? `+${modifier}` : `−${-modifier}`})</span>` : "";
  const stats =
    card.type === "unit"
      ? `<span class="mstats">${icon("attack")}${statText(card.attack)} ${icon("health")}${statText(card.health, card.min_health)}</span>`
      : "";
  return `
    <div class="mcard ${dim} ${buy ? "buyable" : ""}" data-mcard="${card.uid}" ${slot !== null ? `data-slot="${slot}"` : ""} ${border} title="${buy ? t("ui.market.buy_hint", { price }) : ""}"
      ${buy ? `data-action="buy" data-market="${buy.market}" data-slot="${buy.slot}"` : ""}>
      <div class="mhead">${elementIcons(card.elements)}<span class="mname">${esc(cardName(card.id))}</span>
        <span class="price ${priceClass}">${card.cost}${mod}</span></div>
      <div class="mtype">${t(`ui.card.types.${card.type}`)}${stats}</div>
      <div class="mtext">${rulesText(card.id)}</div>
      ${altBuy ? `<button class="alt-buy" data-action="buy-vp" data-market="${altBuy.market}" data-slot="${altBuy.slot}" title="${t("ui.market.buy_vp_hint", { vp: altBuy.vp })}">${t("ui.market.buy_vp", { vp: altBuy.vp })}</button>` : ""}
    </div>`;
}

// A card played this turn, laid out left to right next to its owner's deck: the whole card (name, type,
// rules text, stats). "md": your own row; "sm": the other players' rows (a little smaller). Hover for full text.
export function playedCard(card, size = "md") {
  const stats =
    card.type === "unit"
      ? `<span class="pstats"><span>${icon("attack")}${statText(card.attack)}</span><span>${icon("health")}${statText(card.health, card.min_health)}</span></span>`
      : "";
  return `
    <div class="pcard ${size}" data-played="${card.uid}">
      <span class="phead">${elementIcons(card.elements)}<span class="pcost">${card.cost}</span></span>
      <span class="pname">${esc(cardName(card.id))}</span>
      <span class="ptype">${t(`ui.card.types.${card.type}`)}</span>
      <span class="ptext">${rulesText(card.id)}</span>
      ${stats}
    </div>`;
}

// opts.choose: clickable in a prompt; opts.still: display only (no drag, no click), e.g. in the removal overlay;
// opts.canSwap: show the element-swap button; opts.swap: {from, to} chosen for this card (shown on the card)
export function handCard(card, { playable = false, blocked = false, choose = false, still = false, canSwap = false, swap = null, locked = false } = {}) {
  if (swap) card = { ...card, elements: card.elements.map((e) => (e === swap.from ? swap.to : e)) };
  const classes = ["hcard", card.type === "unit" ? "ucard" : "", playable ? "playable" : "", blocked ? "blocked" : "", choose ? "choosable" : "", locked ? "locked" : ""].join(" ");
  let attrs = `draggable="true" data-hand-uid="${card.uid}" data-playable="${playable ? 1 : 0}"`;
  if (choose) attrs = `data-action="choose-card" data-uid="${card.uid}"`;
  else if (still) attrs = "";
  const swapButton = canSwap
    ? `<button class="swap-btn ${swap ? "on" : ""}" data-action="swap-open" data-uid="${card.uid}" draggable="false" title="${t("ui.swap.button")}">⇄</button>`
    : "";
  if (card.type === "unit") return unitCard(card, classes, attrs, swap, swapButton, locked);
  return `
    <div class="${classes}" ${attrs} data-card="${card.uid}">
      <div class="top">
        <span class="${swap ? "swapped" : ""}">${elementIcons(card.elements)}</span>
        ${swapButton}
        <span class="cost">${card.cost}</span>
      </div>
      <div class="name">${esc(cardName(card.id))}</div>
      <div class="type">${t(`ui.card.types.${card.type}`)}</div>
      <div class="text">${locked ? `<span class="locked-note">${t("ui.card.locked")}</span>` : ""}${rulesText(card.id)}</div>
      ${card.number ? `<div class="num">No. ${String(card.number).padStart(3, "0")}</div>` : ""}
    </div>`;
}

// Unit cards, "stained glass" style: the owner's hero colour as background (the card's own class before it has an
// owner), name and cost on top, the art in an arch with the elements down its left side, the rules text, the deck it
// comes from on a ribbon, attack and HP in the bottom corners. Sizes are in em, so the zoomed card is the same card.
// Round attack / HP badge. Invoke-based stats ("INV+3", "INV−1 (min 1)") stack as "INV" over "+3"; the whole
// text stays in the tooltip.
function statBadge(cls, label, text) {
  const m = /^INV(\S*)/.exec(text);
  const body = m ? `<small>INV</small><span>${esc(m[1])}</span>` : esc(text);
  return `<span class="${cls} ${m ? "inv" : ""}" title="${esc(`${label}: ${text}`)}">${body}</span>`;
}

function unitCard(card, classes, attrs, swap, swapButton, locked) {
  const owned = card.owner !== null && card.owner !== undefined && card.owner >= 0 ? seatClasses[card.owner] : null;
  const frameClass = card.card_class && card.card_class !== "shared" ? card.card_class : owned;
  const deck = t(`ui.card.decks.${card.source}`, { class_name: card.card_class ? t(`classes.${card.card_class}.name`) : "" });
  // In the hand the ribbon is short (class emblem + "Market" / "Starter" / "Shared"); the zoomed card spells it out.
  const deckShort = `${icon(classTheme(card.card_class).emblem)}${t(`ui.card.decks_short.${card.source}`)}`;

  const els = card.elements.map((e) => `<span class="u-el ${swap ? "swapped" : ""}" style="--el:var(--el-${e})">${icon(e, t(`ui.elements.${e}`))}</span>`).join("");
  return `
    <div class="${classes}" ${attrs} data-card="${card.uid}" style="--frame:${classTheme(frameClass).bg}">
      <div class="u-head"><span class="u-name">${esc(cardName(card.id))}</span><span class="cost">${card.cost}</span></div>
      <div class="u-pic"><div class="u-els ${card.elements.length > 3 ? "many" : ""}">${els}</div><div class="u-art">${cardArt(card.elements)}</div>${swapButton}</div>
      <div class="text">${locked ? `<span class="locked-note">${t("ui.card.locked")}</span>` : ""}${rulesText(card.id)}</div>
      <div class="u-foot">
        ${statBadge("u-atk", t("ui.card.attack"), statText(card.attack))}
        <span class="u-deck" title="${esc(deck)}"><span class="short">${deckShort}</span><span class="full">${esc(deck)}</span></span>
        ${statBadge("u-hp", t("ui.card.health"), statText(card.health, card.min_health))}
      </div>
    </div>`;
}

export const hiddenCard = () => `<div class="hcard hidden"></div>`;
