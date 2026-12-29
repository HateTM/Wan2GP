import type { StudioPoseCameraRecord } from "../pose-camera/poseTargets";

export type FormValue = string | boolean;
export type FormState = Record<string, FormValue>;

export interface SelectOption {
  value: string;
  label: string;
  desc?: string;
}

export interface SelectGroup {
  label: string;
  options: SelectOption[];
}

export type FieldKind = "select" | "checkbox" | "textarea" | "text" | "color" | "number";

export interface SchemaField {
  id: string;
  kind: FieldKind;
  value?: string;
  checked?: boolean;
  label?: string;
  options?: SelectOption[];
  groups?: SelectGroup[];
  hint?: string;
  placeholder?: string;
  rows?: number;
  maxlength?: number;
  min?: number;
  max?: number;
  step?: number;
  cap?: string;
}

export interface ControlItem {
  cap?: string;
  wide?: boolean;
  fields: SchemaField[];
  special?: string;
}

export interface ControlsBlock {
  type: "controls";
  items: ControlItem[];
}

export interface ChecksBlock {
  type: "checks";
  fields: SchemaField[];
}

export interface ForceMeta {
  checkbox: { id: string; checked: boolean };
  button: { forceId: string; useId: string; label: string };
}

export interface RandomMeta {
  sec: string;
  use: string;
  label: string;
}

export interface SectionUse {
  id: string;
  label: string;
  checked: boolean;
}

export interface ModeButton {
  id: string;
  mode: string;
  label: string;
}

export interface MemeSlot {
  index: number;
  title: string;
  fields: SchemaField[];
  on: { id: string; checked: boolean };
}

export interface MemeMeta {
  slots: MemeSlot[];
  note?: string;
}

export interface SceneStudioSection {
  id: string;
  title: string;
  note?: string;
  blocks?: Array<ControlsBlock | ChecksBlock>;
  use?: SectionUse;
  force?: ForceMeta;
  random?: RandomMeta;
  customBox?: { hint: string };
  modeButtons?: ModeButton[];
  meme?: MemeMeta;
}

export interface ToolbarButton {
  id: string;
  label: string;
  tone: string;
  action: string;
  kind?: string | string[];
}

export interface ToolbarGroup {
  label: string;
  buttons: ToolbarButton[];
}

export interface TopAction {
  id: string;
  label: string;
  tone: string;
}

export interface SceneStudioTexts {
  footer: string;
  defaultOut: string;
  savedPrompts: string;
  generate: string;
}

export interface SceneStudioCustomMeta {
  hint: string;
  subjects: Array<{ label: string }>;
  counts: string[];
  pronouns: string[];
}

export interface SceneStudioSchema {
  version: number;
  title: string;
  badge: string;
  subtitle: string;
  topActions: TopAction[];
  guide: string[];
  jump: Array<{ id: string; label: string }>;
  sections: SceneStudioSection[];
  toolbar: ToolbarGroup[];
  texts: SceneStudioTexts;
  hints: Record<string, string>;
  custom: SceneStudioCustomMeta;
  defaults: FormState;
  fieldKinds: Record<string, string>;
}

export interface SceneStudioMetaLine {
  time: string;
  text: string;
  lock: boolean;
}

export interface SceneStudioMeta {
  head: string;
  lines: SceneStudioMetaLine[];
  lock: boolean;
  chips: string[];
  hasRecap: boolean;
}

export interface SceneStudioActionResponse {
  ok: boolean;
  prompt: string;
  meta: SceneStudioMeta;
  state: unknown;
  form: FormState;
  hasScene: boolean;
  stages: string[];
  error: string | null;
}

export interface ScenePoseState {
  modelType: string;
  targetKey: string;
  applyMode: string;
  mapKind: string;
  path: string;
  mediaId?: string | null;
  name?: string;
  subject?: string;
  promptHint?: string;
  camera?: string;
  record: StudioPoseCameraRecord;
}

export interface SceneStudioSave {
  sceneMeta?: import("./sceneMeta").StudioSceneMetaV2;
  id: string;
  at: string;
  label: string;
  text: string;
  refs?: string[];
  startImage?: string;
  pose?: ScenePoseState | null;
  extraPoses?: ScenePoseState[];
}

export interface SceneReference {
  path: string;
  id?: string;
  name: string;
}

export interface SceneGenerationResult {
  jobId: string;
  modelType: string;
  modelName: string;
  kind: "image" | "video";
  path: string;
  at: number;
}

export interface SceneEnhanceStatus {
  enabled: boolean;
  reason: string | null;
}

export interface SceneStudioSavesResponse {
  saves: SceneStudioSave[];
}
