export interface SceneStageDef {
  id: string;
  sectionId: string;
  useId: string;
  mainFields: string[];
}

export const SCENE_STAGES: readonly SceneStageDef[] = [
  { id: "intro", sectionId: "secIntro", useId: "useIntro", mainFields: ["introDo", "inLook", "inHeight", "inAngle", "inMove"] },
  { id: "tease", sectionId: "secTease", useId: "useTease", mainFields: ["teaseDo", "teLook", "teHeight", "teAngle", "teMove"] },
  { id: "hj", sectionId: "secHj", useId: "useHj", mainFields: ["hjPos", "hjGrip", "hjExp", "hjTempo", "hjLook"] },
  { id: "bj", sectionId: "secBj", useId: "useBj", mainFields: ["bjPos", "bjDepth", "bjExp", "bjTempo", "bjHands"] },
  { id: "breast", sectionId: "secBreast", useId: "useBreast", mainFields: ["brKind", "brExp", "brLook", "brTempo"] },
  { id: "sex", sectionId: "secSex", useId: "useSex", mainFields: ["sxKind", "sxPos", "sxExp", "sxBounce", "sxLook"] },
  { id: "cum", sectionId: "secCum", useId: "useCum", mainFields: ["cumWhere", "cuQty", "cuFinish", "cuLook"] },
] as const;

export const STAGE_ORDER = SCENE_STAGES.map((stage) => stage.id);
export const STAGE_USE: Record<string, string> = Object.fromEntries(
  SCENE_STAGES.map((stage) => [stage.id, stage.useId]),
);

export function normalizeStageId(value: string): string {
  const lower = String(value || "").trim().toLowerCase();
  if (lower.startsWith("sec") && lower.length > 3) return lower.slice(3);
  if (lower.startsWith("use") && lower.length > 3) return lower.slice(3);
  return lower;
}

export function stageBySection(sectionId: string): SceneStageDef | undefined {
  const key = normalizeStageId(sectionId);
  return SCENE_STAGES.find((stage) => stage.id === key);
}

export function stageById(id: string): SceneStageDef | undefined {
  return stageBySection(id);
}

export function poseMatchesStage(pose: {
  tags?: string[];
  stages?: string[];
  category?: string;
  acts?: string[];
}, stageId: string): boolean {
  if (!stageId) return true;
  const needle = normalizeStageId(stageId);
  if (!needle) return true;
  const values = [
    ...(pose.stages ?? []),
    ...(pose.tags ?? []),
    ...(pose.acts ?? []),
    pose.category ?? "",
  ].map((value) => normalizeStageId(String(value)));
  return values.some((value) => value === needle || value.includes(needle));
}
