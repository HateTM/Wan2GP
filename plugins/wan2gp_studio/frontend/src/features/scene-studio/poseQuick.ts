import type { PoseTarget } from "../../api/types";
import { ALL_MAP_KINDS, mapKindsForTarget, type MapKind } from "../pose-camera/poseTargets";
import { POSE_PRESETS, applyPosePreset, normalizeJoints, computeJointWorldPositions, OPENPOSE_POSE_BONES, type JointMap } from "../pose-camera/rig";

export interface QuickPose {
  id: string;
  name: string;
  joints?: JointMap;
  actors?: JointMap[];
  people?: import("./poseLift").Point[][] | string[];
  approximate?: boolean;
  maps?: Record<string,string>;
  preview?: string;
  favorite?: boolean;
  hidden?: boolean;
  tags?: string[];
  mime?: string;
  aliases?: string[];
  triggers?: string[];
  category?: string;
  acts?: string[];
  stages?: string[];
  camera?: string;
  promptHint?: string;
  variants?: string[];
  pitfalls?: string[];
  danbooru?: string[];
  provenance?: {
    source?: string;
    licenseDeclared?: string;
    licenseConcluded?: string;
    assetLicense?: string;
    redistribution?: string;
    userProvided?: boolean;
    format?: string;
  };
}

export const builtin: QuickPose[] = POSE_PRESETS.map(p => ({id:p.id, name:p.label, joints:applyPosePreset(p.id)}));

export function metadataPeople(pose: QuickPose): string[] {
  const values = pose.people;
  return Array.isArray(values) && values.every((value) => typeof value === "string") ? values as string[] : [];
}

export function detectedPeople(pose: QuickPose): import("./poseLift").Point[][] {
  const values = pose.people;
  return Array.isArray(values) && values.every((value) => Array.isArray(value))
    ? values as import("./poseLift").Point[][]
    : [];
}

export function bones(pose: QuickPose) {
  const pos = computeJointWorldPositions(normalizeJoints(pose.joints));
  return OPENPOSE_POSE_BONES.filter(b => pos[b.from] && pos[b.to]).map(b => ({
    x1: pos[b.from][0], y1: -pos[b.from][1],
    x2: pos[b.to][0], y2: -pos[b.to][1],
    stroke: "rgb(" + b.color.join(",") + ")",
  }));
}

export const roles = ["identity","clothing","accessory","object","scene","style","layout","pose","base","free"];
export const templates = [
  ["identity","clothing"], ["identity","accessory"], ["scene","layout"], ["base","style"],
];
export const roleAliases: Record<string, string> = {
  person: "identity", outfit: "clothing", prop: "object", environment: "scene",
  background: "scene", character: "identity", face: "identity",
};


export function controlMapTarget(targets: PoseTarget[], kind: MapKind, extra: boolean) {
  const valid = targets.filter(t => mapKindsForTarget(t).includes(kind));
  const preferred = extra ? "image_refs" : "image_guide";
  return valid.find(t => t.target_key === preferred) ?? valid[0];
}


export interface ControlMapChoice {
  target: PoseTarget;
  mapKind: MapKind;
  asset: string;
}

export function availableMapKinds(pose: QuickPose): MapKind[] {
  const maps = pose.maps ?? {};
  return ALL_MAP_KINDS.filter((kind) => typeof maps[kind] === "string" && maps[kind].trim().length > 0);
}

export function isReferenceOnlyPose(pose: QuickPose): boolean {
  return availableMapKinds(pose).length === 0;
}

export function chooseControlMap(targets: PoseTarget[], pose: QuickPose, extra: boolean): ControlMapChoice | null {
  const maps = pose.maps ?? {};
  const kinds = availableMapKinds(pose);
  if (kinds.length === 0) return null;
  const preferred = extra ? "image_refs" : "image_guide";
  const ordered = [
    ...targets.filter((target) => target.target_key === preferred),
    ...targets.filter((target) => target.target_key !== preferred),
  ];
  for (const target of ordered) {
    const kind = mapKindsForTarget(target).find((item) => kinds.includes(item));
    if (!kind) continue;
    const asset = String(maps[kind] || "").trim();
    if (asset) return { target, mapKind: kind, asset };
  }
  return null;
}
