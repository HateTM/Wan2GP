# WanGP Cockpit — Integration and Compatibility

Cockpit is an integration shell. It reaches optional plugins only through documented in-process APIs and degrades when they are missing.

## Naming and coexistence

Cockpit was called **WanGP Studio** until 2026-12-26. That name, and the web path `/studio`, belong to the Omar92 plugin listed in the upstream `plugins.json` catalogue (`gitlab.com/ooomar92/wangp-studio`), whose public edition is served at `/studio`. Cockpit therefore registers `/cockpit`, and the two plugins no longer collide on routes.

Like the bundled apps, Cockpit declares a WanGP UI tab (`wan2gp_cockpit_app`) and `app_url: /cockpit` with `fullscreen: true`, so the Plugin Manager can open it and `/cockpit/` is its launch page. The tab embeds the SPA through a same-origin iframe, which is why its responses allow framing by the same origin only.

Identifiers that existed before the rename are unchanged on purpose, so saved data keeps working:

- plugin folder and Python package `wan2gp_studio`, class `WanGPStudioPlugin`;
- `STUDIO_*` environment variables and the `studio-api-base` meta tag;
- `studio_sendto` hand-off parameters and the `studio_image_editor=1` link;
- the `studio_pose_camera` and `poseCamera` settings keys;
- the `wan2gp-studio-graph` IR id and the `studio` export format;
- the state folder `<workspaces>/studio/`.

## Integration levels

| Level | Meaning | Allowed when |
|---|---|---|
| **L1** | Deep link to the plugin's native WanGP tab. No code or API use. | Always |
| **L2** | In-process calls through the registry (`app.plugin_manager.get_all_plugins()`) or contract methods. No code copying. | The plugin has a license and a stable contract |
| **L3** | Vendoring code (copy/port) into Cockpit. | The license allows redistribution (Apache-2.0, public domain) |

## Known plugins

| Plugin | Level | License | Notes |
|---|---|---|---|
| `wan2gp-status-pro` | L2 (data only) | Public domain | Cockpit reads the same telemetry sources; it does not depend on the plugin's UI injections |
| `models_manager` | L2 (bundled) | WanGP Community License 2.0 | Bundled plugin, not a third-party dependency; destructive file operations stay in its own UI |
| `ImageSuite-Wan2GP` | **L1** | WanGP Community License 2.0 | Deep link plus a real SendTo hand-off driven by its `sendto.json` manifest (see below). No code copying: only the documented manifest is read |
| `wan2gp-lora-manager` | **L1** | **None declared** | No LICENSE in the upstream repository → no import, no copy. Link only |
| `wan2gp-queue-editor` | **L1** | **None declared** | Same: link only. Live queue work uses `WanGPSession` |

The only vendored material is a small Apache-2.0 portion in `graph/native_settings.py`; see `THIRD_PARTY_NOTICES.md`. The Workflow engine itself (`graph/`) is native and has no optional-plugin dependency.

## Capability registry

`GET /cockpit/api/environment` returns the core version and one entry per known plugin, plus every other loaded plugin with `integration: "native"`:

```json
{
  "core": {"version": "24.01", "runtime": "WanGP WebUI"},
  "plugins": [
    {"id": "wan2gp-status-pro", "state": "enabled", "version": "1.0",
     "integration": "L2 (data)", "capabilities": ["telemetry.sources"], "license": "public-domain"},
    {"id": "ImageSuite-Wan2GP", "state": "enabled", "version": "",
     "integration": "L1", "capabilities": [], "license": "WanGP-Community-2.0"}
  ]
}
```

`state` is `enabled` (loaded by the plugin manager), `disabled` (folder exists, plugin not loaded) or `not_installed` (no folder). Plugins that ship a `sendto.json` manifest additionally carry the `sendto.inbox` capability and a `sendto` object describing the target (tab, inbox key, accepted media kinds, slots). The Settings view renders this table.

## SendTo hand-off (Cockpit → plugin tab)

A Cockpit HTTP handler never sees a Gradio session, so it cannot write another plugin's `state[inbox_key]` itself. The hand-off is therefore a two-step protocol, entirely on documented surfaces:

1. **Park** — `POST /api/media/{id}/sendto` validates the request against the target plugin's `sendto.json` (`accepts`, slot list) and parks a one-shot id in `sendto.SendToRegistry` (bounded, 120 s TTL). The answer carries `/?studio_sendto=<id>` for the WanGP UI.
2. **Deliver** — the injected `SENDTO_BRIDGE_JS` (registered through `add_custom_js`) picks the id up in the newly opened tab, fills a hidden control that Cockpit inserts after the generation status (`insert_after("gen_status", …)`), and clicks it. The hidden callback receives the live session `state`, appends `{"path", "slot"}` to the manifest's `inbox_key`, and the JS then selects the target tab so the plugin's own `on_tab_select` drain loads the frame.

Rules: the id is consumed exactly once and never carries more than a path + slot; the absolute path never crosses HTTP (the status endpoint answers with names only); a missing manifest, a disabled plugin or a missing bridge each produce a distinct error the UI can explain, with **Copy path** as the manual fallback.

The same bridge script also handles `/?studio_image_editor=1`: it waits for the **Image Suite** tab and selects it.

## Degradation rules

1. No optional plugin is imported at module import time; adapters look plugins up lazily.
2. A missing plugin turns its SendTo target list or integration registry entry into a status entry, never into a crash.
3. The Workflow engine (`/api/graph/*`) is native: it works with `wan2gp-wanflow-ui` absent or disabled. The `prompt_enhancer` node is the one place that needs a host capability; when WanGP's prompt enhancer engine is not available the node fails with an explicit message instead of silently passing the prompt through.
4. Private WanGP bindings (`server_config`, the model release helper) are isolated in guarded plugin helpers.
5. Cockpit never duplicates the runtime, the queue, the allocator, the thumbnail engine or the telemetry collector.

## Compatibility

| Component | Verified against |
|---|---|
| WanGP core | 24.01 (`shared/api.py` surface used by the plugin); metadata declares 19.0 as the minimum, the first version with the app navigation the Cockpit tab is built on |
| Python | 3.11 (uv environment in this repository) |
| Gradio / FastAPI | the versions pinned by the WanGP release in use |
| Windows | verified on Windows 11, RTX 5070 Ti Laptop 12 GB, 32 GB RAM |
| Linux | unit tests (pytest), browser E2E (Playwright), Vitest, typecheck and the SPA build passed on Ubuntu 24.04 in GitHub Codespaces on 2026-12-26; GPU acceptance was not run on Linux. Cockpit code has no platform-specific paths |

After a WanGP update, re-run `python -m pytest plugins/wan2gp_studio/tests` and open `/cockpit/` once to check that native session hooks still exist.

## Adding a new optional integration

1. Add the plugin id to `KNOWN_PLUGINS` in `plugin.py` (integration level, capabilities, license).
2. Use L1 unless the plugin has an explicit license and a stable contract.
3. If L2 is required, resolve the capability lazily at call time, probe for its presence, wrap every private call in try/except and fail with a structured error when it is unavailable (the prompt enhancer lookup in `graph/executor.py` is the pattern).
4. Add tests with a stub host (see `tests/test_graph_executor.py`) and a live smoke check.
