import type { PoseTarget } from "../../api/types";
import type { StudioPoseCameraRecord } from "../pose-camera/poseTargets";
import type { FormState, ScenePoseState, SceneReference } from "./types";

const TARGET_PRIORITY = ["image_guide", "image_start", "image_refs"];

export const MAX_EXTRA_POSES = 3;
export const MAX_SCENE_SUBJECTS = 4;
const POSE_SUBJECT_PATTERN = /^<(?:Subject|Picture) \d+>$/;

export function normalizePoseSubject(value: unknown): string | undefined {
  const text = typeof value === "string" ? value.trim() : "";
  return POSE_SUBJECT_PATTERN.test(text) ? text : undefined;
}

export function sceneSubjectCount(form: FormState): number {
  const cast = String(form.cast ?? "fm").trim().toLowerCase();
  if (cast === "custom") {
    const parsed = Number.parseInt(String(form.customN ?? "2"), 10);
    if (!Number.isFinite(parsed)) return 2;
    return Math.min(Math.max(parsed, 1), MAX_SCENE_SUBJECTS);
  }
  const count = Array.from(cast).filter((char) => char === "f" || char === "m").length;
  return count > 0 ? Math.min(count, MAX_SCENE_SUBJECTS) : 2;
}

export function sceneSubjectOptions(
  form: FormState,
  refs: SceneReference[],
): Array<{ value: string; label: string }> {
  return Array.from({ length: sceneSubjectCount(form) }, (_, index) => {
    const value = `<Subject ${index + 1}>`;
    const refName = refs[index]?.name?.trim();
    return { value, label: refName ? `${value} · ${refName}` : value };
  });
}

export function withPoseSubject(pose: ScenePoseState, value: unknown): ScenePoseState {
  const subject = normalizePoseSubject(value);
  const next = { ...pose };
  if (subject) next.subject = subject;
  else delete next.subject;
  return next;
}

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
  const subject = normalizePoseSubject(raw.subject);
  return {
    modelType: String(raw.modelType || ""),
    targetKey: String(raw.targetKey || typedRecord.targetKey || ""),
    applyMode: String(raw.applyMode || typedRecord.applyMode || ""),
    mapKind: String(raw.mapKind || typedRecord.mapKind || ""),
    path,
    mediaId: raw.mediaId != null ? String(raw.mediaId) : typedRecord.rendered?.mediaId ?? null,
    name: raw.name != null ? String(raw.name) : undefined,
    ...(typeof raw.promptHint === "string" && raw.promptHint.trim() ? { promptHint: raw.promptHint.trim() } : {}),
    ...(typeof raw.camera === "string" && raw.camera.trim() ? { camera: raw.camera.trim() } : {}),
    ...(subject ? { subject } : {}),
    record: typedRecord,
  };
}

export function parseScenePoseList(value: unknown): ScenePoseState[] {
  if (!Array.isArray(value)) return [];
  const result: ScenePoseState[] = [];
  const seen = new Set<string>();
  for (const entry of value) {
    const pose = parseScenePose(entry);
    if (!pose || seen.has(pose.path)) continue;
    seen.add(pose.path);
    result.push(pose);
    if (result.length >= MAX_EXTRA_POSES) break;
  }
  return result;
}

export function normalizeScenePosePair(
  pose: ScenePoseState | null | undefined,
  extraPoses: ScenePoseState[] | null | undefined,
): { pose: ScenePoseState | null; extraPoses: ScenePoseState[] } {
  const combined: ScenePoseState[] = [];
  const seen = new Set<string>();
  for (const entry of [pose ?? null, ...(extraPoses ?? [])]) {
    if (!entry || !entry.path || seen.has(entry.path)) continue;
    seen.add(entry.path);
    combined.push(entry);
  }
  if (combined.length === 0) return { pose: null, extraPoses: [] };
  return { pose: combined[0], extraPoses: combined.slice(1, 1 + MAX_EXTRA_POSES) };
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
