import type { ModelDetailResponse, ModelMetadataRecord } from "../../api/types";
import { cloneValue } from "../parameters/schemaAdapter";
import { prepareJobSettings } from "../parameters/parameterState";
import { kindOfMedia, setSlotPaths } from "../parameters/mediaRoles";
import { getPoseTargets } from "../pose-camera/availableTargets";
import { applyScenePosesToGenerateSettings, normalizeScenePrompt } from "./handoff";
import { normalizePoseSubject, normalizeScenePosePair } from "./pose";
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

export function modelAcceptsStartImage(model: ModelMetadataRecord | null | undefined): boolean {
  if (!model) return false;
  const media = model.media_inputs;
  if (media && typeof media === "object") {
    const image = (media as Record<string, unknown>).image;
    if (image && typeof image === "object" && "start" in image) {
      return Boolean((image as Record<string, unknown>).start);
    }
  }
  return false;
}

export function detailAcceptsStartImage(detail: ModelDetailResponse | null | undefined): boolean {
  if (!detail) return false;
  const defaults = detail.defaults && typeof detail.defaults === "object" ? detail.defaults : {};
  if (Object.prototype.hasOwnProperty.call(defaults, "image_start")) return true;
  if (modelAcceptsStartImage(detail.metadata)) return true;
  return getPoseTargets(detail).some((target) => (
    target.target_key === "image_start" || target.applyMode === "image_start"
  ));
}

export function isSceneImagePath(path: string | null | undefined): boolean {
  return kindOfMedia({ path: String(path || "") }) === "image";
}

function poseResolvesToStartImage(
  targets: ReturnType<typeof getPoseTargets>,
  pose: ScenePoseState | null | undefined,
): boolean {
  if (!pose || !pose.path) return false;
  const target = targets.find((item) => item.target_key === pose.targetKey)
    ?? targets.find((item) => item.applyMode === pose.applyMode);
  return target?.target_key === "image_start";
}

export function posesTargetStartImage(
  detail: ModelDetailResponse | null | undefined,
  poses: Array<ScenePoseState | null | undefined>,
): boolean {
  if (!detail) return false;
  const targets = getPoseTargets(detail);
  return poses.some((pose) => poseResolvesToStartImage(targets, pose));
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

export function detailSupportsScenePoses(
  detail: ModelDetailResponse | null | undefined,
  poses: Array<ScenePoseState | null | undefined>,
): boolean {
  const active = poses.filter((pose): pose is ScenePoseState => Boolean(pose && pose.path));
  if (active.length === 0) return true;
  return active.every((pose) => detailSupportsScenePose(detail, pose));
}

export function sceneResolutionChoices(detail: ModelDetailResponse | null | undefined): string[] {
  if (!detail || !Array.isArray(detail.resolution_choices)) return [];
  const result: string[] = [];
  const seen = new Set<string>();
  for (const choice of detail.resolution_choices) {
    const value = typeof choice?.value === "string" ? choice.value.trim() : "";
    if (!value || seen.has(value)) continue;
    seen.add(value);
    result.push(value);
  }
  return result;
}

function resolutionArea(value: string): number | null {
  const match = value.trim().match(/^(\d+)\s*[x×]\s*(\d+)$/i);
  if (!match) return null;
  const width = Number(match[1]);
  const height = Number(match[2]);
  if (!Number.isFinite(width) || !Number.isFinite(height) || width <= 0 || height <= 0) return null;
  return width * height;
}

export function lowestSceneResolution(choices: string[]): string | null {
  let best: string | null = null;
  let bestArea = Number.POSITIVE_INFINITY;
  for (const choice of choices) {
    const area = resolutionArea(choice);
    if (area === null || area >= bestArea) continue;
    best = choice;
    bestArea = area;
  }
  return best;
}

function modelAvailable(model: ModelMetadataRecord): boolean {
  const availability = model.availability;
  if (typeof availability === "boolean") return availability;
  if (typeof availability === "string") {
    return !/unavail|missing|disabled|error/i.test(availability);
  }
  if (availability && typeof availability === "object") {
    const record = availability as Record<string, unknown>;
    if (typeof record.available === "boolean") return record.available;
    if (typeof record.ready === "boolean") return record.ready;
    if (typeof record.status === "string") {
      return !/unavail|missing|disabled|error/i.test(record.status);
    }
  }
  return true;
}

function lightModelScore(model: ModelMetadataRecord, index: number): [number, number, number, number] {
  const text = `${model.model_type || ""} ${model.name || ""}`.toLowerCase();
  const params = Array.from(text.matchAll(/(\d+(?:\.\d+)?)b(?![a-z])/g))
    .map((match) => Number(match[1]))
    .filter((value) => Number.isFinite(value) && value > 0);
  const paramsCount = params.length > 0 ? Math.min(...params) : null;
  const lightKeyword = /(?:^|[^a-z])(?:lite|light|small|mini|tiny|fast|flash|turbo|nano|distill(?:ed)?)(?=[^a-z]|$)/.test(text);
  const light = lightKeyword || paramsCount !== null;
  return [
    modelAvailable(model) ? 0 : 1,
    light ? 0 : 1,
    paramsCount ?? Number.POSITIVE_INFINITY,
    index,
  ];
}

export function pickLightSceneModel(models: ModelMetadataRecord[]): string | null {
  const candidates = models.filter((model) => Boolean(String(model.model_type || "").trim()));
  if (candidates.length === 0) return null;
  const ranked = candidates
    .map((model, index) => ({ model, score: lightModelScore(model, index) }))
    .sort((left, right) => {
      for (let position = 0; position < left.score.length; position += 1) {
        if (left.score[position] !== right.score[position]) return left.score[position] - right.score[position];
      }
      return 0;
    });
  return String(ranked[0].model.model_type || "");
}

export type SceneStrengthSetting = "control_net_weight" | "control_net_weight2" | "denoising_strength";

export interface SceneStrengthControl {
  key: SceneStrengthSetting;
  label: string;
  min: number;
  max: number;
  step: number;
  defaultValue: number;
}

function finiteNumber(value: unknown): number | null {
  const parsed = Number(value);
  return value !== null && value !== undefined && value !== "" && Number.isFinite(parsed) ? parsed : null;
}

export function sceneStrengthControls(detail: ModelDetailResponse | null | undefined): SceneStrengthControl[] {
  if (!detail) return [];
  const defaults = detail.defaults && typeof detail.defaults === "object" ? detail.defaults : {};
  const descriptors = Array.isArray(detail.native_settings) && detail.native_settings.length > 0
    ? detail.native_settings
    : null;
  if (descriptors) {
    const byKey = new Map<string, (typeof descriptors)[number]>();
    for (const descriptor of descriptors) {
      if (descriptor && typeof descriptor.key === "string" && !byKey.has(descriptor.key)) {
        byKey.set(descriptor.key, descriptor);
      }
    }
    const weightKeys = (["control_net_weight", "control_net_weight2"] as const)
      .filter((key) => byKey.has(key));
    const keys: SceneStrengthSetting[] = weightKeys.length > 0
      ? weightKeys
      : byKey.has("denoising_strength")
        ? ["denoising_strength"]
        : [];
    return keys.map((key) => {
      const descriptor = byKey.get(key)!;
      const rawDefault = finiteNumber((defaults as Record<string, unknown>)[key])
        ?? finiteNumber(descriptor.default)
        ?? 1;
      const fallbackMax = key === "denoising_strength" ? 1 : 2;
      return {
        key,
        label: descriptor.label || key,
        min: finiteNumber(descriptor.min) ?? 0,
        max: finiteNumber(descriptor.max) ?? fallbackMax,
        step: finiteNumber(descriptor.step) ?? 0.05,
        defaultValue: rawDefault,
      };
    });
  }
  for (const key of ["control_net_weight", "denoising_strength"] as const) {
    if (!Object.prototype.hasOwnProperty.call(defaults, key)) continue;
    const value = finiteNumber((defaults as Record<string, unknown>)[key]);
    if (value === null) continue;
    return [{
      key,
      label: key === "control_net_weight" ? "Control strength" : "Denoising strength",
      min: 0,
      max: key === "denoising_strength" ? 1 : 2,
      step: 0.05,
      defaultValue: value,
    }];
  }
  return [];
}

export function sceneStrengthSetting(detail: ModelDetailResponse | null | undefined): SceneStrengthSetting | null {
  return sceneStrengthControls(detail)[0]?.key ?? null;
}

export interface SceneGenerationPayloadResult {
  payload: Record<string, unknown>;
  droppedRefs: boolean;
  droppedPose: boolean;
  droppedStartImage: boolean;
  startPoseConflict: boolean;
}

export function buildSceneGenerationPayload(args: {
  detail: ModelDetailResponse;
  modelType: string;
  prompt: string;
  refs: SceneReference[];
  pose: ScenePoseState | null;
  extraPoses?: ScenePoseState[];
  startImage?: string | null;
  controlStrength?: number | null;
  strengthValues?: Partial<Record<SceneStrengthSetting, number>> | null;
  resolution?: string | null;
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

  const startImage = typeof args.startImage === "string" ? args.startImage.trim() : "";
  let droppedStartImage = false;
  let startImageApplied = false;
  if (startImage) {
    if (detailAcceptsStartImage(args.detail)) {
      settings = setSlotPaths(settings, "image_start", [startImage]);
      startImageApplied = true;
    } else {
      droppedStartImage = true;
    }
  }

  let droppedPose = false;
  let startPoseConflict = false;
  const normalized = normalizeScenePosePair(args.pose, args.extraPoses);
  const poses = normalized.pose ? [normalized.pose, ...normalized.extraPoses] : [];
  if (poses.length > 0) {
    const targets = getPoseTargets(args.detail);
    const conflicting = startImageApplied
      ? poses.filter((pose) => poseResolvesToStartImage(targets, pose))
      : [];
    const applicable = conflicting.length > 0
      ? poses.filter((pose) => !poseResolvesToStartImage(targets, pose))
      : poses;
    startPoseConflict = conflicting.length > 0;
    const applied = applicable.length > 0
      ? applyScenePosesToGenerateSettings(settings, targets, applicable)
      : { settings, applied: false, dropped: false, appliedCount: 0, droppedCount: 0 };
    if (applied.appliedCount > 0) settings = applied.settings;
    droppedPose = startPoseConflict
      || applied.droppedCount > 0
      || (applicable.length > 0 && applied.appliedCount === 0);
  }
  const strengthControls = sceneStrengthControls(args.detail);
  const primaryStrength = strengthControls[0]?.key;
  const controlStrength = finiteNumber(args.controlStrength);
  for (const control of strengthControls) {
    const value = finiteNumber(args.strengthValues?.[control.key])
      ?? (control.key === primaryStrength ? controlStrength : null);
    if (value !== null) settings = { ...settings, [control.key]: value };
  }
  const resolution = typeof args.resolution === "string" ? args.resolution.trim() : "";
  const resolutionChoices = sceneResolutionChoices(args.detail);
  if (resolution && (resolutionChoices.length === 0 || resolutionChoices.includes(resolution))) {
    settings = { ...settings, resolution };
  }

  return {
    payload: prepareJobSettings(settings, args.modelType),
    droppedRefs,
    droppedPose,
    droppedStartImage,
    startPoseConflict,
  };
}

function cameraVector(value: unknown): string {
  const items = Array.isArray(value) ? value.slice(0, 3) : [0, 0, 0];
  while (items.length < 3) items.push(0);
  return `[${items.map((item) => (Number.isFinite(Number(item)) ? Number(item).toFixed(2) : "0.00")).join(", ")}]`;
}

function poseLibraryHint(pose: ScenePoseState): string {
  const hint = typeof pose.promptHint === "string" ? pose.promptHint.trim() : "";
  const camera = typeof pose.camera === "string" ? pose.camera.trim() : "";
  return [camera ? `Pose library camera: ${camera}.` : "", hint ? `Pose library hint: ${hint}` : ""]
    .filter(Boolean).join(" ");
}

function singlePoseEnhanceContext(pose: ScenePoseState): string {
  if (!pose.path || !pose.record || !pose.record.camera) return "";
  const { position, target, fov } = pose.record.camera;
  const mapKind = pose.mapKind || pose.record.mapKind || "pose";
  const cleanFov = Number.isFinite(Number(fov)) ? Number(fov).toFixed(1) : "0.0";
  const subject = normalizePoseSubject(pose.subject);
  const binding = subject
    ? ` This control map is bound to ${subject}: apply the body pose and silhouette to ${subject} only, `
      + "keeping other characters consistent with the prompt and references."
    : "";
  const hint = poseLibraryHint(pose);
  return (`The scene uses a ${mapKind} control map from 3D Pose & Camera `
    + `(camera position ${cameraVector(position)}, target ${cameraVector(target)}, fov ${cleanFov} degrees). `
    + `Preserve the body pose, silhouette and camera framing implied by this control map.${binding}`
    + `${hint ? " " + hint : ""}`).replace(/\s+/g, " ").trim();
}

export function poseEnhanceContext(
  input: ScenePoseState | ScenePoseState[] | null | undefined,
): string {
  const poses = (Array.isArray(input) ? input : input ? [input] : [])
    .filter((pose) => Boolean(pose && pose.path && (
      (pose.record && pose.record.camera) || pose.promptHint || pose.camera
    )));
  if (poses.length === 0) return "";
  if (poses.length === 1) {
    if (poses[0].record?.camera) return singlePoseEnhanceContext(poses[0]);
    const hint = poseLibraryHint(poses[0]);
    return hint ? `The scene uses a pose library reference. ${hint}`.replace(/\s+/g, " ").trim() : "";
  }
  const bindings: string[] = [];
  const details = poses.map((pose, index) => {
    const camera = pose.record?.camera;
    const mapKind = pose.mapKind || pose.record?.mapKind || "pose";
    const subject = normalizePoseSubject(pose.subject);
    if (subject) bindings.push(`${subject} uses control map ${index + 1}`);
    if (!camera) {
      const hint = poseLibraryHint(pose);
      return `${index + 1}) ${mapKind} pose reference${subject ? ` (bound to ${subject})` : ""}`
        + `${hint ? `: ${hint}` : ""}`;
    }
    const { position, target, fov } = camera;
    const cleanFov = Number.isFinite(Number(fov)) ? Number(fov).toFixed(1) : "0.0";
    let detail = `${index + 1}) ${mapKind} map with camera position ${cameraVector(position)}, `
      + `target ${cameraVector(target)}, fov ${cleanFov} degrees${subject ? ` (bound to ${subject})` : ""}`;
    const hint = poseLibraryHint(pose);
    if (hint) detail += ` (${hint})`;
    return detail;
  }).join("; ");
  const bindingNote = bindings.length > 0
    ? `Apply each bound control map to its named subject only (${bindings.join(", ")}); `
      + "keep other characters consistent with the prompt and references. "
    : "";
  return (`The scene uses ${poses.length} 3D Pose & Camera control maps (${details}). `
    + `${bindingNote}Preserve the body poses, silhouettes and camera framing implied by these control maps.`).replace(/\s+/g, " ").trim();
}
