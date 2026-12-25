export interface HealthResponse {
  status: string;
  application: string;
  version: string;
  runtime: string;
  session: "ready" | "lazy" | string;
}

export interface SendToManifest {
  tab?: string;
  inbox_key?: string;
  accepts?: string[];
  slots?: Array<{ key: string; label?: string; accepts?: string[] }>;
  [key: string]: unknown;
}

export interface PluginEnvironmentEntry {
  id: string;
  state: "enabled" | "disabled" | "not_installed" | string;
  version?: string | null;
  integration: string;
  capabilities: string[];
  license?: string | null;
  sendto?: SendToManifest;
}

export interface EnvironmentResponse {
  core: { version: string; runtime: string };
  plugins: PluginEnvironmentEntry[];
}

export interface ChoiceItem {
  label: string;
  value: unknown;
}

export interface NativeSettingDescriptor {
  key: string;
  label: string;
  type: string;
  min?: number | null;
  max?: number | null;
  step?: number | null;
  choices?: ChoiceItem[];
  custom?: boolean;
  disabled?: boolean;
  default?: unknown;
  description?: string;
}

export interface ModelSummary {
  total: number;
  available: number;
  unavailable: number;
  by_output: Record<string, { total: number; available: number }>;
  by_family: Record<string, { total: number; available: number }>;
}

export interface ModelAvailability {
  available?: boolean;
  ready?: boolean;
  status?: string;
  [key: string]: unknown;
}

export interface ModelMetadataRecord {
  model_type?: string;
  name?: string;
  family?: string;
  family_label?: string;
  base_model_type?: string;
  architecture?: string;
  main_output?: string | string[];
  outputs?: string[];
  inputs?: string[];
  media_inputs?: Record<string, unknown>;
  capabilities?: Record<string, unknown>;
  fixed_resolution?: boolean;
  fps?: number | null;
  frames_minimum?: number | null;
  frames_maximum?: number | null;
  frames_steps?: number | null;
  availability?: boolean | ModelAvailability | string;
  [key: string]: unknown;
}

export interface ModelPresetEntry {
  id: string;
  name?: string;
  type?: string;
}

export interface PoseTarget {
  applyMode: "image_start" | "image_refs" | "image_guide" | string;
  target_key: string;
  video_prompt_type_patch: string;
  video_prompt_type_add?: string;
  video_prompt_type_set?: boolean;
  replace_process_letters?: string;
  map_kinds: string[];
  label: string;
  note: string;
}

export interface ModelDetailResponse {
  model: Record<string, unknown>;
  metadata: ModelMetadataRecord & Record<string, unknown>;
  schema: { metadata?: Record<string, unknown>; inputs?: unknown; [key: string]: unknown };
  defaults: Record<string, unknown>;
  native_settings: NativeSettingDescriptor[];
  resolution_choices: ChoiceItem[];
  pose_targets?: PoseTarget[];
  pose_control_note?: string;
  presets: { settings?: ModelPresetEntry[]; [key: string]: unknown };
  loras: { supported?: boolean; [key: string]: unknown };
}

export type TaskStatus = "submitting" | "queued" | "running" | "completed" | "failed" | "cancelled" | string;

export interface TaskItem {
  id: string;
  kind: "generation" | "workflow" | string;
  engine?: string;
  status: TaskStatus;
  name: string;
  progress: number;
  message?: string;
  phase?: string;
  outputs: string[];
  errors: string[];
  has_graph?: boolean;
  media?: Array<{ id: string; name: string }>;
  created_at: number;
}

export interface MediaCard {
  id: string;
  kind: string;
  name: string;
  relative?: string;
  size?: number;
  mtime?: number;
  path?: string;
  width?: number;
  height?: number;
  duration?: number;
  model?: string;
  seed?: number;
  prompt_hint?: string;
  [key: string]: unknown;
}

export interface JobSnapshot {
  id: string;
  model_type?: string;
  prompt?: string;
  status: TaskStatus;
  progress: number;
  phase?: string;
  message?: string;
  created_at: number;
  updated_at?: number;
  generated_files: string[];
  errors: string[];
  settings?: Record<string, unknown>;
}

export interface MediaListResponse {
  items: MediaCard[];
  [key: string]: unknown;
}

export interface TelemetrySnapshot {
  timestamp?: number;
  gpu?: {
    available: boolean;
    source?: string;
    name?: string;
    utilization_percent?: number;
    vram_percent?: number;
    vram_used_mb?: number;
    vram_total_mb?: number;
    temperature_c?: number;
  };
  system?: {
    cpu_percent?: number;
    ram_percent?: number;
    ram_used_mb?: number;
    ram_total_mb?: number;
  };
  studio?: {
    active_jobs?: number;
    active_workflow_runs?: number;
  };
  [key: string]: unknown;
}
