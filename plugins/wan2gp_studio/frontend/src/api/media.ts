import { apiFetch, postJson } from "./client";
import type { MediaCard, MediaListResponse } from "./types";

export const MAX_UPLOAD_BYTES = 512 * 1024 * 1024; // 536 870 912 B — matches server MEDIA_UPLOAD_MAX_BYTES

export function listMedia(
  params: { kind?: string; q?: string; sort?: string; limit?: number; offset?: number } = {},
): Promise<MediaListResponse> {
  const query = new URLSearchParams();
  if (params.kind && params.kind !== "all") query.set("kind", params.kind);
  if (params.q) query.set("q", params.q);
  if (params.sort) query.set("sort", params.sort);
  query.set("limit", String(params.limit ?? 24));
  query.set("offset", String(params.offset ?? 0));
  return apiFetch<MediaListResponse>(`media?${query.toString()}`, { timeoutMs: 20000 });
}

export interface MediaDetailResponse {
  item: MediaCard & { path: string };
  metadata: Record<string, unknown> | null;
  world: Record<string, unknown> | null;
  links: unknown[];
}

export function getMediaDetail(mediaId: string): Promise<MediaDetailResponse> {
  return apiFetch<MediaDetailResponse>(`media/${encodeURIComponent(mediaId)}`, { timeoutMs: 20000 });
}

export interface SendToTarget {
  plugin: string;
  plugin_label: string;
  slot: string;
  label: string;
  tab?: string;
  accepts: string[];
  enabled: boolean;
}

export function getSendToTargets(): Promise<{ targets: SendToTarget[]; bridge: boolean }> {
  return apiFetch<{ targets: SendToTarget[]; bridge: boolean }>("sendto/targets", { timeoutMs: 15000 });
}

export function sendMediaTo(
  mediaId: string,
  payload: { plugin: string; slot: string },
): Promise<{ handoff_id: string; url: string; bridge: boolean }> {
  return postJson(`media/${encodeURIComponent(mediaId)}/sendto`, payload, 20000);
}

export function uploadMediaFile(
  file: File,
  onProgress?: (percent: number) => void,
  signal?: AbortSignal,
): Promise<{ item: Record<string, unknown> }> {
  if (file.size > MAX_UPLOAD_BYTES) {
    return Promise.reject(new Error(`File is larger than 512 MiB (${file.size} bytes)`));
  }
  if (signal?.aborted) {
    // Pre-aborted signal: xhr.abort() before send() fires no abort event per spec.
    return Promise.reject(new DOMException("Upload aborted", "AbortError"));
  }
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    const base = document
      .querySelector<HTMLMetaElement>('meta[name="studio-api-base"]')
      ?.content ?? "./api/";
    const normalized = base.endsWith("/") ? base : `${base}/`;
    xhr.open("POST", `${normalized}media/upload`);
    xhr.responseType = "json";
    xhr.upload.onprogress = (event) => {
      if (event.lengthComputable && onProgress) onProgress(Math.round((event.loaded / event.total) * 100));
    };
    xhr.onload = () => {
      const body = (xhr.response || {}) as { item?: Record<string, unknown>; detail?: unknown };
      if (xhr.status >= 200 && xhr.status < 300 && body.item) {
        resolve({ item: body.item });
      } else {
        reject(new Error(typeof body.detail === "string" ? body.detail : `Upload failed (HTTP ${xhr.status})`));
      }
    };
    xhr.onerror = () => reject(new Error("Upload failed (network error)"));
    xhr.onabort = () => reject(new DOMException("Upload aborted", "AbortError"));
    if (signal) {
      signal.addEventListener("abort", () => xhr.abort(), { once: true });
    }
    const form = new FormData();
    form.append("file", file);
    xhr.send(form);
  });
}
