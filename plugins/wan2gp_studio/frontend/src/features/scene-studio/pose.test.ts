import { describe, expect, it } from "vitest";
import type { PoseTarget } from "../../api/types";
import type { StudioPoseCameraRecord } from "../pose-camera/poseTargets";
import { parseScenePose, preferredPoseTargetKey, scenePoseFromSettings } from "./pose";

function record(overrides: Partial<StudioPoseCameraRecord> = {}): StudioPoseCameraRecord {
  return {
    version: 1,
    mapKind: "pose",
    palette: "openpose-coco",
    applyMode: "image_start",
    targetKey: "image_start",
    videoPromptTypePatch: "",
    resolution: "832x480",
    camera: { position: [0, 1, 4], target: [0, 1, 0], fov: 45 },
    joints: {},
    rendered: { mediaId: "media-1", path: "images/pose.png", at: 10 },
    ...overrides,
  };
}

function target(targetKey: string, applyMode: string): PoseTarget {
  return {
    target_key: targetKey,
    applyMode,
    video_prompt_type_patch: "",
    map_kinds: ["pose"],
    label: targetKey,
    note: "",
  };
}

describe("scene pose state", () => {
  it("parses a persisted pose and derives missing fields from its record", () => {
    const parsed = parseScenePose({ record: record() });
    expect(parsed).toMatchObject({
      modelType: "",
      targetKey: "image_start",
      applyMode: "image_start",
      mapKind: "pose",
      path: "images/pose.png",
      mediaId: "media-1",
    });
    expect(parseScenePose(null)).toBeNull();
    expect(parseScenePose({ record: { ...record(), version: 2 } })).toBeNull();
    expect(parseScenePose({ record: record(), path: "  " })).toMatchObject({ path: "images/pose.png" });
  });

  it("builds pose state from the settings applied by Pose & Camera", () => {
    const pose = scenePoseFromSettings(
      "minimax_h3_ref2va",
      { studio_pose_camera: record() },
      { id: "media-1", name: "pose.png", path: "images/pose.png" },
    );
    expect(pose).toMatchObject({
      modelType: "minimax_h3_ref2va",
      targetKey: "image_start",
      path: "images/pose.png",
      mediaId: "media-1",
      name: "pose.png",
    });
    expect(scenePoseFromSettings("m", {}, { id: null, name: "", path: "x.png" })).toBeNull();
  });

  it("prefers control-image targets before start and reference slots", () => {
    expect(preferredPoseTargetKey([target("image_refs", "image_refs"), target("image_start", "image_start")])).toBe("image_start");
    expect(preferredPoseTargetKey([target("image_start", "image_start"), target("image_guide", "image_guide")])).toBe("image_guide");
    expect(preferredPoseTargetKey([target("custom", "image_guide")])).toBe("custom");
    expect(preferredPoseTargetKey([])).toBeUndefined();
  });
});
