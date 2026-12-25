export class ApiError extends Error {
  constructor(
    public readonly status: number,
    public readonly detail: unknown,
    message?: string,
  ) {
    super(message || extractMessage(detail) || `HTTP ${status}`);
    this.name = "ApiError";
  }

  get state(): string | undefined {
    if (this.detail && typeof this.detail === "object" && !Array.isArray(this.detail)) {
      const value = (this.detail as Record<string, unknown>).state;
      return typeof value === "string" ? value : undefined;
    }
    return undefined;
  }

  get report(): unknown {
    if (this.detail && typeof this.detail === "object" && !Array.isArray(this.detail)) {
      return (this.detail as Record<string, unknown>).report;
    }
    return undefined;
  }
}

function extractMessage(detail: unknown): string | undefined {
  if (typeof detail === "string" && detail.trim()) return detail;
  if (detail && typeof detail === "object" && !Array.isArray(detail)) {
    const message = (detail as Record<string, unknown>).message;
    if (typeof message === "string" && message.trim()) return message;
  }
  return undefined;
}

export function resolveApiBase(metaContent?: string | null): string {
  const trimmed = (metaContent || "").trim();
  if (!trimmed) return "./api/";
  return trimmed.endsWith("/") ? trimmed : `${trimmed}/`;
}

function metaBase(): string | null {
  if (typeof document === "undefined" || typeof document.querySelector !== "function") {
    return null;
  }
  return document.querySelector<HTMLMetaElement>('meta[name="studio-api-base"]')?.content ?? null;
}

export function getApiBase(): string {
  return resolveApiBase(metaBase());
}

export function apiUrl(path: string, base: string = getApiBase()): string {
  const clean = path.replace(/^\/+/, "");
  return `${resolveApiBase(base)}${clean}`;
}

export const API_BASE = getApiBase();

export interface ApiFetchOptions extends RequestInit {
  timeoutMs?: number;
}

export async function apiFetch<T = unknown>(path: string, options: ApiFetchOptions = {}): Promise<T> {
  const { timeoutMs, ...init } = options;
  const controller = new AbortController();
  let timedOut = false;
  const timer =
    timeoutMs && timeoutMs > 0
      ? setTimeout(() => {
          timedOut = true;
          controller.abort();
        }, timeoutMs)
      : null;

  const externalSignal = init.signal;
  const forwardAbort = () => controller.abort();
  if (externalSignal) {
    if (externalSignal.aborted) controller.abort();
    else externalSignal.addEventListener("abort", forwardAbort, { once: true });
  }

  const headers: Record<string, string> = { Accept: "application/json" };
  if (init.body != null && !(init.body instanceof FormData)) {
    headers["Content-Type"] = "application/json";
  }
  if (init.headers) {
    new Headers(init.headers).forEach((value, key) => {
      headers[key] = value;
    });
  }

  try {
    const response = await fetch(apiUrl(path), {
      ...init,
      headers,
      cache: "no-store",
      signal: controller.signal,
    });

    if (!response.ok) {
      let detail: unknown = null;
      const text = await response.text().catch(() => "");
      if (text) {
        try {
          const parsed = JSON.parse(text) as Record<string, unknown>;
          detail = parsed && typeof parsed === "object" && "detail" in parsed ? parsed.detail : parsed;
        } catch {
          detail = text;
        }
      }
      throw new ApiError(response.status, detail);
    }

    if (response.status === 204) return undefined as T;
    return (await response.json()) as T;
  } catch (error) {
    if (timedOut) {
      throw new ApiError(0, null, `Request timed out after ${timeoutMs} ms`);
    }
    throw error;
  } finally {
    if (timer !== null) clearTimeout(timer);
    if (externalSignal) externalSignal.removeEventListener("abort", forwardAbort);
  }
}

export function postJson<T = unknown>(path: string, body: unknown, timeoutMs?: number): Promise<T> {
  return apiFetch<T>(path, {
    method: "POST",
    body: JSON.stringify(body ?? {}),
    ...(timeoutMs !== undefined ? { timeoutMs } : {}),
  });
}

export function deleteJson<T = unknown>(path: string): Promise<T> {
  return apiFetch<T>(path, { method: "DELETE" });
}
