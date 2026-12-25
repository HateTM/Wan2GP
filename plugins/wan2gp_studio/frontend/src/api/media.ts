import { apiFetch } from "./client";
import type { MediaListResponse } from "./types";

export const MAX_UPLOAD_BYTES = 512 * 1024 * 1024; // 536 870 912 B — matches server MEDIA_UPLOAD_MAX_BYTES

export function listMedia(params: { kind?: string; limit?: number; offset?: number } = {}): Promise<MediaListResponse> {
  const query = new URLSearchParams();
  if (params.kind) query.set("kind", params.kind);
  query.set("limit", String(params.limit ?? 24));
  query.set("offset", String(params.offset ?? 0));
  return apiFetch<MediaListResponse>(`media?${query.toString()}`, { timeoutMs: 20000 });
}

export function uploadMediaFile(
  file: File,
  onProgress?: (percent: number) => void,
  signal?: AbortSignal,
): Promise<{ item: Record<string, unknown> }> {
  if (file.size > MAX_UPLOAD_BYTES) {
    return Promise.reject(new Error(`File is larger than 512 MiB (${file.size} bytes)`));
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
      if (signal.aborted) {
        xhr.abort();
        return;
      }
      signal.addEventListener("abort", () => xhr.abort(), { once: true });
    }
    const form = new FormData();
    form.append("file", file);
    xhr.send(form);
  });
}
