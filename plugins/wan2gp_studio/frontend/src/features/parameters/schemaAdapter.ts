// Schema adapter for Studio Generate (ported from Studio 1.7 parameter-schema.js).
// Values come from WanGP factory defaults; ranges/choices/custom flags come from
// native_settings built on the backend without wan2gp-wanflow-ui.
import type { ChoiceItem, ModelDetailResponse, NativeSettingDescriptor } from "../../api/types";

export interface ParameterGroupDef {
  id: string;
  label: string;
  hint: string;
}

export const GROUPS: ParameterGroupDef[] = [
  { id: "generation", label: "Generation", hint: "Output size and batch" },
  { id: "motion", label: "Motion", hint: "Frames, rate, sliding window" },
  { id: "sampling", label: "Sampling", hint: "Steps, solver, guidance, seed" },
  { id: "guidance", label: "Inputs & conditioning", hint: "Reference and control strength" },
  { id: "performance", label: "Performance", hint: "Attention, caching, LoRA weight" },
  { id: "model", label: "Model options", hint: "Model-specific WanGP settings" },
];

export const GROUP_ORDER = GROUPS.map((group) => group.id);

export type ControlKind = "toggle" | "select" | "slider" | "stepper" | "number" | "text" | "textarea" | "seed" | "color";

export interface ParameterDescriptor {
  key: string;
  label: string;
  description: string;
  group: string;
  type: string;
  control: ControlKind | string;
  unit: string;
  min: number | null;
  max: number | null;
  step: number | string | null;
  choices: ChoiceItem[];
  custom: boolean;
  disabled: boolean;
  default: unknown;
  source: "native" | "core";
}

interface CoreSpec {
  label: string;
  group: string;
  control: string;
  type: string;
  min?: number;
  max?: number;
  unit?: string;
  description: string;
}

export const CORE: Record<string, CoreSpec> = {
  resolution: {
    label: "Resolution",
    group: "generation",
    control: "select",
    type: "string",
    description: "Output size. The list is the model's own resolution catalogue.",
  },
  batch_size: {
    label: "Batch size",
    group: "generation",
    control: "stepper",
    type: "integer",
    min: 1,
    description: "How many variations this task submits.",
  },
  num_inference_steps: {
    label: "Steps",
    group: "sampling",
    control: "stepper",
    type: "integer",
    min: 1,
    description: "Denoising steps. More steps cost proportionally more time.",
  },
  seed: {
    label: "Seed",
    group: "sampling",
    control: "seed",
    type: "integer",
    description: "-1 draws a fresh random seed on every run.",
  },
  sample_solver: {
    label: "Sampler",
    group: "sampling",
    control: "select",
    type: "string",
    description: "Sampling solver exposed by this model.",
  },
  flow_shift: {
    label: "Shift",
    group: "sampling",
    control: "slider",
    type: "number",
    description: "Flow-matching shift.",
  },
  denoising_strength: {
    label: "Denoise strength",
    group: "sampling",
    control: "slider",
    type: "number",
    description: "How much of the input is repainted.",
  },
  guidance_scale: {
    label: "Guidance",
    group: "sampling",
    control: "slider",
    type: "number",
    description: "Classifier-free guidance scale.",
  },
  video_length: {
    label: "Frames",
    group: "motion",
    control: "stepper",
    type: "integer",
    unit: "frames",
    description: "Number of frames to generate.",
  },
  duration_seconds: {
    label: "Duration",
    group: "motion",
    control: "number",
    type: "number",
    min: 0,
    unit: "s",
    description: "Requested clip length; the model converts it to frames.",
  },
  force_fps: {
    label: "FPS",
    group: "motion",
    control: "text",
    type: "string",
    description: "Playback rate. Empty keeps the model default.",
  },
};

const VIDEO_ONLY: Record<string, boolean> = { video_length: true, duration_seconds: true, force_fps: true };

// Native WanGP ATTACHMENT_KEYS (wgp.py). Explicit list: a prefix rule such as
// /^video_/ would also match generation settings like video_length.
export const ATTACHMENT_KEY_SET: ReadonlySet<string> = new Set([
  "image_start", "image_end", "image_refs", "image_guide", "image_mask",
  "video_guide", "video_guide2", "video_guide3", "video_mask", "video_source",
  "audio_guide", "audio_guide2", "audio_guide3", "audio_source",
  "custom_guide", "replace_voice_sample", "replace_voice_sample2",
  "postprocessing_reference_images",
  "keep_frames_video_source", "keep_frames_video_guide",
]);

export const NON_PARAMETER_KEYS: Record<string, boolean> = {
  prompt: true, negative_prompt: true, alt_prompt: true, client_id: true,
  settings_version: true, model_type: true, custom_settings: true,
  activated_loras: true, loras_multipliers: true, image_mode: true,
};

export function isPlainObject(value: unknown): value is Record<string, unknown> {
  return Boolean(value) && typeof value === "object" && !Array.isArray(value);
}

export function own(object: unknown, key: string): boolean {
  return Boolean(object) && typeof object === "object" && Object.prototype.hasOwnProperty.call(object, key);
}

export function asList(value: unknown): unknown[] {
  if (Array.isArray(value)) return value.slice();
  if (value === undefined || value === null || value === "") return [];
  return [value];
}

export function normalizeType(type: unknown): string {
  const text = String(type || "").toLowerCase();
  if (text === "int" || text === "integer") return "integer";
  if (text === "float" || text === "double") return "number";
  if (text === "bool" || text === "boolean") return "boolean";
  return text || "string";
}

export function isMediaKey(key: string): boolean {
  return ATTACHMENT_KEY_SET.has(key);
}

export function groupForKey(key: string): string {
  if (CORE[key]?.group) return CORE[key].group;
  const name = String(key || "");
  if (name === "prompt_enhancer") return "sampling";
  if (/^(sliding_window|sub_parallel|riflex|duration|video_length|force_fps)/i.test(name) || /motion/i.test(name)) return "motion";
  if (/^(skip_steps|override_attention|attention|cache|perturbation|apg|cfg_star|cfg_zero|lora)/i.test(name)) return "performance";
  if (/^(mask|masking|control_net|image_refs|audio_|video_guide|guide|denoising|input_video)/i.test(name)) return "guidance";
  if (/(steps|solver|scheduler|seed|guidance|scale|shift|temperature|top_|sigmas|sampling|switch_threshold)/i.test(name)) return "sampling";
  if (/^(resolution|batch)/i.test(name)) return "generation";
  return "model";
}

function decimalsOf(step: number | string | null | undefined): number {
  if (step === undefined || step === null || step === "") return 0;
  const text = String(step);
  const dot = text.indexOf(".");
  return dot < 0 ? 0 : Math.min(text.length - dot - 1, 6);
}

export function roundToStep(value: number, step: number | string | null | undefined): number {
  if (!step || step === "any") return value;
  const numeric = Number(step);
  if (!Number.isFinite(numeric) || numeric <= 0) return value;
  const decimals = decimalsOf(step);
  const snapped = Math.round(value / numeric) * numeric;
  return Number(snapped.toFixed(decimals));
}

export interface CoerceResult {
  ok: boolean;
  value?: unknown;
  error?: string;
}

export function coerce(descriptor: Pick<ParameterDescriptor, "type" | "label" | "key" | "min" | "max" | "step" | "choices">, raw: unknown): CoerceResult {
  const type = normalizeType(descriptor.type);
  const label = descriptor.label || descriptor.key;
  if (raw === undefined || raw === null) return { ok: true, value: undefined };
  if (type === "boolean") {
    if (typeof raw === "boolean") return { ok: true, value: raw };
    const text = String(raw).trim().toLowerCase();
    return { ok: true, value: text === "1" || text === "true" || text === "on" };
  }
  if (type === "integer" || type === "number") {
    if (typeof raw === "string" && raw.trim() === "") return { ok: true, value: undefined };
    const numeric = typeof raw === "number" ? raw : Number(raw);
    if (!Number.isFinite(numeric)) return { ok: false, error: `${label} must be a number` };
    if (type === "integer" && !Number.isInteger(numeric)) return { ok: false, error: `${label} must be a whole number` };
    if (descriptor.min !== null && descriptor.min !== undefined && numeric < descriptor.min) {
      return { ok: false, error: `${label} must be at least ${descriptor.min}` };
    }
    if (descriptor.max !== null && descriptor.max !== undefined && numeric > descriptor.max) {
      return { ok: false, error: `${label} must be at most ${descriptor.max}` };
    }
    return { ok: true, value: roundToStep(numeric, descriptor.step) };
  }
  if (type === "enum" || descriptor.choices.length > 0) {
    const text = String(raw);
    const hit = descriptor.choices.find((choice) => String(choice.value) === text);
    if (!hit && descriptor.choices.length) {
      // Unknown current values remain selectable in the dropdown ("(current)" option);
      // only reject them on explicit programmatic coercion of enum descriptors.
      if (type === "enum") return { ok: false, error: `${label} has an unknown value` };
      return { ok: true, value: raw };
    }
    return { ok: true, value: hit ? hit.value : raw };
  }
  return { ok: true, value: typeof raw === "string" ? raw : String(raw) };
}

export function valuesEqual(left: unknown, right: unknown, step?: number | string | null): boolean {
  if (left === right) return true;
  if (typeof left === "number" && typeof right === "number") {
    const numericStep = step === undefined || step === null ? NaN : Number(step);
    const epsilon = Number.isFinite(numericStep) && numericStep !== 0 ? Math.abs(numericStep) / 1000 : 1e-9;
    return Math.abs(left - right) <= epsilon;
  }
  if (left === undefined || left === null || left === "") {
    return right === undefined || right === null || right === "";
  }
  if (right === undefined || right === null || right === "") return false;
  if (Array.isArray(left) && Array.isArray(right)) {
    return left.length === right.length && left.every((item, index) => valuesEqual(item, right[index]));
  }
  if (isPlainObject(left) && isPlainObject(right)) {
    const leftKeys = Object.keys(left);
    const rightKeys = Object.keys(right);
    return leftKeys.length === rightKeys.length && leftKeys.every((key) => own(right, key) && valuesEqual(left[key], right[key], step));
  }
  return String(left) === String(right);
}

export function normalizeChoices(raw: unknown): ChoiceItem[] {
  if (!Array.isArray(raw)) return [];
  return raw.map((choice): ChoiceItem => {
    if (isPlainObject(choice)) {
      const value = own(choice, "value") ? choice.value : choice.id;
      const label = own(choice, "label") ? choice.label : value;
      return { label: String(label === undefined ? value : label), value: value === undefined ? "" : value };
    }
    return { label: String(choice), value: choice };
  });
}

export function mergeDef(key: string, definition?: NativeSettingDescriptor | null): ParameterDescriptor {
  const core = CORE[key];
  const hasApi = Boolean(definition);
  const type = hasApi ? normalizeType(definition?.type) : normalizeType(core?.type);
  const choices = normalizeChoices(definition?.choices);
  let control: string = core?.control || "";
  if (!control) {
    if (type === "boolean") control = "toggle";
    else if (choices.length) control = "select";
    else if (type === "integer" || type === "number") control = "number";
    else control = "text";
  }
  if (type === "enum" || (choices.length && control !== "toggle")) control = "select";
  const rawMin = hasApi ? definition?.min : core?.min;
  const rawMax = hasApi ? definition?.max : core?.max;
  const rawStep = hasApi ? definition?.step : undefined;
  return {
    key: String(key),
    label: (hasApi && definition?.label) || core?.label || String(key),
    description: (hasApi && definition?.description) || core?.description || "",
    group: groupForKey(key),
    type,
    control,
    unit: core?.unit || "",
    min: rawMin !== undefined && rawMin !== null ? Number(rawMin) : null,
    max: rawMax !== undefined && rawMax !== null ? Number(rawMax) : null,
    step: rawStep !== undefined && rawStep !== null ? rawStep : (type === "integer" ? 1 : null),
    choices,
    custom: Boolean(definition?.custom),
    disabled: Boolean(definition?.disabled),
    default: undefined,
    source: hasApi ? "native" : "core",
  };
}

// Resolved control after checking data constraints (mirrors controls.js controlFor).
export function effectiveControl(descriptor: ParameterDescriptor): ControlKind {
  let control = descriptor.control || "text";
  const numeric = descriptor.type === "integer" || descriptor.type === "number";
  const missing = (value: number | null) => value === null || value === undefined;
  if (descriptor.type === "boolean") control = "toggle";
  if (descriptor.choices.length && control !== "toggle") control = "select";
  if (control === "slider" && (missing(descriptor.min) || missing(descriptor.max))) control = "number";
  if (control === "stepper" && !numeric) control = "number";
  const allowed: string[] = ["toggle", "select", "slider", "stepper", "number", "text", "textarea", "seed", "color"];
  if (!allowed.includes(control)) control = numeric ? "number" : "text";
  return control as ControlKind;
}

export function applyFrameBounds(descriptor: ParameterDescriptor, metadata: Record<string, unknown>): void {
  const minimum = Number(metadata.frames_minimum);
  const maximum = Number(metadata.frames_maximum);
  const steps = Number(metadata.frames_steps);
  if (Number.isFinite(minimum)) descriptor.min = minimum;
  if (Number.isFinite(maximum) && maximum > 0) descriptor.max = maximum;
  if (Number.isFinite(steps) && steps > 0) descriptor.step = steps;
  if (Number(metadata.fps)) {
    descriptor.description = `${descriptor.description} Model default: ${metadata.fps} fps.`.trim();
  }
}

export interface ParameterGroupView {
  id: string;
  label: string;
  hint: string;
  params: ParameterDescriptor[];
}

export interface ParameterSchema {
  params: ParameterDescriptor[];
  byKey: Record<string, ParameterDescriptor>;
  groups: ParameterGroupView[];
  resolutionChoices: ChoiceItem[];
  outputs: string[];
  videoOutput: boolean;
  loraSupported: boolean;
}

export interface BuildSchemaInput {
  metadata?: Record<string, unknown>;
  schemaMetadata?: Record<string, unknown>;
  caps?: Record<string, unknown>;
  defaults?: Record<string, unknown>;
  nativeSettings?: NativeSettingDescriptor[];
  resolutionChoices?: ChoiceItem[];
  loraSupported?: boolean;
}

export function schemaInputFromDetail(detail: ModelDetailResponse): BuildSchemaInput {
  const metadata: ModelDetailResponse["metadata"] = detail.metadata || {};
  const schemaMeta = detail.schema?.metadata || {};
  const caps = (isPlainObject(metadata.capabilities) ? metadata.capabilities : {}) || {};
  return {
    metadata,
    schemaMetadata: schemaMeta,
    caps,
    defaults: isPlainObject(detail.defaults) ? detail.defaults : {},
    nativeSettings: Array.isArray(detail.native_settings) ? detail.native_settings : [],
    resolutionChoices: Array.isArray(detail.resolution_choices) ? detail.resolution_choices : [],
    loraSupported: detail.loras ? detail.loras.supported !== false : true,
  };
}

function groupParams(params: ParameterDescriptor[]): ParameterGroupView[] {
  const buckets: Record<string, ParameterDescriptor[]> = {};
  for (const param of params) {
    const id = GROUP_ORDER.includes(param.group) ? param.group : "model";
    if (!buckets[id]) buckets[id] = [];
    buckets[id].push(param);
  }
  return GROUPS.filter((group) => buckets[group.id]?.length).map((group) => ({
    ...group,
    params: buckets[group.id],
  }));
}

export function buildSchema(input: BuildSchemaInput = {}): ParameterSchema {
  const metadata = { ...(input.metadata || {}), ...(input.schemaMetadata || {}) };
  const caps = input.caps || {};
  const defaults = isPlainObject(input.defaults) ? input.defaults : {};
  const defaultsCustom = isPlainObject(defaults.custom_settings) ? defaults.custom_settings : {};
  const definitions = Array.isArray(input.nativeSettings) ? input.nativeSettings : [];
  const index: Record<string, NativeSettingDescriptor> = {};
  for (const definition of definitions) {
    if (definition?.key) index[definition.key] = definition;
  }
  const resolutionChoices = normalizeChoices(input.resolutionChoices ?? (caps.resolution_choices as ChoiceItem[] | undefined) ?? metadata.resolution_choices);
  const rawOutputs = caps.outputs || metadata.outputs || metadata.main_output;
  const outputs = asList(rawOutputs).map(String);
  const videoOutput = outputs.includes("video") || outputs.includes("world") || Boolean(metadata.fps);
  const context = { videoOutput, fixedResolution: Boolean(metadata.fixed_resolution), resolutionChoices };

  const params: ParameterDescriptor[] = [];
  const seen = new Set<string>();

  const push = (descriptor: ParameterDescriptor, defaultValue: unknown) => {
    if (seen.has(descriptor.key)) return;
    if (NON_PARAMETER_KEYS[descriptor.key] || isMediaKey(descriptor.key)) return;
    seen.add(descriptor.key);
    descriptor.default = defaultValue;
    params.push(descriptor);
  };

  for (const key of Object.keys(CORE)) {
    if (VIDEO_ONLY[key] && !context.videoOutput) continue;
    if (key === "resolution" && context.fixedResolution && context.resolutionChoices.length === 0) continue;
    const known = own(defaults, key) || own(index, key);
    if (!known) continue;
    const descriptor = mergeDef(key, index[key] || null);
    if (key === "resolution") {
      if (descriptor.choices.length === 0) descriptor.choices = resolutionChoices;
      if (descriptor.choices.length === 0) descriptor.control = "text";
    }
    if (key === "video_length") applyFrameBounds(descriptor, metadata);
    if (key === "duration_seconds" && !own(defaults, key)) continue;
    push(descriptor, defaults[key]);
  }

  for (const definition of definitions) {
    if (!definition?.key || seen.has(definition.key) || CORE[definition.key]) continue;
    if (NON_PARAMETER_KEYS[definition.key] || isMediaKey(definition.key)) continue;
    if (definition.choices && definition.choices.length === 0) continue;
    const descriptor = mergeDef(definition.key, definition);
    const defaultValue = descriptor.custom ? defaultsCustom[definition.key] : defaults[definition.key];
    push(descriptor, defaultValue);
  }

  const byKey: Record<string, ParameterDescriptor> = {};
  for (const param of params) byKey[param.key] = param;

  return {
    params,
    byKey,
    groups: groupParams(params),
    resolutionChoices,
    outputs,
    videoOutput,
    loraSupported: input.loraSupported !== undefined ? Boolean(input.loraSupported) : caps.lora !== false,
  };
}

// Carries every key across a model switch; keys unknown to the next model stay
// in settings (reported as unsupported so the user can keep or drop them).
export function reconcileForModel(
  previousSettings: Record<string, unknown>,
  nextSchema: ParameterSchema,
  nextDefaults: Record<string, unknown>,
): { settings: Record<string, unknown>; conflicts: string[]; preserved: string[] } {
  const previous = isPlainObject(previousSettings) ? previousSettings : {};
  const defaults = isPlainObject(nextDefaults) ? nextDefaults : {};
  const carried: Record<string, unknown> = {};
  const conflicts: string[] = [];
  const preserved: string[] = [];

  for (const key of Object.keys(previous)) {
    if (NON_PARAMETER_KEYS[key] && key !== "prompt" && key !== "negative_prompt") continue;
    carried[key] = cloneValue(previous[key]);
    if (!nextSchema.byKey[key] && !own(defaults, key)) {
      if (isMediaKey(key)) preserved.push(key);
      else conflicts.push(key);
    }
  }
  for (const key of Object.keys(defaults)) {
    if (!own(carried, key)) carried[key] = cloneValue(defaults[key]);
  }

  // Merge custom_settings explicitly: NON_PARAMETER_KEYS skipped it above.
  const prevCustom = isPlainObject(previous.custom_settings) ? previous.custom_settings : null;
  const nextDefaultsCustom = isPlainObject(defaults.custom_settings) ? defaults.custom_settings : null;
  const mergedCustom: Record<string, unknown> = prevCustom ? cloneValue(prevCustom) : {};
  const nextCustomKeys = new Set<string>();
  for (const key of Object.keys(nextSchema.byKey)) {
    if (nextSchema.byKey[key].custom) nextCustomKeys.add(key);
  }
  if (prevCustom) {
    for (const key of Object.keys(prevCustom)) {
      if (!nextCustomKeys.has(key) && !(nextDefaultsCustom && own(nextDefaultsCustom, key))) {
        conflicts.push(`custom_settings.${key}`);
      }
    }
  }
  if (nextDefaultsCustom) {
    for (const key of Object.keys(nextDefaultsCustom)) {
      if (!own(mergedCustom, key)) mergedCustom[key] = cloneValue(nextDefaultsCustom[key]);
    }
  }
  if (Object.keys(mergedCustom).length > 0) {
    carried.custom_settings = mergedCustom;
  }

  if (!own(carried, "model_type") && own(defaults, "model_type")) {
    carried.model_type = defaults.model_type;
  }

  const uniqueConflicts = Array.from(new Set(conflicts));
  const uniquePreserved = Array.from(new Set(preserved));
  return { settings: carried, conflicts: uniqueConflicts, preserved: uniquePreserved };
}

export function cloneValue<T>(value: T): T {
  if (Array.isArray(value)) return value.map((item) => cloneValue(item)) as unknown as T;
  if (isPlainObject(value)) {
    const copy: Record<string, unknown> = {};
    for (const key of Object.keys(value)) copy[key] = cloneValue(value[key]);
    return copy as T;
  }
  return value;
}

export function baseName(path: unknown): string {
  const text = String(path || "");
  if (!text) return "";
  return text.split(/[\\/]/).filter(Boolean).pop() || text;
}
