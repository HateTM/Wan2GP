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
}

export interface ModelSummary {
  total: number;
  available: number;
  unavailable: number;
  by_output: Record<string, { total: number; available: number }>;
  by_family: Record<string, { total: number; available: number }>;
}

export interface ModelMetadataRecord {
  model_type?: string;
  name?: string;
  family?: string;
  family_label?: string;
  main_output?: string;
  outputs?: string[];
  availability?: boolean | { available?: boolean; status?: string } | string;
  [key: string]: unknown;
}

export interface ModelDetailResponse {
  model: Record<string, unknown>;
  metadata: Record<string, unknown>;
  schema: { metadata?: Record<string, unknown>; [key: string]: unknown };
  defaults: Record<string, unknown>;
  native_settings: NativeSettingDescriptor[];
  resolution_choices: ChoiceItem[];
  presets: { settings?: Array<{ id: string; name?: string }>; [key: string]: unknown };
  loras: Record<string, unknown>;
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
  [key: string]: unknown;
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
