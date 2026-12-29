import { POSE_PRESETS, applyPosePreset, normalizeJoints, computeJointWorldPositions, OPENPOSE_POSE_BONES, type JointMap } from "../pose-camera/rig";

export interface QuickPose {
  id: string;
  name: string;
  joints?: JointMap;
  actors?: JointMap[];
  people?: import("./poseLift").Point[][];
  approximate?: boolean;
  maps?: Record<string,string>;
  preview?: string;
  favorite?: boolean;
  hidden?: boolean;
  tags?: string[];
  mime?: string;
}

export const builtin: QuickPose[] = POSE_PRESETS.map(p => ({id:p.id, name:p.label, joints:applyPosePreset(p.id)}));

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
