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

export function applyScenePoseToGenerateSettings(
  settings: Record<string, unknown>,
  targets: PoseTarget[],
  pose: ScenePoseState | null | undefined,
): ScenePoseApplyResult {
  if (!pose) return { settings, applied: false, dropped: false };
  const target = targets.find((item) => item.target_key === pose.targetKey)
    ?? targets.find((item) => item.applyMode === pose.applyMode);
  if (!target || !pose.path) return { settings, applied: false, dropped: true };
  const next = applyPosePathToSettings(settings, target, pose.path);
  return {
    settings: { ...next, studio_pose_camera: pose.record },
    applied: true,
    dropped: false,
  };
}
