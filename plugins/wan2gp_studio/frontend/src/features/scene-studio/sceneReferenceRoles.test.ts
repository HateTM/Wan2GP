import { expect, it } from "vitest";
import { readMeta } from "./sceneMeta";
import {
  DEFAULT_REFERENCE_SUBJECTS,
  REFERENCE_ROLES,
  REFERENCE_TEMPLATES,
  applyReferenceTemplate,
  normalizeReferenceRoles,
  referenceTemplates,
  reorderReferences,
} from "./sceneReferenceRoles";

const refs = ["a", "b", "c"].map((path) => ({ path, name: path }));

it("normalizes reference role aliases", () => {
  expect(REFERENCE_ROLES).toContain("identity");
  expect(normalizeReferenceRoles(["person", "outfit", "environment", "identity"])).toEqual(
    ["identity", "clothing", "scene"],
  );
  expect(normalizeReferenceRoles(["unknown"])).toBeUndefined();
  expect(normalizeReferenceRoles(undefined)).toBeUndefined();
});

it("exposes eight localized reference templates with slots", () => {
  expect(REFERENCE_TEMPLATES).toHaveLength(8);
  expect(new Set(REFERENCE_TEMPLATES.map((template) => template.id)).size).toBe(8);
  for (const template of REFERENCE_TEMPLATES) {
    expect(template.slots.length).toBeGreaterThan(0);
    for (const slot of template.slots) {
      expect(REFERENCE_ROLES).toContain(slot.role);
      expect(slot.max).toBeGreaterThanOrEqual(slot.min);
      if (slot.subject) expect(DEFAULT_REFERENCE_SUBJECTS).toContain(slot.subject);
    }
  }
  const ru = referenceTemplates("ru");
  const en = referenceTemplates("en");
  expect(ru.map((item) => item.id)).toEqual(REFERENCE_TEMPLATES.map((template) => template.id));
  expect(en[0].label).toBe("Character + Clothing + Scene");
});

it("applies template assignments in order without touching prompt or order", () => {
  const meta = readMeta(undefined, refs, null, []);
  const template = REFERENCE_TEMPLATES.find((item) => item.id === "person-outfit-scene")!;
  const result = applyReferenceTemplate(meta, refs, template, "en");
  expect(result.assignments.map((item) => item.role)).toEqual(["identity", "clothing", "scene"]);
  expect(result.meta.references.map((binding) => binding.path)).toEqual(["a", "b", "c"]);
  expect(result.meta.references.map((binding) => binding.roles)).toEqual(
    [["identity"], ["clothing"], ["scene"]],
  );
  expect(result.meta.references[0].subject).toBe("Female 1");
  expect(result.used).toBe(3);
  expect(result.warnings).toEqual([]);
});

it("reports missing required slots and extra untouched references", () => {
  const meta = readMeta(undefined, [refs[0]], null, []);
  const group = REFERENCE_TEMPLATES.find((item) => item.id === "group")!;
  const missing = applyReferenceTemplate(meta, [refs[0]], group, "en");
  expect(missing.warnings.some((warning) => warning.includes("at least 2"))).toBe(true);
  const outfit = REFERENCE_TEMPLATES.find((item) => item.id === "outfit")!;
  const extra = applyReferenceTemplate(meta, refs, outfit, "ru");
  expect(extra.warnings.some((warning) => warning.includes("остались без изменения"))).toBe(true);
});

it("reorders references without mutating the source", () => {
  expect(reorderReferences(refs, 0, 2).map((ref) => ref.path)).toEqual(["b", "c", "a"]);
  expect(reorderReferences(refs, 2, 0).map((ref) => ref.path)).toEqual(["c", "a", "b"]);
  expect(reorderReferences(refs, 5, 0).map((ref) => ref.path)).toEqual(["a", "b", "c"]);
  expect(refs.map((ref) => ref.path)).toEqual(["a", "b", "c"]);
});
