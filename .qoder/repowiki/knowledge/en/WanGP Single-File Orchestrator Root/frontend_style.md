## Overview

WanGP has no standalone CSS framework build step at repo root — its frontend style surface is built on two complementary layers:

1. **Gradio-hosted UIs** — most Python-side Gradio apps are styled by overriding Gradio's internal styles with plain `.css` files under `shared/gradio/` and loading them via Gradio's theme/custom CSS mechanism.
2. **WanStudio SPA** — a dedicated Vite-built SPA lives under `plugins/wan2gp_studio/frontend/src` and ships a design-token layer plus per-feature CSS modules.
3. **Plugin SPAs** — individual plugin web frontends live inside their own `web/css`, `web/styles`, or `web/assets` directories.

There is no Tailwind, SCSS compiler, PostCSS pipeline, or centralized component library in the repo source tree. Styled assets under `env_uv/lib/site-packages` are vendored third-party builds (gradio, matplotlib, sklearn, etc.) and are not part of the project's styling system.

## Key Files

| File | Role |
|---|---|
| `shared/gradio/ui_styles.css` | Base Gradio override: global layout, sticky floating actions, dropdown separators, container geometry |
| `shared/gradio/ui_studio_classic.css` / `_amethyst.css` / `_emerald.css` / `_rose.css` | Palette theme variants per studio "skin" |
| `shared/gradio/app_bar.css`, `prompt_layout.css`, `image_zoom.css`, `progress.css`, `ui_studio_emerald.css`, `confirm.css`, `media_viewer.css`, `workspace_viewer.css`, `workspaces.css`, `chat.css`, `window.css`, `app_player.css` | Feature-specific visual tweaks layered over Gradio base |
| `shared/gradio/hierarchy_selector/templates/component/style.css` | Custom Gradio component stylesheet injected alongside the component template |
| `shared/deepy/web/*.css` | Deep Engine viewer/workspace surfaces (separate scope) |
| `plugins/wan2gp_studio/frontend/src/styles/tokens.css` | Root-level CSS custom properties declaring tokens (`--bg`, `--panel`, `--accent`, `--radius`, `--shadow-*`, font families) for the Studio SPA |
| `plugins/wan2gp_studio/frontend/src/styles/app.css` | App-level entry that imports token set and feature modules |
| `plugins/wan2gp_studio/frontend/src/features/**/style.css` | Per-feature scoped styles (generate, workflow, queue, media, parameters, views, pose-camera, scene-studio, benchmark) |
| `manager/ui/style.css` | Tauri manager desktop app styling |
| `plugins/*/web/{style.css,style.scss,app.css,prompt_layout.css}` | Plugin SPA styling (configuration skills editor, media flow, motion designer, publications, wandini, showrunner, soulmancer) |
| `shared/apps/templates/*/style.css` | Template previews (audio-visualizer, blank, canvas-2d, phaser-game, physics-toy, three-game, three-scene) |
| `plugins/wangp-studio/web/css/studio.css`, `pipelines.css` | Wangp Studio web view overrides |

## Architecture & Conventions

### Design tokens as CSS custom properties

`plugins/wan2gp_studio/frontend/src/styles/tokens.css` declares a single `:root` block with semantic tokens under four prefixes:

- Background/panel stack: `--bg`, `--panel`, `--panel-2`, `--panel-3`, `--line`, `--line-soft`
- Text: `--text`, `--muted`, `--nav-link-text`
- Accent: `--accent`, `--accent-2`, `--accent-soft`
- Top bar: `--top-strip-top`, `--top-strip-bottom`
- Feedback: `--green`, `--amber`, `--red`
- Spacing/shapes: `--radius`, `--radius-sm`, `--shadow-1`, `--shadow-2`
- Fonts: `--font-ui` (Inter/system), `--font-code`

The Studio palette uses a parallel naming convention (`--studio-surface`, `--studio-input`, `--studio-border`, `--studio-label`, `--studio-accent`, `--studio-soft`, `--studio-button`, `--studio-button-hover`, `--studio-button-text`, `--studio-disabled`, `--studio-disabled-text`) applied to a `.wangp-studio-scope` wrapper, which makes color variants pluggable without changing layout rules.

### Theme swatches are isolated CSS files

`shared/gradio/ui_studio_amethyst.css` (and the classic/emerald/rose siblings) follow an identical pattern: they only re-assign `--studio-*` variables inside `.wangp-studio-scope`, both for light mode and a matching `.dark .wangp-studio-scope` block. This is how WanGP swaps palettes — the layout rules consume the tokens, the theme file supplies colors.

### Gradio override conventions

`shared/gradio/ui_styles.css` targets Gradio internals directly:

- Uses `[data-testid="..."]` selectors to reach Gradio-rendered elements (dropdown options, gallery blocks).
- Sets `--wangp-ui-scale` on `:root` and reads it back.
- Wraps floating action buttons in classes like `.wangp-settings-actions`, `.wangp-media-actions` with `position: sticky` / `position: fixed !important` fallbacks.
- Leverages CSS nesting (`& :hover` / `:has(...)`) and modern functions (`color-mix()`, `env(safe-area-inset-bottom)`, `100dvh`).
- Keeps Gradio controls responsive through `@keyframes wangp-settings-separator-ready` animations rather than layout recalculation.

### Scoped scoping strategy

Styling is deliberately localized to named scopes:

- Global Gradio overrides live in `shared/gradio/`.
- Studio SPA tokens live in `.../frontend/src/styles/tokens.css`.
- Features consume them from `.../features/<name>/style.css`.
- Each plugin's web UI lives under its own `web/` directory so styles cannot collide.

The `--studio-*` vs. `--bg/*panel*` split separates "editor/surface" chrome from content/background layers.

### No toolchain assumptions

The repo contains zero `tailwind.config.*`, no `.postcssrc`, no `package.json` bundling at this level (only `plugins/wan2gp_studio/frontend/node_modules/@xyflow/...` is used for React Flow graph styling). Styles are authored as plain `.css` and either loaded into Gradio or shipped by the SPA's Vite build.

## Conventions Observed

- **Variables-first**: Colors, radii, shadows, and fonts are exposed as CSS custom properties; components reference them rather than hardcoding values.
- **Palette abstraction**: Swatch files (`_amethyst`, `_emerald`, `_rose`, `_classic`) only assign variable values; layout rules stay theme-agnostic.
- **Dark-mode blocks are explicit**: `.dark .scope { ... }` companion blocks mirror every light-mode token assignment.
- **Gradio selectors use `[data-testid=...]`** rather than class names for brittle target access.
- **Scope wrappers**: Studio UIs wrap content in `.wangp-studio-scope` so theme variables are namespaced.
- **Feature-per-file CSS**: The Studio SPA keeps one `style.css` per feature module instead of one monolithic sheet.
- **Sticky/fixed action bars**: Actions near previews use `position: sticky` first, falling back to `position: fixed` with CSS variable-driven `left`/`bottom`/`width`, reading safe-area insets for mobile.
- **Modern CSS**: `color-mix()`, `dvh` units, `:has()`, logical properties (`padding-inline`, `border-inline`) are used throughout `shared/gradio/ui_styles.css`.