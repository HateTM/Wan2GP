// Camera state, presets and fast framing fit for 3D Pose & Camera.
import { Vector3 } from "three";
import { computeJointWorldPositions, type JointMap, type Vec3 } from "./rig";

export interface CameraState {
  position: Vec3;
  target: Vec3;
  fov: number;
}

export const DEFAULT_CAMERA: CameraState = {
  position: [0, 1.05, 3.8],
  target: [0, 0.98, 0],
  fov: 40,
};

export function clampFov(value: unknown): number {
  const num = typeof value === "number" ? value : Number(value);
  if (!Number.isFinite(num)) return 40;
  return Math.round(Math.min(100, Math.max(10, num)) * 10) / 10;
}

const vec = (v: Vec3): Vec3 => [Math.round(v[0] * 1000) / 1000, Math.round(v[1] * 1000) / 1000, Math.round(v[2] * 1000) / 1000];

export const CAMERA_PRESETS: ReadonlyArray<{ id: string; label: string; state: CameraState }> = [
  { id: "front", label: "Фронт", state: { position: [0, 1.05, 3.8], target: [0, 0.98, 0], fov: 40 } },
  { id: "profileR", label: "Профиль R (справа)", state: { position: [3.8, 1.05, 0], target: [0, 0.98, 0], fov: 40 } },
  { id: "profileL", label: "Профиль L (слева)", state: { position: [-3.8, 1.05, 0], target: [0, 0.98, 0], fov: 40 } },
  { id: "threeQuarter", label: "Три четверти", state: { position: [2.5, 1.35, 2.8], target: [0, 0.98, 0], fov: 40 } },
  { id: "top", label: "Сверху", state: { position: [0.01, 4.4, 1.4], target: [0, 0.85, 0], fov: 42 } },
  { id: "bottom", label: "Снизу", state: { position: [0.01, 0.22, 3.4], target: [0, 1.05, 0], fov: 44 } },
  { id: "closeUp", label: "Крупный план (голова и плечи)", state: { position: [0.28, 1.62, 1.25], target: [0, 1.56, 0], fov: 38 } },
  { id: "fullBody", label: "Полный рост", state: { position: [0, 1.0, 4.3], target: [0, 0.92, 0], fov: 40 } },
];

export function cameraPresetState(id: string): CameraState | null {
  const found = CAMERA_PRESETS.find((item) => item.id === id);
  if (!found) return null;
  return { position: [...found.state.position], target: [...found.state.target], fov: found.state.fov };
}

export function normalizeCameraState(input: unknown, fallback: CameraState = DEFAULT_CAMERA): CameraState {
  if (!input || typeof input !== "object") return { ...fallback, position: [...fallback.position], target: [...fallback.target] };
  const raw = input as Record<string, unknown>;
  const parseVec = (value: unknown, fallbackVec: Vec3): Vec3 => {
    if (!Array.isArray(value) || value.length !== 3) return [...fallbackVec] as Vec3;
    const nums = value.map((item) => Number(item));
    return nums.every((n) => Number.isFinite(n)) ? [nums[0], nums[1], nums[2]] : ([...fallbackVec] as Vec3);
  };
  return {
    position: parseVec(raw.position, fallback.position),
    target: parseVec(raw.target, fallback.target),
    fov: clampFov(raw.fov ?? fallback.fov),
  };
}

export function cameraStatesEqual(a: CameraState, b: CameraState): boolean {
  return (
    a.fov === b.fov
    && a.position.every((v, i) => Math.abs(v - b.position[i]) < 1e-3)
    && a.target.every((v, i) => Math.abs(v - b.target[i]) < 1e-3)
  );
}

// Fits the joint cloud into the frustum along the current viewing direction.
export function fitCameraToRig(
  joints: JointMap,
  aspect = 1,
  current?: CameraState | null,
  margin = 1.28,
): CameraState {
  const positions = computeJointWorldPositions(joints);
  const points = Object.values(positions).map((p) => new Vector3(p[0], p[1] + 0.12, p[2]));
  let minX = Infinity, minY = Infinity, minZ = Infinity, maxX = -Infinity, maxY = -Infinity, maxZ = -Infinity;
  for (const p of points) {
    minX = Math.min(minX, p.x); maxX = Math.max(maxX, p.x);
    minY = Math.min(minY, p.y); maxY = Math.max(maxY, p.y);
    minZ = Math.min(minZ, p.z); maxZ = Math.max(maxZ, p.z);
  }
  if (!Number.isFinite(minX)) return cameraPresetState("fullBody")!;
  const center = new Vector3((minX + maxX) / 2, (minY + maxY) / 2, (minZ + maxZ) / 2);
  const halfY = Math.max(0.35, (maxY - minY) / 2 + 0.12);
  const halfX = Math.max(0.35, (maxX - minX) / 2 + 0.12);
  const fov = clampFov(current?.fov ?? 40);
  const safeAspect = Number.isFinite(aspect) && aspect > 0.1 ? aspect : 1;
  const tanHalfV = Math.tan((fov * Math.PI) / 360);
  const tanHalfH = tanHalfV * safeAspect;
  const distV = halfY / tanHalfV;
  const distH = halfX / tanHalfH;
  const distance = Math.max(0.9, Math.max(distV, distH) * margin);

  const direction = current
    ? new Vector3(current.position[0] - current.target[0], current.position[1] - current.target[1], current.position[2] - current.target[2])
    : new Vector3(0, 0.12, 1);
  if (direction.lengthSq() < 1e-6) direction.set(0, 0.12, 1);
  direction.normalize().multiplyScalar(distance);
  const pos = center.clone().add(direction);
  return {
    position: vec([pos.x, pos.y, pos.z]),
    target: vec([center.x, center.y, center.z]),
    fov,
  };
}
