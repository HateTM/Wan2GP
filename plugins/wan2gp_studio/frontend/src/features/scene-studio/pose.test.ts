import { describe, expect, it } from "vitest";
import type { PoseTarget } from "../../api/types";
import type { StudioPoseCameraRecord } from "../pose-camera/poseTargets";
import {
  MAX_EXTRA_POSES,
  normalizePoseSubject,
  normalizeScenePosePair,
  parseScenePose,
  parseScenePoseList,
  preferredPoseTargetKey,
  scenePoseFromSettings,
  sceneSubjectCount,
  sceneSubjectOptions,
  withPoseSubject,
} from "./pose";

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

  it("parses extra poses with deduplication and the configured cap", () => {
    const entries = [
      { record: record(), path: "images/a.png" },
      { record: record(), path: "images/a.png" },
      { record: record(), path: "images/b.png" },
      { record: record(), path: "images/c.png" },
      { record: record(), path: "images/d.png" },
      { record: record(), path: "images/e.png" },
    ];
    const list = parseScenePoseList(entries);
    expect(list.map((pose) => pose.path)).toEqual(["images/a.png", "images/b.png", "images/c.png"]);
    expect(list).toHaveLength(MAX_EXTRA_POSES);
    expect(parseScenePoseList("nope")).toEqual([]);
  });

  it("normalizes a primary pose and extra poses into one ordered list", () => {
    const primary = parseScenePose({ record: record(), path: "images/a.png" })!;
    const duplicate = parseScenePose({ record: record(), path: "images/a.png" })!;
    const extra = parseScenePose({ record: record(), path: "images/b.png" })!;
    expect(normalizeScenePosePair(primary, [duplicate, extra])).toEqual({
      pose: primary,
      extraPoses: [extra],
    });
    expect(normalizeScenePosePair(null, [extra])).toEqual({
      pose: extra,
      extraPoses: [],
    });
  });

  it("prefers control-image targets before start and reference slots", () => {
    expect(preferredPoseTargetKey([target("image_refs", "image_refs"), target("image_start", "image_start")])).toBe("image_start");
    expect(preferredPoseTargetKey([target("image_start", "image_start"), target("image_guide", "image_guide")])).toBe("image_guide");
    expect(preferredPoseTargetKey([target("custom", "image_guide")])).toBe("custom");
    expect(preferredPoseTargetKey([])).toBeUndefined();
  });

  it("preserves a character binding and derives subject options from the cast", () => {
    const bound = parseScenePose({ record: record(), path: "images/a.png", subject: "<Subject 2>" });
    expect(bound?.subject).toBe("<Subject 2>");
    expect(parseScenePose({ record: record(), subject: "Alice" })?.subject).toBeUndefined();
    expect(withPoseSubject(bound!, "<Picture 1>").subject).toBe("<Picture 1>");
    const cleared = withPoseSubject(bound!, "");
    expect(cleared.subject).toBeUndefined();
    expect("subject" in cleared).toBe(false);
    expect(normalizePoseSubject(" <Subject 1> ")).toBe("<Subject 1>");
    expect(normalizePoseSubject("bad")).toBeUndefined();
    expect(sceneSubjectCount({ cast: "fm" })).toBe(2);
    expect(sceneSubjectCount({ cast: "ffmm" })).toBe(4);
    expect(sceneSubjectCount({ cast: "soloM" })).toBe(1);
    expect(sceneSubjectCount({ cast: "custom", customN: "3" })).toBe(3);
    expect(sceneSubjectCount({ cast: "custom", customN: "9" })).toBe(4);
    expect(sceneSubjectOptions({ cast: "fm" }, [{ path: "images/a.png", name: "refA.png" }])).toEqual([
      { value: "<Subject 1>", label: "<Subject 1> · refA.png" },
      { value: "<Subject 2>", label: "<Subject 2>" },
    ]);
  });
});
