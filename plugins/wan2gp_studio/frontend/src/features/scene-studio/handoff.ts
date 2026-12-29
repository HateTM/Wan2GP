import type { ModelMetadataRecord, PoseTarget } from "../../api/types";
import { applyPosePathToSettings } from "../pose-camera/poseTargets";
import type { ScenePoseState } from "./types";

export const SCENE_STUDIO_PLACEHOLDER = "Hit New scene.";

export function normalizeScenePrompt(value: string): string {
  const trimmed = value.trim();
  if (!trimmed || trimmed === SCENE_STUDIO_PLACEHOLDER) return "";
  return trimmed;
}

export function isH3Ref2vaArchitecture(architecture: unknown): boolean {
  const value = String(architecture || "");
  return value === "minimax_h3_ref2va_pruned" || value === "minimax_h3_ref2va";
}

export function isH3Ref2vaModel(model: ModelMetadataRecord): boolean {
  return isH3Ref2vaArchitecture(model.architecture) || isH3Ref2vaArchitecture(model.base_model_type);
}

function modelArchitecture(model: ModelMetadataRecord): string {
  return String(model.architecture || model.base_model_type || "");
}

function isModelReady(model: ModelMetadataRecord): boolean {
  const availability = model.availability;
  if (typeof availability === "boolean") return availability;
  if (!availability || typeof availability !== "object") return false;
  const status = String(availability.status || "").toLowerCase();
  if (status === "missing" || availability.available === false) return false;
  return availability.available === true || availability.ready === true || status === "available";
}

export function pickH3Ref2vaModel(
  models: ModelMetadataRecord[],
  selectedModel: string | null,
): ModelMetadataRecord | null {
  const candidates = models.filter(isH3Ref2vaModel);
  if (candidates.length === 0) return null;
  const current = candidates.find((model) => String(model.model_type || "") === selectedModel);
  if (current) return current;
  return (
    candidates.find((model) => modelArchitecture(model) === "minimax_h3_ref2va_pruned" && isModelReady(model))
    ?? candidates.find(isModelReady)
    ?? null
  );
}

export interface ScenePoseApplyResult {
  settings: Record<string, unknown>;
  applied: boolean;
  dropped: boolean;
}

export interface ScenePosesApplyResult extends ScenePoseApplyResult {
  appliedCount: number;
  droppedCount: number;
}

export function applyScenePosesToGenerateSettings(
  settings: Record<string, unknown>,
  targets: PoseTarget[],
  poses: Array<ScenePoseState | null | undefined>,
): ScenePosesApplyResult {
  const candidates = poses.filter((pose): pose is ScenePoseState => Boolean(pose));
  if (candidates.length === 0) {
    return { settings, applied: false, dropped: false, appliedCount: 0, droppedCount: 0 };
  }
  let next = settings;
  let appliedCount = 0;
  let droppedCount = 0;
  let primaryRecord: ScenePoseState["record"] | null = null;
  const usedControlTargets = new Set<string>();
  for (const pose of candidates) {
    const target = targets.find((item) => item.target_key === pose.targetKey)
      ?? targets.find((item) => item.applyMode === pose.applyMode);
    if (!target || !pose.path) {
      droppedCount += 1;
      continue;
    }
    if (target.target_key !== "image_refs") {
      if (usedControlTargets.has(target.target_key)) {
        droppedCount += 1;
        continue;
      }
      usedControlTargets.add(target.target_key);
    }
    next = applyPosePathToSettings(next, target, pose.path);
    if (appliedCount === 0) primaryRecord = pose.record;
    appliedCount += 1;
  }
  if (appliedCount > 0 && primaryRecord) {
    next = { ...next, studio_pose_camera: primaryRecord };
  }
  return {
    settings: next,
    applied: appliedCount > 0,
    dropped: droppedCount > 0,
    appliedCount,
    droppedCount,
  };
}

export function applyScenePoseToGenerateSettings(
  settings: Record<string, unknown>,
  targets: PoseTarget[],
  pose: ScenePoseState | null | undefined,
): ScenePoseApplyResult {
  if (!pose) return { settings, applied: false, dropped: false };
  const result = applyScenePosesToGenerateSettings(settings, targets, [pose]);
  return { settings: result.settings, applied: result.applied, dropped: result.dropped };
}
