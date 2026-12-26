import { afterEach, describe, expect, it, vi } from "vitest";
import { uploadMediaFile } from "../media";

describe("uploadMediaFile", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("rejects immediately with AbortError when the signal is already aborted", async () => {
    const xhrFactory = vi.fn();
    vi.stubGlobal("XMLHttpRequest", xhrFactory);
    const controller = new AbortController();
    controller.abort();
    await expect(
      uploadMediaFile(new File(["abc"], "a.png", { type: "image/png" }), undefined, controller.signal),
    ).rejects.toMatchObject({ name: "AbortError" });
    expect(xhrFactory).not.toHaveBeenCalled();
  });
});
