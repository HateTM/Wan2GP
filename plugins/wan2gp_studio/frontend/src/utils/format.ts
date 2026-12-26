import { ApiError } from "../api/client";

export function pluralize(count: number, singular: string, plural = `${singular}s`): string {
  return count === 1 ? singular : plural;
}

export function formatCount(count: number, singular: string, plural?: string): string {
  return `${count} ${pluralize(count, singular, plural)}`;
}

export function formatBytes(bytes: number | null | undefined): string {
  if (bytes === null || bytes === undefined || !Number.isFinite(bytes) || bytes < 0) return "—";
  if (bytes < 1024) return `${Math.round(bytes)} B`;
  const units = ["KB", "MB", "GB", "TB"];
  let value = bytes / 1024;
  let unit = 0;
  while (value >= 1024 && unit < units.length - 1) {
    value /= 1024;
    unit += 1;
  }
  const digits = value >= 100 ? 0 : value >= 10 ? 1 : 2;
  return `${value.toFixed(digits)} ${units[unit]}`;
}

export function formatDuration(seconds: number | null | undefined): string {
  if (seconds === null || seconds === undefined || !Number.isFinite(seconds) || seconds <= 0) return "—";
  if (seconds < 1) return `${Math.round(seconds * 1000)} ms`;
  if (seconds < 60) return `${seconds.toFixed(seconds < 10 ? 2 : 1)} s`;
  const whole = Math.round(seconds);
  return `${Math.floor(whole / 60)}m ${whole % 60}s`;
}

export function formatApiError(error: unknown, fallback = "Something went wrong."): string {
  if (error instanceof ApiError) {
    return error.message || fallback;
  }
  if (error instanceof Error && error.message.trim()) return error.message.trim();
  if (typeof error === "string" && error.trim()) return error.trim();
  if (error && typeof error === "object") {
    const record = error as Record<string, unknown>;
    if (typeof record.message === "string" && record.message.trim()) return record.message.trim();
    if (typeof record.detail === "string" && record.detail.trim()) return record.detail.trim();
    if (record.detail && typeof record.detail === "object") {
      const detail = record.detail as Record<string, unknown>;
      if (typeof detail.message === "string" && detail.message.trim()) return detail.message.trim();
      if (typeof detail.error === "string" && detail.error.trim()) return detail.error.trim();
    }
  }
  return fallback;
}

export function humanizeKey(key: string): string {
  return key
    .replace(/[_-]+/g, " ")
    .trim()
    .replace(/\b\w/g, (letter) => letter.toUpperCase());
}

const KIND_LABELS: Record<string, string> = {
  image: "Image",
  video: "Video",
  audio: "Audio",
  world: "World",
  text: "Text",
  "3d": "3D",
  any: "Any",
  all: "All",
};

export function kindLabel(kind: string | null | undefined): string {
  if (!kind) return "Media";
  return KIND_LABELS[kind.toLowerCase()] || humanizeKey(kind);
}

const SLOT_LABELS: Record<string, string> = {
  image_start: "Start frame",
  image_end: "End frame",
  image_guide: "Image guide",
  image_refs: "Reference images",
  image_mask: "Mask image",
  video_guide: "Guide video",
  video_refs: "Reference videos",
  video_start: "Start video",
  video_end: "End video",
  video_mask: "Video mask",
  audio_guide: "Guide audio",
  audio_refs: "Reference audio",
  audio_start: "Start audio",
  audio_end: "End audio",
};

export function slotLabel(key: string): string {
  return SLOT_LABELS[key] || humanizeKey(key);
}

export function availabilityLabel(value: unknown): string {
  if (value === true) return "Available — files ready";
  if (value === false) return "Availability unknown";
  if (value === null || value === undefined || value === "") return "Availability unknown";
  if (typeof value === "object") {
    const record = value as Record<string, unknown>;
    return availabilityLabel(record.status ?? record.available);
  }
  const raw = String(value).toLowerCase();
  if (raw === "available" || raw === "ready" || raw === "ok") return "Available — files ready";
  if (raw === "partial" || raw === "incomplete") return "Partially downloaded";
  if (raw === "missing") return "Files missing";
  if (raw === "n/a" || raw === "na" || raw === "unknown" || raw === "unavailable") return "Availability unknown";
  return humanizeKey(raw);
}

export function stableStringify(value: unknown): string {
  if (value === null || typeof value !== "object") return JSON.stringify(value);
  if (Array.isArray(value)) return `[${value.map(stableStringify).join(",")}]`;
  const record = value as Record<string, unknown>;
  return `{${Object.keys(record).sort().map((key) => `${JSON.stringify(key)}:${stableStringify(record[key])}`).join(",")}}`;
}

export function settingsEqual(a: Record<string, unknown>, b: Record<string, unknown>): boolean {
  return stableStringify(a) === stableStringify(b);
}
