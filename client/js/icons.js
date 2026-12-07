// Inline SVG icons (no external icon font). Elements are always shown as icons, never colours.
const PATHS = {
  fire: "M12 3c1 4 6 6 6 11a6 6 0 0 1-12 0c0-3 2-5 3-6 0 2 1 3 2 3 0-3 0-5 1-8z",
  water: "M12 3s-7 8-7 12a7 7 0 0 0 14 0c0-4-7-12-7-12z",
  wind: "M3 8h11a3 3 0 1 0-3-3M3 12h16a3 3 0 1 1-3 3M3 16h7",
  lightning: "M13 3 4 14h7l-1 7 9-11h-7z",
  shadow: "M20 14.5A8 8 0 1 1 9.5 4a6.5 6.5 0 0 0 10.5 10.5z",
  attack: "M20 4 9 15M14 4h6v6M6 13l5 5M4 15l5 5M7 17l-3 3",
  health: "M12 20s-8-5-8-11a4.5 4.5 0 0 1 8-2.5A4.5 4.5 0 0 1 20 9c0 6-8 11-8 11z",
  shield: "M12 3l8 3v6c0 5-4 8-8 9-4-1-8-4-8-9V6z",
  stun: "M12 3a9 9 0 1 0 .01 0M5.6 5.6l12.8 12.8",
  freeze: "M12 3v18M4.2 7.5l15.6 9M19.8 7.5l-15.6 9",
  star: "M12 3l2.7 5.6 6.1.9-4.4 4.3 1 6.1L12 17l-5.4 2.9 1-6.1L3.2 9.5l6.1-.9z",
  refresh: "M20 11a8 8 0 0 0-14.9-3M4 4v4h4M4 13a8 8 0 0 0 14.9 3M20 20v-4h-4",
  cards: "M8 4h11v15H8zM5 7v13h11",
  arrowUp: "M12 19V5M5 12l7-7 7 7",
  undo: "M9 14 4 9l5-5M4 9h11a5 5 0 0 1 0 10h-3",
  cancel: "M6 6l12 12M18 6 6 18",
  check: "M5 12l5 5L20 7",
  trash: "M4 7h16M10 11v6M14 11v6M5 7l1 13h12l1-13M9 7V4h6v3",
  sparkle: "M12 3c.6 4.6 2.4 6.4 7 7-4.6.6-6.4 2.4-7 7-.6-4.6-2.4-6.4-7-7 4.6-.6 6.4-2.4 7-7z",
  crown: "M4 17l-1-9 5 4 4-7 4 7 5-4-1 9zM4 20h16",
  dice: "M6 4h12a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2zM9 9h.01M15 15h.01M12 12h.01",
  sun: "M12 4V2M12 22v-2M4 12H2M22 12h-2M5.6 5.6 4.2 4.2M19.8 19.8l-1.4-1.4M5.6 18.4l-1.4 1.4M19.8 4.2l-1.4 1.4M12 8a4 4 0 1 0 0 8 4 4 0 0 0 0-8z",
  robot: "M6 8h12a2 2 0 0 1 2 2v7a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2v-7a2 2 0 0 1 2-2zM12 8V5M12 4h.01M9 13h.01M15 13h.01M9.5 16h5",
  thermometer: "M12 4a2 2 0 0 1 2 2v8.5a4 4 0 1 1-4 0V6a2 2 0 0 1 2-2zM12 11v6",
  shieldOutline: "M12 3l8 3v6c0 5-4 8-8 9-4-1-8-4-8-9V6z",
  cube: "M12 3l8 4.5v9L12 21l-8-4.5v-9zM12 12l8-4.5M12 12v9M12 12L4 7.5",
  coins: "M12 4c4.4 0 8 1.3 8 3s-3.6 3-8 3-8-1.3-8-3 3.6-3 8-3zM4 7v5c0 1.7 3.6 3 8 3s8-1.3 8-3V7M4 12v5c0 1.7 3.6 3 8 3s8-1.3 8-3v-5",
  diamond: "M12 3l9 9-9 9-9-9z",
  coin: "M12 3a9 9 0 1 0 .01 0M15 9h-4a2 2 0 0 0 0 4h2a2 2 0 0 1 0 4H9M12 6v2M12 16v2",
};

export function icon(name, title = "") {
  const d = PATHS[name] || "";
  const label = title ? `<title>${title}</title>` : "";
  return `<svg class="ic" viewBox="0 0 24 24" aria-hidden="${title ? "false" : "true"}">${label}<path d="${d}"/></svg>`;
}
