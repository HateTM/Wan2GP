import type { CatalogModelEntry, GraphTemplateEntry } from "../../api/graphs";

export interface TemplateGroup {
  category: string;
  label: string;
  templates: GraphTemplateEntry[];
}

export const ALL_CATEGORIES = "all";

/** Templates grouped by category in first-seen order, each group ready templates first. */
export function groupTemplates(templates: GraphTemplateEntry[]): TemplateGroup[] {
  const groups = new Map<string, TemplateGroup>();
  for (const template of templates) {
    const category = template.category || "basics";
    if (!groups.has(category)) {
      groups.set(category, { category, label: template.category_label || category, templates: [] });
    }
    groups.get(category)!.templates.push(template);
  }
  for (const group of groups.values()) {
    group.templates.sort((a, b) => Number(b.ready ?? true) - Number(a.ready ?? true));
  }
  return [...groups.values()];
}

export function matchesTemplate(template: GraphTemplateEntry, query: string, category: string): boolean {
  if (category !== ALL_CATEGORIES && (template.category || "basics") !== category) return false;
  const text = query.trim().toLowerCase();
  if (!text) return true;
  return [template.name, template.description ?? "", ...(template.steps ?? [])]
    .join(" ")
    .toLowerCase()
    .includes(text);
}

/** The model names behind a template's nodes, in graph order, without repeats. */
export function templateModelNames(template: GraphTemplateEntry, models: CatalogModelEntry[]): string[] {
  const names: string[] = [];
  for (const modelType of Object.values(template.models ?? {})) {
    const name = models.find((m) => m.model_type === modelType)?.name || modelType;
    if (!names.includes(name)) names.push(name);
  }
  return names;
}

export function templateSummary(template: GraphTemplateEntry, maxSteps = 4): string {
  const steps = template.steps ?? [];
  return steps.length > maxSteps ? `${steps.slice(0, maxSteps).join(" → ")} → …` : steps.join(" → ");
}
