/**
 * HUD theme / skin selector for GitHub Pages hubs.
 * Sets data-skin on <html>, persists to localStorage, syncs across same-origin tabs.
 *
 * Customize SKINS, STORAGE_KEY, LIGHT_SKINS, and DEFAULT_SKIN per site.
 * Pair with CSS variables keyed as html[data-skin="…"] (see hud-style-selector.md).
 */
const STORAGE_KEY = "site-skin";

/** @typedef {{ id: string, label: string, hint?: string }} Skin */

/** @type {Skin[]} */
export const SKINS = [
  { id: "neon", label: "// NEON", hint: "cyan HUD default" },
  { id: "grid", label: "// GRID", hint: "TRON cyan / pink" },
  { id: "terminal", label: "// 3270", hint: "amber phosphor" },
  { id: "harbor", label: "// HARBOR", hint: "navy / seafoam" },
  { id: "ember", label: "// EMBER", hint: "charcoal / copper" },
  { id: "glacier", label: "// GLACIER", hint: "ice / steel blue" },
  { id: "meadow", label: "// MEADOW", hint: "sage / moss" },
  { id: "volt", label: "// VOLT", hint: "electric lime" },
];

const LIGHT_SKINS = new Set(["glacier", "meadow"]);
const DEFAULT_SKIN = "neon";

export function getStoredSkin() {
  try {
    const v = localStorage.getItem(STORAGE_KEY);
    if (v && SKINS.some((s) => s.id === v)) return v;
  } catch {
    /* private mode */
  }
  return DEFAULT_SKIN;
}

export function applySkin(id) {
  const skin = SKINS.some((s) => s.id === id) ? id : DEFAULT_SKIN;
  document.documentElement.setAttribute("data-skin", skin);
  document.documentElement.style.colorScheme = LIGHT_SKINS.has(skin)
    ? "light"
    : "dark";
  try {
    localStorage.setItem(STORAGE_KEY, skin);
  } catch {
    /* ignore */
  }
  document.querySelectorAll("[data-style-selector]").forEach((root) => {
    root.querySelectorAll("[data-skin-id]").forEach((btn) => {
      const on = btn.getAttribute("data-skin-id") === skin;
      btn.classList.toggle("active", on);
      btn.setAttribute("aria-pressed", String(on));
    });
  });
  window.dispatchEvent(
    new CustomEvent("site-skin-change", { detail: { skin } }),
  );
  return skin;
}

/**
 * @param {HTMLElement} host
 * @param {{ label?: string }} [opts]
 */
export function mountStyleSelector(host, opts = {}) {
  if (!host || host.dataset.mounted === "1") return;
  host.dataset.mounted = "1";
  host.setAttribute("data-style-selector", "");
  host.classList.add("style-selector");
  host.setAttribute("role", "group");
  host.setAttribute("aria-label", opts.label ?? "Site style");

  const label = document.createElement("span");
  label.className = "style-selector-label";
  label.textContent = opts.label ?? "STYLE";
  host.appendChild(label);

  for (const skin of SKINS) {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "style-tab";
    btn.setAttribute("data-skin-id", skin.id);
    btn.title = skin.hint ?? skin.label;
    btn.textContent = skin.label;
    btn.addEventListener("click", () => applySkin(skin.id));
    host.appendChild(btn);
  }

  applySkin(getStoredSkin());
}

export function bootStyleSelectors(selector = "[data-style-selector-mount]") {
  applySkin(getStoredSkin());
  document.querySelectorAll(selector).forEach((el) => {
    if (el instanceof HTMLElement) mountStyleSelector(el);
  });
}

if (typeof document !== "undefined") {
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", () => bootStyleSelectors());
  } else {
    bootStyleSelectors();
  }
  window.addEventListener("storage", (e) => {
    if (e.key === STORAGE_KEY && e.newValue) applySkin(e.newValue);
  });
}
