import { beforeEach, describe, expect, it } from "vitest";
import { generateUiStore } from "./generateUiStore";

describe("generateUiStore scene handoff", () => {
  beforeEach(() => {
    generateUiStore.getState().clearSceneHandoff();
  });

  it("stores and clears an atomic Scene Studio handoff", () => {
    const handoff = {
      prompt: "scene prompt",
      imageRefs: ["images/a.png", "images/b.png"],
      startImage: "images/frame.png",
    };
    generateUiStore.getState().queueSceneHandoff(handoff);
    expect(generateUiStore.getState().pendingSceneHandoff).toEqual(handoff);

    generateUiStore.getState().clearSceneHandoff();
    expect(generateUiStore.getState().pendingSceneHandoff).toBeNull();
  });
});

describe("generateUiStore per-model drafts", () => {
  beforeEach(() => {
    generateUiStore.getState().clearDraft();
  });

  it("keeps a separate draft per model instead of overwriting", () => {
    generateUiStore.getState().saveDraft({ modelType: "model_a", settings: { steps: 8 }, presetId: "" });
    generateUiStore.getState().saveDraft({ modelType: "model_b", settings: { steps: 12 }, presetId: "p1" });

    const drafts = generateUiStore.getState().drafts;
    expect(Object.keys(drafts).sort()).toEqual(["model_a", "model_b"]);
    expect(drafts.model_a.settings).toEqual({ steps: 8 });
    expect(drafts.model_b.settings).toEqual({ steps: 12 });
  });

  it("clears a single model draft without touching the others", () => {
    generateUiStore.getState().saveDraft({ modelType: "model_a", settings: { steps: 8 }, presetId: "" });
    generateUiStore.getState().saveDraft({ modelType: "model_b", settings: { steps: 12 }, presetId: "" });

    generateUiStore.getState().clearDraft("model_a");
    expect(Object.keys(generateUiStore.getState().drafts)).toEqual(["model_b"]);
    expect(generateUiStore.getState().draft?.modelType).toBe("model_b");
  });
});
