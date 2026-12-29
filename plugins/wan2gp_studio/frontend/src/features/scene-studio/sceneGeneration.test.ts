import { projectScene, readMeta } from "./sceneMeta";
import { describe, expect, it } from "vitest";
import type { ModelDetailResponse, ModelMetadataRecord } from "../../api/types";
import type { StudioPoseCameraRecord } from "../pose-camera/poseTargets";
import { buildSceneGenerationPayload, detailAcceptsReferenceImages, detailAcceptsStartImage, detailSupportsScenePose, isSceneImagePath, lowestSceneResolution, modelAcceptsStartImage, modelOutputKind, pickLightSceneModel, poseEnhanceContext, posesTargetStartImage, sceneResolutionChoices, sceneStrengthControls, sceneStrengthSetting } from "./sceneGeneration";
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
    const inputs = {
      detail: detail(),
      modelType: "fake_h3",
      prompt: "  subject_definitions: test  ",
      refs: [{ path: "/assets/ref-a.png", name: "a.png" }, { path: "/assets/ref-b.png", name: "b.png" }],
      pose: poseState(),
    };
    const editor = readMeta(undefined, inputs.refs, inputs.pose, []);
    editor.poses[0].stageId = "secIntro";
    editor.poses[0].source = "library";
    const projected = projectScene(editor, inputs.refs, inputs.pose, []);
    const result = buildSceneGenerationPayload(inputs);
    expect(buildSceneGenerationPayload({...inputs,...projected})).toEqual(result);
    expect(result!.payload).toMatchSnapshot();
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

  it("appends extra pose maps to references in order", () => {
    const extra = poseState({
      path: "/assets/pose-2.png",
      mediaId: "m2",
      name: "pose-2.png",
      record: { ...poseState().record, rendered: { mediaId: "m2", path: "/assets/pose-2.png", at: 2 } },
    });
    const result = buildSceneGenerationPayload({
      detail: detail(),
      modelType: "fake_h3",
      prompt: "a prompt",
      refs: [{ path: "/assets/ref-a.png", name: "a.png" }],
      pose: poseState(),
      extraPoses: [extra],
    });
    expect(result).not.toBeNull();
    expect(result!.droppedPose).toBe(false);
    expect(result!.payload.image_refs).toEqual([
      "/assets/ref-a.png",
      "/assets/pose.png",
      "/assets/pose-2.png",
    ]);
    expect(result!.payload.studio_pose_camera).toEqual(poseState().record);
  });

  it("applies a start frame separately from references and skips conflicting start poses", () => {
    const startDetail = detail({
      metadata: { model_type: "vid", media_inputs: { image: { start: true, reference: true } } },
      defaults: { prompt: "", resolution: "768x1280", image_start: "" },
      pose_targets: [
        {
          applyMode: "image_start",
          target_key: "image_start",
          video_prompt_type_patch: "",
          video_prompt_type_add: "",
          map_kinds: ["pose"],
          label: "Start frame",
          note: "",
        },
        ...detail().pose_targets!,
      ],
    });
    expect(modelAcceptsStartImage(startDetail.metadata)).toBe(true);
    expect(detailAcceptsStartImage(startDetail)).toBe(true);
    expect(isSceneImagePath("/assets/frame.png")).toBe(true);
    expect(isSceneImagePath("/assets/clip.mp4")).toBe(false);

    const startPose = poseState({
      targetKey: "image_start",
      applyMode: "image_start",
      record: { ...poseState().record, targetKey: "image_start", applyMode: "image_start" },
    });
    expect(posesTargetStartImage(startDetail, [startPose])).toBe(true);
    expect(posesTargetStartImage(startDetail, [poseState()])).toBe(false);

    const result = buildSceneGenerationPayload({
      detail: startDetail,
      modelType: "vid",
      prompt: "a prompt",
      refs: [{ path: "/assets/ref.png", name: "ref.png" }],
      startImage: " /assets/frame.png ",
      pose: startPose,
    });
    expect(result).not.toBeNull();
    expect(result!.payload.image_start).toBe("/assets/frame.png");
    expect(result!.payload.image_refs).toEqual(["/assets/ref.png"]);
    expect(result!.payload.studio_pose_camera).toBeUndefined();
    expect(result!.droppedStartImage).toBe(false);
    expect(result!.startPoseConflict).toBe(true);
    expect(result!.droppedPose).toBe(true);

    const noStartDetail = detail({
      metadata: { model_type: "vid", media_inputs: { image: { reference: true } } },
      pose_targets: detail().pose_targets,
    });
    expect(detailAcceptsStartImage(noStartDetail)).toBe(false);
    const dropped = buildSceneGenerationPayload({
      detail: noStartDetail,
      modelType: "vid",
      prompt: "a prompt",
      refs: [],
      startImage: "/assets/frame.png",
      pose: null,
    });
    expect(dropped!.payload.image_start).toBeUndefined();
    expect(dropped!.droppedStartImage).toBe(true);
    expect(dropped!.startPoseConflict).toBe(false);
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

  it("applies the model's control or denoise strength when requested", () => {
    const controlDetail = detail({ defaults: { prompt: "", resolution: "768x1280", control_net_weight: 1 } });
    expect(sceneStrengthSetting(controlDetail)).toBe("control_net_weight");
    const withControl = buildSceneGenerationPayload({
      detail: controlDetail,
      modelType: "fake_h3",
      prompt: "a prompt",
      refs: [],
      pose: poseState(),
      controlStrength: 0.65,
    });
    expect(withControl!.payload.control_net_weight).toBe(0.65);

    const denoiseDetail = detail({ defaults: { prompt: "", resolution: "768x1280", denoising_strength: 0.85 } });
    expect(sceneStrengthSetting(denoiseDetail)).toBe("denoising_strength");
    const withDenoise = buildSceneGenerationPayload({
      detail: denoiseDetail,
      modelType: "fake_h3",
      prompt: "a prompt",
      refs: [],
      pose: poseState(),
      controlStrength: 0.8,
    });
    expect(withDenoise!.payload.denoising_strength).toBe(0.8);

    const plainDetail = detail();
    expect(sceneStrengthSetting(plainDetail)).toBeNull();
    const withoutSupport = buildSceneGenerationPayload({
      detail: plainDetail,
      modelType: "fake_h3",
      prompt: "a prompt",
      refs: [],
      pose: poseState(),
      controlStrength: 0.5,
    });
    expect(withoutSupport!.payload.control_net_weight).toBeUndefined();
    expect(withoutSupport!.payload.denoising_strength).toBeUndefined();
  });

  it("uses native settings to detect VACE control weights and ignore unsupported strength", () => {
    const vaceDetail = detail({
      defaults: {
        prompt: "",
        resolution: "832x480",
        control_net_weight: 1,
        control_net_weight2: 1,
        denoising_strength: 1,
      },
      native_settings: [
        { key: "denoising_strength", label: "Denoising Strength", type: "number", min: 0, max: 1, step: 0.01 },
        { key: "control_net_weight", label: "Vace Weight #1", type: "number", min: 0, max: 2, step: 0.01 },
        { key: "control_net_weight2", label: "Vace Weight #2", type: "number", min: 0, max: 2, step: 0.01 },
      ],
    });
    const controls = sceneStrengthControls(vaceDetail);
    expect(controls.map((control) => control.key)).toEqual(["control_net_weight", "control_net_weight2"]);
    expect(controls[0]).toMatchObject({ label: "Vace Weight #1", min: 0, max: 2, defaultValue: 1 });
    expect(controls[1]).toMatchObject({ label: "Vace Weight #2", min: 0, max: 2, defaultValue: 1 });
    const inputs = {
      detail: vaceDetail,
      modelType: "fake_h3",
      prompt: "a prompt",
      refs: [],
      pose: poseState(),
      strengthValues: { control_net_weight: 0.7, control_net_weight2: 0.4 },
    };
    const editor = readMeta(undefined, inputs.refs, inputs.pose, []);
    editor.poses[0].stageId = "secIntro";
    editor.poses[0].source = "library";
    const projected = projectScene(editor, inputs.refs, inputs.pose, []);
    const vacePayload = buildSceneGenerationPayload(inputs);
    expect(buildSceneGenerationPayload({...inputs,...projected})).toEqual(vacePayload);
    expect(vacePayload!.payload).toMatchSnapshot();
    expect(vacePayload!.payload.control_net_weight).toBe(0.7);
    expect(vacePayload!.payload.control_net_weight2).toBe(0.4);
    expect(vacePayload!.payload.denoising_strength).toBe(1);

    const plainDetail = detail({
      defaults: { prompt: "", resolution: "768x1280", control_net_weight: 1, denoising_strength: 1 },
      native_settings: [{ key: "guidance_scale", label: "Guidance", type: "number" }],
    });
    expect(sceneStrengthControls(plainDetail)).toEqual([]);
    expect(sceneStrengthSetting(plainDetail)).toBeNull();

    const denoiseDetail = detail({
      defaults: { prompt: "", resolution: "768x1280", control_net_weight: 1, denoising_strength: 0.9 },
      native_settings: [{ key: "denoising_strength", label: "Denoising Strength", type: "number", min: 0, max: 1, step: 0.01 }],
    });
    expect(sceneStrengthControls(denoiseDetail)).toEqual([{
      key: "denoising_strength",
      label: "Denoising Strength",
      min: 0,
      max: 1,
      step: 0.01,
      defaultValue: 0.9,
    }]);
  });

  it("extracts resolution choices and applies a valid quick resolution", () => {
    const withChoices = detail({
      resolution_choices: [
        { label: "768x1280", value: "768x1280" },
        { label: "480x832", value: "480x832" },
        { label: "480x832", value: "480x832" },
        { label: "bad", value: "" },
      ],
    });
    expect(sceneResolutionChoices(withChoices)).toEqual(["768x1280", "480x832"]);
    const low = buildSceneGenerationPayload({
      detail: withChoices,
      modelType: "fake_h3",
      prompt: "a prompt",
      refs: [],
      pose: null,
      resolution: "480x832",
    });
    expect(low!.payload.resolution).toBe("480x832");
    const invalid = buildSceneGenerationPayload({
      detail: withChoices,
      modelType: "fake_h3",
      prompt: "a prompt",
      refs: [],
      pose: null,
      resolution: "2048x2048",
    });
    expect(invalid!.payload.resolution).toBe("768x1280");
    const withoutChoices = detail({ resolution_choices: [] });
    expect(sceneResolutionChoices(withoutChoices)).toEqual([]);
    const free = buildSceneGenerationPayload({
      detail: withoutChoices,
      modelType: "fake_h3",
      prompt: "a prompt",
      refs: [],
      pose: null,
      resolution: "512x512",
    });
    expect(free!.payload.resolution).toBe("512x512");
  });

  it("picks the lightest available model and smallest resolution for draft mode", () => {
    expect(lowestSceneResolution([])).toBeNull();
    expect(lowestSceneResolution(["768x1280", "480x832", "832x480", "bad"])).toBe("480x832");
    expect(lowestSceneResolution(["512x512", "768x1280"])).toBe("512x512");

    const models = [
      { model_type: "wan_14b", name: "Wan 14B", outputs: ["video"] },
      { model_type: "flux2_klein_12b", name: "Flux 12B", outputs: ["image"] },
      { model_type: "flux2_klein_4b", name: "Flux 4B", outputs: ["image"], availability: true },
      { model_type: "qwen_image_lite", name: "Qwen Lite", outputs: ["image"] },
      { model_type: "small_video_2b", name: "Small 2B", outputs: ["video"], availability: { available: false } },
    ] as ModelMetadataRecord[];
    expect(pickLightSceneModel([])).toBeNull();
    expect(pickLightSceneModel(models.slice(0, 2))).toBe("flux2_klein_12b");
    expect(pickLightSceneModel(models.slice(1, 3))).toBe("flux2_klein_4b");
    expect(pickLightSceneModel(models.slice(1, 4))).toBe("flux2_klein_4b");
    expect(pickLightSceneModel(models.slice(3, 5))).toBe("qwen_image_lite");
    expect(pickLightSceneModel(models.slice(3, 4))).toBe("qwen_image_lite");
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

  it("includes library metadata hints and camera without a pose record camera", () => {
    const withMetadata = poseState({ promptHint: "hands on hips", camera: "low angle" });
    const single = poseEnhanceContext(withMetadata);
    expect(single).toContain("Pose library camera: low angle");
    expect(single).toContain("Pose library hint: hands on hips");
    const metadataOnly = { path: "/assets/meta.png", record: { version: 1 }, promptHint: "wide stance", camera: "eye level" } as ScenePoseState;
    const hintOnly = poseEnhanceContext(metadataOnly);
    expect(hintOnly).toContain("pose library reference");
    expect(hintOnly).toContain("Pose library hint: wide stance");
    const multiple = poseEnhanceContext([poseState(), metadataOnly]);
    expect(multiple).toContain("Pose library hint: wide stance");
  });

  it("describes multiple pose maps for prompt enhancement", () => {
    const extra = poseState({ path: "/assets/pose-2.png", mediaId: "m2" });
    const context = poseEnhanceContext([poseState(), extra]);
    expect(context).toContain("2 3D Pose & Camera control maps");
    expect(context).toContain("1) pose map with camera position [0.00, 1.00, 3.00]");
    expect(context).toContain("2) pose map with camera position [0.00, 1.00, 3.00]");
  });

  it("includes character bindings in prompt enhancement guidance", () => {
    const single = poseEnhanceContext(poseState({ subject: "<Subject 2>" }));
    expect(single).toContain("bound to <Subject 2>");
    expect(single).toContain("apply the body pose and silhouette to <Subject 2> only");

    const first = poseState({ subject: "<Subject 1>" });
    const second = poseState({
      path: "/assets/pose-2.png",
      mediaId: "m2",
      subject: "<Subject 2>",
    });
    const multiple = poseEnhanceContext([first, second]);
    expect(multiple).toContain("(bound to <Subject 1>)");
    expect(multiple).toContain("(bound to <Subject 2>)");
    expect(multiple).toContain("Apply each bound control map to its named subject only (<Subject 1> uses control map 1, <Subject 2> uses control map 2)");
  });
});
