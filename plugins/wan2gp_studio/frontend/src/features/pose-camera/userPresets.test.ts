import { afterEach, beforeEach, describe, expect, it } from "vitest";
import { DEFAULT_JOINTS, normalizeJoints, type JointMap } from "./rig";
import {
  MAX_USER_POSE_PRESETS,
  USER_POSE_PRESETS_KEY,
  deleteUserPosePreset,
  loadUserPosePresets,
  saveUserPosePreset,
} from "./userPresets";

function memoryStorage(): Storage {
  const data = new Map<string, string>();
  return {
    get length() {
      return data.size;
    },
    clear: () => data.clear(),
    getItem: (key: string) => data.get(key) ?? null,
    key: (index: number) => Array.from(data.keys())[index] ?? null,
    removeItem: (key: string) => {
      data.delete(key);
    },
    setItem: (key: string, value: string) => {
      data.set(key, String(value));
    },
  };
}

describe("user pose presets", () => {
  let original: unknown;

  beforeEach(() => {
    original = (globalThis as { localStorage?: unknown }).localStorage;
    (globalThis as { localStorage?: unknown }).localStorage = memoryStorage();
  });

  afterEach(() => {
    if (original === undefined) delete (globalThis as { localStorage?: unknown }).localStorage;
    else (globalThis as { localStorage?: unknown }).localStorage = original;
  });

  it("saves, loads and deletes a custom pose with its camera", () => {
    const joints: JointMap = { ...normalizeJoints(DEFAULT_JOINTS) };
    joints.elbowL = { x: -35, y: -12, z: 8 };
    const saved = saveUserPosePreset("  My pose  ", joints, {
      position: [1, 2, 3],
      target: [0, 1, 0],
      fov: 42,
    });
    expect(saved).toHaveLength(1);
    expect(saved[0].name).toBe("My pose");
    expect(saved[0].joints.elbowL).toEqual({ x: -35, y: -12, z: 8 });
    expect(saved[0].camera).toEqual({ position: [1, 2, 3], target: [0, 1, 0], fov: 42 });

    const listed = loadUserPosePresets();
    expect(listed).toHaveLength(1);
    expect(listed[0].id).toBe(saved[0].id);

    expect(deleteUserPosePreset(saved[0].id)).toEqual([]);
    expect(loadUserPosePresets()).toEqual([]);
  });

  it("ignores blank names, corrupt storage and invalid entries", () => {
    expect(saveUserPosePreset("   ", DEFAULT_JOINTS)).toEqual([]);
    localStorage.setItem(USER_POSE_PRESETS_KEY, "{not json");
    expect(loadUserPosePresets()).toEqual([]);
    localStorage.setItem(USER_POSE_PRESETS_KEY, JSON.stringify([
      null,
      { id: "", name: "no id", joints: {} },
      { id: "ok", name: "Valid", joints: { elbowL: { x: -20 } } },
      { id: "ok", name: "Duplicate id", joints: {} },
    ]));
    const listed = loadUserPosePresets();
    expect(listed).toHaveLength(1);
    expect(listed[0].name).toBe("Valid");
    expect(listed[0].joints.elbowL.x).toBe(-20);
  });

  it("caps stored presets at the configured maximum", () => {
    for (let index = 0; index < MAX_USER_POSE_PRESETS + 3; index += 1) {
      saveUserPosePreset(`Pose ${index}`, DEFAULT_JOINTS);
    }
    const listed = loadUserPosePresets();
    expect(listed).toHaveLength(MAX_USER_POSE_PRESETS);
    expect(listed[0].name).toBe(`Pose ${MAX_USER_POSE_PRESETS + 2}`);
  });
});
