import type { PoseTarget } from "../../api/types";
import type { StudioPoseCameraRecord } from "../pose-camera/poseTargets";
import type { ScenePoseState } from "./types";

const TARGET_PRIORITY = ["image_guide", "image_start", "image_refs"];

export function preferredPoseTargetKey(targets: PoseTarget[]): string | undefined {
  for (const key of TARGET_PRIORITY) {
    const found = targets.find((target) => target.target_key === key);
    if (found) return found.target_key;
  }
  return targets[0]?.target_key;
}

export function parseScenePose(value: unknown): ScenePoseState | null {
  if (!value || typeof value !== "object" || Array.isArray(value)) return null;
  const raw = value as Record<string, unknown>;
  const record = raw.record;
  if (!record || typeof record !== "object" || Array.isArray(record)) return null;
  const typedRecord = record as StudioPoseCameraRecord;
  if (typedRecord.version !== 1) return null;
  const rawPath = typeof raw.path === "string" ? raw.path.trim() : "";
  const renderedPath = typeof typedRecord.rendered?.path === "string" ? typedRecord.rendered.path.trim() : "";
  const path = rawPath || renderedPath;
  if (!path) return null;
  return {
    modelType: String(raw.modelType || ""),
    targetKey: String(raw.targetKey || typedRecord.targetKey || ""),
    applyMode: String(raw.applyMode || typedRecord.applyMode || ""),
    mapKind: String(raw.mapKind || typedRecord.mapKind || ""),
    path,
    mediaId: raw.mediaId != null ? String(raw.mediaId) : typedRecord.rendered?.mediaId ?? null,
    name: raw.name != null ? String(raw.name) : undefined,
    record: typedRecord,
  };
}

export function scenePoseFromSettings(
  modelType: string,
  settings: Record<string, unknown>,
  meta: { id: string | null; name: string; path: string },
): ScenePoseState | null {
  const record = settings.studio_pose_camera;
  if (!record || typeof record !== "object" || Array.isArray(record)) return null;
  const typedRecord = record as StudioPoseCameraRecord;
  const path = String(typedRecord.rendered?.path || meta.path || "").trim();
  if (typedRecord.version !== 1 || !path) return null;
  return {
    modelType,
    targetKey: typedRecord.targetKey,
    applyMode: typedRecord.applyMode,
    mapKind: typedRecord.mapKind,
    path,
    mediaId: typedRecord.rendered?.mediaId ?? meta.id,
    name: meta.name,
    record: typedRecord,
  };
}
