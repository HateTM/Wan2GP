import type { Binding, StudioSceneMetaV2 } from "./sceneMeta";
import type { SceneReference } from "./types";

export const REFERENCE_ROLES = [
  "identity", "clothing", "accessory", "object", "scene", "style", "layout", "pose", "base", "free",
] as const;

export type ReferenceRole = (typeof REFERENCE_ROLES)[number];

export const ROLE_ALIASES: Record<string, ReferenceRole> = {
  person: "identity",
  character: "identity",
  face: "identity",
  outfit: "clothing",
  clothes: "clothing",
  prop: "object",
  environment: "scene",
  background: "scene",
  location: "scene",
  composition: "layout",
  layout: "layout",
  base: "base",
  reference: "free",
};

export function normalizeReferenceRole(value: string): ReferenceRole | null {
  const clean = value.trim().toLowerCase();
  if ((REFERENCE_ROLES as readonly string[]).includes(clean)) return clean as ReferenceRole;
  return ROLE_ALIASES[clean] ?? null;
}

export function normalizeReferenceRoles(values: unknown): ReferenceRole[] | undefined {
  if (!Array.isArray(values)) return undefined;
  const result: ReferenceRole[] = [];
  for (const value of values) {
    if (typeof value !== "string") continue;
    const role = normalizeReferenceRole(value);
    if (role && !result.includes(role)) result.push(role);
  }
  return result.length > 0 ? result : undefined;
}

export const DEFAULT_REFERENCE_SUBJECTS = [
  "Female 1", "Female 2", "Male 1", "Male 2", "Extra", "Location", "Object",
];

export interface ReferenceSlot {
  role: ReferenceRole;
  min: number;
  max: number;
  optional?: boolean;
  subject?: string;
}

export interface ReferenceTemplateDef {
  id: string;
  label: { ru: string; en: string };
  hint: { ru: string; en: string };
  slots: ReferenceSlot[];
}

export const REFERENCE_TEMPLATES: readonly ReferenceTemplateDef[] = [
  {
    id: "person-outfit-scene",
    label: { ru: "Персона + одежда + сцена", en: "Character + Clothing + Scene" },
    hint: { ru: "Персона, одежда и окружение", en: "Identity, outfit and setting" },
    slots: [
      { role: "identity", min: 1, max: 1, subject: "Female 1" },
      { role: "clothing", min: 0, max: 1, optional: true },
      { role: "scene", min: 0, max: 1, optional: true },
    ],
  },
  {
    id: "outfit",
    label: { ru: "Переодеть", en: "Outfit replacement" },
    hint: { ru: "Одежда для персонажа", en: "Clothing on the character" },
    slots: [
      { role: "clothing", min: 1, max: 1 },
      { role: "identity", min: 0, max: 1, optional: true },
    ],
  },
  {
    id: "scene",
    label: { ru: "Сменить сцену", en: "Change scene" },
    hint: { ru: "Новое окружение", en: "New environment" },
    slots: [
      { role: "scene", min: 1, max: 1 },
      { role: "identity", min: 0, max: 1, optional: true },
    ],
  },
  {
    id: "pose",
    label: { ru: "Повторить позу", en: "Repeat pose" },
    hint: { ru: "Поза из референса", en: "Pose reference" },
    slots: [
      { role: "pose", min: 1, max: 1 },
      { role: "identity", min: 0, max: 1, optional: true },
    ],
  },
  {
    id: "group",
    label: { ru: "Групповой портрет", en: "Group portrait" },
    hint: { ru: "От 2 до 4 персонажей", en: "Two to four characters" },
    slots: [
      { role: "identity", min: 2, max: 4 },
    ],
  },
  {
    id: "style",
    label: { ru: "Стиль", en: "Style" },
    hint: { ru: "Художественный стиль", en: "Artistic style" },
    slots: [
      { role: "style", min: 1, max: 1 },
    ],
  },
  {
    id: "object",
    label: { ru: "Добавить объект", en: "Add object" },
    hint: { ru: "Предмет в кадре", en: "Object in frame" },
    slots: [
      { role: "object", min: 1, max: 1, subject: "Object" },
    ],
  },
  {
    id: "base-local",
    label: { ru: "База + локальная правка", en: "Base + local edit" },
    hint: { ru: "Исходник и свободные дополнения", en: "Base image plus free extras" },
    slots: [
      { role: "base", min: 1, max: 1 },
      { role: "free", min: 0, max: 2, optional: true },
    ],
  },
] as const;

export function referenceTemplates(lang: "ru" | "en") {
  return REFERENCE_TEMPLATES.map((template) => ({
    id: template.id,
    label: template.label[lang],
    hint: template.hint[lang],
  }));
}

export interface ReferenceTemplateResult {
  meta: StudioSceneMetaV2;
  assignments: Array<{ id: string; role: ReferenceRole; subject?: string }>;
  warnings: string[];
  used: number;
}

export function applyReferenceTemplate(
  meta: StudioSceneMetaV2,
  refs: SceneReference[],
  template: ReferenceTemplateDef,
  lang: "ru" | "en" = "ru",
): ReferenceTemplateResult {
  const bindings = refs.map((ref, index) => (
    meta.references.find((binding) => binding.path === ref.path)
    ?? { id: `ref-${index}`, path: ref.path, enabled: true } as Binding
  ));
  const assignments: Array<{ id: string; role: ReferenceRole; subject?: string }> = [];
  const warnings: string[] = [];
  const byRole = new Map<string, Binding[]>();
  for (const binding of bindings) {
    for (const role of normalizeReferenceRoles(binding.roles) ?? []) {
      const list = byRole.get(role) ?? [];
      list.push(binding);
      byRole.set(role, list);
    }
  }
  const assigned = new Map<string, { roles: ReferenceRole[]; subject?: string }>();
  for (const slot of template.slots) {
    const available = bindings.filter((binding) => !assigned.has(binding.id));
    const slotNeeded = slot.max;
    if (slot.min > 0 && byRole.get(slot.role)?.length === 0 && available.length === 0) {
      warnings.push(lang === "ru"
        ? `Не хватает референса для роли «${slot.role}» (нужно ${slot.min})`
        : `Missing reference for role "${slot.role}" (need ${slot.min})`);
      continue;
    }
    let used = 0;
    for (const binding of bindings) {
      if (used >= slotNeeded) break;
      if (assigned.has(binding.id)) continue;
      assigned.set(binding.id, { roles: [slot.role], subject: slot.subject });
      assignments.push({ id: binding.id, role: slot.role, subject: slot.subject });
      used += 1;
    }
    if (used < slot.min && (byRole.get(slot.role)?.length ?? 0) < slot.min) {
      warnings.push(lang === "ru"
        ? `Шаблон требует минимум ${slot.min} для роли «${slot.role}», назначено ${used}`
        : `Template requires at least ${slot.min} for "${slot.role}", assigned ${used}`);
    }
  }
  if (bindings.length > assignments.length) {
    warnings.push(lang === "ru"
      ? `Лишние референсы (${bindings.length - assignments.length}) остались без изменения`
      : `Extra references (${bindings.length - assignments.length}) left unchanged`);
  }
  const updated = new Map(assignments.map((item) => [item.id, item]));
  return {
    meta: {
      ...meta,
      references: bindings.map((binding) => {
        const item = updated.get(binding.id);
        if (!item) return binding;
        return {
          ...binding,
          roles: [item.role],
          ...(item.subject ? { subject: item.subject } : {}),
        };
      }),
    },
    assignments,
    warnings,
    used: assignments.length,
  };
}

export function reorderReferences(refs: SceneReference[], from: number, to: number): SceneReference[] {
  if (from === to || from < 0 || to < 0 || from >= refs.length || to >= refs.length) return refs.slice();
  const next = refs.slice();
  const [moved] = next.splice(from, 1);
  next.splice(to, 0, moved);
  return next;
}
