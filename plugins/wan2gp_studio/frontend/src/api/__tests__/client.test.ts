import { afterEach, describe, expect, it, vi } from "vitest";
import { ApiError, apiFetch, apiUrl, resolveApiBase } from "../client";

describe("apiUrl and resolveApiBase", () => {
  it("normalizes trailing slashes and leading slashes", () => {
    expect(resolveApiBase("/cockpit/api")).toBe("/cockpit/api/");
    expect(resolveApiBase("/cockpit/api/")).toBe("/cockpit/api/");
    expect(apiUrl("/models", "/cockpit/api")).toBe("/cockpit/api/models");
    expect(apiUrl("jobs/abc/cancel", "http://lan-host:7860/cockpit/api/")).toBe(
      "http://lan-host:7860/cockpit/api/jobs/abc/cancel",
    );
  });

  it("falls back to relative ./api/ when meta is absent", () => {
    expect(resolveApiBase(null)).toBe("./api/");
    expect(resolveApiBase("")).toBe("./api/");
    expect(apiUrl("health", "./api/")).toBe("./api/health");
  });
});

describe("apiFetch", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("requests no-store and parses JSON on success", async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      new Response(JSON.stringify({ status: "ok" }), { status: 200, headers: { "Content-Type": "application/json" } }),
    );
    vi.stubGlobal("fetch", fetchMock);

    const result = await apiFetch<{ status: string }>("health");
    expect(result).toEqual({ status: "ok" });
    expect(fetchMock).toHaveBeenCalledTimes(1);
    const [url, init] = fetchMock.mock.calls[0] as [string, RequestInit];
    expect(url.endsWith("api/health")).toBe(true);
    expect(init.cache).toBe("no-store");
    expect((init.headers as Record<string, string>)["Content-Type"]).toBeUndefined();
  });

  it("sends JSON content-type for objects and not for FormData", async () => {
    const fetchMock = vi
      .fn()
      .mockImplementation(() => Promise.resolve(new Response(JSON.stringify({}), { status: 200 })));
    vi.stubGlobal("fetch", fetchMock);

    await apiFetch("jobs", { method: "POST", body: JSON.stringify({ settings: {} }) });
    const firstInit = (fetchMock.mock.calls[0] as [string, RequestInit])[1];
    expect((firstInit.headers as Record<string, string>)["Content-Type"]).toBe("application/json");

    await apiFetch("media/upload", { method: "POST", body: new FormData() });
    const secondInit = (fetchMock.mock.calls[1] as [string, RequestInit])[1];
    expect((secondInit.headers as Record<string, string>)["Content-Type"]).toBeUndefined();
  });

  it("extracts message, state and report from structured FastAPI detail", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        new Response(
          JSON.stringify({ detail: { state: "limit", message: "Too many active runs", report: { node: 3 } } }),
          { status: 429, headers: { "Content-Type": "application/json" } },
        ),
      ),
    );

    const error = await apiFetch("graph/runs", { method: "POST" }).catch((e: unknown) => e);
    expect(error).toBeInstanceOf(ApiError);
    const apiError = error as ApiError;
    expect(apiError.status).toBe(429);
    expect(apiError.message).toBe("Too many active runs");
    expect(apiError.state).toBe("limit");
    expect(apiError.report).toEqual({ node: 3 });
  });

  it("aborts and reports timeout when server is too slow", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockImplementation((_url: string, init: RequestInit) =>
        new Promise((_resolve, reject) => {
          init.signal?.addEventListener("abort", () => reject(new DOMException("Aborted", "AbortError")));
        }),
      ),
    );

    const error = await apiFetch("slow", { timeoutMs: 20 }).catch((e: unknown) => e);
    expect(error).toBeInstanceOf(ApiError);
    expect((error as ApiError).status).toBe(0);
    expect((error as ApiError).message).toContain("timed out");
  });
});
