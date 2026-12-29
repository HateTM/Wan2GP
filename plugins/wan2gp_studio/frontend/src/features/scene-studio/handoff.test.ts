import { describe, expect, it } from "vitest";
import type { ModelMetadataRecord } from "../../api/types";
import { applyScenePoseToGenerateSettings, applyScenePosesToGenerateSettings, isH3Ref2vaArchitecture, normalizeScenePrompt, pickH3Ref2vaModel } from "./handoff";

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

describe("applyScenePoseToGenerateSettings", () => {
  const pose = {
    modelType: "h3",
    targetKey: "image_refs",
    applyMode: "image_refs",
    mapKind: "pose",
    path: "images/pose.png",
    mediaId: "media-1",
    name: "pose.png",
    record: { version: 1 } as never,
  };

  it("appends a pose map to existing reference images and records studio_pose_camera", () => {
    const targets = [{
      target_key: "image_refs",
      applyMode: "image_refs",
      video_prompt_type_patch: "I",
      video_prompt_type_add: "I",
      map_kinds: ["pose"],
      label: "References",
      note: "",
    }];
    const result = applyScenePoseToGenerateSettings({ image_refs: ["images/ref.png"], prompt: "p" }, targets, pose);
    expect(result.applied).toBe(true);
    expect(result.dropped).toBe(false);
    expect(result.settings.image_refs).toEqual(["images/ref.png", "images/pose.png"]);
    expect(result.settings.studio_pose_camera).toEqual(pose.record);
  });

  it("applies a control image with the target's video prompt patch", () => {
    const targets = [{
      target_key: "image_guide",
      applyMode: "image_guide",
      video_prompt_type_patch: "V",
      video_prompt_type_set: true,
      map_kinds: ["pose"],
      label: "Control",
      note: "",
    }];
    const result = applyScenePoseToGenerateSettings(
      { video_prompt_type: "P" },
      targets,
      { ...pose, targetKey: "image_guide", applyMode: "image_guide" },
    );
    expect(result.applied).toBe(true);
    expect(result.settings.image_guide).toBe("images/pose.png");
    expect(result.settings.video_prompt_type).toBe("V");
  });

  it("reports a dropped pose when the target model has no matching slot", () => {
    const result = applyScenePoseToGenerateSettings({ prompt: "p" }, [], pose);
    expect(result.applied).toBe(false);
    expect(result.dropped).toBe(true);
    expect(result.settings).toEqual({ prompt: "p" });
  });

  it("leaves settings untouched when no pose is present", () => {
    const settings = { prompt: "p" };
    const result = applyScenePoseToGenerateSettings(settings, [], null);
    expect(result).toEqual({ settings, applied: false, dropped: false });
  });

  it("appends multiple reference pose maps and keeps the first as studio_pose_camera", () => {
    const targets = [{
      target_key: "image_refs",
      applyMode: "image_refs",
      video_prompt_type_patch: "I",
      video_prompt_type_add: "I",
      map_kinds: ["pose"],
      label: "References",
      note: "",
    }];
    const second = {
      ...pose,
      path: "images/pose-2.png",
      mediaId: "media-2",
      name: "pose-2.png",
      record: { version: 1, targetKey: "image_refs" } as never,
    };
    const result = applyScenePosesToGenerateSettings(
      { image_refs: ["images/ref.png"], prompt: "p" },
      targets,
      [pose, second],
    );
    expect(result.applied).toBe(true);
    expect(result.dropped).toBe(false);
    expect(result.appliedCount).toBe(2);
    expect(result.droppedCount).toBe(0);
    expect(result.settings.image_refs).toEqual(["images/ref.png", "images/pose.png", "images/pose-2.png"]);
    expect(result.settings.studio_pose_camera).toEqual(pose.record);
  });

  it("keeps only one map for a single control slot and reports the extra as dropped", () => {
    const targets = [{
      target_key: "image_guide",
      applyMode: "image_guide",
      video_prompt_type_patch: "V",
      video_prompt_type_set: true,
      map_kinds: ["pose"],
      label: "Control",
      note: "",
    }];
    const second = { ...pose, path: "images/pose-2.png", targetKey: "image_guide", applyMode: "image_guide" };
    const result = applyScenePosesToGenerateSettings(
      { video_prompt_type: "P" },
      targets,
      [{ ...pose, targetKey: "image_guide", applyMode: "image_guide" }, second],
    );
    expect(result.applied).toBe(true);
    expect(result.dropped).toBe(true);
    expect(result.appliedCount).toBe(1);
    expect(result.droppedCount).toBe(1);
    expect(result.settings.image_guide).toBe("images/pose.png");
    expect(result.settings.video_prompt_type).toBe("V");
  });
});
