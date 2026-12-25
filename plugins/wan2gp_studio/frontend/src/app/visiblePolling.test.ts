import { afterEach, describe, expect, it, vi } from "vitest";
import { isDocumentVisible, visibleIntervalMs } from "./visiblePolling";

afterEach(() => {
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
