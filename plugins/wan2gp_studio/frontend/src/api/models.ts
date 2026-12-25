import { apiFetch } from "./client";
import type { ModelDetailResponse, ModelMetadataRecord, ModelSummary } from "./types";

export interface ModelListQuery {
  q?: string;
  family?: string;
  output?: string;
  availability?: boolean;
  limit?: number;
  offset?: number;
}

export function listModels(query: ModelListQuery = {}): Promise<ModelMetadataRecord[]> {
  const params = new URLSearchParams();
  if (query.q) params.set("q", query.q);
  if (query.family) params.set("family", query.family);
  if (query.output) params.set("output", query.output);
  if (query.availability) params.set("availability", "1");
  if (query.limit !== undefined) params.set("limit", String(query.limit));
  if (query.offset !== undefined) params.set("offset", String(query.offset));
  const suffix = params.toString() ? `?${params.toString()}` : "";
  return apiFetch<ModelMetadataRecord[]>(`models${suffix}`, { timeoutMs: 20000 });
}

export function getModelsSummary(): Promise<ModelSummary> {
  return apiFetch<ModelSummary>("models/summary", { timeoutMs: 20000 });
}

export function getModelDetail(modelType: string): Promise<ModelDetailResponse> {
  return apiFetch<ModelDetailResponse>(`models/${encodeURIComponent(modelType)}`, { timeoutMs: 20000 });
}

export function getModelPreset(modelType: string, settingId: string): Promise<Record<string, unknown>> {
  const query = new URLSearchParams({ setting_id: settingId });
  return apiFetch<Record<string, unknown>>(`models/${encodeURIComponent(modelType)}/settings?${query.toString()}`, {
    timeoutMs: 20000,
  });
}
