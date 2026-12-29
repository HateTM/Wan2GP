import { afterEach, describe, expect, it } from "vitest";
import { DEFAULT_JOINTS, normalizeJoints } from "./rig";
import type { PoseTarget } from "../../api/types";
import {
  POSE_MAP_CACHE_LIMIT,
  cachePoseMap,
  clearPoseMapCache,
  getCachedPoseMap,
  poseMapCacheKey,
} from "./usePoseApply";
import type { AppliedPoseResult } from "./usePoseApply";

const TARGET: PoseTarget = {
  applyMode: "image_refs",
  target_key: "image_refs",
  video_prompt_type_patch: "I",
  video_prompt_type_add: "I",
  map_kinds: ["pose"],
  label: "Reference image",
  note: "",
};

function cachedResult(path: string): AppliedPoseResult {
  return {
    path,
    mediaId: path,
    name: `${path}.png`,
    record: {
      version: 1,
      mapKind: "pose",
      palette: "openpose-coco",
      applyMode: "image_refs",
      targetKey: "image_refs",
      videoPromptTypePatch: "I",
      resolution: "1024x1024",
      camera: { position: [0, 1, 3], target: [0, 1, 0], fov: 40 },
      joints: {},
      rendered: { mediaId: path, path, at: 1 },
    },
  };
}

describe("pose map cache", () => {
  afterEach(() => clearPoseMapCache());

  it("keys by map kind, target, resolution, camera and joints", () => {
    const base = {
      mapKind: "pose" as const,
      target: TARGET,
      resolution: "1024x1024",
      camera: { position: [0, 1, 3] as [number, number, number], target: [0, 1, 0] as [number, number, number], fov: 40 },
      joints: normalizeJoints(DEFAULT_JOINTS),
    };
    const key = poseMapCacheKey(base);
    expect(poseMapCacheKey({ ...base, joints: normalizeJoints(DEFAULT_JOINTS) })).toBe(key);
    expect(poseMapCacheKey({ ...base, mapKind: "depth" })).not.toBe(key);
    expect(poseMapCacheKey({ ...base, resolution: "512x512" })).not.toBe(key);
    expect(poseMapCacheKey({ ...base, camera: { ...base.camera, fov: 55 } })).not.toBe(key);
    const movedJoints = { ...base.joints, elbowL: { x: -30, y: 0, z: 0 } };
    expect(poseMapCacheKey({ ...base, joints: movedJoints })).not.toBe(key);
    expect(poseMapCacheKey({ ...base, target: { ...TARGET, target_key: "image_guide" } })).not.toBe(key);
  });

  it("stores, refreshes and evicts the oldest entries", () => {
    for (let index = 0; index < POSE_MAP_CACHE_LIMIT + 2; index += 1) {
      cachePoseMap(`key-${index}`, cachedResult(`/assets/${index}.png`));
    }
    expect(getCachedPoseMap("key-0")).toBeNull();
    expect(getCachedPoseMap("key-1")).toBeNull();
    expect(getCachedPoseMap("key-2")?.path).toBe("/assets/2.png");
    expect(getCachedPoseMap("key-2")?.path).toBe("/assets/2.png");
    clearPoseMapCache();
    expect(getCachedPoseMap("key-2")).toBeNull();
  });
});
