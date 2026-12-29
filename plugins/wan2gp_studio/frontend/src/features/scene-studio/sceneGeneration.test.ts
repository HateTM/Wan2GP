import { describe, expect, it } from "vitest";
import type { ModelDetailResponse, ModelMetadataRecord } from "../../api/types";
import type { StudioPoseCameraRecord } from "../pose-camera/poseTargets";
import { buildSceneGenerationPayload, detailAcceptsReferenceImages, detailSupportsScenePose, modelOutputKind, poseEnhanceContext } from "./sceneGeneration";
import type { ScenePoseState } from "./types";

function poseState(overrides: Partial<ScenePoseState> = {}): ScenePoseState {
  const record: StudioPoseCameraRecord = {
    version: 1,
    mapKind: "pose",
    palette: "openpose-coco",
    applyMode: "image_refs",
    targetKey: "image_refs",
    videoPromptTypePatch: "I",
    resolution: "1024x1024",
    camera: { position: [0, 1, 3], target: [0, 1, 0], fov: 40 },
    joints: {},
    rendered: { mediaId: "m1", path: "/assets/pose.png", at: 1 },
  };
  return {
    modelType: "fake_h3",
    targetKey: "image_refs",
    applyMode: "image_refs",
    mapKind: "pose",
    path: "/assets/pose.png",
    mediaId: "m1",
    name: "pose.png",
    record,
    ...overrides,
  };
}

function detail(overrides: Partial<ModelDetailResponse> = {}): ModelDetailResponse {
  return {
    model: {},
    metadata: {
      model_type: "fake_h3",
      media_inputs: { image: { reference: true } },
      outputs: ["video"],
    },
    schema: {},
    defaults: { prompt: "", resolution: "768x1280", seed: -1 },
    native_settings: [],
    resolution_choices: [],
    pose_targets: [{
      applyMode: "image_refs",
      target_key: "image_refs",
      video_prompt_type_patch: "I",
      video_prompt_type_add: "I",
      map_kinds: ["pose"],
      label: "Reference image",
      note: "",
    }],
    presets: {},
    loras: {},
    ...overrides,
  };
}

describe("scene generation helpers", () => {
  it("classifies model outputs for the image/video switches", () => {
    expect(modelOutputKind({ model_type: "img", outputs: ["image"] } as ModelMetadataRecord)).toBe("image");
    expect(modelOutputKind({ model_type: "vid", main_output: "video" } as ModelMetadataRecord)).toBe("video");
    expect(modelOutputKind({ model_type: "aud", outputs: ["audio"] } as ModelMetadataRecord)).toBe("other");
  });

  it("builds a job payload with ordered refs and the pose control map", () => {
    const result = buildSceneGenerationPayload({
      detail: detail(),
      modelType: "fake_h3",
      prompt: "  subject_definitions: test  ",
      refs: [{ path: "/assets/ref-a.png", name: "a.png" }, { path: "/assets/ref-b.png", name: "b.png" }],
      pose: poseState(),
    });
    expect(result).not.toBeNull();
    expect(result!.droppedRefs).toBe(false);
    expect(result!.droppedPose).toBe(false);
    expect(result!.payload.model_type).toBe("fake_h3");
    expect(result!.payload.prompt).toBe("subject_definitions: test");
    expect(result!.payload.resolution).toBe("768x1280");
    expect(result!.payload.image_refs).toEqual([
      "/assets/ref-a.png",
      "/assets/ref-b.png",
      "/assets/pose.png",
    ]);
    expect(result!.payload.video_prompt_type).toBe("I");
    expect(result!.payload.studio_pose_camera).toEqual(poseState().record);
  });

  it("drops refs and pose when the target model cannot accept them", () => {
    const noRefDetail = detail({
      metadata: { model_type: "img", media_inputs: { image: { start: true } } },
      pose_targets: [],
    });
    expect(detailAcceptsReferenceImages(noRefDetail)).toBe(false);
    expect(detailSupportsScenePose(noRefDetail, poseState())).toBe(false);
    const result = buildSceneGenerationPayload({
      detail: noRefDetail,
      modelType: "img",
      prompt: "a prompt",
      refs: [{ path: "/assets/ref-a.png", name: "a.png" }],
      pose: poseState(),
    });
    expect(result!.droppedRefs).toBe(true);
    expect(result!.droppedPose).toBe(true);
    expect(result!.payload.image_refs).toBeUndefined();
    expect(result!.payload.studio_pose_camera).toBeUndefined();
  });

  it("returns null for an empty placeholder prompt", () => {
    expect(buildSceneGenerationPayload({
      detail: detail(),
      modelType: "fake_h3",
      prompt: "Hit New scene.",
      refs: [],
      pose: null,
    })).toBeNull();
  });

  it("describes pose and camera for prompt enhancement", () => {
    expect(poseEnhanceContext(null)).toBe("");
    const context = poseEnhanceContext(poseState());
    expect(context).toContain("pose control map");
    expect(context).toContain("camera position [0.00, 1.00, 3.00]");
    expect(context).toContain("target [0.00, 1.00, 0.00]");
    expect(context).toContain("fov 40.0 degrees");
  });
});
