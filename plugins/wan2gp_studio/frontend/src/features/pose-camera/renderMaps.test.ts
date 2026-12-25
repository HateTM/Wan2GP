import { describe, expect, it } from "vitest";
import { flipRowsBottomUpToTopDown, normalizeRenderSize } from "./renderMaps";
import { patchPoseIntoNodeParams, patchPoseIntoSettings } from "./usePoseApply";
import type { PoseTarget } from "../../api/types";
import type { AppliedPoseResult } from "./usePoseApply";

describe("normalizeRenderSize", () => {
  it("parses WxH and keeps aspect ratio under the 2048 cap with even sides", () => {
    expect(normalizeRenderSize("1024x1024")).toEqual({ width: 1024, height: 1024 });
    expect(normalizeRenderSize("1920x1080")).toEqual({ width: 1920, height: 1080 });
    const big = normalizeRenderSize("4096x2048");
    expect(big.width).toBe(2048);
    expect(big.height).toBe(1024);
    const tall = normalizeRenderSize("3000x7000", 2048);
    expect(tall.height).toBe(2048);
    expect(tall.width % 2).toBe(0);
    expect(tall.height % 2).toBe(0);
    expect(tall.width / tall.height).toBeCloseTo(3000 / 7000, 1);
    expect(normalizeRenderSize("not-a-size")).toEqual({ width: 1024, height: 1024 });
    expect(normalizeRenderSize(undefined)).toEqual({ width: 1024, height: 1024 });
  });
});

describe("flipRowsBottomUpToTopDown", () => {
  it("flips 2 rows of pixels without extra allocations", () => {
    // 2x2 image: top row red [255,0,0], bottom row blue [0,0,255]
    const glBottomUp = new Uint8Array([
      0, 0, 255, 255, 0, 0, 255, 255, // bottom row (y=0 in GL)
      255, 0, 0, 255, 0, 255, 0, 255,  // top row (y=1 in GL)
    ]);
    const target = new Uint8ClampedArray(16);
    const out = flipRowsBottomUpToTopDown(glBottomUp, 2, 2, target);
    expect(out).toBe(target);
    expect(Array.from(out.slice(0, 4))).toEqual([255, 0, 0, 255]);
    expect(Array.from(out.slice(4, 8))).toEqual([0, 255, 0, 255]);
    expect(Array.from(out.slice(8, 12))).toEqual([0, 0, 255, 255]);
  });
});

describe("pose patches preserve attachments and poseCamera", () => {
  const target: PoseTarget = {
    applyMode: "image_guide",
    target_key: "image_guide",
    video_prompt_type_patch: "V",
    map_kinds: ["pose"],
    label: "Guide",
    note: "",
  };
  const applied: AppliedPoseResult = {
    path: "/out/map.png",
    mediaId: "m1",
    name: "map.png",
    record: {
      version: 1,
      mapKind: "pose",
      palette: "openpose-coco",
      applyMode: "image_guide",
      targetKey: "image_guide",
      videoPromptTypePatch: "V",
      resolution: "1024x1024",
      camera: { position: [0, 1, 3], target: [0, 1, 0], fov: 40 },
      joints: {},
      rendered: { mediaId: "m1", path: "/out/map.png", at: 123 },
    },
  };

  it("writes image_guide and studio_pose_camera in settings", () => {
    const next = patchPoseIntoSettings({ prompt: "hello", video_prompt_type: "PV" }, applied, target);
    expect(next.image_guide).toBe("/out/map.png");
    expect(next.prompt).toBe("hello");
    expect(next.video_prompt_type).toBe("V");
    expect(next.studio_pose_camera).toEqual(applied.record);
  });

  it("writes path and poseCamera in node params without leaking poseCamera into settings", () => {
    const params = patchPoseIntoNodeParams({ prompt: "node", video_prompt_type: "PDV" }, applied, target);
    expect(params.image_guide).toBe("/out/map.png");
    expect(params.video_prompt_type).toBe("V");
    expect(params.poseCamera).toEqual(applied.record);
    expect(params.studio_pose_camera).toBeUndefined();
  });
});
