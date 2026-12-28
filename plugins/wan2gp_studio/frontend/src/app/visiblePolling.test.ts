import { afterEach, describe, expect, it, vi } from "vitest";
import { QueryClient, QueryObserver, environmentManager, focusManager } from "@tanstack/react-query";
import { followHostVisibility, isDocumentVisible } from "./visiblePolling";

afterEach(() => {
  focusManager.setFocused(undefined);
  vi.unstubAllGlobals();
  vi.useRealTimers();
});

describe("visiblePolling helpers", () => {
  it("accepts explicit visibility argument for unit checks", () => {
    expect(isDocumentVisible("hidden")).toBe(false);
    expect(isDocumentVisible("visible")).toBe(true);
    expect(isDocumentVisible("prerender")).toBe(false);
  });
});

describe("focusManager polling", () => {
  it("resumes polling after a request finishes while the page is hidden", async () => {
    vi.useFakeTimers();
    environmentManager.setIsServer(() => false);
    let calls = 0;
    let release: () => void = () => undefined;
    const queryFn = vi.fn(async () => {
      calls += 1;
      if (calls === 2) {
        await new Promise<void>((resolve) => {
          release = () => resolve();
        });
      }
      return calls;
    });
    const client = new QueryClient({ defaultOptions: { queries: { retry: false, staleTime: 0 } } });
    focusManager.setFocused(false);
    const observer = new QueryObserver(client, {
      queryKey: ["focus-polling"],
      queryFn,
      refetchInterval: 1000,
      refetchIntervalInBackground: false,
      staleTime: 0,
    });
    const unsubscribe = observer.subscribe(() => undefined);
    try {
      await vi.advanceTimersByTimeAsync(0);
      expect(queryFn).toHaveBeenCalledTimes(1);

      await vi.advanceTimersByTimeAsync(2500);
      expect(queryFn).toHaveBeenCalledTimes(1);

      const inFlight = observer.refetch();
      await vi.advanceTimersByTimeAsync(0);
      expect(queryFn).toHaveBeenCalledTimes(2);
      release();
      await inFlight;
      await vi.advanceTimersByTimeAsync(2500);
      expect(queryFn).toHaveBeenCalledTimes(2);

      focusManager.setFocused(true);
      await vi.advanceTimersByTimeAsync(1000);
      expect(queryFn).toHaveBeenCalledTimes(3);
    } finally {
      unsubscribe();
      client.clear();
      environmentManager.setIsServer(() => typeof window === "undefined" || "Deno" in globalThis);
    }
  });
});

describe("followHostVisibility", () => {
  // The WanGP page around the iframe, as far as the bridge can see it.
  function hostPage() {
    const listeners = new Set<(event: MessageEvent) => void>();
    const parent = {};
    const document = { visibilityState: "visible", dispatchEvent: vi.fn() };
    // TanStack's focus manager reads the global document; the bridge notifies the very same object.
    vi.stubGlobal("document", document);
    const target = {
      parent,
      location: { origin: "http://wangp.test" },
      document,
      addEventListener: (_type: "message", listener: (event: MessageEvent) => void) => {
        listeners.add(listener);
      },
      removeEventListener: (_type: "message", listener: (event: MessageEvent) => void) => {
        listeners.delete(listener);
      },
    };
    const post = (data: unknown, source: unknown = parent, origin = "http://wangp.test") => {
      listeners.forEach((listener) => listener({ data, source, origin } as MessageEvent));
    };
    return { target, post, document };
  }

  it("pauses polling while the WanGP tab holding the page is hidden, although the document stays visible", () => {
    const { target, post, document } = hostPage();
    const stop = followHostVisibility(target);

    post({ wangpWebView: "hidden" });
    expect(isDocumentVisible()).toBe(false);
    expect(focusManager.isFocused()).toBe(false);
    expect(document.dispatchEvent).toHaveBeenCalledWith(expect.objectContaining({ type: "visibilitychange" }));

    post({ wangpWebView: "shown" });
    expect(isDocumentVisible()).toBe(true);
    expect(focusManager.isFocused()).toBe(true);
    stop();
  });

  it("leaves the browser tab in charge once the host has shown the page", () => {
    const { target, post, document } = hostPage();
    const stop = followHostVisibility(target);
    post({ wangpWebView: "hidden" });
    post({ wangpWebView: "shown" });

    document.visibilityState = "hidden";
    expect(isDocumentVisible()).toBe(false);
    expect(focusManager.isFocused()).toBe(false);
    stop();
  });

  it("ignores other senders, origins and payloads, and stops listening on teardown", () => {
    const { target, post } = hostPage();
    const stop = followHostVisibility(target);

    post({ wangpWebView: "hidden" }, {}, "http://wangp.test"); // not the WanGP page
    post({ wangpWebView: "hidden" }, undefined, "http://other.test"); // another origin
    post({ wangpWebView: "minimised" });
    post("wangpWebView: hidden");
    expect(isDocumentVisible()).toBe(true);
    expect(focusManager.isFocused()).toBe(true);

    post({ wangpWebView: "hidden" });
    expect(isDocumentVisible()).toBe(false);

    stop();
    post({ wangpWebView: "shown" });
    expect(isDocumentVisible()).toBe(false);
    post({ wangpWebView: "shown" });
    stop(); // the page was shown again for the next test
  });
});
