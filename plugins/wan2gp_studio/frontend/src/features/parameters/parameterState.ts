// Immutable parameter state helpers for Studio Generate (Stage 2).
// Single source of truth is the `settings` object itself; functions return the
// exact same reference when nothing changes and a shallow/structural copy otherwise.
import {
  NON_PARAMETER_KEYS,
  cloneValue,
  isMediaKey,
  isPlainObject,
  own,
  valuesEqual,
  type ParameterDescriptor,
  type ParameterSchema,
} from "./schemaAdapter";

export type ParameterStatus = "default" | "modified" | "inherited" | "unsupported";

// UI-only settings that travel through settings without becoming a "Not supported" badge.
export const PRESERVED_NON_SCHEMA_KEYS: ReadonlySet<string> = new Set(["studio_pose_camera"]);

function customBucket(settings: Record<string, unknown>): Record<string, unknown> {
  return isPlainObject(settings.custom_settings) ? settings.custom_settings : {};
}

export function getDefaultValue(defaults: Record<string, unknown>, descriptor: ParameterDescriptor): unknown {
  const source = isPlainObject(defaults) ? defaults : {};
  if (descriptor.custom) {
    const bucket = customBucket(source);
    return own(bucket, descriptor.key) ? cloneValue(bucket[descriptor.key]) : undefined;
  }
  return own(source, descriptor.key) ? cloneValue(source[descriptor.key]) : undefined;
}

export function getParameterValue(
  settings: Record<string, unknown>,
  defaults: Record<string, unknown>,
  descriptor: ParameterDescriptor,
): unknown {
  const current = isPlainObject(settings) ? settings : {};
  if (descriptor.custom) {
    const bucket = customBucket(current);
    if (own(bucket, descriptor.key)) return bucket[descriptor.key];
    return getDefaultValue(defaults, descriptor);
  }
  if (own(current, descriptor.key)) return current[descriptor.key];
  return getDefaultValue(defaults, descriptor);
}

export function hasOwnParameter(settings: Record<string, unknown>, descriptor: ParameterDescriptor): boolean {
  if (!isPlainObject(settings)) return false;
  if (descriptor.custom) {
    const bucket = customBucket(settings);
    return own(bucket, descriptor.key);
  }
  return own(settings, descriptor.key);
}

export function isParameterModified(
  settings: Record<string, unknown>,
  defaults: Record<string, unknown>,
  descriptor: ParameterDescriptor,
): boolean {
  const value = getParameterValue(settings, defaults, descriptor);
  if (value === undefined) return false;
  const fallback = getDefaultValue(defaults, descriptor);
  return !valuesEqual(value, fallback, descriptor.step);
}

export function setParameterValue(
  settings: Record<string, unknown>,
  descriptor: ParameterDescriptor,
  nextValue: unknown,
): Record<string, unknown> {
  const current = isPlainObject(settings) ? settings : {};
  if (descriptor.custom) {
    const bucket = customBucket(current);
    if (nextValue === undefined) {
      if (!own(bucket, descriptor.key)) return settings;
      const nextBucket = { ...bucket };
      delete nextBucket[descriptor.key];
      const next = { ...current };
      if (Object.keys(nextBucket).length === 0) delete next.custom_settings;
      else next.custom_settings = nextBucket;
      return next;
    }
    if (own(bucket, descriptor.key) && Object.is(bucket[descriptor.key], nextValue)) return settings;
    return { ...current, custom_settings: { ...bucket, [descriptor.key]: cloneValue(nextValue) } };
  }

  if (nextValue === undefined) {
    if (!own(current, descriptor.key)) return settings;
    const next = { ...current };
    delete next[descriptor.key];
    return next;
  }
  if (own(current, descriptor.key) && Object.is(current[descriptor.key], nextValue)) return settings;
  return { ...current, [descriptor.key]: cloneValue(nextValue) };
}

// Media attachments survive a full reset (same rule as Studio 1.7).
export function resetParameterField(
  settings: Record<string, unknown>,
  defaults: Record<string, unknown>,
  descriptor: ParameterDescriptor,
): Record<string, unknown> {
  const fallback = getDefaultValue(defaults, descriptor);
  return setParameterValue(settings, descriptor, fallback === undefined ? undefined : fallback);
}

export function resetParameterGroup(
  settings: Record<string, unknown>,
  defaults: Record<string, unknown>,
  params: ParameterDescriptor[],
  groupId: string,
): Record<string, unknown> {
  let next = settings;
  for (const param of params) {
    if (param.group === groupId) next = resetParameterField(next, defaults, param);
  }
  return next;
}

export function unknownKeys(
  settings: Record<string, unknown>,
  defaults: Record<string, unknown>,
  schema: ParameterSchema,
): string[] {
  if (!isPlainObject(settings)) return [];
  return Object.keys(settings).filter((key) => {
    if (schema.byKey[key]) return false;
    if (isPlainObject(defaults) && own(defaults, key)) return false;
    if (NON_PARAMETER_KEYS[key]) return false;
    if (isMediaKey(key)) return false; // attachment keys live in media slots, never "unsupported"
    if (key === "custom_settings" || key === "model_type" || key === "settings_version") return false;
    return true;
  });
}

export function unknownCustomKeys(
  settings: Record<string, unknown>,
  defaults: Record<string, unknown>,
  schema: ParameterSchema,
): string[] {
  if (!isPlainObject(settings) || !isPlainObject(settings.custom_settings)) return [];
  const defaultsCustom = isPlainObject(defaults?.custom_settings) ? defaults.custom_settings : {};
  return Object.keys(settings.custom_settings).filter((key) => {
    if (schema.byKey[key]?.custom) return false;
    if (own(defaultsCustom, key)) return false;
    return true;
  });
}

// Keys that trigger the explicit "Not supported" badge while remaining in settings.
export function unsupportedKeys(
  settings: Record<string, unknown>,
  defaults: Record<string, unknown>,
  schema: ParameterSchema,
): string[] {
  const top = unknownKeys(settings, defaults, schema)
    .filter((key) => !PRESERVED_NON_SCHEMA_KEYS.has(key))
    .map((key) => key);
  const custom = unknownCustomKeys(settings, defaults, schema).map((key) => `custom_settings.${key}`);
  return [...top, ...custom];
}

export function resetAllParameters(
  settings: Record<string, unknown>,
  defaults: Record<string, unknown>,
  schema: ParameterSchema,
): Record<string, unknown> {
  const current = isPlainObject(settings) ? settings : {};
  const base = cloneValue(isPlainObject(defaults) ? defaults : {});

  // Keep every unknown / non-schema key and media attachment from the live settings.
  for (const key of Object.keys(current)) {
    const isUnknown = !schema.byKey[key] && !own(defaults, key) && !NON_PARAMETER_KEYS[key] && key !== "custom_settings";
    const isMedia = isMediaKey(key);
    if (isUnknown || isMedia || key === "studio_pose_camera" || key === "model_type") {
      base[key] = cloneValue(current[key]);
    }
  }

  const currentCustom = isPlainObject(current.custom_settings) ? current.custom_settings : {};
  const baseCustom: Record<string, unknown> = isPlainObject(base.custom_settings) ? { ...base.custom_settings } : {};
  for (const key of Object.keys(currentCustom)) {
    if (!schema.byKey[key]?.custom) baseCustom[key] = cloneValue(currentCustom[key]);
  }
  if (Object.keys(baseCustom).length > 0) base.custom_settings = baseCustom;
  else delete base.custom_settings;

  return base;
}

export interface ParameterStatusOptions {
  unsupportedKeys?: readonly string[];
  inheritedKeys?: readonly string[];
}

export function parameterStatus(
  settings: Record<string, unknown>,
  defaults: Record<string, unknown>,
  descriptor: ParameterDescriptor,
  options: ParameterStatusOptions = {},
): ParameterStatus {
  const stateKey = descriptor.custom ? `custom_settings.${descriptor.key}` : descriptor.key;
  if (options.unsupportedKeys && options.unsupportedKeys.includes(stateKey)) return "unsupported";
  if (options.inheritedKeys && options.inheritedKeys.includes(stateKey)) return "inherited";
  return isParameterModified(settings, defaults, descriptor) ? "modified" : "default";
}

// Deep-merges preset settings on top of current settings, keeping unknown keys.
// Used by preset preview/apply helpers and tested directly.
export function applyPresetSettings(
  currentSettings: Record<string, unknown>,
  presetSettings: Record<string, unknown>,
  defaults: Record<string, unknown>,
  schema: ParameterSchema,
): { settings: Record<string, unknown>; changedKeys: string[] } {
  const preset = isPlainObject(presetSettings) ? presetSettings : {};
  const diffKeys = Object.keys(preset).filter((key) => {
    const descriptor = schema.byKey[key];
    return !valuesEqual(preset[key], defaults?.[key], descriptor?.step);
  });
  // Only overrides relative to defaults are applied; a preset equal to defaults keeps user edits.
  const keysToApply = diffKeys;
  const next: Record<string, unknown> = { ...currentSettings };
  for (const key of keysToApply) {
    if (NON_PARAMETER_KEYS[key] && key !== "custom_settings") continue;
    if (key === "custom_settings" && isPlainObject(preset[key])) {
      next.custom_settings = { ...customBucket(currentSettings), ...cloneValue(preset[key]) };
      continue;
    }
    next[key] = cloneValue(preset[key]);
  }
  return { settings: next, changedKeys: diffKeys };
}

// Payload sent to POST /api/jobs. Keeps unknown keys and studio_pose_camera intact
// (the server persists settings for Repeat); strips empty image_refs only.
export function prepareJobSettings(settings: Record<string, unknown>, modelType: string): Record<string, unknown> {
  const payload = cloneValue(isPlainObject(settings) ? settings : {});
  payload.model_type = modelType;
  if (own(payload, "image_refs")) {
    const raw = payload.image_refs;
    if (Array.isArray(raw)) {
      const cleaned = raw.filter((item) => String(item || "").trim() !== "");
      if (cleaned.length) payload.image_refs = cleaned;
      else delete payload.image_refs;
    } else if (raw === undefined || raw === null || String(raw).trim() === "") {
      delete payload.image_refs;
    }
  }
  if (isPlainObject(payload.custom_settings) && Object.keys(payload.custom_settings).length === 0) {
    delete payload.custom_settings;
  }
  return payload;
}
