// WanGP Studio 1.7 - parameter schema adapter (ST17-02 / ST17-03).
//
// One place that turns WanGP metadata into the descriptor list the controls
// renderer consumes. WanGP stays the only source of truth for *values*:
// defaults come from `/api/models/<type>` (factory settings), ranges / steps /
// enum choices come from the workflow catalog's `native_settings` (which is
// built from `shared/extra_settings.py` + the model definition), resolution
// choices come from the catalog too.
//
// What this file adds is presentation only: which section a key belongs to and
// a label/description for the handful of core generation keys that WanGP does
// not describe as "extra settings" (resolution, frames, steps, seed, ...).
// Nothing here invents a default, an enum list or a numeric limit that WanGP
// does not already declare - and parameters unknown to both sources are never
// touched, they travel through Advanced JSON untouched.
(function (root, factory) {
  const api = factory();
  if (typeof module === "object" && module.exports) module.exports = api;
  if (root) root.WanGPStudioParameters = api;
})(typeof globalThis !== "undefined" ? globalThis : this, function () {
  "use strict";

  // ---------------------------------------------------------------------
  // sections (order = display order)
  // ---------------------------------------------------------------------
  const GROUPS = [
    { id: "generation", label: "Generation", hint: "Output size and batch" },
    { id: "motion", label: "Motion", hint: "Frames, rate, sliding window" },
    { id: "sampling", label: "Sampling", hint: "Steps, solver, guidance, seed" },
    { id: "guidance", label: "Inputs & conditioning", hint: "Reference and control strength" },
    { id: "performance", label: "Performance", hint: "Attention, caching, LoRA weight" },
    { id: "model", label: "Model options", hint: "Model-specific WanGP settings" }
  ];
  const GROUP_ORDER = GROUPS.map((group) => group.id);

  // Presentation for the core queue keys. `type`/`min`/`max`/`step`/`choices`
  // are only a fallback: whenever the model definition exposes the key through
  // `native_settings`, that definition wins (see mergeDef).
  const CORE = {
    resolution: {
      label: "Resolution", group: "generation", control: "select", type: "string",
      description: "Output size. The list is the model's own resolution catalogue."
    },
    batch_size: {
      label: "Batch size", group: "generation", control: "stepper", type: "integer", min: 1,
      description: "How many variations this task submits."
    },
    num_inference_steps: {
      label: "Steps", group: "sampling", control: "stepper", type: "integer", min: 1,
      description: "Denoising steps. More steps cost proportionally more time."
    },
    seed: {
      label: "Seed", group: "sampling", control: "seed", type: "integer",
      description: "-1 draws a fresh random seed on every run."
    },
    sample_solver: {
      label: "Sampler", group: "sampling", control: "select", type: "string",
      description: "Sampling solver exposed by this model."
    },
    flow_shift: {
      label: "Shift", group: "sampling", control: "slider", type: "number",
      description: "Flow-matching shift."
    },
    denoising_strength: {
      label: "Denoise strength", group: "sampling", control: "slider", type: "number",
      description: "How much of the input is repainted."
    },
    guidance_scale: {
      label: "Guidance", group: "sampling", control: "slider", type: "number",
      description: "Classifier-free guidance scale."
    },
    video_length: {
      label: "Frames", group: "motion", control: "stepper", type: "integer", unit: "frames",
      description: "Number of frames to generate."
    },
    duration_seconds: {
      label: "Duration", group: "motion", control: "number", type: "number", min: 0, unit: "s",
      description: "Requested clip length; the model converts it to frames."
    },
    force_fps: {
      label: "FPS", group: "motion", control: "text", type: "string",
      description: "Playback rate. Empty keeps the model default."
    }
  };

  const VIDEO_ONLY = { video_length: true, duration_seconds: true, force_fps: true };

  // WanGP attachment keys the queue consumes as-is (wgp.py ATTACHMENT_KEYS).
  const INPUT_KEY_BY_ROLE = {
    image: "image_guide",
    video: "video_guide",
    audio: "audio_guide",
    text: ""
  };
  const ACCEPT_BY_ROLE = { image: "image/*", video: "video/*", audio: "audio/*" };
  // WanGP's native ATTACHMENT_KEYS (wgp.py). An explicit list on purpose: a
  // prefix rule such as /^video_/ also matches generation keys like
  // `video_length`, which must stay ordinary parameters.
  const ATTACHMENT_KEYS = {
    image_start: true, image_end: true, image_refs: true, image_guide: true, image_mask: true,
    video_guide: true, video_guide2: true, video_guide3: true, video_mask: true, video_source: true,
    audio_guide: true, audio_guide2: true, audio_guide3: true, audio_source: true,
    custom_guide: true, replace_voice_sample: true, replace_voice_sample2: true,
    postprocessing_reference_images: true,
    keep_frames_video_source: true, keep_frames_video_guide: true
  };

  function isMediaKey(key) {
    return Boolean(ATTACHMENT_KEYS[key]);
  }
  const ROLE_LABEL = { image: "Image guide", video: "Video guide", audio: "Audio guide" };
  const ROLE_PURPOSE = {
    image: "First frame / reference still for this run.",
    video: "Motion or structure the model should follow.",
    audio: "Voice or soundtrack the model should match."
  };

  // Keys WanGP owns outside the parameter list (prompt block, media slots).
  const NON_PARAMETER_KEYS = {
    prompt: true, negative_prompt: true, alt_prompt: true, client_id: true,
    settings_version: true, model_type: true, custom_settings: true,
    activated_loras: true, loras_multipliers: true, image_mode: true
  };

  function isPlainObject(value) {
    return Boolean(value) && typeof value === "object" && !Array.isArray(value);
  }

  function own(object, key) {
    return Boolean(object) && Object.prototype.hasOwnProperty.call(object, key);
  }

  function asList(value) {
    if (Array.isArray(value)) return value.slice();
    if (value === undefined || value === null || value === "") return [];
    return [value];
  }

  function normalizeType(type) {
    const text = String(type || "").toLowerCase();
    if (text === "int" || text === "integer") return "integer";
    if (text === "float" || text === "double") return "number";
    if (text === "bool" || text === "boolean") return "boolean";
    return text || "string";
  }

  // Section for a key the model exposes through `native_settings`. Purely
  // presentational: no behaviour depends on the section a key lands in.
  function groupForKey(key) {
    if (CORE[key] && CORE[key].group) return CORE[key].group;
    const name = String(key || "");
    if (/^(sliding_window|sub_parallel|riflex|duration|video_length|force_fps)/i.test(name) || /motion/i.test(name)) return "motion";
    if (/^(skip_steps|override_attention|attention|cache|perturbation|apg|cfg_star|cfg_zero|lora)/i.test(name)) return "performance";
    if (/^(mask|masking|control_net|image_refs|audio_|video_guide|guide|denoising|input_video)/i.test(name)) return "guidance";
    if (/(steps|solver|scheduler|seed|guidance|scale|shift|temperature|top_|sigmas|sampling|switch_threshold)/i.test(name)) return "sampling";
    if (/^(resolution|batch)/i.test(name)) return "generation";
    return "model";
  }

  // ---------------------------------------------------------------------
  // numbers: validate against what WanGP declared, never silently clamp
  // ---------------------------------------------------------------------
  function decimalsOf(step) {
    if (step === undefined || step === null || step === "") return 0;
    const text = String(step);
    const dot = text.indexOf(".");
    return dot < 0 ? 0 : text.length - dot - 1;
  }

  function roundToStep(value, step) {
    if (!step || step === "any") return value;
    const numeric = Number(step);
    if (!isFinite(numeric) || numeric <= 0) return value;
    const decimals = Math.min(decimalsOf(step), 6);
    const snapped = Math.round(value / numeric) * numeric;
    return Number(snapped.toFixed(decimals));
  }

  // {ok, value, error} - the renderer shows `error` and keeps the last good
  // value, so a rejected keystroke can never corrupt the settings object.
  function coerce(descriptor, raw) {
    const type = normalizeType(descriptor && descriptor.type);
    if (raw === undefined || raw === null) return { ok: true, value: null };
    if (type === "boolean") {
      if (typeof raw === "boolean") return { ok: true, value: raw };
      const text = String(raw).trim().toLowerCase();
      return { ok: true, value: text === "1" || text === "true" || text === "on" };
    }
    if (type === "integer" || type === "number") {
      if (typeof raw === "string" && raw.trim() === "") return { ok: true, value: "" };
      const numeric = Number(raw);
      if (!isFinite(numeric)) {
        return { ok: false, error: (descriptor.label || descriptor.key) + " must be a number" };
      }
      if (type === "integer" && !Number.isInteger(numeric)) {
        return { ok: false, error: (descriptor.label || descriptor.key) + " must be a whole number" };
      }
      const low = descriptor.min;
      const high = descriptor.max;
      if (low !== null && low !== undefined && numeric < low) {
        return { ok: false, error: (descriptor.label || descriptor.key) + " must be at least " + low };
      }
      if (high !== null && high !== undefined && numeric > high) {
        return { ok: false, error: (descriptor.label || descriptor.key) + " must be at most " + high };
      }
      return { ok: true, value: roundToStep(numeric, descriptor.step) };
    }
    if (type === "enum") {
      const choices = descriptor.choices || [];
      const text = String(raw);
      const hit = choices.some((choice) => String(choice.value) === text);
      if (!hit && choices.length) {
        return { ok: false, error: (descriptor.label || descriptor.key) + " has an unknown value" };
      }
      return { ok: true, value: text };
    }
    return { ok: true, value: typeof raw === "string" ? raw : String(raw) };
  }

  function valuesEqual(left, right, step) {
    if (left === right) return true;
    const bothNumeric = typeof left === "number" && typeof right === "number";
    if (bothNumeric) {
      const epsilon = step && isFinite(Number(step)) ? Math.abs(Number(step)) / 1000 : 1e-9;
      return Math.abs(left - right) <= epsilon;
    }
    if (left === undefined || left === null || left === "") return right === undefined || right === null || right === "";
    if (right === undefined || right === null || right === "") return false;
    return String(left) === String(right);
  }

  // ---------------------------------------------------------------------
  // schema
  // ---------------------------------------------------------------------
  function nativeIndex(nativeSettings) {
    const index = {};
    (Array.isArray(nativeSettings) ? nativeSettings : []).forEach((definition) => {
      if (definition && definition.key) index[definition.key] = definition;
    });
    return index;
  }

  function normalizeChoices(raw) {
    return (Array.isArray(raw) ? raw : []).map((choice) => {
      if (isPlainObject(choice)) {
        const value = own(choice, "value") ? choice.value : choice.id;
        return { label: String(choice.label === undefined ? value : choice.label), value: value === undefined ? "" : value };
      }
      return { label: String(choice), value: choice };
    });
  }

  // Merge the model's own definition over the presentation fallback.
  function mergeDef(key, definition, extra) {
    const core = CORE[key] || {};
    const hasApi = Boolean(definition);
    const type = hasApi ? normalizeType(definition.type) : normalizeType(core.type);
    const choices = hasApi ? normalizeChoices(definition.choices) : normalizeChoices(extra && extra.choices);
    let control = core.control || "";
    if (!control) {
      if (type === "boolean") control = "toggle";
      else if (choices.length) control = "select";
      else if (type === "integer" || type === "number") control = "number";
      else control = "text";
    }
    if (type === "enum" || (choices.length && control !== "toggle")) control = "select";
    return {
      key: String(key),
      label: (hasApi && definition.label) || core.label || String(key),
      description: core.description || "",
      group: groupForKey(key),
      type: type,
      control: control,
      unit: core.unit || "",
      min: hasApi && definition.min !== undefined && definition.min !== null ? Number(definition.min) : (core.min !== undefined ? core.min : null),
      max: hasApi && definition.max !== undefined && definition.max !== null ? Number(definition.max) : (core.max !== undefined ? core.max : null),
      step: hasApi && definition.step !== undefined && definition.step !== null ? definition.step : (core.step !== undefined ? core.step : null),
      choices: choices,
      custom: Boolean(definition && definition.custom),
      disabled: Boolean(definition && definition.disabled),
      source: hasApi ? "native" : "core",
      advanced: Boolean(hasApi && definition.advanced)
    };
  }

  function coreSupported(key, context) {
    if (VIDEO_ONLY[key] && !context.videoOutput) return false;
    if (key === "resolution" && context.fixedResolution && !context.resolutionChoices.length) return false;
    return true;
  }

  // input: {metadata, caps, defaults, settings, nativeSettings,
  //         resolutionChoices, loraSupported}
  function buildSchema(input) {
    input = input || {};
    const metadata = input.metadata || {};
    const caps = input.caps || {};
    const defaults = isPlainObject(input.defaults) ? input.defaults : {};
    const settings = isPlainObject(input.settings) ? input.settings : {};
    const outputs = asList(caps.outputs || metadata.outputs || metadata.main_output).map(String);
    const definitions = input.nativeSettings || caps.native_settings || [];
    const index = nativeIndex(definitions);
    const resolutionChoices = normalizeChoices(
      input.resolutionChoices || caps.resolution_choices || metadata.resolution_choices || []
    );
    const videoOutput = outputs.indexOf("video") >= 0 || outputs.indexOf("world") >= 0 || Boolean(metadata.fps);
    const context = {
      videoOutput: videoOutput,
      resolutionChoices: resolutionChoices,
      fixedResolution: Boolean(metadata.fixed_resolution)
    };

    const params = [];
    const seen = {};

    function push(descriptor, value, defaultValue) {
      if (seen[descriptor.key]) return;
      if (NON_PARAMETER_KEYS[descriptor.key]) return;
      if (isMediaKey(descriptor.key)) return;
      seen[descriptor.key] = true;
      descriptor.value = value;
      descriptor.default = defaultValue;
      descriptor.modified = own(settings, descriptor.key) && !valuesEqual(value, defaultValue, descriptor.step);
      descriptor.supported = true;
      params.push(descriptor);
    }

    // 1. core queue keys the model actually carries
    Object.keys(CORE).forEach((key) => {
      if (!coreSupported(key, context)) return;
      const known = own(defaults, key) || own(settings, key) || own(index, key);
      if (!known) return;
      const descriptor = mergeDef(key, index[key], { choices: key === "resolution" ? resolutionChoices : null });
      if (key === "resolution" && descriptor.choices.length === 0) descriptor.choices = resolutionChoices;
      if (key === "resolution" && descriptor.choices.length === 0) descriptor.control = "text";
      if (key === "video_length") applyFrameBounds(descriptor, metadata);
      if (key === "duration_seconds" && !own(defaults, key)) return;
      push(descriptor, pick(settings, defaults, key), defaults[key]);
    });

    // 2. everything the model definition declares as a native setting
    (Array.isArray(definitions) ? definitions : []).forEach((definition) => {
      if (!definition || !definition.key || seen[definition.key]) return;
      if (NON_PARAMETER_KEYS[definition.key]) return;
      if (definition.choices && !definition.choices.length) return;
      const descriptor = mergeDef(definition.key, definition, {});
      push(descriptor, pick(settings, defaults, definition.key), defaults[definition.key]);
    });

    const byKey = {};
    params.forEach((param) => { byKey[param.key] = param; });

    return {
      params: params,
      byKey: byKey,
      groups: groupParams(params),
      resolutionChoices: resolutionChoices,
      outputs: outputs,
      videoOutput: videoOutput,
      loraSupported: input.loraSupported !== undefined ? Boolean(input.loraSupported) : caps.lora !== false
    };
  }

  // Convenience wrapper for callers that hold a workflow-catalog model entry
  // (the canvas inspector) instead of the two Generate payloads. Same rules,
  // same sources - there is no second parsing path.
  function schemaForModel(input) {
    input = input || {};
    const model = input.model || {};
    const defaults = isPlainObject(input.defaults) ? input.defaults : (isPlainObject(model.defaults) ? model.defaults : {});
    return buildSchema({
      metadata: model.metadata || {},
      caps: model.capabilities || {},
      defaults: defaults,
      settings: input.settings || {},
      nativeSettings: model.native_settings || [],
      resolutionChoices: model.resolution_choices || [],
      loraSupported: model.lora_supported
    });
  }

  function pick(settings, defaults, key) {
    return own(settings, key) ? settings[key] : defaults[key];
  }

  function applyFrameBounds(descriptor, metadata) {
    const minimum = Number(metadata.frames_minimum);
    const maximum = Number(metadata.frames_maximum);
    const steps = Number(metadata.frames_steps);
    if (isFinite(minimum)) descriptor.min = minimum;
    if (isFinite(maximum) && maximum > 0) descriptor.max = maximum;
    if (isFinite(steps) && steps > 0) descriptor.step = steps;
    if (isFinite(metadata.fps) && metadata.fps) descriptor.description = descriptor.description + " Model default: " + metadata.fps + " fps.";
  }

  function groupParams(params) {
    const buckets = {};
    params.forEach((param) => {
      const id = GROUP_ORDER.indexOf(param.group) >= 0 ? param.group : "model";
      if (!buckets[id]) buckets[id] = [];
      buckets[id].push(param);
    });
    return GROUPS.filter((group) => buckets[group.id] && buckets[group.id].length).map((group) => ({
      id: group.id,
      label: group.label,
      hint: group.hint,
      params: buckets[group.id]
    }));
  }

  // ---------------------------------------------------------------------
  // media slots
  // ---------------------------------------------------------------------
  function mediaRoles(metadata, caps) {
    const mediaInputs = (caps && caps.media_inputs) || (metadata && metadata.media_inputs) || null;
    let roles = [];
    if (isPlainObject(mediaInputs)) {
      roles = Object.keys(mediaInputs).filter((role) => {
        const value = mediaInputs[role];
        if (isPlainObject(value)) return Object.keys(value).some((key) => Boolean(value[key]));
        return Boolean(value);
      });
    }
    if (!roles.length) roles = asList((metadata && metadata.inputs) || (caps && caps.inputs)).map(String);
    return roles.filter((role, position) => INPUT_KEY_BY_ROLE[role] && roles.indexOf(role) === position);
  }

  function mediaSlots(input) {
    input = input || {};
    const defaults = isPlainObject(input.defaults) ? input.defaults : {};
    const settings = isPlainObject(input.settings) ? input.settings : {};
    return mediaRoles(input.metadata, input.caps).map((role) => {
      const key = INPUT_KEY_BY_ROLE[role];
      const value = own(settings, key) ? settings[key] : defaults[key];
      return {
        role: role,
        key: key,
        label: ROLE_LABEL[role] || role,
        purpose: ROLE_PURPOSE[role] || "",
        accept: ACCEPT_BY_ROLE[role] || "",
        value: value === undefined || value === null ? "" : String(value)
      };
    });
  }

  function baseName(path) {
    const text = String(path || "");
    if (!text) return "";
    return text.split(/[\\/]/).filter(Boolean).pop() || text;
  }

  // ---------------------------------------------------------------------
  // model switching
  // ---------------------------------------------------------------------
  // Returns the settings to carry into `nextSchema`. Every previous key is
  // carried, including the ones the new model does not declare: losing a value
  // silently is worse than submitting one extra, and the Studio UI reports the
  // conflicting keys so the user can drop them on demand.
  function reconcileForModel(previousSettings, nextSchema, nextDefaults) {
    const previous = isPlainObject(previousSettings) ? previousSettings : {};
    const defaults = isPlainObject(nextDefaults) ? nextDefaults : {};
    const nextKeys = (nextSchema && nextSchema.byKey) || {};
    const carried = {};
    const conflicts = [];
    const preserved = [];
    Object.keys(previous).forEach((key) => {
      if (NON_PARAMETER_KEYS[key] && key !== "prompt" && key !== "negative_prompt") return;
      carried[key] = previous[key];
      if (!nextKeys[key] && !own(defaults, key)) {
        if (isMediaKey(key)) preserved.push(key);
        else conflicts.push(key);
      }
    });
    Object.keys(defaults).forEach((key) => {
      if (!own(carried, key)) carried[key] = defaults[key];
    });
    return { settings: carried, conflicts: conflicts, preserved: preserved };
  }

  return {
    GROUPS: GROUPS,
    GROUP_ORDER: GROUP_ORDER,
    CORE: CORE,
    INPUT_KEY_BY_ROLE: INPUT_KEY_BY_ROLE,
    ACCEPT_BY_ROLE: ACCEPT_BY_ROLE,
    NON_PARAMETER_KEYS: NON_PARAMETER_KEYS,
    buildSchema: buildSchema,
    schemaForModel: schemaForModel,
    mediaSlots: mediaRoles,
    mediaSlotsFor: mediaSlots,
    reconcileForModel: reconcileForModel,
    mergeDef: mergeDef,
    groupForKey: groupForKey,
    coerce: coerce,
    valuesEqual: valuesEqual,
    roundToStep: roundToStep,
    normalizeChoices: normalizeChoices,
    normalizeType: normalizeType,
    baseName: baseName,
    isMediaKey: isMediaKey,
    own: own,
    asList: asList,
    isPlainObject: isPlainObject
  };
});
