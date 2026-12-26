---
name: "WanGP Cockpit"
description: "Professional dark workspace for local media generation and visual workflows."
colors:
  bg: "#0b0e14"
  panel: "#121722"
  panel-2: "#161c29"
  panel-3: "#1b2231"
  line: "#242c3c"
  line-soft: "#1a2130"
  text: "#e9eef8"
  muted: "#93a0b6"
  accent: "#7c5cff"
  accent-2: "#5b8cff"
  accent-soft: "#241f45"
  green: "#3fcf9b"
  amber: "#e0a95f"
  red: "#ef6f7a"
typography:
  headline:
    fontFamily: "Inter, ui-sans-serif, system-ui, -apple-system, \"Segoe UI\", sans-serif"
    fontSize: "20px"
  card-title:
    fontFamily: "Inter, ui-sans-serif, system-ui, -apple-system, \"Segoe UI\", sans-serif"
    fontSize: "18px"
  section-title:
    fontFamily: "Inter, ui-sans-serif, system-ui, -apple-system, \"Segoe UI\", sans-serif"
    fontSize: "14px"
  field:
    fontFamily: "Inter, ui-sans-serif, system-ui, -apple-system, \"Segoe UI\", sans-serif"
    fontSize: "12.5px"
  button:
    fontFamily: "Inter, ui-sans-serif, system-ui, -apple-system, \"Segoe UI\", sans-serif"
    fontSize: "12px"
  model:
    fontFamily: "ui-monospace, SFMono-Regular, Consolas, monospace"
    fontSize: "11.5px"
rounded:
  sm: "7px"
  default: "10px"
spacing:
  nav-gap: "4px"
  chip-gap: "6px"
  toolbar-gap: "8px"
  grid-gap: "14px"
  page-gap: "16px"
components:
  button:
    backgroundColor: "{colors.panel-3}"
    textColor: "{colors.text}"
    rounded: "{rounded.sm}"
    padding: "6px 12px"
  button-primary:
    textColor: "#fff"
    rounded: "{rounded.sm}"
    padding: "6px 12px"
  button-quiet:
    backgroundColor: "{colors.panel-2}"
    textColor: "{colors.text}"
    rounded: "{rounded.sm}"
    padding: "6px 12px"
  button-xs:
    backgroundColor: "{colors.panel-3}"
    textColor: "{colors.text}"
    rounded: "{rounded.sm}"
    padding: "2px 8px"
  field:
    backgroundColor: "{colors.panel-2}"
    textColor: "{colors.text}"
    rounded: "{rounded.sm}"
    padding: "7px 9px"
  navigation-active:
    backgroundColor: "{colors.accent-soft}"
    textColor: "#d5c9ff"
    rounded: "8px"
    padding: "7px 11px"
  gpu-chip:
    backgroundColor: "{colors.panel-2}"
    textColor: "{colors.muted}"
    rounded: "14px"
    padding: "5px 10px"
  card:
    backgroundColor: "{colors.panel}"
    textColor: "{colors.text}"
    rounded: "{rounded.default}"
    padding: "16px 18px"
  workflow-node:
    textColor: "#e7ecf5"
    rounded: "9px"
    width: "238px"
    backgroundColor: "#1b2230"
---

# Design System: WanGP Cockpit

## Overview

**Creative North Star: "Operator Cockpit"**

WanGP Cockpit is a precise, calm control surface for local media generation. The operator scans status, adjusts parameters and checks results in the same workspace. Technical labels stay close to the values they describe. Compact controls leave room for the prompt, graph or media under review.

The modules share one visual language. Dashboard is the operator console, Generate the generation workstation and Workflow the visual engineering environment. Media Center works as a media studio and Queue as a dispatch desk. Models is a technical catalogue, Resource Center a monitoring lab, Plugins an integration hub and Settings the system configuration area. Generate and Workflow have equal standing.

**Key Characteristics:**

- Functional density with clear visual hierarchy and consistent spacing.
- Tonal layers, subtle borders and restrained shadows on dark surfaces.
- Precise, technical controls that keep professional work focused, efficient and predictable.
- Content first, with minimal decoration and progressive disclosure.

## Colors

Cool near-black surfaces support pale text, violet focus and blue interaction cues. The following values come from [tokens.css](frontend/src/styles/tokens.css). The names describe the existing variables. The eight-step ramps in `.impeccable/design.json` are generated for previews only. The canonical colors below match the application.

| Name | CSS token | HEX | Use |
| --- | --- | --- | --- |
| Night Background | `--bg` | `#0b0e14` | Workspace canvas |
| Surface | `--panel` | `#121722` | Cards and popovers |
| Elevated Surface | `--panel-2` | `#161c29` | Fields, quiet buttons and GPU chips |
| Control Surface | `--panel-3` | `#1b2231` | Standard buttons |
| Slate Border | `--line` | `#242c3c` | Control and card edges |
| Soft Slate Border | `--line-soft` | `#1a2130` | List item edges |
| Ice Text | `--text` | `#e9eef8` | Primary copy |
| Muted Slate | `--muted` | `#93a0b6` | Secondary copy and telemetry |
| Violet Accent | `--accent` | `#7c5cff` | Focused parameter borders |
| Blue Accent | `--accent-2` | `#5b8cff` | Button hover borders and list selection |
| Soft Violet | `--accent-soft` | `#241f45` | Current navigation background |
| Status Green | `--green` | `#3fcf9b` | Healthy status dot |
| Attention Amber | `--amber` | `#e0a95f` | Partial availability and unsaved JSON |
| Error Red | `--red` | `#ef6f7a` | Errors and unhealthy status dot |

The shell retains its faint radial background from `#151a2a` into Night Background. The primary action uses its own violet gradient. Neither treatment extends to ordinary panels.

## Typography

Use `--font-ui` for the interface. Inter is first in the stack with system fallbacks. Use `--font-code` for technical identifiers such as the current model. The exact stacks appear above.

| Role | Observed size | Example |
| --- | --- | --- |
| Page heading | 20px | Generate heading |
| Card heading | 18px / 14px | Card h2 / h3 |
| Working text | 12.5px | Parameter fields, navigation and Generate introduction |
| Action | 12px / 14px | Standard button / main Run segment |
| Metadata | 11.5px | GPU chip and monospace model name |

Primary actions use weight 700 and node headers use 600. Preserve inherited browser metrics where the selectors leave weight, tracking or line height unspecified.

## Layout

[The shell](frontend/src/styles/app.css) uses a 100dvh root and a scrolling main region centered at up to 1440px with 20px 24px 32px padding. Page stacks use 16px gaps. Card grids fit as many columns as possible with a 290px minimum and 14px gaps. [View toolbars](frontend/src/features/views.css) wrap with 8px gaps. Spacing names above describe observed uses, not global CSS variables.

- **Generate** starts with three tracks of 300–350px, at least 360px and at least 320px. The flexible tracks share space at 1fr and 0.95fr.
- **At 1280px and below**, Generate uses a 290–340px first track and a flexible second track.
- **At 1024px and below**, main padding becomes 14px 12px 24px. Navigation scrolls horizontally in one row.
- **At 820px and below**, Generate uses one column.

## Elevation & Depth

Surface changes and narrow borders separate groups. Shadows identify the plane a component occupies.

| Shadow | CSS value | Use |
| --- | --- | --- |
| `--shadow-1` | `0 6px 18px #00000066` | Cards |
| `--shadow-2` | `0 16px 40px #00000099` | Fixed view popover |
| Node | `0 4px 14px rgba(0, 0, 0, 0.35)` | Resting graph node |

Selection replaces the node shadow with a 2px translucent blue ring. Running nodes use a 3px ring. These rings convey state.

## Shapes

Controls use 7px corners, matching `--radius-sm`. Cards use `--radius` at 10px. Navigation uses 8px, nodes 9px, popovers 12px and GPU chips 14px. Most outlined controls use a 1px border. Status dots are 7px circles.

## Components

### Buttons

[Standard buttons](frontend/src/features/parameters/parameters.css) use Control Surface and 6px 12px padding. Enabled hover changes the border to Blue Accent. Disabled buttons use 0.5 opacity and a blocked cursor. Quiet buttons use Elevated Surface. Extra-small buttons use 11px text and 2px 8px padding.

[Primary actions](frontend/src/features/generate/generate.css) use white text over a vertical gradient from `#785af5` to `#6b4ce6`. Hover changes the stops to `#7959f5` and `#7657ec` with a `#b3a0ff` border. The main Run segment overrides padding to 10px 14px and squares its right corners to join the adjacent control.

### Parameter fields

Number, text, select and multiline fields fill their available width. Use Elevated Surface, a Slate Border and 7px 9px padding. Focus replaces the border color with Violet Accent. Disabled fields use 0.55 opacity. Error copy uses Error Red.

### Navigation and telemetry

Navigation links use 7px 11px padding and 4px gaps. Hover shows Elevated Surface and primary text. The current link uses Soft Violet with `#d5c9ff` text. GPU chips pair muted metadata with a 6px internal gap and 5px 10px padding. Keep chips visually distinct from actions.

### Cards and popovers

Cards frame related content with 16px 18px padding. The view popover uses 14px 16px padding and a width of 380px capped at the viewport width minus 28px. Both use Surface and a Slate Border.

### Workflow nodes

[Graph nodes](frontend/src/features/workflow/workflow.css) are 238px wide with a `#1b2230` fill, `#e7ecf5` text and a 1.5px `#364259` border. The header uses 7px 10px padding. Border and shadow changes take 150ms with ease timing. Selected nodes use `#6c9cff`, running nodes `#4d9fff`, completed nodes `#3ec98b` and errors `#f06a6a`. Disabled nodes use 0.6 opacity. Excluded nodes also have a dashed border.

## Do's and Don'ts

### Do:

- **Do** reuse the 7px control radius and 10px card radius where those components apply.
- **Do** preserve the distinction between navigation selection, parameter focus and graph execution status.
- **Do** keep the same spacing and type roles across modules.

### Don't:

- **Don't** turn every group into a card or impose a generic SaaS dashboard layout.
- **Don't** add decorative gradients, neon glows, excessive rounding or glass effects without a functional purpose.
- **Don't** hide expert controls permanently to simplify a first run.
