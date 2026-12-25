// Pure target-list reader with zero Three.js dependency so GenerateView does not pull WebGL code.
import type { ModelDetailResponse, PoseTarget } from "../../api/types";

export function getPoseTargets(detail: ModelDetailResponse | null | undefined): PoseTarget[] {
  if (!detail || !Array.isArray(detail.pose_targets)) return [];
  return detail.pose_targets.filter((item) => item && typeof item.target_key === "string");
}
