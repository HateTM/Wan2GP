import type { ModelDetailResponse, ModelMetadataRecord } from "../../api/types";
import { cloneValue } from "../parameters/schemaAdapter";
import { prepareJobSettings } from "../parameters/parameterState";
import { setSlotPaths } from "../parameters/mediaRoles";
import { getPoseTargets } from "../pose-camera/availableTargets";
import { applyScenePoseToGenerateSettings, normalizeScenePrompt } from "./handoff";
import type { ScenePoseState, SceneReference } from "./types";

export type SceneOutputKind = "image" | "video";

function outputList(values: unknown): string[] {
  if (Array.isArray(values)) return values.map((value) => String(value || "").toLowerCase());
  if (typeof values === "string" && values.trim()) return [values.trim().toLowerCase()];
  return [];
}

export function modelOutputKind(model: ModelMetadataRecord): SceneOutputKind | "other" {
  const outputs = [...outputList(model.main_output), ...outputList(model.outputs)];
  if (outputs.includes("video")) return "video";
  if (outputs.includes("image")) return "image";
  if (outputs.includes("audio") || outputs.includes("text")) return "other";
  const family = String(model.family || model.base_model_type || "").toLowerCase();
  if (/image|flux|qwen|z_|sdxl/.test(family)) return "image";
  if (/wan|ltx|minimax|hunyuan|video/.test(family)) return "video";
  return "other";
}

export function detailAcceptsReferenceImages(detail: ModelDetailResponse | null | undefined): boolean {
  if (!detail) return false;
  const defaults = detail.defaults && typeof detail.defaults === "object" ? detail.defaults : {};
  if (Object.prototype.hasOwnProperty.call(defaults, "image_refs")) return true;
  const media = detail.metadata?.media_inputs;
  if (media && typeof media === "object") {
    const image = (media as Record<string, unknown>).image;
    if (image && typeof image === "object" && "reference" in image) {
      return Boolean((image as Record<string, unknown>).reference);
    }
  }
  return false;
}

export function detailSupportsScenePose(
  detail: ModelDetailResponse | null | undefined,
  pose: ScenePoseState | null | undefined,
): boolean {
  if (!pose || !pose.path) return true;
  if (!detail) return false;
  const targets = getPoseTargets(detail);
  return targets.some((target) => target.target_key === pose.targetKey)
    || targets.some((target) => target.applyMode === pose.applyMode);
}

export interface SceneGenerationPayloadResult {
  payload: Record<string, unknown>;
  droppedRefs: boolean;
  droppedPose: boolean;
}

export function buildSceneGenerationPayload(args: {
  detail: ModelDetailResponse;
  modelType: string;
  prompt: string;
  refs: SceneReference[];
  pose: ScenePoseState | null;
}): SceneGenerationPayloadResult | null {
  const prompt = normalizeScenePrompt(args.prompt);
  if (!prompt || !args.modelType) return null;
  const defaults = cloneValue(args.detail.defaults || {}) as Record<string, unknown>;
  let settings: Record<string, unknown> = {
    ...defaults,
    model_type: args.modelType,
    prompt,
  };

  let droppedRefs = false;
  const refPaths = args.refs.map((item) => item.path.trim()).filter(Boolean);
  if (refPaths.length > 0) {
    if (detailAcceptsReferenceImages(args.detail)) {
      settings = setSlotPaths(settings, "image_refs", refPaths);
    } else {
      droppedRefs = true;
    }
  }

  let droppedPose = false;
  if (args.pose && args.pose.path) {
    const applied = applyScenePoseToGenerateSettings(settings, getPoseTargets(args.detail), args.pose);
    if (applied.applied) settings = applied.settings;
    else droppedPose = true;
  }

  return {
    payload: prepareJobSettings(settings, args.modelType),
    droppedRefs,
    droppedPose,
  };
}

function cameraVector(value: unknown): string {
  const items = Array.isArray(value) ? value.slice(0, 3) : [0, 0, 0];
  while (items.length < 3) items.push(0);
  return `[${items.map((item) => (Number.isFinite(Number(item)) ? Number(item).toFixed(2) : "0.00")).join(", ")}]`;
}

export function poseEnhanceContext(pose: ScenePoseState | null | undefined): string {
  if (!pose || !pose.path || !pose.record || !pose.record.camera) return "";
  const { position, target, fov } = pose.record.camera;
  const mapKind = pose.mapKind || pose.record.mapKind || "pose";
  const cleanFov = Number.isFinite(Number(fov)) ? Number(fov).toFixed(1) : "0.0";
  return (`The scene uses a ${mapKind} control map from 3D Pose & Camera `
    + `(camera position ${cameraVector(position)}, target ${cameraVector(target)}, fov ${cleanFov} degrees). `
    + "Preserve the body pose, silhouette and camera framing implied by this control map.").replace(/\s+/g, " ").trim();
}
