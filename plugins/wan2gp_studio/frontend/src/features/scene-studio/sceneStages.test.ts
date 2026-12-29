import { expect, it } from "vitest";
import schema from "../../../../scene_studio/schema.json";
import {
  SCENE_STAGES,
  STAGE_USE,
  normalizeStageId,
  poseMatchesStage,
  stageById,
  stageBySection,
} from "./sceneStages";
import type { SceneStudioSchema } from "./types";

it("maps H3 stages to sections and use fields", () => {
  const typed = schema as unknown as SceneStudioSchema;
  expect(SCENE_STAGES).toHaveLength(7);
  expect(normalizeStageId("secIntro")).toBe("intro");
  expect(normalizeStageId("useSex")).toBe("sex");
  expect(normalizeStageId("cum")).toBe("cum");
  for (const stage of SCENE_STAGES) {
    const section = typed.sections.find((item) => item.id === stage.sectionId);
    expect(section?.use?.id).toBe(STAGE_USE[stage.id]);
    expect(stageById(stage.sectionId)?.id).toBe(stage.id);
    expect(stageBySection(stage.sectionId)?.id).toBe(stage.id);
    expect(stage.mainFields.length).toBeGreaterThan(0);
  }
});

it("matches pose metadata to canonical or section stage ids", () => {
  const pose = { tags: ["standing"], stages: ["tease", "bj"], category: "oral", acts: ["handjob"] };
  expect(poseMatchesStage(pose, "")).toBe(true);
  expect(poseMatchesStage(pose, "secTease")).toBe(true);
  expect(poseMatchesStage(pose, "tease")).toBe(true);
  expect(poseMatchesStage(pose, "secBj")).toBe(true);
  expect(poseMatchesStage(pose, "sex")).toBe(false);
  expect(poseMatchesStage(pose, "secCum")).toBe(false);
});
