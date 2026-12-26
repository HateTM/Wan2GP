import { afterEach, describe, expect, it, vi } from "vitest";
import { focusManager } from "@tanstack/react-query";
import { followHostVisibility, isDocumentVisible, visibleIntervalMs } from "./visiblePolling";

afterEach(() => {
  focusManager.setFocused(undefined);
  vi.unstubAllGlobals();
});

describe("visiblePolling helpers", () => {
  it("returns the interval only when the tab is visible", () => {
    const twoSeconds = visibleIntervalMs(2000);
    const chip = visibleIntervalMs(15000);
    vi.stubGlobal("document", { visibilityState: "visible" });
    expect(twoSeconds()).toBe(2000);
    expect(chip()).toBe(15000);

    vi.stubGlobal("document", { visibilityState: "hidden" });
    expect(twoSeconds()).toBe(false);
    expect(chip()).toBe(false);
  });

  it("accepts explicit visibility argument for unit checks", () => {
    expect(isDocumentVisible("hidden")).toBe(false);
    expect(isDocumentVisible("visible")).toBe(true);
    expect(isDocumentVisible("prerender")).toBe(false);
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
    const liveTelemetry = visibleIntervalMs(2000);

    post({ wangpWebView: "hidden" });
    expect(isDocumentVisible()).toBe(false);
    expect(liveTelemetry()).toBe(false);
    expect(focusManager.isFocused()).toBe(false);
    expect(document.dispatchEvent).toHaveBeenCalledWith(expect.objectContaining({ type: "visibilitychange" }));

    post({ wangpWebView: "shown" });
    expect(isDocumentVisible()).toBe(true);
    expect(liveTelemetry()).toBe(2000);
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
