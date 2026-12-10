// Point at a card with the mouse (or hold it with a finger on touch screens) to see it big in the middle of the
// screen with its whole text. Works for hand, market, played and table cards, piles and prompt choices.
// Also marks card texts that don't fit with "…" (markClipped).
import { handCard } from "./card.js";
import { boardUnits } from "./util.js";

const HOVER_MS = 350; // mouse: show after pointing at a card this long (instantly when moving between cards)
const HOLD_MS = 450; // touch: long press
const MOVE_TOLERANCE = 6; // px; moving more (e.g. starting a drag) cancels the hold
const CARD_SELECTOR = "[data-card], [data-mcard], [data-played], .place[data-uid]";

let timer = null;
let hoverEl = null; // the card under the mouse
let start = null;
let overlay = null;
let swallowClick = false;
let bound = false;

// Every card the viewer can see, by uid.
function findCard(view, uid) {
  if (!view || !uid) return null;
  const pools = [];
  for (const p of view.players) {
    pools.push(p.hand || [], p.in_play, p.discard, p.removed, p.private_market.row.filter(Boolean).map((e) => e.card));
  }
  pools.push(view.shared_market.row.filter(Boolean).map((e) => e.card), view.shared_market.removed || []);
  for (const p of view.players) pools.push(p.private_market.removed || []);
  if (view.basic_supply?.piles) pools.push(view.basic_supply.piles.map((p) => p.card).filter(Boolean));
  pools.push(boardUnits(view).map((x) => x.unit));
  const options = view.pending?.prompt?.options;
  if (Array.isArray(options)) pools.push(options.filter((o) => o && typeof o === "object"));
  if (view.pending?.card) pools.push([view.pending.card]);
  for (const pool of pools) {
    const card = pool.find((c) => c && c.uid === uid);
    if (card) return card;
  }
  return null;
}

// A button or field inside a card (e.g. "↑ T2", ⇄) keeps its own hover; a card that is itself a button (a basic
// supply pile) still zooms.
const onControl = (target, el) => {
  const ctl = target.closest("button, select, input");
  return Boolean(ctl) && ctl !== el && el.contains(ctl);
};

const uidOf = (el) => el.dataset.card || el.dataset.mcard || el.dataset.played || el.dataset.uid;

function cancel() {
  clearTimeout(timer);
  timer = null;
  start = null;
}

function close() {
  cancel();
  if (overlay) {
    overlay.remove();
    overlay = null;
  }
}

function open(card, swallow = true) {
  close();
  overlay = document.createElement("div");
  overlay.className = "zoom-overlay";
  overlay.innerHTML = handCard(card, { still: true }).replace('class="hcard', 'class="hcard zoomed');
  document.body.appendChild(overlay);
  overlay.firstElementChild.animate(
    [{ transform: "scale(0.6)", opacity: 0 }, { transform: "scale(1)", opacity: 1 }],
    { duration: 160, easing: "ease-out" },
  );
  swallowClick = swallow; // releasing after a touch hold must not also buy / select the card
}

// `getView` returns the current view (cards are looked up by uid when the hold completes).
export function bindZoom(getView) {
  if (bound) return;
  bound = true;
  // Mouse: hover.
  document.addEventListener("pointerover", (event) => {
    if (event.pointerType !== "mouse") return;
    const el = event.target.closest(CARD_SELECTOR);
    if (el === hoverEl) return;
    hoverEl = el;
    clearTimeout(timer);
    if (!el || onControl(event.target, el)) {
      if (overlay) close();
      return;
    }
    timer = setTimeout(() => {
      const card = findCard(getView(), uidOf(el));
      if (card) open(card, false);
    }, overlay ? 0 : HOVER_MS);
  });
  document.addEventListener("mouseleave", () => {
    hoverEl = null;
    close();
  });
  // Touch: long press.
  document.addEventListener("pointerdown", (event) => {
    if (event.pointerType === "mouse") {
      hoverEl = null;
      close(); // clicking or starting a drag closes the zoom
      return;
    }
    if (event.button !== 0) return;
    const el = event.target.closest(CARD_SELECTOR);
    if (!el || onControl(event.target, el)) return;
    start = { x: event.clientX, y: event.clientY };
    clearTimeout(timer);
    timer = setTimeout(() => {
      const card = findCard(getView(), uidOf(el));
      if (card) open(card);
    }, HOLD_MS);
  });
  document.addEventListener("pointermove", (event) => {
    if (event.pointerType !== "mouse" && start && Math.hypot(event.clientX - start.x, event.clientY - start.y) > MOVE_TOLERANCE) cancel();
  });
  document.addEventListener("pointerup", (event) => {
    if (event.pointerType !== "mouse") close();
  });
  document.addEventListener("pointercancel", close);
  document.addEventListener("dragstart", close);
  window.addEventListener("blur", close);
  document.addEventListener("contextmenu", (event) => {
    if (overlay) event.preventDefault(); // long press on touch screens
  });
  document.addEventListener(
    "click",
    (event) => {
      if (!swallowClick) return;
      swallowClick = false;
      event.stopPropagation();
      event.preventDefault();
    },
    true,
  );
  document.addEventListener("pointerdown", () => (swallowClick = false), true); // a fresh press clears it
}

// Card texts that don't fit their box first get a smaller font (down to ~80 %); if they still don't fit they get a
// "…" marker (pointing at the card shows the rest).
export function markClipped(root) {
  root.querySelectorAll(".hcard .text, .mcard .mtext").forEach((el) => {
    el.style.fontSize = "";
    const fits = () => el.scrollHeight <= el.clientHeight + 1;
    if (!fits() && el.clientHeight > 0) {
      let size = parseFloat(getComputedStyle(el).fontSize);
      const min = size * 0.8;
      while (!fits() && size > min) {
        size -= 0.5;
        el.style.fontSize = `${size}px`;
      }
    }
    el.classList.toggle("clipped", !fits());
  });
}
