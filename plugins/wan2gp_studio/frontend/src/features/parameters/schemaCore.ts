// Core parameter group and descriptor definitions for WanGP Cockpit forms.
import type { ChoiceItem } from "../../api/types";

export interface ParameterGroupDef {
  id: string;
  label: string;
  hint: string;
}

export const GROUPS: ParameterGroupDef[] = [
  { id: "generation", label: "Generation", hint: "Output size and batch" },
  { id: "motion", label: "Motion", hint: "Frames, rate, sliding window" },
  { id: "sampling", label: "Sampling", hint: "Steps, solver, guidance, seed" },
  { id: "guidance", label: "Inputs & conditioning", hint: "Reference and control strength" },
  { id: "performance", label: "Performance", hint: "Attention, caching, LoRA weight" },
  { id: "model", label: "Model options", hint: "Model-specific WanGP settings" },
];

export const GROUP_ORDER = GROUPS.map((group) => group.id);

export type ControlKind = "toggle" | "select" | "slider" | "stepper" | "number" | "text" | "textarea" | "seed" | "color";

export interface ParameterDescriptor {
  key: string;
  label: string;
  description: string;
  group: string;
  type: string;
  control: ControlKind | string;
  unit: string;
  min: number | null;
  max: number | null;
  step: number | string | null;
  choices: ChoiceItem[];
  custom: boolean;
  disabled: boolean;
  default: unknown;
  source: "native" | "core";
}

export interface CoreSpec {
  label: string;
  group: string;
  control: string;
  type: string;
  min?: number;
  max?: number;
  unit?: string;
  description: string;
}

export const CORE: Record<string, CoreSpec> = {
  resolution: {
    label: "Resolution",
    group: "generation",
    control: "select",
    type: "string",
    description: "Output size. The list is the model's own resolution catalogue.",
  },
  batch_size: {
    label: "Batch size",
    group: "generation",
    control: "stepper",
    type: "integer",
    min: 1,
    description: "How many variations this task submits.",
  },
  num_inference_steps: {
    label: "Steps",
    group: "sampling",
    control: "stepper",
    type: "integer",
    min: 1,
    description: "Denoising steps. More steps cost proportionally more time.",
  },
  seed: {
    label: "Seed",
    group: "sampling",
    control: "seed",
    type: "integer",
    description: "-1 draws a fresh random seed on every run.",
  },
  sample_solver: {
    label: "Sampler",
    group: "sampling",
    control: "select",
    type: "string",
    description: "Sampling solver exposed by this model.",
  },
  flow_shift: {
    label: "Shift",
    group: "sampling",
    control: "slider",
    type: "number",
    description: "Flow-matching shift.",
  },
  denoising_strength: {
    label: "Denoise strength",
    group: "sampling",
    control: "slider",
    type: "number",
    description: "How much of the input is repainted.",
  },
  guidance_scale: {
    label: "Guidance",
    group: "sampling",
    control: "slider",
    type: "number",
    description: "Classifier-free guidance scale.",
  },
  video_length: {
    label: "Frames",
    group: "motion",
    control: "stepper",
    type: "integer",
    unit: "frames",
    description: "Number of frames to generate.",
  },
  duration_seconds: {
    label: "Duration",
    group: "motion",
    control: "number",
    type: "number",
    min: 0,
    unit: "s",
    description: "Requested clip length; the model converts it to frames.",
  },
  force_fps: {
    label: "FPS",
    group: "motion",
    control: "text",
    type: "string",
    description: "Playback rate. Empty keeps the model default.",
  },
};

export const VIDEO_ONLY: Record<string, boolean> = {
  video_length: true,
  duration_seconds: true,
  force_fps: true,
};

// Native WanGP ATTACHMENT_KEYS (wgp.py). Explicit list so video_length is never matched.
export const ATTACHMENT_KEY_SET: ReadonlySet<string> = new Set([
  "image_start", "image_end", "image_refs", "image_guide", "image_mask",
  "video_guide", "video_guide2", "video_guide3", "video_mask", "video_source",
  "audio_guide", "audio_guide2", "audio_guide3", "audio_source",
  "custom_guide", "replace_voice_sample", "replace_voice_sample2",
  "postprocessing_reference_images",
  "keep_frames_video_source", "keep_frames_video_guide",
]);

export const NON_PARAMETER_KEYS: Record<string, boolean> = {
  prompt: true, negative_prompt: true, alt_prompt: true, client_id: true,
  settings_version: true, model_type: true, custom_settings: true,
  activated_loras: true, loras_multipliers: true, image_mode: true,
};
