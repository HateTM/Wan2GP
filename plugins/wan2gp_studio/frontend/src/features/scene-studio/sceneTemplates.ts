import type { SceneTextKey } from "./sceneI18n";
import type { FormState, FormValue } from "./types";

export interface SceneTemplateDef {
  id: string;
  labelKey: SceneTextKey;
  hintKey: SceneTextKey;
  patch: Record<string, FormValue>;
}

export const SCENE_TEMPLATES: readonly SceneTemplateDef[] = [
  {
    id: "date",
    labelKey: "templateDate",
    hintKey: "templateDateHint",
    patch: {
      cast: "fm", mode: "seq", cutMode: "flow", dur: "12", useCloth: false,
      useIntro: true, useTease: true, useHj: false, useBj: false,
      useBreast: false, useSex: true, useCum: true,
    },
  },
  {
    id: "solo",
    labelKey: "templateSolo",
    hintKey: "templateSoloHint",
    patch: {
      cast: "f", mode: "single", dur: "8", useCloth: false,
      useIntro: false, useTease: true, useHj: false, useBj: false,
      useBreast: false, useSex: true, useCum: false,
    },
  },
  {
    id: "trio",
    labelKey: "templateTrio",
    hintKey: "templateTrioHint",
    patch: {
      cast: "custom", customN: "3", mode: "seq", cutMode: "flow", dur: "10",
      useCloth: false, useIntro: true, useTease: true, useHj: false,
      useBj: false, useBreast: false, useSex: true, useCum: false,
    },
  },
  {
    id: "quick",
    labelKey: "templateQuick",
    hintKey: "templateQuickHint",
    patch: {
      cast: "fm", mode: "single", cutMode: "cut", dur: "6", useCloth: false,
      useIntro: false, useTease: false, useHj: false, useBj: true,
      useBreast: false, useSex: false, useCum: false,
    },
  },
];

export function applySceneTemplate(form: FormState, template: SceneTemplateDef): FormState {
  return { ...form, ...template.patch };
}
