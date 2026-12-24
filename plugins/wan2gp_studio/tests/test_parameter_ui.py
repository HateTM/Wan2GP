"""Unit checks for the 1.7 parameter layer (ST17-14).

The Studio frontend has no build step, so these tests load the shipped browser
modules in Node exactly as the page does (`require` on the same files) and
assert the behaviour the ТЗ calls out: schema built from API metadata, numeric
validation against declared ranges, enum handling, defaults, reset scoping,
unknown-parameter preservation, model switching and control markup.

Anything that needs layout stays in the Playwright suite (e2e/).
"""
import json
import os
import shutil
import subprocess

import pytest

TESTS_DIR = os.path.dirname(os.path.abspath(__file__))
PLUGIN_DIR = os.path.dirname(TESTS_DIR)
ASSETS = os.path.join(PLUGIN_DIR, "web", "assets")

HARNESS = r"""
const path = require("path");
const base = process.argv[2];
const P = require(path.join(base, "parameter-schema.js"));
const Store = require(path.join(base, "parameter-state.js"));
const C = require(path.join(base, "controls.js"));

const videoDetail = {
  model: { name: "Stub T2V" },
  metadata: { inputs: ["text"], outputs: ["video"], fps: 16, frames_minimum: 1, frames_maximum: 81, frames_steps: 4 },
  defaults: {
    prompt: "", negative_prompt: "", resolution: "832x480", video_length: 81, num_inference_steps: 30,
    guidance_scale: 5, flow_shift: 3, denoising_strength: 1, seed: -1, batch_size: 1, image_guide: null
  }
};
const videoCatalog = {
  capabilities: { outputs: ["video"], inputs: ["text"], lora: true },
  native_settings: [
    { key: "guidance_scale", label: "Guidance scale", type: "number", min: 0, max: 20, step: 0.5 },
    { key: "flow_shift", label: "Flow shift", type: "number", min: 1, max: 12, step: 0.1 },
    { key: "sliding_window_size", label: "Sliding window", type: "integer", min: 17, max: 1024, step: 8 }
  ],
  resolution_choices: [{ label: "832x480", value: "832x480" }, { label: "1280x720", value: "1280x720" }]
};
const imageDetail = {
  model: { name: "Stub Image" },
  metadata: { inputs: ["text"], outputs: ["image"] },
  defaults: { prompt: "", resolution: "1024x1024", num_inference_steps: 8, seed: -1, batch_size: 1 }
};

function schemaFor(detail, catalog, settings) {
  return P.buildSchema({
    metadata: detail.metadata,
    caps: (catalog && catalog.capabilities) || {},
    defaults: detail.defaults,
    settings: settings || detail.defaults,
    nativeSettings: (catalog && catalog.native_settings) || [],
    resolutionChoices: (catalog && catalog.resolution_choices) || []
  });
}

const checks = {
  schema_uses_api_ranges() {
    const s = schemaFor(videoDetail, videoCatalog);
    const g = s.byKey.guidance_scale ? s.params.find((p) => p.key === "guidance_scale") : null;
    if (!g) return "guidance_scale missing";
    if (g.min !== 0 || g.max !== 20 || g.step !== 0.5) return "range not taken from native_settings: " + JSON.stringify(g);
    if (g.label !== "Guidance scale") return "API label not preferred";
    return true;
  },

  schema_core_fallback() {
    const s = schemaFor(videoDetail, null);
    const keys = s.params.map((p) => p.key);
    ["resolution", "video_length", "num_inference_steps", "seed", "batch_size"].forEach((key) => {
      if (keys.indexOf(key) < 0) throw new Error("missing core key " + key);
    });
    if (keys.indexOf("force_fps") >= 0) throw new Error("force_fps invented without a model default");
    const frames = s.params.find((p) => p.key === "video_length");
    if (frames.min !== 1 || frames.max !== 81 || frames.step !== 4) throw new Error("frame bounds not from metadata: " + JSON.stringify(frames));
    return true;
  },

  schema_is_model_specific() {
    const video = schemaFor(videoDetail, videoCatalog).params.map((p) => p.key);
    const image = schemaFor(imageDetail, null).params.map((p) => p.key);
    if (video.join() === image.join()) return "video and image models produced the same parameter set";
    if (image.indexOf("video_length") >= 0) return "image model exposes video_length";
    if (video.indexOf("video_length") < 0) return "video model hides video_length";
    return true;
  },

  schema_has_no_duplicates() {
    const keys = schemaFor(videoDetail, videoCatalog).params.map((p) => p.key);
    if (new Set(keys).size !== keys.length) return "duplicate keys: " + keys.join(",");
    return true;
  },

  schema_never_invents_defaults() {
    const s = P.buildSchema({
      metadata: {}, caps: {}, defaults: {}, settings: {},
      nativeSettings: [{ key: "mystery", label: "Mystery", type: "number" }]
    });
    const param = s.params.find((p) => p.key === "mystery");
    if (!param) return "native setting dropped";
    if (param.default !== undefined) return "invented default " + param.default;
    if (param.min !== null || param.max !== null) return "invented range";
    return true;
  },

  schema_drops_media_and_prompt_keys() {
    const keys = schemaFor(videoDetail, videoCatalog).params.map((p) => p.key);
    ["prompt", "negative_prompt", "image_guide", "model_type"].forEach((key) => {
      if (keys.indexOf(key) >= 0) throw new Error(key + " must not be a schema parameter");
    });
    return true;
  },

  validation_rejects_out_of_range() {
    const param = { key: "steps", label: "Steps", type: "integer", min: 1, max: 10, step: 1 };
    if (P.coerce(param, "0").ok) return "0 accepted below min";
    if (P.coerce(param, "11").ok) return "11 accepted above max";
    if (P.coerce(param, "3.5").ok) return "3.5 accepted for an integer";
    if (P.coerce(param, "abc").ok) return "text accepted for an integer";
    const ok = P.coerce(param, "7");
    if (!ok.ok || ok.value !== 7) return "valid value rejected";
    return true;
  },

  validation_keeps_precision() {
    const param = { key: "guidance", type: "number", min: 0, max: 20, step: 0.05 };
    const result = P.coerce(param, "7.35");
    if (!result.ok || result.value !== 7.35) return "precision lost: " + result.value;
    if (String(result.value).length > 5) return "unexpected rounding " + result.value;
    if (P.roundToStep(1.004, 0.01) !== 1) return "step rounding off";
    return true;
  },

  validation_enum_and_boolean() {
    const param = { key: "sampler", type: "enum", choices: [{ label: "Euler", value: "euler" }, { label: "DPM", value: "dpm" }] };
    if (!P.coerce(param, "euler").ok) return "declared enum value rejected";
    if (P.coerce(param, "nope").ok) return "unknown enum value accepted";
    const flag = P.coerce({ key: "x", type: "boolean" }, "true");
    if (!flag.ok || flag.value !== true) return "boolean coercion broken";
    return true;
  },

  choicesKeepUnknownCurrentValue() {
    const param = { key: "resolution", type: "string", control: "select", choices: [{ label: "832x480", value: "832x480" }] };
    const markup = C.bodyMarkup(param, "4096x4096");
    if (markup.indexOf('value="4096x4096" selected') < 0) return "current value dropped from the select";
    return true;
  },

  markup_covers_every_control_type() {
    const cases = {
      toggle: { key: "a", type: "boolean" },
      stepper: { key: "b", type: "integer", control: "stepper", min: 1, step: 1 },
      slider: { key: "c", type: "number", control: "slider", min: 0, max: 1, step: 0.01 },
      select: { key: "d", type: "string", choices: [{ label: "x", value: "x" }] },
      text: { key: "e", type: "string" },
      number: { key: "f", type: "number", control: "slider" }
    };
    const expected = { toggle: 'role="switch"', stepper: 'type="number"', slider: 'type="range"', select: "<select", text: 'type="text"', number: 'type="number"' };
    Object.keys(cases).forEach((name) => {
      const markup = C.bodyMarkup(cases[name], "");
      if (markup.indexOf(expected[name]) < 0) throw new Error(name + " markup is " + markup);
    });
    if (C.controlFor(cases.number) !== "number") throw new Error("slider without bounds must degrade to a number field");
    return true;
  },

  markup_escapes_html() {
    const markup = C.fieldMarkup({ key: "x", label: "<script>alert(1)</script>", type: "string", description: "<img src=x>" }, "", false);
    if (markup.indexOf("<script>") >= 0 || markup.indexOf("<img src=x>") >= 0) return "unescaped markup";
    if (markup.indexOf("&lt;script&gt;") < 0) return "escaping missing";
    return true;
  },

  markup_exposes_modified_state() {
    const param = { key: "steps", label: "Steps", type: "integer", min: 1 };
    const clean = C.fieldMarkup(param, 20, false);
    const dirty = C.fieldMarkup(param, 30, true);
    if (!/data-action="reset-field"[^>]*hidden/.test(clean)) return "reset button visible on an unmodified field";
    if (/data-action="reset-field"[^>]*hidden/.test(dirty)) return "reset button hidden on a modified field";
    if (dirty.indexOf(">Modified<") < 0) return "no Modified badge";
    return true;
  },

  state_tracks_modified() {
    const schema = schemaFor(videoDetail, videoCatalog);
    const store = Store.create({ settings: videoDetail.defaults, defaults: videoDetail.defaults, params: schema.params });
    if (store.isModified("num_inference_steps")) return "fresh defaults reported as modified";
    store.setValue("num_inference_steps", 40);
    if (!store.isModified("num_inference_steps")) return "edit not detected";
    store.resetField("num_inference_steps");
    if (store.value("num_inference_steps") !== 30) return "reset did not restore the default";
    if (store.isModified("num_inference_steps")) return "reset field still marked modified";
    return true;
  },

  reset_field_is_scoped() {
    const schema = schemaFor(videoDetail, videoCatalog);
    const store = Store.create({ settings: videoDetail.defaults, defaults: videoDetail.defaults, params: schema.params });
    store.setValue("num_inference_steps", 40);
    store.setValue("seed", 1234);
    store.resetField("num_inference_steps");
    if (store.value("seed") !== 1234) return "reset touched another field";
    return true;
  },

  reset_group_is_scoped() {
    const schema = schemaFor(videoDetail, videoCatalog);
    const store = Store.create({ settings: videoDetail.defaults, defaults: videoDetail.defaults, params: schema.params });
    store.setValue("num_inference_steps", 40);
    store.setValue("seed", 1234);
    store.setValue("resolution", "1280x720");
    const group = store.params.filter((p) => p.group === "sampling").map((p) => p.key);
    store.resetGroup("sampling");
    if (store.value("num_inference_steps") !== 30 || store.value("seed") !== -1) return "sampling group not reset";
    if (store.value("resolution") !== "1280x720") return "reset leaked into the generation group";
    return true;
  },

  reset_all_keeps_unknown_and_media() {
    const schema = schemaFor(videoDetail, videoCatalog);
    const settings = Object.assign({}, videoDetail.defaults, { plugin_private: { a: 1 }, image_guide: "C:/media/seed.png" });
    const store = Store.create({ settings: settings, defaults: videoDetail.defaults, params: schema.params });
    store.setValue("num_inference_steps", 40);
    store.setValue("resolution", "1280x720");
    store.resetAll();
    if (store.value("num_inference_steps") !== 30) return "resetAll did not restore defaults";
    if (store.value("resolution") !== "832x480") return "resetAll did not restore resolution";
    if (!store.settings.plugin_private) return "unknown key destroyed by resetAll";
    if (store.settings.image_guide !== "C:/media/seed.png") return "attached media destroyed by resetAll";
    if (store.unknownKeys().indexOf("plugin_private") < 0) return "unknown key no longer reported";
    return true;
  },

  edits_never_drop_unknown_keys() {
    const schema = schemaFor(videoDetail, videoCatalog);
    const settings = Object.assign({}, videoDetail.defaults, { plugin_private: { a: 1 } });
    const store = Store.create({ settings: settings, defaults: videoDetail.defaults, params: schema.params });
    store.setValue("num_inference_steps", 40);
    if (!store.settings.plugin_private) return "edit removed an unknown key";
    store.resetField("num_inference_steps");
    if (!store.settings.plugin_private) return "reset removed an unknown key";
    return true;
  },

  custom_settings_bucket() {
    const params = [P.mergeDef("my_extra", { key: "my_extra", label: "Mine", type: "number", custom: true }, {})];
    const store = Store.create({ settings: { custom_settings: {} }, defaults: { custom_settings: {} }, params: params });
    store.setValue("my_extra", 7);
    if (!store.settings.custom_settings || store.settings.custom_settings.my_extra !== 7) return "custom parameter not written to custom_settings";
    if (store.settings.my_extra !== undefined) return "custom parameter leaked to the top level";
    return true;
  },

  model_switch_keeps_everything() {
    const nextSchema = schemaFor(imageDetail, null);
    const previous = {
      resolution: "1280x720", video_length: 81, seed: 42, image_guide: "C:/m/a.png",
      plugin_private: 1, model_type: "video", settings_version: 3
    };
    const result = P.reconcileForModel(previous, nextSchema, imageDetail.defaults);
    if (result.settings.resolution !== "1280x720") return "compatible value lost";
    if (result.settings.seed !== 42) return "compatible seed lost";
    if (result.settings.video_length !== 81) return "unsupported value dropped instead of reported";
    if (result.conflicts.indexOf("video_length") < 0) return "unsupported key not reported";
    if (result.preserved.indexOf("image_guide") < 0) return "media key not reported as preserved";
    if (result.settings.plugin_private !== 1) return "unknown key lost on model switch";
    if (result.settings.num_inference_steps !== 8) return "new defaults missing";
    return true;
  },

  media_slots_map_to_native_keys() {
    const slots = P.mediaSlotsFor({ metadata: { inputs: ["image", "text"] }, defaults: { image_guide: "C:/m/seed.png" } });
    if (slots.length !== 1) return "text role rendered as a media slot: " + JSON.stringify(slots);
    if (slots[0].key !== "image_guide") return "wrong attachment key";
    if (slots[0].value !== "C:/m/seed.png") return "current value not exposed";
    if (slots[0].accept !== "image/*") return "accept filter missing";
    return true;
  },

  json_roundtrip_is_detached() {
    const schema = schemaFor(videoDetail, videoCatalog);
    const store = Store.create({ settings: videoDetail.defaults, defaults: videoDetail.defaults, params: schema.params });
    const snapshot = store.toJSON();
    snapshot.num_inference_steps = 999;
    if (store.value("num_inference_steps") === 999) return "toJSON returned a live reference";
    return true;
  },

  schema_for_catalog_model() {
    const schema = P.schemaForModel({ model: videoCatalog, settings: { guidance_scale: 7 } });
    const guidance = schema.byKey.guidance_scale;
    if (!guidance) return "native setting missing from the catalog schema";
    if (guidance.max !== 20) return "declared range lost";
    if (guidance.value !== 7) return "explicit value lost";
    if (schema.byKey.prompt) return "prompt must never be a parameter";
    return true;
  },

  parameter_state_vocabulary() {
    const schema = schemaFor(videoDetail, videoCatalog);
    const store = Store.create({ settings: videoDetail.defaults, defaults: videoDetail.defaults, params: schema.params });
    if (store.stateOf("num_inference_steps") !== "default") return "fresh default state wrong";
    store.setValue("num_inference_steps", 40);
    if (store.stateOf("num_inference_steps") !== "modified") return "modified state not detected";
    if (store.stateOf("num_inference_steps", { inherited: ["num_inference_steps"] }) !== "inherited") return "inherited must win over modified";
    if (store.stateOf("num_inference_steps", { unsupported: ["num_inference_steps"] }) !== "unsupported") return "unsupported must win over modified";
    if (store.stateOf("num_inference_steps", { inherited: [], unsupported: [] }) !== "modified") return "empty options changed the state";
    return true;
  },

  inherited_badge_markup() {
    const param = { key: "prompt", label: "Prompt", type: "string" };
    const inherited = C.fieldMarkup(param, "x", { inherited: true, modified: true }, "ctl-");
    if (inherited.indexOf("From node") < 0) return "inherited badge missing";
    if (inherited.indexOf('data-inherited="1"') < 0) return "inherited attribute missing";
    if (!/data-action="reset-field"[^>]*hidden/.test(inherited)) return "reset must stay hidden for an inherited field";
    const unsupported = C.fieldMarkup(param, "x", { unsupported: true }, "ctl-");
    if (unsupported.indexOf("Not supported") < 0) return "unsupported badge missing";
    return true;
  },

  id_prefix_is_honoured() {
    const markup = C.fieldMarkup({ key: "guidance_scale", label: "G", type: "number", min: 0, max: 20 }, 5, false, "editNative_");
    if (markup.indexOf('id="editNative_guidance_scale"') < 0) return "prefix not applied: " + markup.slice(0, 140);
    if (markup.indexOf('id="ctl-') >= 0) return "default prefix leaked into the control";
    return true;
  }
};

const result = {};
Object.keys(checks).forEach((name) => {
  try {
    const outcome = checks[name]();
    result[name] = outcome === true ? { ok: true } : { ok: false, detail: String(outcome) };
  } catch (error) {
    result[name] = { ok: false, detail: String(error && error.message ? error.message : error) };
  }
});
process.stdout.write(JSON.stringify(result));
"""


@pytest.fixture(scope="module")
def results(tmp_path_factory):
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not available")
    harness = tmp_path_factory.mktemp("harness") / "checks.js"
    harness.write_text(HARNESS, encoding="utf-8")
    completed = subprocess.run(
        [node, str(harness), ASSETS],
        capture_output=True, text=True, timeout=120,
    )
    assert completed.returncode == 0, completed.stderr[:2000]
    return json.loads(completed.stdout)


def _names(results_map):
    return sorted(results_map.keys())


@pytest.mark.parametrize("check", [
    "schema_uses_api_ranges",
    "schema_core_fallback",
    "schema_is_model_specific",
    "schema_has_no_duplicates",
    "schema_never_invents_defaults",
    "schema_drops_media_and_prompt_keys",
    "validation_rejects_out_of_range",
    "validation_keeps_precision",
    "validation_enum_and_boolean",
    "choicesKeepUnknownCurrentValue",
    "markup_covers_every_control_type",
    "markup_escapes_html",
    "markup_exposes_modified_state",
    "state_tracks_modified",
    "reset_field_is_scoped",
    "reset_group_is_scoped",
    "reset_all_keeps_unknown_and_media",
    "edits_never_drop_unknown_keys",
    "custom_settings_bucket",
    "model_switch_keeps_everything",
    "media_slots_map_to_native_keys",
    "json_roundtrip_is_detached",
    "schema_for_catalog_model",
    "id_prefix_is_honoured",
    "parameter_state_vocabulary",
    "inherited_badge_markup",
])
def test_parameter_layer(check, results):
    assert check in results, f"harness produced no result for {check}; got {_names(results)}"
    assert results[check]["ok"], results[check].get("detail", "")


def test_generate_view_uses_the_shared_renderer():
    with open(os.path.join(ASSETS, "generate.js"), encoding="utf-8") as handle:
        source = handle.read()
    assert "Controls.mount(" in source
    assert "P.buildSchema(" in source
    assert "Store.create(" in source
    # the advanced JSON editor must stay wired both ways
    assert '("generate-settings-json")' in source
    assert "applyJsonText" in source


def test_index_loads_modules_before_generate():
    with open(os.path.join(PLUGIN_DIR, "web", "index.html"), encoding="utf-8") as handle:
        html = handle.read()
    order = ["parameter-schema.js", "parameter-state.js", "controls.js", "generate.js"]
    positions = [html.find("assets/" + name) for name in order]
    assert all(position >= 0 for position in positions), positions
    assert positions == sorted(positions), "modules must load in dependency order"
    assert "controls.css" in html


def test_canvas_reuses_the_shared_parameter_layer():
    """ST17-05: the workflow inspector renders native parameters with the same
    adapter as Generate instead of keeping its own copy of schema parsing."""
    with open(os.path.join(ASSETS, "canvas.js"), encoding="utf-8") as handle:
        canvas = handle.read()
    assert "window.WanGPStudioParameters" in canvas
    assert "window.WanGPStudioControls" in canvas
    assert "window.WanGPStudioParameterState" in canvas
    assert "schemaForModel(" in canvas
    assert "inspectorMarkup(" in canvas
    assert "Store.create(" in canvas
    # the native block no longer reads its values through the legacy id helper
    read_block = canvas.split("function readNativeSettings", 1)[1].split("function uid(", 1)[0]
    assert "nativeSettingId(" not in read_block
    assert '[data-field=' in read_block


def test_canvas_frame_inlines_the_shared_modules():
    with open(os.path.join(ASSETS, "workflow.js"), encoding="utf-8") as handle:
        host = handle.read()
    for name in ("parameter-schema.js", "parameter-state.js", "controls.js", "controls.css"):
        assert name in host, name
    # a sandboxed srcdoc frame cannot fetch for itself: sources are concatenated
    assert "[schemaJs, stateJs, controlsJs, js].join" in host


def test_reset_and_advanced_exist_in_the_view():
    with open(os.path.join(PLUGIN_DIR, "web", "index.html"), encoding="utf-8") as handle:
        html = handle.read()
    for marker in ('id="generate-inspector"', 'id="generate-reset-all"', 'id="generate-settings-json"',
                   'id="generate-json-error"', 'id="generate-unknown-count"'):
        assert marker in html, marker
