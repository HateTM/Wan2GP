// Shared apply-to-settings / apply-to-node logic for Pose & Camera exports.
import { uploadMediaFile } from "../../api/media";
import type { PoseTarget } from "../../api/types";
import { MAX_UPLOAD_BYTES } from "../parameters/mediaRoles";
import {
  applyPosePathToParams,
  applyPosePathToSettings,
  buildStudioPoseCameraRecord,
  type MapKind,
  type StudioPoseCameraRecord,
} from "./poseTargets";
import type { CameraState } from "./presets";
import type { JointMap } from "./rig";

export interface ApplyPoseArgs {
  blob: Blob;
  mapKind: MapKind;
  target: PoseTarget;
  resolution: string;
  camera: CameraState;
  joints: JointMap;
  onProgress?: (percent: number) => void;
}

export interface AppliedPoseResult {
  path: string;
  mediaId: string | null;
  name: string;
  record: StudioPoseCameraRecord;
}

export const POSE_MAP_CACHE_LIMIT = 8;

const uploadedPoseMaps = new Map<string, AppliedPoseResult>();

export function poseMapCacheKey(
  args: Pick<ApplyPoseArgs, "mapKind" | "target" | "resolution" | "camera" | "joints">,
): string {
  return JSON.stringify([
    args.mapKind,
    args.target.applyMode,
    args.target.target_key,
    args.target.video_prompt_type_patch || "",
    args.resolution,
    [args.camera.position, args.camera.target, args.camera.fov],
    args.joints,
  ]);
}

export function getCachedPoseMap(key: string): AppliedPoseResult | null {
  const cached = uploadedPoseMaps.get(key);
  if (!cached) return null;
  uploadedPoseMaps.delete(key);
  uploadedPoseMaps.set(key, cached);
  return cached;
}

export function cachePoseMap(key: string, result: AppliedPoseResult): void {
  uploadedPoseMaps.delete(key);
  uploadedPoseMaps.set(key, result);
  while (uploadedPoseMaps.size > POSE_MAP_CACHE_LIMIT) {
    const oldest = uploadedPoseMaps.keys().next().value;
    if (oldest === undefined) break;
    uploadedPoseMaps.delete(oldest);
  }
}

export function clearPoseMapCache(): void {
  uploadedPoseMaps.clear();
}

// Pure settings/node patch once a path is known — shared with Vitest and Workflow.
export function patchPoseIntoSettings(
  settings: Record<string, unknown>,
  result: AppliedPoseResult,
  target: PoseTarget,
): Record<string, unknown> {
  const next = applyPosePathToSettings(settings, target, result.path);
  return { ...next, studio_pose_camera: result.record };
}

export function patchPoseIntoNodeParams(
  params: Record<string, unknown>,
  result: AppliedPoseResult,
  target: PoseTarget,
): Record<string, unknown> {
  const next = applyPosePathToParams(params, target, result.path);
  return { ...next, poseCamera: result.record };
}

export async function renderBlobToUploadedPose(args: ApplyPoseArgs): Promise<AppliedPoseResult> {
  if (args.blob.size <= 0) throw new Error("Rendered pose map is empty");
  if (args.blob.size > MAX_UPLOAD_BYTES) throw new Error("Rendered pose map exceeds the 512 MiB upload limit");
  const stamp = new Date().toISOString().replace(/[:.]/g, "-");
  const suffix = Math.random().toString(36).slice(2, 7);
  const file = new File([args.blob], `pose-map-${args.mapKind}-${stamp}-${suffix}.png`, { type: "image/png" });
  const { item } = await uploadMediaFile(file, args.onProgress);
  const path = String(item.path || "");
  if (!path) throw new Error("Upload response did not include a file path");
  const mediaId = item.id ? String(item.id) : null;
  const record = buildStudioPoseCameraRecord({
    mapKind: args.mapKind,
    applyMode: args.target.applyMode,
    targetKey: args.target.target_key,
    videoPromptTypePatch: args.target.video_prompt_type_patch || "",
    resolution: args.resolution,
    camera: args.camera,
    joints: args.joints,
    mediaId,
    path,
  });
  return { path, mediaId, name: String(item.name || file.name), record };
}
