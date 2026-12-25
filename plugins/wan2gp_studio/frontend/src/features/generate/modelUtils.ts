import type { ModelDetailResponse, ModelMetadataRecord } from "../../api/types";

export function modelDisplayName(record: ModelMetadataRecord | null | undefined): string {
  if (!record) return "";
  const nested = (record as Record<string, unknown>).metadata;
  const nestedName = nested && typeof nested === "object" ? (nested as Record<string, unknown>).name : undefined;
  return String(record.name || nestedName || record.model_type || "");
}

export function modelOutputs(record: ModelMetadataRecord | null | undefined): string[] {
  if (!record) return [];
  const meta = ((record as Record<string, unknown>).metadata as Record<string, unknown> | undefined) || record;
  const raw = meta.main_output || meta.outputs || [];
  return (Array.isArray(raw) ? raw : [raw]).map(String).filter(Boolean);
}

export function modelCategory(record: ModelMetadataRecord): string {
  const text = modelOutputs(record).join(" ").toLowerCase();
  if (text.includes("video")) return "video";
  if (text.includes("image")) return "image";
  if (text.includes("audio")) return "audio";
  if (text.includes("3d") || text.includes("mesh")) return "3d";
  return "other";
}

export function modelAvailabilityStatus(record: ModelMetadataRecord): "available" | "partial" | "missing" | "unknown" {
  const value = record.availability
    || ((record as Record<string, unknown>).metadata as Record<string, unknown> | undefined)?.availability as ModelMetadataRecord["availability"];
  if (typeof value === "boolean") return value ? "available" : "missing";
  if (value && typeof value === "object") {
    const status = String(value.status || "").toLowerCase();
    if (status === "available" || value.available === true || value.ready === true) return "available";
    if (status === "partial") return "partial";
    if (status === "missing" || value.available === false) return "missing";
  }
  return "unknown";
}

export function availabilityLabel(status: string): string {
  if (status === "available") return "files ready";
  if (status === "partial") return "partial files";
  if (status === "missing") return "files missing";
  return "files unknown";
}

export function promptLimitForDetail(detail: ModelDetailResponse | undefined): number {
  if (!detail) return 2000;
  const candidates = [
    (detail.model as Record<string, unknown> | undefined)?.max_prompt_length,
    (detail.model as Record<string, unknown> | undefined)?.prompt_max_length,
    detail.metadata?.prompt_max_length,
  ];
  for (const candidate of candidates) {
    const numeric = Number(candidate);
    if (Number.isFinite(numeric) && numeric > 0) return numeric;
  }
  const nativePrompt = (detail.native_settings || []).find((item) => item.key === "prompt" && item.max);
  if (nativePrompt?.max) return nativePrompt.max;
  return 2000;
}
