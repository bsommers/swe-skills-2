# HUD theme / skin selector (Pages hubs)

Use when a neon or multi-look Pages hub should switch chrome (and optionally app themes) without a full redesign. Pattern: `data-skin` on `<html>` + CSS variables + a monospace `// LABEL` tab bar + `localStorage`.

Ship the module as `docs/assets/js/style-selector.js` (start from `style-selector.js` beside this file). Customize `SKINS`, `STORAGE_KEY`, `LIGHT_SKINS`, and `DEFAULT_SKIN`. Prefer storage keys namespaced to the product (`<pkg>-site-skin`) when the site shares an origin with demos.

## Contract

| Piece | Requirement |
| --- | --- |
| Attribute | `html[data-skin="<id>"]` drives all chrome tokens |
| Persist | `localStorage` + `storage` event for same-origin tabs |
| Event | `site-skin-change` `{ detail: { skin } }` for vanilla / framework listeners |
| FOUC | Inline head script reads storage and sets `data-skin` before CSS paints |
| A11y | `role="group"`, `aria-pressed`, keyboard-focusable `<button>` tabs |
| Mount | Empty `<div data-style-selector-mount></div>` in the sticky header |

## FOUC + mount

```html
<html lang="en" data-skin="neon">
<head>
  <script>
    (function () {
      try {
        var s = localStorage.getItem("site-skin");
        if (s) document.documentElement.setAttribute("data-skin", s);
      } catch (e) {}
    })();
  </script>
  <!-- fonts + site.css -->
</head>
<body>
  <header>
    <div data-style-selector-mount></div>
  </header>
  <script type="module" src="assets/js/style-selector.js"></script>
</body>
</html>
```

## CSS shape

Define one variable block per skin. Keep the same token names (`--bg-void`, `--neon-cyan`, `--text-muted`, …) so components stay skin-agnostic:

```css
:root,
html[data-skin="neon"] { /* default neon tokens */ }

html[data-skin="grid"] { /* override tokens */ }

.style-selector { display: flex; flex-wrap: wrap; gap: 0.35rem 0.5rem; }
.style-selector-label {
  font-family: var(--mono); font-size: 0.7rem;
  letter-spacing: 0.14em; text-transform: uppercase; color: var(--text-muted);
}
.style-tab {
  appearance: none; background: transparent; border: 1px solid transparent;
  color: var(--text-muted); font-family: var(--mono); font-size: 0.78rem;
  padding: 0.35rem 0.75rem; border-radius: 4px; cursor: pointer;
  letter-spacing: 0.06em; text-transform: uppercase;
}
.style-tab:hover {
  color: var(--neon-cyan);
  border-color: color-mix(in srgb, var(--neon-cyan) 35%, transparent);
}
.style-tab.active,
.style-tab[aria-pressed="true"] {
  background: color-mix(in srgb, var(--neon-cyan) 15%, transparent);
  border-color: var(--neon-cyan); color: var(--neon-cyan);
}
```

Light skins: set `color-scheme: light`, drop glow/`text-shadow` on active tabs, and include those ids in `LIGHT_SKINS`.

## App / example wiring

- **Static hub:** mount only; CSS skins are enough.
- **Vanilla demos:** listen for `site-skin-change` and re-render with the matching palette.
- **React / framework demos:** keep the same skin ids as theme map keys (`getTheme(skin)` / `themes[skin]`) so one tab drives chrome and widget tones. Persist with the same storage key as the hub when demos share the Pages origin.

## Tests

Assert `assets/js/style-selector.js` exists, hub HTML contains `data-style-selector-mount` and the storage key string, and `site.css` defines `data-skin` for every id listed in `SKINS`.

## Mistakes

- Painting skins only in JS without CSS variables → FOUC and hard-coded colors.
- Different storage keys on hub vs playground on the same origin → selections diverge.
- Using `<a>` or non-button controls without `aria-pressed` → poor screen-reader feedback.
