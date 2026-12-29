// Pure skeleton hierarchy, angle limits and forward kinematics for 3D Pose & Camera.
// World matrices use the exact same T(offset) * R(EulerXYZ) convention as R3F <group>.
import { Euler, Matrix4 } from "three";

export type Vec3 = [number, number, number];

export interface JointRotation {
  x: number; // degrees
  y: number; // degrees
  z: number; // degrees
}

export type JointMap = Record<string, JointRotation>;

export interface JointDef {
  key: string;
  label: string;
  parent: string | null;
  offset: Vec3; // constant translation from parent joint in parent local space
  jointRadius: number;
  limits: { x: [number, number]; y: [number, number]; z: [number, number] };
}

export const ROOT_POSITION: Vec3 = [0, 1.02, 0];

// Listed in topological order: every parent precedes its children.
export const JOINT_DEFS: readonly JointDef[] = [
  { key: "hips", label: "Hips (pelvis)", parent: null, offset: [0, 0, 0], jointRadius: 0.095, limits: { x: [-35, 35], y: [-60, 60], z: [-35, 35] } },
  { key: "spine", label: "Spine", parent: "hips", offset: [0, 0.15, 0], jointRadius: 0.06, limits: { x: [-45, 45], y: [-45, 45], z: [-35, 35] } },
  { key: "chest", label: "Chest", parent: "spine", offset: [0, 0.2, 0], jointRadius: 0.065, limits: { x: [-35, 45], y: [-50, 50], z: [-35, 35] } },
  { key: "neck", label: "Neck", parent: "chest", offset: [0, 0.23, 0], jointRadius: 0.045, limits: { x: [-35, 35], y: [-50, 50], z: [-30, 30] } },
  { key: "head", label: "Head", parent: "neck", offset: [0, 0.11, 0], jointRadius: 0.105, limits: { x: [-40, 40], y: [-65, 65], z: [-35, 35] } },
  { key: "shoulderL", label: "Left shoulder", parent: "chest", offset: [0.2, 0.18, 0], jointRadius: 0.055, limits: { x: [-120, 120], y: [-90, 90], z: [-60, 175] } },
  { key: "shoulderR", label: "Right shoulder", parent: "chest", offset: [-0.2, 0.18, 0], jointRadius: 0.055, limits: { x: [-120, 120], y: [-90, 90], z: [-175, 60] } },
  // Forearm hangs along -Y at zero rotation: X = -90 swings it forward (+Z), so min <= X <= 0 (never bends backwards).
  { key: "elbowL", label: "Left elbow", parent: "shoulderL", offset: [0, -0.29, 0], jointRadius: 0.045, limits: { x: [-150, 0], y: [-15, 15], z: [-30, 30] } },
  { key: "elbowR", label: "Right elbow", parent: "shoulderR", offset: [0, -0.29, 0], jointRadius: 0.045, limits: { x: [-150, 0], y: [-15, 15], z: [-30, 30] } },
  { key: "wristL", label: "Left wrist", parent: "elbowL", offset: [0, -0.26, 0], jointRadius: 0.035, limits: { x: [-70, 70], y: [-60, 60], z: [-35, 35] } },
  { key: "wristR", label: "Right wrist", parent: "elbowR", offset: [0, -0.26, 0], jointRadius: 0.035, limits: { x: [-70, 70], y: [-60, 60], z: [-35, 35] } },
  { key: "hipL", label: "Left hip", parent: "hips", offset: [0.1, -0.04, 0], jointRadius: 0.06, limits: { x: [-115, 25], y: [-30, 30], z: [-40, 50] } },
  { key: "hipR", label: "Right hip", parent: "hips", offset: [-0.1, -0.04, 0], jointRadius: 0.06, limits: { x: [-115, 25], y: [-30, 30], z: [-50, 40] } },
  // Shin folds backwards (-Z) with positive X rotation: 0..145 deg, never hyperextends forward.
  { key: "kneeL", label: "Left knee", parent: "hipL", offset: [0, -0.43, 0], jointRadius: 0.05, limits: { x: [0, 145], y: [-5, 5], z: [-5, 5] } },
  { key: "kneeR", label: "Right knee", parent: "hipR", offset: [0, -0.43, 0], jointRadius: 0.05, limits: { x: [0, 145], y: [-5, 5], z: [-5, 5] } },
  { key: "ankleL", label: "Left ankle", parent: "kneeL", offset: [0, -0.42, 0], jointRadius: 0.04, limits: { x: [-35, 35], y: [-25, 25], z: [-20, 20] } },
  { key: "ankleR", label: "Right ankle", parent: "kneeR", offset: [0, -0.42, 0], jointRadius: 0.04, limits: { x: [-35, 35], y: [-25, 25], z: [-20, 20] } },
];

export const JOINT_KEYS: readonly string[] = JOINT_DEFS.map((def) => def.key);
export const JOINT_DEF_BY_KEY: Record<string, JointDef> = Object.fromEntries(JOINT_DEFS.map((def) => [def.key, def]));

const clamp = (value: number, min: number, max: number) => Math.min(max, Math.max(min, value));
const round1 = (value: number) => Math.round(value * 10) / 10;
const degToRad = (deg: number) => (deg * Math.PI) / 180;

export const DEFAULT_JOINTS: JointMap = normalizeJoints({});

export function clampJointRotation(key: string, rot: Partial<JointRotation> | undefined | null): JointRotation {
  const def = JOINT_DEF_BY_KEY[key];
  if (!def) return { x: 0, y: 0, z: 0 };
  const cleanAxis = (raw: unknown, [min, max]: [number, number]) => {
    const num = typeof raw === "number" ? raw : Number(raw);
    const finite = Number.isFinite(num) ? num : 0;
    return round1(clamp(finite, min, max));
  };
  return {
    x: cleanAxis(rot?.x, def.limits.x),
    y: cleanAxis(rot?.y, def.limits.y),
    z: cleanAxis(rot?.z, def.limits.z),
  };
}

export function normalizeJoints(input: unknown): JointMap {
  const source = input && typeof input === "object" && !Array.isArray(input) ? (input as Record<string, unknown>) : {};
  const out: JointMap = {};
  for (const def of JOINT_DEFS) {
    const raw = source[def.key];
    out[def.key] = clampJointRotation(def.key, (raw && typeof raw === "object" ? raw : {}) as Partial<JointRotation>);
  }
  return out;
}

export function serializeJoints(joints: JointMap): Record<string, JointRotation> {
  const normalized = normalizeJoints(joints);
  return JSON.parse(JSON.stringify(normalized)) as Record<string, JointRotation>;
}

export function jointsEqual(a: JointMap, b: JointMap): boolean {
  for (const key of JOINT_KEYS) {
    const ra = a[key] || { x: 0, y: 0, z: 0 };
    const rb = b[key] || { x: 0, y: 0, z: 0 };
    if (ra.x !== rb.x || ra.y !== rb.y || ra.z !== rb.z) return false;
  }
  return true;
}

export function computeJointWorldMatrices(joints: JointMap, rootPosition: Vec3 = ROOT_POSITION): Record<string, Matrix4> {
  const safe = normalizeJoints(joints);
  const matrices: Record<string, Matrix4> = {};
  for (const def of JOINT_DEFS) {
    const base = def.parent
      ? matrices[def.parent].clone().multiply(new Matrix4().makeTranslation(...def.offset))
      : new Matrix4().makeTranslation(rootPosition[0], rootPosition[1], rootPosition[2]);
    const rot = safe[def.key];
    const rotated = new Matrix4().makeRotationFromEuler(new Euler(degToRad(rot.x), degToRad(rot.y), degToRad(rot.z), "XYZ"));
    matrices[def.key] = base.multiply(rotated);
  }
  return matrices;
}

export function computeJointWorldPositions(joints: JointMap, rootPosition: Vec3 = ROOT_POSITION): Record<string, Vec3> {
  const matrices = computeJointWorldMatrices(joints, rootPosition);
  const out: Record<string, Vec3> = {};
  for (const def of JOINT_DEFS) {
    const el = matrices[def.key].elements;
    out[def.key] = [
      Math.round(el[12] * 1e6) / 1e6,
      Math.round(el[13] * 1e6) / 1e6,
      Math.round(el[14] * 1e6) / 1e6,
    ];
  }
  return out;
}

export interface PosePreset {
  id: string;
  label: string;
  joints: Partial<JointMap>;
  cameraId?: string;
}

export const POSE_PRESETS: readonly PosePreset[] = [
  { id: "stand", label: "Neutral stand", joints: {}, cameraId: "front" },
  {
    id: "tpose",
    label: "T-pose",
    joints: {
      shoulderL: { x: 0, y: 0, z: 86 },
      shoulderR: { x: 0, y: 0, z: -86 },
    },
    cameraId: "front",
  },
  {
    id: "sitting",
    label: "Sitting",
    joints: {
      hipL: { x: -85, y: 0, z: 0 },
      hipR: { x: -85, y: 0, z: 0 },
      kneeL: { x: 88, y: 0, z: 0 },
      kneeR: { x: 88, y: 0, z: 0 },
      shoulderL: { x: -35, y: 0, z: 10 },
      shoulderR: { x: -35, y: 0, z: -10 },
      elbowL: { x: -55, y: 0, z: 0 },
      elbowR: { x: -55, y: 0, z: 0 },
      spine: { x: 8, y: 0, z: 0 },
    },
    cameraId: "threeQuarter",
  },
  {
    id: "stride",
    label: "Stride",
    joints: {
      hipL: { x: -32, y: 0, z: 4 },
      hipR: { x: 26, y: 0, z: -4 },
      kneeL: { x: 18, y: 0, z: 0 },
      kneeR: { x: 48, y: 0, z: 0 },
      shoulderL: { x: 28, y: 0, z: 12 },
      shoulderR: { x: -28, y: 0, z: -12 },
      elbowL: { x: -25, y: 0, z: 0 },
      elbowR: { x: -55, y: 0, z: 0 },
      spine: { x: 6, y: -8, z: 0 },
    },
    cameraId: "threeQuarter",
  },
  {
    id: "raised-arm",
    label: "Raised arm",
    joints: {
      shoulderL: { x: 0, y: 0, z: 150 },
      elbowL: { x: -30, y: 0, z: 0 },
      shoulderR: { x: 12, y: 0, z: -14 },
      head: { x: -10, y: 15, z: 0 },
      chest: { x: -6, y: 10, z: -4 },
    },
    cameraId: "front",
  },
  {
    id: "kneel",
    label: "Kneeling",
    joints: {
      hipL: { x: -32, y: 0, z: 8 },
      hipR: { x: -32, y: 0, z: -8 },
      kneeL: { x: 112, y: 0, z: 0 },
      kneeR: { x: 112, y: 0, z: 0 },
      spine: { x: 12, y: 0, z: 0 },
      chest: { x: 8, y: 0, z: 0 },
      shoulderL: { x: -12, y: 0, z: 14 },
      shoulderR: { x: -12, y: 0, z: -14 },
      elbowL: { x: -38, y: 0, z: 0 },
      elbowR: { x: -38, y: 0, z: 0 },
      head: { x: -6, y: 0, z: 0 },
    },
    cameraId: "fullBody",
  },
  {
    id: "all-fours",
    label: "On all fours",
    joints: {
      hips: { x: 24, y: 0, z: 0 },
      spine: { x: 42, y: 0, z: 0 },
      chest: { x: 24, y: 0, z: 0 },
      head: { x: -28, y: 0, z: 0 },
      shoulderL: { x: -74, y: 0, z: 16 },
      shoulderR: { x: -74, y: 0, z: -16 },
      elbowL: { x: -8, y: 0, z: 0 },
      elbowR: { x: -8, y: 0, z: 0 },
      hipL: { x: -34, y: 0, z: 12 },
      hipR: { x: -34, y: 0, z: -12 },
      kneeL: { x: 108, y: 0, z: 0 },
      kneeR: { x: 108, y: 0, z: 0 },
    },
    cameraId: "threeQuarter",
  },
  {
    id: "bent-over",
    label: "Bent over",
    joints: {
      hips: { x: 22, y: 0, z: 0 },
      spine: { x: 45, y: 0, z: 0 },
      chest: { x: 34, y: 0, z: 0 },
      neck: { x: -18, y: 0, z: 0 },
      head: { x: -22, y: 0, z: 0 },
      shoulderL: { x: -58, y: 0, z: 18 },
      shoulderR: { x: -58, y: 0, z: -18 },
      elbowL: { x: -24, y: 0, z: 0 },
      elbowR: { x: -24, y: 0, z: 0 },
      hipL: { x: -12, y: 0, z: 10 },
      hipR: { x: -12, y: 0, z: -10 },
      kneeL: { x: 18, y: 0, z: 0 },
      kneeR: { x: 18, y: 0, z: 0 },
    },
    cameraId: "threeQuarter",
  },
  {
    id: "on-back",
    label: "Lying on back",
    joints: {
      hips: { x: -30, y: 0, z: 0 },
      spine: { x: -24, y: 0, z: 0 },
      chest: { x: -18, y: 0, z: 0 },
      head: { x: 16, y: 0, z: 0 },
      shoulderL: { x: -26, y: 0, z: 38 },
      shoulderR: { x: -26, y: 0, z: -38 },
      elbowL: { x: -46, y: 0, z: 0 },
      elbowR: { x: -46, y: 0, z: 0 },
      hipL: { x: -82, y: 0, z: 24 },
      hipR: { x: -82, y: 0, z: -24 },
      kneeL: { x: 72, y: 0, z: 0 },
      kneeR: { x: 72, y: 0, z: 0 },
    },
    cameraId: "threeQuarter",
  },
  {
    id: "on-side",
    label: "Lying on side",
    joints: {
      hips: { x: 0, y: 0, z: 34 },
      spine: { x: -10, y: 18, z: 18 },
      chest: { x: -8, y: 12, z: 12 },
      head: { x: 0, y: -18, z: -10 },
      shoulderL: { x: -48, y: 0, z: 44 },
      shoulderR: { x: -22, y: 0, z: -24 },
      elbowL: { x: -78, y: 0, z: 0 },
      elbowR: { x: -36, y: 0, z: 0 },
      hipL: { x: -64, y: 0, z: 30 },
      hipR: { x: -42, y: 0, z: -18 },
      kneeL: { x: 76, y: 0, z: 0 },
      kneeR: { x: 94, y: 0, z: 0 },
    },
    cameraId: "top",
  },
  {
    id: "legs-spread",
    label: "Legs spread (seated)",
    joints: {
      hips: { x: -10, y: 0, z: 0 },
      spine: { x: 14, y: 0, z: 0 },
      chest: { x: 8, y: 0, z: 0 },
      shoulderL: { x: 18, y: 0, z: 28 },
      shoulderR: { x: 18, y: 0, z: -28 },
      elbowL: { x: -28, y: 0, z: 0 },
      elbowR: { x: -28, y: 0, z: 0 },
      hipL: { x: -84, y: 0, z: 46 },
      hipR: { x: -84, y: 0, z: -46 },
      kneeL: { x: 92, y: 0, z: 4 },
      kneeR: { x: 92, y: 0, z: -4 },
    },
    cameraId: "threeQuarter",
  },
  {
    id: "straddle",
    label: "Straddling",
    joints: {
      hips: { x: 8, y: 0, z: 0 },
      spine: { x: 24, y: 0, z: 0 },
      chest: { x: 14, y: 0, z: 0 },
      head: { x: -10, y: 0, z: 0 },
      shoulderL: { x: -44, y: 0, z: 24 },
      shoulderR: { x: -44, y: 0, z: -24 },
      elbowL: { x: -66, y: 0, z: 0 },
      elbowR: { x: -66, y: 0, z: 0 },
      hipL: { x: -58, y: 0, z: 44 },
      hipR: { x: -58, y: 0, z: -44 },
      kneeL: { x: 104, y: 0, z: 4 },
      kneeR: { x: 104, y: 0, z: -4 },
    },
    cameraId: "front",
  },
  {
    id: "against-wall",
    label: "Against wall",
    joints: {
      hips: { x: -8, y: 0, z: 0 },
      spine: { x: -10, y: 0, z: 0 },
      chest: { x: -8, y: 0, z: 0 },
      head: { x: -8, y: 12, z: 0 },
      shoulderL: { x: 0, y: 0, z: 158 },
      shoulderR: { x: 0, y: 0, z: -158 },
      elbowL: { x: -24, y: 0, z: 0 },
      elbowR: { x: -24, y: 0, z: 0 },
      hipL: { x: -10, y: 0, z: 16 },
      hipR: { x: -10, y: 0, z: -16 },
      kneeL: { x: 24, y: 0, z: 0 },
      kneeR: { x: 12, y: 0, z: 0 },
    },
    cameraId: "front",
  },
  {
    id: "arch-back",
    label: "Arched back",
    joints: {
      hips: { x: 12, y: 0, z: 0 },
      spine: { x: -34, y: 0, z: 0 },
      chest: { x: -28, y: 0, z: 0 },
      neck: { x: -12, y: 0, z: 0 },
      head: { x: 18, y: 0, z: 0 },
      shoulderL: { x: 32, y: 0, z: 30 },
      shoulderR: { x: 32, y: 0, z: -30 },
      elbowL: { x: -62, y: 0, z: 0 },
      elbowR: { x: -62, y: 0, z: 0 },
      hipL: { x: -24, y: 0, z: 18 },
      hipR: { x: -24, y: 0, z: -18 },
      kneeL: { x: 52, y: 0, z: 0 },
      kneeR: { x: 52, y: 0, z: 0 },
    },
    cameraId: "threeQuarter",
  },
  {
    id: "hands-behind-head",
    label: "Hands behind head",
    joints: {
      spine: { x: 6, y: 0, z: 0 },
      chest: { x: -4, y: 0, z: 0 },
      head: { x: 4, y: 0, z: 0 },
      shoulderL: { x: -16, y: 0, z: 164 },
      shoulderR: { x: -16, y: 0, z: -164 },
      elbowL: { x: -124, y: -10, z: 12 },
      elbowR: { x: -124, y: 10, z: -12 },
      wristL: { x: 20, y: 0, z: 10 },
      wristR: { x: 20, y: 0, z: -10 },
      hipL: { x: -8, y: 0, z: 14 },
      hipR: { x: -8, y: 0, z: -14 },
      kneeL: { x: 16, y: 0, z: 0 },
      kneeR: { x: 16, y: 0, z: 0 },
    },
    cameraId: "front",
  },
];

export function applyPosePreset(presetId: string): JointMap {
  const preset = POSE_PRESETS.find((entry) => entry.id === presetId);
  if (!preset) return normalizeJoints({});
  const merged: Record<string, unknown> = {};
  for (const key of JOINT_KEYS) merged[key] = preset.joints[key] ?? { x: 0, y: 0, z: 0 };
  return normalizeJoints(merged);
}

export interface OpenPoseBoneStyle {
  from: string;
  to: string;
  color: [number, number, number]; // RGB 0..255, OpenPose COCO palette
}

// Standard OpenPose 18-point COCO color sequence applied along COCO body parts.
export const OPENPOSE_COCO_PALETTE: ReadonlyArray<[number, number, number]> = [
  [255, 0, 0], [255, 85, 0], [255, 170, 0], [255, 255, 0], [170, 255, 0], [85, 255, 0],
  [0, 255, 0], [0, 255, 85], [0, 255, 170], [0, 255, 255], [0, 170, 255], [0, 85, 255],
  [0, 0, 255], [85, 0, 255], [170, 0, 255], [255, 0, 255], [255, 0, 170], [255, 0, 85],
];

export const OPENPOSE_POSE_BONES: readonly OpenPoseBoneStyle[] = [
  { from: "neck", to: "head", color: OPENPOSE_COCO_PALETTE[0] },
  { from: "chest", to: "neck", color: OPENPOSE_COCO_PALETTE[1] },
  { from: "hips", to: "chest", color: OPENPOSE_COCO_PALETTE[2] }, // spine bridge
  { from: "chest", to: "shoulderL", color: OPENPOSE_COCO_PALETTE[3] },
  { from: "shoulderL", to: "elbowL", color: OPENPOSE_COCO_PALETTE[4] },
  { from: "elbowL", to: "wristL", color: OPENPOSE_COCO_PALETTE[5] },
  { from: "chest", to: "shoulderR", color: OPENPOSE_COCO_PALETTE[6] },
  { from: "shoulderR", to: "elbowR", color: OPENPOSE_COCO_PALETTE[7] },
  { from: "elbowR", to: "wristR", color: OPENPOSE_COCO_PALETTE[8] },
  { from: "hips", to: "hipL", color: OPENPOSE_COCO_PALETTE[9] },
  { from: "hipL", to: "kneeL", color: OPENPOSE_COCO_PALETTE[10] },
  { from: "kneeL", to: "ankleL", color: OPENPOSE_COCO_PALETTE[11] },
  { from: "hips", to: "hipR", color: OPENPOSE_COCO_PALETTE[12] },
  { from: "hipR", to: "kneeR", color: OPENPOSE_COCO_PALETTE[13] },
  { from: "kneeR", to: "ankleR", color: OPENPOSE_COCO_PALETTE[14] },
  { from: "spine", to: "chest", color: OPENPOSE_COCO_PALETTE[15] },
];
