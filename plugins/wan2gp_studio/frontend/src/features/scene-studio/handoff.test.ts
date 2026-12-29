import { describe, expect, it } from "vitest";
import type { ModelMetadataRecord } from "../../api/types";
import { isH3Ref2vaArchitecture, normalizeScenePrompt, pickH3Ref2vaModel } from "./handoff";

const available = { available: true, status: "available" };
const missing = { available: false, status: "missing" };

function model(modelType: string, architecture: string, availability: ModelMetadataRecord["availability"] = available): ModelMetadataRecord {
  return { model_type: modelType, name: modelType, architecture, availability };
}

describe("normalizeScenePrompt", () => {
  it("trims scene text and rejects the empty placeholder", () => {
    expect(normalizeScenePrompt("  [Shot 1] At 00:00.000 ...  ")).toBe("[Shot 1] At 00:00.000 ...");
    expect(normalizeScenePrompt("Hit New scene.")).toBe("");
    expect(normalizeScenePrompt("   ")).toBe("");
  });
});

describe("isH3Ref2vaArchitecture", () => {
  it("matches only H3 Ref2VA architectures", () => {
    expect(isH3Ref2vaArchitecture("minimax_h3_ref2va_pruned")).toBe(true);
    expect(isH3Ref2vaArchitecture("minimax_h3_ref2va")).toBe(true);
    expect(isH3Ref2vaArchitecture("minimax_h3_fl2va")).toBe(false);
    expect(isH3Ref2vaArchitecture("minimax_h3_control_pruned")).toBe(false);
    expect(isH3Ref2vaArchitecture(undefined)).toBe(false);
  });
});

describe("pickH3Ref2vaModel", () => {
  it("keeps the currently selected H3 Ref2VA model", () => {
    const models = [
      model("h3_base", "minimax_h3_ref2va"),
      model("h3_pruned", "minimax_h3_ref2va_pruned"),
      model("qwen", "qwen_image"),
    ];
    expect(pickH3Ref2vaModel(models, "h3_base")?.model_type).toBe("h3_base");
  });

  it("prefers an available pruned Ref2VA model over other candidates", () => {
    const models = [
      model("h3_missing", "minimax_h3_ref2va_pruned", missing),
      model("h3_base", "minimax_h3_ref2va"),
      model("h3_pruned", "minimax_h3_ref2va_pruned"),
      model("qwen", "qwen_image"),
    ];
    expect(pickH3Ref2vaModel(models, "qwen")?.model_type).toBe("h3_pruned");
  });

  it("recognizes catalog metadata that exposes base_model_type instead of architecture", () => {
    const models: ModelMetadataRecord[] = [
      {
        model_type: "minimax_h3_fasth3_omni_nvfp4",
        name: "FastH3 Omni",
        base_model_type: "minimax_h3_ref2va_pruned",
        availability: available,
      },
    ];
    expect(pickH3Ref2vaModel(models, "qwen_image")?.model_type).toBe("minimax_h3_fasth3_omni_nvfp4");
  });

  it("falls back to an available base Ref2VA model and ignores unavailable only options", () => {
    const models = [
      model("h3_missing", "minimax_h3_ref2va_pruned", missing),
      model("h3_base", "minimax_h3_ref2va", true),
      model("qwen", "qwen_image"),
    ];
    expect(pickH3Ref2vaModel(models, "qwen")?.model_type).toBe("h3_base");
    expect(pickH3Ref2vaModel([model("h3_missing", "minimax_h3_ref2va_pruned", missing)], null)).toBeNull();
    expect(pickH3Ref2vaModel([model("qwen", "qwen_image")], "qwen")).toBeNull();
  });
});
