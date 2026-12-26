// Media slot roles, attachment rules and file validation for Studio Generate.
// Ported and extended from media-picker.js / parameter-schema.js.
import { MAX_UPLOAD_BYTES } from "../../api/media";
import type { ModelDetailResponse } from "../../api/types";
import { ATTACHMENT_KEY_SET, asList, baseName, isPlainObject, own } from "./schemaAdapter";

export { MAX_UPLOAD_BYTES };
export type { ModelDetailResponse };

export type MediaKind = "image" | "video" | "audio";
export type ExpectedMediaKind = MediaKind | "any";

// Keep these lists identical to IMAGE_EXTENSIONS / VIDEO_EXTENSIONS / AUDIO_EXTENSIONS in media_index.py:
// a file the server cannot store must be refused here, before it is uploaded.
export const EXTENSIONS: Record<MediaKind, string[]> = {
  image: [".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif", ".tif", ".tiff"],
  video: [".mp4", ".webm", ".mkv", ".mov", ".avi", ".m4v"],
  audio: [".wav", ".mp3", ".flac", ".ogg", ".m4a", ".aac", ".opus"],
};

export const KIND_LABEL: Record<ExpectedMediaKind, string> = {
  image: "image",
  video: "video",
  audio: "audio",
  any: "media",
};

export const KIND_ACCEPT: Record<ExpectedMediaKind, string> = {
  image: "image/*,.gif",
  video: "video/*",
  audio: "audio/*",
  any: "image/*,video/*,audio/*,.gif,.mp3,.wav,.mp4,.png,.jpg,.jpeg,.webp",
};

export function extensionOf(name: unknown): string {
  const text = String(name || "").toLowerCase();
  const dot = text.lastIndexOf(".");
  return dot < 0 ? "" : text.slice(dot);
}

// .gif always resolves to image to match media_index/probe.py (extension-only classification);
// otherwise MIME first (browsers fill it for picked files), extension as the fallback.
export function kindOfMedia(file: { name?: string; path?: string; type?: string } | null | undefined): MediaKind | "" {
  const type = String(file?.type || "").toLowerCase();
  const extension = extensionOf(file?.name || file?.path);
  if (extension === ".gif") return "image";
  for (const kind of ["image", "video", "audio"] as const) {
    if (type.startsWith(`${kind}/`)) return kind;
  }
  for (const kind of ["image", "video", "audio"] as const) {
    if (EXTENSIONS[kind].includes(extension)) return kind;
  }
  return "";
}

export interface MediaValidationResult {
  ok: boolean;
  kind?: MediaKind;
  error?: string;
}

export function validateMediaFile(
  file: { name?: string; path?: string; type?: string; size?: number } | null | undefined,
  expected: ExpectedMediaKind = "any",
): MediaValidationResult {
  if (!file) return { ok: false, error: "No file selected." };
  const size = Number(file.size ?? 0);
  if (Number.isFinite(size) && size > MAX_UPLOAD_BYTES) {
    return { ok: false, error: `${file.name || "File"} is larger than 512 MiB (${size} bytes; limit ${MAX_UPLOAD_BYTES}).` };
  }
  const kind = kindOfMedia(file);
  if (!kind) return { ok: false, error: `Unsupported file type: ${file.name || "unknown"}` };
  if (expected !== "any" && kind !== expected) {
    return {
      ok: false,
      kind,
      error: `This slot takes ${KIND_LABEL[expected]} files, but ${file.name || "the file"} is ${KIND_LABEL[kind]}.`,
    };
  }
  return { ok: true, kind };
}

export function kindForAttachmentKey(key: string): ExpectedMediaKind {
  if (key === "custom_guide") return "any";
  if (key.startsWith("image_")) return "image";
  if (key.startsWith("video_") || key.startsWith("keep_frames_video")) return "video";
  if (key.startsWith("audio_") || key.startsWith("replace_voice_sample")) return "audio";
  return "any";
}

export interface MediaSlotSpec {
  key: string;
  label: string;
  purpose: string;
  kind: ExpectedMediaKind;
  accept: string;
  multiple: boolean;
}

const SLOT_META: Record<string, { label: string; purpose: string }> = {
  image_start: { label: "Start frame", purpose: "First frame / starting image (image_start)." },
  image_end: { label: "End frame", purpose: "Target last frame for interpolation (image_end)." },
  image_guide: { label: "Image guide", purpose: "Guide or edit source image (image_guide)." },
  image_refs: { label: "Reference images", purpose: "One or more reference stills (image_refs list)." },
  image_mask: { label: "Mask image", purpose: "Inpainting mask (image_mask)." },
  video_guide: { label: "Guide video", purpose: "Motion, control or reference clip (video_guide)." },
  audio_guide: { label: "Guide audio", purpose: "Voice or soundtrack reference (audio_guide)." },
};

function specForKey(key: string): MediaSlotSpec {
  const kind = kindForAttachmentKey(key);
  const meta = SLOT_META[key] || { label: key, purpose: `WanGP attachment ${key}.` };
  return {
    key,
    label: meta.label,
    purpose: meta.purpose,
    kind,
    accept: KIND_ACCEPT[kind],
    multiple: key === "image_refs",
  };
}

function isTruthyRecordFlag(container: unknown, flag: string): boolean {
  return isPlainObject(container) && Boolean(container[flag]);
}

function hasAnyTruthyFlag(container: unknown): boolean {
  return isPlainObject(container) && Object.keys(container).some((flag) => Boolean(container[flag]));
}

// Primary media slots derived from metadata.inputs, metadata.media_inputs and
// defaults. Filled keys in defaults/settings are always surfaced so no preset or
// restored value is hidden from the user.
export function computeMediaSlots(
  detail: Pick<ModelDetailResponse, "metadata" | "schema" | "defaults">,
  settings: Record<string, unknown> = {},
): MediaSlotSpec[] {
  const meta = detail.metadata || {};
  const defaults = isPlainObject(detail.defaults) ? detail.defaults : {};
  const schemaMeta = isPlainObject(detail.schema?.metadata) ? detail.schema?.metadata : {};
  const mediaInputs = (isPlainObject(meta.media_inputs) ? meta.media_inputs : null)
    || (isPlainObject(schemaMeta.media_inputs) ? schemaMeta.media_inputs : null)
    || {};
  const rawInputs = meta.inputs || schemaMeta.inputs;
  const inputs = asList(rawInputs).map(String);
  const imageInfo = isPlainObject(mediaInputs.image) ? mediaInputs.image : {};
  const videoInfo = isPlainObject(mediaInputs.video) ? mediaInputs.video : {};
  const audioInfo = isPlainObject(mediaInputs.audio) ? mediaInputs.audio : {};

  const orderedKeys: string[] = [];
  const add = (key: string) => {
    if (ATTACHMENT_KEY_SET.has(key) && !orderedKeys.includes(key)) orderedKeys.push(key);
  };

  const hasImageInput = inputs.includes("image") || hasAnyTruthyFlag(imageInfo);
  if (isTruthyRecordFlag(imageInfo, "start")) add("image_start");
  if (isTruthyRecordFlag(imageInfo, "end")) add("image_end");
  if (isTruthyRecordFlag(imageInfo, "reference")) add("image_refs");
  if (isTruthyRecordFlag(imageInfo, "mask")) add("image_mask");

  const wantsImageGuide =
    isTruthyRecordFlag(imageInfo, "control")
    || (hasImageInput && !orderedKeys.length);
  if (wantsImageGuide) add("image_guide");

  if (inputs.includes("video") || hasAnyTruthyFlag(videoInfo)) add("video_guide");
  if (inputs.includes("audio") || isTruthyRecordFlag(audioInfo, "prompt") || isTruthyRecordFlag(audioInfo, "reference")) {
    add("audio_guide");
  }

  // Surface already-populated attachment keys from defaults or live settings.
  for (const source of [defaults, settings]) {
    if (!isPlainObject(source)) continue;
    for (const key of Object.keys(source)) {
      if (!ATTACHMENT_KEY_SET.has(key)) continue;
      const value = source[key];
      const nonEmpty = Array.isArray(value) ? value.length > 0 : Boolean(value && String(value).trim());
      if (nonEmpty) add(key);
    }
  }

  return orderedKeys.map(specForKey);
}

export function getSlotPaths(settings: Record<string, unknown>, key: string): string[] {
  if (!isPlainObject(settings) || !own(settings, key)) return [];
  const value = settings[key];
  if (Array.isArray(value)) {
    return value.map((item) => String(item ?? "").trim()).filter(Boolean);
  }
  const text = String(value ?? "").trim();
  return text ? [text] : [];
}

export function setSlotPaths(
  settings: Record<string, unknown>,
  key: string,
  paths: string[],
): Record<string, unknown> {
  const cleaned = paths.map((item) => String(item || "").trim()).filter(Boolean);
  const next = { ...settings };
  if (!cleaned.length) {
    if (!own(settings, key)) return settings;
    delete next[key];
    return next;
  }
  if (key === "image_refs") {
    next[key] = cleaned;
    return next;
  }
  const value = cleaned[cleaned.length - 1];
  if (own(settings, key) && settings[key] === value) return settings;
  next[key] = value;
  return next;
}

export function addSlotPaths(settings: Record<string, unknown>, key: string, newPaths: string[]): Record<string, unknown> {
  const existing = getSlotPaths(settings, key);
  if (key === "image_refs") return setSlotPaths(settings, key, [...existing, ...newPaths]);
  return setSlotPaths(settings, key, newPaths.length ? [newPaths[newPaths.length - 1]] : []);
}

export function removeSlotPathAt(settings: Record<string, unknown>, key: string, index: number): Record<string, unknown> {
  const existing = getSlotPaths(settings, key);
  if (index < 0 || index >= existing.length) return settings;
  const next = existing.slice();
  next.splice(index, 1);
  return setSlotPaths(settings, key, next);
}

export function availableExtraAttachmentKeys(activeKeys: readonly string[]): string[] {
  return Array.from(ATTACHMENT_KEY_SET).filter((key) => !activeKeys.includes(key)).sort();
}

export function basename(path: unknown): string {
  return baseName(path);
}
