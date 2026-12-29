import { normalizeJoints, type JointMap } from "./rig";
import { normalizeCameraState, type CameraState } from "./presets";

export interface UserPosePreset {
  id: string;
  name: string;
  joints: JointMap;
  camera?: CameraState;
}

export const USER_POSE_PRESETS_KEY = "studio.poseCamera.userPresets.v1";
export const MAX_USER_POSE_PRESETS = 24;
export const MAX_USER_POSE_PRESET_NAME = 60;

function storage(): Storage | null {
  try {
    return typeof localStorage === "undefined" ? null : localStorage;
  } catch {
    return null;
  }
}

function parsePreset(raw: unknown): UserPosePreset | null {
  if (!raw || typeof raw !== "object" || Array.isArray(raw)) return null;
  const value = raw as Record<string, unknown>;
  const id = typeof value.id === "string" ? value.id.trim() : "";
  const name = typeof value.name === "string" ? value.name.trim().slice(0, MAX_USER_POSE_PRESET_NAME) : "";
  if (!id || !name) return null;
  const joints = normalizeJoints(value.joints);
  const camera = value.camera && typeof value.camera === "object" && !Array.isArray(value.camera)
    ? normalizeCameraState(value.camera)
    : undefined;
  return { id, name, joints, ...(camera ? { camera } : {}) };
}

export function loadUserPosePresets(): UserPosePreset[] {
  const store = storage();
  if (!store) return [];
  try {
    const parsed = JSON.parse(store.getItem(USER_POSE_PRESETS_KEY) || "[]");
    if (!Array.isArray(parsed)) return [];
    const result: UserPosePreset[] = [];
    const seenIds = new Set<string>();
    for (const entry of parsed) {
      const preset = parsePreset(entry);
      if (!preset || seenIds.has(preset.id)) continue;
      seenIds.add(preset.id);
      result.push(preset);
      if (result.length >= MAX_USER_POSE_PRESETS) break;
    }
    return result;
  } catch {
    return [];
  }
}

function writeUserPosePresets(presets: UserPosePreset[]): void {
  const store = storage();
  if (!store) return;
  try {
    store.setItem(USER_POSE_PRESETS_KEY, JSON.stringify(presets.slice(0, MAX_USER_POSE_PRESETS)));
  } catch {
    // storage may be full or unavailable; keep the in-memory list
  }
}

export function saveUserPosePreset(
  name: string,
  joints: JointMap,
  camera?: CameraState | null,
): UserPosePreset[] {
  const cleanName = name.trim().slice(0, MAX_USER_POSE_PRESET_NAME);
  if (!cleanName) return loadUserPosePresets();
  const current = loadUserPosePresets();
  const preset: UserPosePreset = {
    id: `user-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 7)}`,
    name: cleanName,
    joints: normalizeJoints(joints),
    ...(camera ? { camera: normalizeCameraState(camera) } : {}),
  };
  const next = [preset, ...current].slice(0, MAX_USER_POSE_PRESETS);
  writeUserPosePresets(next);
  return next;
}

export function deleteUserPosePreset(id: string): UserPosePreset[] {
  const next = loadUserPosePresets().filter((preset) => preset.id !== id);
  writeUserPosePresets(next);
  return next;
}
