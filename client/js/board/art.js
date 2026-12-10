// Placeholder card art (until real pictures arrive): a small flat scene per element, drawn as inline SVG.
// Cards with all five elements get the prism scene, cards without elements a neutral one.
const SCENES = {
  fire: `<rect width="100" height="100" fill="#4a170c"/><path d="M0 74c18-12 32 8 52-8s34-10 48-4v38H0z" fill="#2c0d06"/>
    <path d="M50 16c12 16 22 24 20 40-2 14-12 22-22 22-12 0-20-10-18-22 2-10 10-14 10-24 6 6 8 12 10 16 4-10 2-20 0-32z" fill="#d9532c"/>
    <path d="M50 44c6 8 10 14 8 22-2 6-6 8-10 8-5 0-8-5-7-10 1-6 7-10 9-20z" fill="#f2b33d"/>`,
  water: `<rect width="100" height="100" fill="#163552"/><circle cx="74" cy="24" r="10" fill="#e9d9a6"/>
    <path d="M0 62c12-6 24 6 36 0s24-6 36 0 20 4 28 0v38H0z" fill="#2f6fb3"/><path d="M0 76c12-6 24 6 36 0s24-6 36 0 20 4 28 0v24H0z" fill="#1d4d82"/>
    <path d="M38 30c6 8 12 14 12 20a12 12 0 0 1-24 0c0-6 6-12 12-20z" fill="#8cc0ea"/>`,
  wind: `<rect width="100" height="100" fill="#173f33"/><path d="M0 80l22-22 16 12 20-24 18 18 24-14v50H0z" fill="#0f2a22"/>
    <path d="M10 34h46a9 9 0 1 0-9-9M10 48h62a9 9 0 1 1-9 9M18 62h26" stroke="#9fe1cb" stroke-width="5" fill="none" stroke-linecap="round"/>`,
  lightning: `<rect width="100" height="100" fill="#2b2a3a"/><ellipse cx="30" cy="22" rx="24" ry="10" fill="#45445a"/><ellipse cx="68" cy="18" rx="26" ry="11" fill="#3a3950"/>
    <path d="M56 24 34 58h16l-6 30 26-40H54z" fill="#f0c43c"/><path d="M0 88h100v12H0z" fill="#1c1b27"/>`,
  shadow: `<rect width="100" height="100" fill="#1f1933"/><circle cx="64" cy="34" r="18" fill="#cfc6ee"/><circle cx="72" cy="28" r="16" fill="#1f1933"/>
    <path d="M0 78c16-10 30 4 48-6s36-6 52 2v26H0z" fill="#120e20"/><circle cx="22" cy="24" r="1.6" fill="#cfc6ee"/><circle cx="36" cy="14" r="1.2" fill="#cfc6ee"/><circle cx="14" cy="44" r="1.2" fill="#cfc6ee"/>`,
  all: `<rect width="100" height="100" fill="#26243a"/><path d="M50 18 74 70H26z" fill="#e9e4f7"/>
    <path d="M74 70 100 52v8L74 72zM74 70l26-6v8zM74 70l26 6v8zM74 70l26 18v8zM0 48l40 2-1 3z" fill="#7cc4a8"/>
    <path d="M76 66 100 50" stroke="#d9532c" stroke-width="3"/><path d="M76 68 100 60" stroke="#f0c43c" stroke-width="3"/><path d="M76 70 100 70" stroke="#3f9c7a" stroke-width="3"/>
    <path d="M76 72 100 80" stroke="#2f6fb3" stroke-width="3"/><path d="M76 74 100 90" stroke="#8b7ac9" stroke-width="3"/>`,
  none: `<rect width="100" height="100" fill="#2d2f36"/><path d="M0 76l26-20 18 12 22-22 34 26v28H0z" fill="#1f2126"/><circle cx="30" cy="28" r="9" fill="#c9a65a"/>`,
};

export function cardArt(elements = []) {
  const key = elements.length >= 5 ? "all" : elements[0] || "none";
  return `<svg class="art-svg" viewBox="0 0 100 100" preserveAspectRatio="xMidYMid slice" aria-hidden="true">${SCENES[key] || SCENES.none}</svg>`;
}
