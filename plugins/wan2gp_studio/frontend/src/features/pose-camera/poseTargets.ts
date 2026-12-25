// Client-side helpers for allowed pose targets and persisted studio_pose_camera state.
import type { PoseTarget } from "../../api/types";
import { addSlotPaths } from "../parameters/mediaRoles";
import { clampJointRotation, normalizeJoints, serializeJoints, type JointMap } from "./rig";
import { clampFov, DEFAULT_CAMERA, normalizeCameraState, type CameraState } from "./presets";

export type MapKind = "shaded" | "pose" | "depth" | "silhouette";

export const MAP_KIND_LABELS: Record<MapKind, string> = {
  shaded: "Shaded mannequin preview",
  pose: "Pose skeleton (OpenPose COCO)",
  depth: "Depth map (white = closer, black = farther)",
  silhouette: "Silhouette (white on black)",
};

export const ALL_MAP_KINDS: MapKind[] = ["shaded", "pose", "depth", "silhouette"];

export const POSE_PALETTE_BY_KIND: Record<MapKind, string> = {
  shaded: "studio-shaded",
  pose: "openpose-coco",
  depth: "linear-depth-white-near",
  silhouette: "binary-silhouette",
};

export interface StudioPoseCameraRecord {
  version: 1;
  mapKind: MapKind;
  palette: string;
  applyMode: string;
  targetKey: string;
  videoPromptTypePatch: string;
  resolution: string;
  camera: { position: [number, number, number]; target: [number, number, number]; fov: number };
  joints: Record<string, { x: number; y: number; z: number }>;
  rendered: { mediaId: string | null; path: string; at: number };
}

export { getPoseTargets } from "./availableTargets";

export function mapKindsForTarget(target: PoseTarget | null | undefined): MapKind[] {
  if (!target || !Array.isArray(target.map_kinds) || target.map_kinds.length === 0) return [...ALL_MAP_KINDS];
  const allowed = target.map_kinds.filter((kind): kind is MapKind => (ALL_MAP_KINDS as string[]).includes(kind));
  return allowed.length ? allowed : [...ALL_MAP_KINDS];
}

const PATCH_LETTERS = new Set("OPEDSLCMU".split(""));

export function patchVideoPromptType(current: unknown, patch: string): string {
  const text = String(current || "");
  const cleanPatch = String(patch || "");
  if (!cleanPatch) return text;
  const kept: string[] = [];
  for (const ch of text) {
    if (PATCH_LETTERS.has(ch) || cleanPatch.includes(ch)) continue;
    kept.push(ch);
  }
  return cleanPatch + kept.join("");
}

export function addUniqueFlags(current: unknown, flags: string): string {
  const text = String(current || "");
  const extra: string[] = [];
  for (const ch of flags) if (!text.includes(ch) && !extra.includes(ch)) extra.push(ch);
  return text + extra.join("");
}

export function applyPoseVideoPromptPatch(
  settings: Record<string, unknown>,
  target: PoseTarget,
): Record<string, unknown> {
  const next = { ...settings };
  if (target.video_prompt_type_set || target.applyMode === "image_guide") {
    const nextMode = patchVideoPromptType(next.video_prompt_type, target.video_prompt_type_patch || "V");
    if (nextMode !== next.video_prompt_type) next.video_prompt_type = nextMode;
  } else if (target.video_prompt_type_add) {
    const nextMode = addUniqueFlags(next.video_prompt_type, target.video_prompt_type_add);
    if (nextMode !== next.video_prompt_type) next.video_prompt_type = nextMode;
  }
  return next;
}

export function applyPosePathToSettings(
  settings: Record<string, unknown>,
  target: PoseTarget,
  path: string,
): Record<string, unknown> {
  const withPath = addSlotPaths(settings, target.target_key, [path]);
  return applyPoseVideoPromptPatch(withPath, target);
}

export function buildStudioPoseCameraRecord(args: {
  mapKind: MapKind;
  applyMode: string;
  targetKey: string;
  videoPromptTypePatch: string;
  resolution: string;
  camera: CameraState;
  joints: JointMap;
  mediaId?: string | null;
  path: string;
}): StudioPoseCameraRecord {
  return {
    version: 1,
    mapKind: args.mapKind,
    palette: POSE_PALETTE_BY_KIND[args.mapKind],
    applyMode: args.applyMode,
    targetKey: args.targetKey,
    videoPromptTypePatch: args.videoPromptTypePatch,
    resolution: args.resolution,
    camera: {
      position: [...args.camera.position] as [number, number, number],
      target: [...args.camera.target] as [number, number, number],
      fov: clampFov(args.camera.fov),
    },
    joints: serializeJoints(normalizeJoints(args.joints)),
    rendered: { mediaId: args.mediaId ?? null, path: args.path, at: Date.now() },
  };
}

export interface RestoredPoseState {
  joints: JointMap;
  camera: CameraState;
  mapKind: MapKind | null;
  applyMode: string | null;
  restored: boolean;
}

export function restorePoseFromSettings(settings: Record<string, unknown> | null | undefined): RestoredPoseState {
  const raw = settings && typeof settings === "object" ? settings.studio_pose_camera : null;
  if (!raw || typeof raw !== "object") {
    return { joints: normalizeJoints({}), camera: { ...DEFAULT_CAMERA, position: [...DEFAULT_CAMERA.position], target: [...DEFAULT_CAMERA.target] }, mapKind: null, applyMode: null, restored: false };
  }
  const record = raw as Record<string, unknown>;
  if (record.version !== 1) {
    return { joints: normalizeJoints({}), camera: { ...DEFAULT_CAMERA, position: [...DEFAULT_CAMERA.position], target: [...DEFAULT_CAMERA.target] }, mapKind: null, applyMode: null, restored: false };
  }
  const rawJoints = (record.joints && typeof record.joints === "object" ? record.joints : {}) as Record<string, { x: number; y: number; z: number }>;
  const mapKind = (ALL_MAP_KINDS as string[]).includes(String(record.mapKind)) ? (record.mapKind as MapKind) : null;
  return {
    joints: normalizeJoints(rawJoints),
    camera: normalizeCameraState(record.camera, DEFAULT_CAMERA),
    mapKind,
    applyMode: typeof record.applyMode === "string" ? record.applyMode : null,
    restored: true,
  };
}

// Helpers for node params in Workflow (params.poseCamera holds joints/camera/etc.).
export function poseStateFromNodeParams(params: Record<string, unknown>): RestoredPoseState {
  return restorePoseFromSettings({ studio_pose_camera: params.poseCamera });
}

export function applyPosePathToParams(
  params: Record<string, unknown>,
  target: PoseTarget,
  path: string,
): Record<string, unknown> {
  return applyPosePathToSettings(params, target, path);
}

export function sanitizeJointAngle(key: string, axis: "x" | "y" | "z", value: number): number {
  const next = clampJointRotation(key, { [axis]: value });
  return next[axis];
}
