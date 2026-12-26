import { describe, expect, it } from "vitest";
import type { CatalogModelEntry, GraphTemplateEntry } from "../../api/graphs";
import {
  ALL_CATEGORIES,
  groupTemplates,
  matchesTemplate,
  templateModelNames,
  templateSummary,
} from "./workflowTemplates";

const graph = { schema: "wan2gp-studio-graph", version: 1, name: "t", nodes: [], edges: [] };

function template(over: Partial<GraphTemplateEntry>): GraphTemplateEntry {
  return { id: over.id ?? "x", name: over.name ?? "X", category: over.category ?? "basics", graph, ...over };
}

const models: CatalogModelEntry[] = [
  { model_type: "flux_dev", name: "Flux Dev" },
  { model_type: "wan_vace", name: "Wan VACE" },
];

describe("groupTemplates", () => {
  it("groups by category in first-seen order and puts ready templates first", () => {
    const groups = groupTemplates([
      template({ id: "b1", category: "basics", ready: false, name: "Basics one" }),
      template({ id: "p1", category: "pipelines", category_label: "Pipelines", ready: true, name: "Pipe one" }),
      template({ id: "b2", category: "basics", ready: true, name: "Basics two" }),
    ]);
    expect(groups.map((g) => [g.category, g.label, g.templates.map((t) => t.id)])).toEqual([
      ["basics", "basics", ["b2", "b1"]],
      ["pipelines", "Pipelines", ["p1"]],
    ]);
  });

  it("treats a template without a category as a basic and without ready as ready", () => {
    const groups = groupTemplates([template({ id: "legacy", category: undefined as unknown as string, name: "Legacy" })]);
    expect(groups[0].category).toBe("basics");
    expect(groups[0].templates[0].id).toBe("legacy");
    expect(groups[0].label).toBe("basics");
  });
});

describe("matchesTemplate", () => {
  const item = template({ id: "t2i", name: "Text → Image → Upscale", description: "Flux and Z-Image", steps: ["Prompt", "Generate Image", "Upscale"] });

  it("matches the name, the description and the step titles", () => {
    expect(matchesTemplate(item, "upscale", ALL_CATEGORIES)).toBe(true);
    expect(matchesTemplate(item, "z-image", ALL_CATEGORIES)).toBe(true);
    expect(matchesTemplate(item, "GENERATE image", ALL_CATEGORIES)).toBe(true);
    expect(matchesTemplate(item, "video", ALL_CATEGORIES)).toBe(false);
  });

  it("narrows by category and lets an empty query through", () => {
    expect(matchesTemplate(item, "", "basics")).toBe(true);
    expect(matchesTemplate(item, "", "pipelines")).toBe(false);
    expect(matchesTemplate(item, "", ALL_CATEGORIES)).toBe(true);
  });
});

describe("templateModelNames", () => {
  it("resolves bound models to names in graph order without repeats and falls back to the model_type", () => {
    const bound = template({ id: "m", models: { gen1: "flux_dev", up: "flux_dev", gen2: "unknown_model" } });
    expect(templateModelNames(bound, models)).toEqual(["Flux Dev", "unknown_model"]);
    expect(templateModelNames(template({ id: "none" }), models)).toEqual([]);
  });
});

describe("templateSummary", () => {
  it("joins the steps and truncates long chains", () => {
    const four = template({ id: "s", steps: ["A", "B", "C", "D"] });
    const five = template({ id: "s", steps: ["A", "B", "C", "D", "E"] });
    expect(templateSummary(four)).toBe("A → B → C → D");
    expect(templateSummary(five)).toBe("A → B → C → D → …");
    expect(templateSummary(template({ id: "s" }))).toBe("");
  });
});
