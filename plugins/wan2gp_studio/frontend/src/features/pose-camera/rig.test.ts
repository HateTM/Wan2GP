import { describe, expect, it } from "vitest";
import {
  DEFAULT_JOINTS,
  JOINT_DEFS,
  JOINT_KEYS,
  POSE_PRESETS,
  applyPosePreset,
  clampJointRotation,
  computeJointWorldPositions,
  jointsEqual,
  normalizeJoints,
  serializeJoints,
} from "./rig";
import { cameraStatesEqual, cameraPresetState, fitCameraToRig, normalizeCameraState } from "./presets";
import {
  buildStudioPoseCameraRecord,
  patchVideoPromptType,
  restorePoseFromSettings,
  applyPosePathToSettings,
} from "./poseTargets";
import type { PoseTarget } from "../../api/types";

describe("pose rig kinematics and limits", () => {
  it("declares all parents before children and never allows hyperextension on elbows/knees", () => {
    const seen = new Set<string>();
    for (const def of JOINT_DEFS) {
      if (def.parent) expect(seen.has(def.parent)).toBe(true);
      seen.add(def.key);
    }
    expect(JOINT_KEYS.length).toBe(17);
    for (const elbow of ["elbowL", "elbowR"]) {
      const limits = JOINT_DEFS.find((d) => d.key === elbow)!.limits.x;
      expect(limits[1]).toBe(0); // forearm cannot bend backwards past straight
      expect(limits[0]).toBeLessThan(0);
    }
    for (const knee of ["kneeL", "kneeR"]) {
      const limits = JOINT_DEFS.find((d) => d.key === knee)!.limits.x;
      expect(limits[0]).toBe(0); // knee cannot fold forward
      expect(limits[1]).toBeGreaterThan(0);
    }
  });

  it("clamps angles to joint limits and sanitizes non-finite inputs", () => {
    expect(clampJointRotation("elbowL", { x: -400, y: 999, z: Number.NaN })).toEqual({ x: -150, y: 15, z: 0 });
    expect(clampJointRotation("kneeL", { x: -50, y: 0, z: 0 }).x).toBe(0);
    expect(clampJointRotation("kneeL", { x: 300, y: 0, z: 0 }).x).toBe(145);
    expect(clampJointRotation("unknown", { x: 10, y: 10, z: 10 })).toEqual({ x: 0, y: 0, z: 0 });
  });

  it("forward kinematics moves forearm and hand together when elbow bends", () => {
    const straight = computeJointWorldPositions(DEFAULT_JOINTS);
    expect(straight.wristL[1]).toBeLessThan(straight.elbowL[1]);
    const bent = computeJointWorldPositions({ ...DEFAULT_JOINTS, elbowL: { x: -90, y: 0, z: 0 } });
    // Forearm swings forward (+Z) instead of straight down.
    expect(bent.wristL[2]).toBeGreaterThan(straight.wristL[2] + 0.2);
    expect(Math.abs(bent.wristL[1] - bent.elbowL[1])).toBeLessThan(0.02);
    // Wrist offset from elbow has fixed length 0.26 regardless of rotation.
    const dy = bent.wristL[1] - bent.elbowL[1];
    const dz = bent.wristL[2] - bent.elbowL[2];
    expect(Math.sqrt(dy * dy + dz * dz)).toBeCloseTo(0.26, 4);
  });

  it("pose presets apply, clamp and round-trip serialize without loss", () => {
    for (const preset of POSE_PRESETS) {
      const applied = applyPosePreset(preset.id);
      const restored = restorePoseFromSettings({
        studio_pose_camera: buildStudioPoseCameraRecord({
          mapKind: "pose",
          applyMode: "image_start",
          targetKey: "image_start",
          videoPromptTypePatch: "",
          resolution: "1024x1024",
          camera: cameraPresetState(preset.cameraId || "front")!,
          joints: applied,
          path: "/out/test.png",
        }),
      });
      expect(restored.restored).toBe(true);
      expect(jointsEqual(restored.joints, applied)).toBe(true);
    }
    const serialized = serializeJoints(applyPosePreset("tpose"));
    expect(normalizeJoints(serialized).shoulderL.z).toBe(86);
  });
});

describe("camera presets and fit", () => {
  it("fitCameraToRig frames the mannequin and preserves camera state on round-trip", () => {
    const joints = applyPosePreset("tpose");
    const fitted = fitCameraToRig(joints, 16 / 9);
    expect(cameraStatesEqual(fitted, normalizeCameraState(fitted))).toBe(true);
    expect(fitted.position[2]).toBeGreaterThan(0);
    const tpose = computeJointWorldPositions(joints);
    const spread = Math.abs(tpose.wristL[0] - tpose.wristR[0]);
    expect(spread).toBeGreaterThan(1.2);
    // Distance should comfortably cover a T-pose wingspan at fov 40 on 16:9.
    expect(fitted.position[2]).toBeGreaterThan(1.4);
  });

  it("patchVideoPromptType strips process letters and keeps reference/modifier flags", () => {
    expect(patchVideoPromptType("PVK", "V")).toBe("VK");
    expect(patchVideoPromptType("PDV", "V")).toBe("V");
    expect(patchVideoPromptType("", "V")).toBe("V");
  });
});

describe("pose path application", () => {
  it("appends image_refs and sets video_prompt_type raw mode without duplicates", () => {
    const refTarget: PoseTarget = {
      applyMode: "image_refs",
      target_key: "image_refs",
      video_prompt_type_patch: "I",
      video_prompt_type_add: "I",
      map_kinds: ["shaded", "pose"],
      label: "Refs",
      note: "",
    };
    const next = applyPosePathToSettings({ image_refs: ["/a.png"], video_prompt_type: "PV" }, refTarget, "/b.png");
    expect(next.image_refs).toEqual(["/a.png", "/b.png"]);
    expect(next.video_prompt_type).toBe("PVI");

    const guideTarget: PoseTarget = {
      applyMode: "image_guide",
      target_key: "image_guide",
      video_prompt_type_patch: "V",
      video_prompt_type_set: true,
      map_kinds: ["pose"],
      label: "Guide",
      note: "",
    };
    const g = applyPosePathToSettings({ video_prompt_type: "PVK" }, guideTarget, "/map.png");
    expect(g.image_guide).toBe("/map.png");
    expect(g.video_prompt_type).toBe("VK");
  });
});
