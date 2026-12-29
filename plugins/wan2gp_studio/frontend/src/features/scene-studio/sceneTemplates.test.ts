import { describe, expect, it } from "vitest";
import { SCENE_TEMPLATES, applySceneTemplate } from "./sceneTemplates";
import type { FormState } from "./types";

describe("scene templates", () => {
  const base: FormState = { cast: "fm", mode: "seq", useBj: false, useSex: true };

  it("applies each template patch without mutating the base form", () => {
    for (const template of SCENE_TEMPLATES) {
      const next = applySceneTemplate(base, template);
      expect(next).not.toBe(base);
      expect(next).toMatchObject(template.patch);
    }
    expect(base.useBj).toBe(false);
  });

  it("gives quick scene a single fast blowjob shot", () => {
    const quick = SCENE_TEMPLATES.find((template) => template.id === "quick");
    expect(quick).toBeDefined();
    const next = applySceneTemplate(base, quick!);
    expect(next.mode).toBe("single");
    expect(next.useBj).toBe(true);
    expect(next.useSex).toBe(false);
  });

  it("has unique template ids", () => {
    const ids = SCENE_TEMPLATES.map((template) => template.id);
    expect(new Set(ids).size).toBe(ids.length);
  });
});
