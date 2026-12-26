# Third-party notices for WanGP Cockpit

## wan2gp-wanflow-ui (Apache-2.0)

- Upstream project: `Javier-bat/wan2gp-wanflow-ui`. It is neither bundled nor required since 2.0.0; the portion below is the only derived code.
- License: Apache License, Version 2.0. Full license text is included in `LICENSE-APACHE-2.0.txt`.
- Files/portions in WanGP Cockpit derived from this project:
  - `graph/native_settings.py` — `_choices` and the `native_settings` descriptor assembly logic adapted from `node_registry.py` so Cockpit can expose model parameter schemas without requiring `wan2gp-wanflow-ui` to be installed or enabled.

## Frontend bundles (`web/spa/assets`)

The committed SPA build contains code from npm packages listed below (versions are pinned in `frontend/package-lock.json`; licenses are the `license` fields of the installed packages).

| Packages | License |
|---|---|
| `react`, `react-dom`, `scheduler`, `@babel/runtime` | MIT |
| `@react-three/fiber`, `three`, `its-fine`, `react-use-measure`, `suspend-react`, `zustand`, `use-sync-external-store` | MIT |
| `@tanstack/react-query`, `@tanstack/query-core` | MIT |
| `@xyflow/react` (React Flow), `@xyflow/system`, `classcat` | MIT |
| `buffer`, `base64-js` | MIT |
| `d3-zoom`, `d3-drag`, `d3-selection`, `d3-interpolate`, `d3-color`, `d3-transition`, `d3-dispatch`, `d3-timer` (pulled in by React Flow) | ISC |
| `d3-ease`, `ieee754` | BSD-3-Clause |

MIT, ISC and BSD-3 require the copyright and permission notices to travel with the code. Each package ships its full license text as `frontend/node_modules/<name>/LICENSE` after `npm ci`; keep `frontend/package-lock.json` and this notice with the repository, and extend this table whenever a runtime dependency is added or removed.
