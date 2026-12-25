import { describe, expect, it } from "vitest";
import {
  buildSchema,
  coerce,
  effectiveControl,
  reconcileForModel,
  roundToStep,
  valuesEqual,
  type ParameterDescriptor,
} from "../schemaAdapter";

function baseDescriptor(overrides: Partial<ParameterDescriptor> = {}): ParameterDescriptor {
  return {
    key: "guidance_scale",
    label: "Guidance",
    description: "",
    group: "sampling",
    type: "number",
    control: "number",
    unit: "",
    min: null,
    max: null,
    step: null,
    choices: [],
    custom: false,
    disabled: false,
    default: 5,
    source: "native",
    ...overrides,
  };
}

describe("schemaAdapter.buildSchema", () => {
  it("builds from native_settings + defaults without WanFlow, handling custom_settings defaults", () => {
    const schema = buildSchema({
      metadata: { main_output: ["image"], inputs: ["text", "image"], fixed_resolution: false },
      schemaMetadata: { fps: null },
      defaults: {
        model_type: "qwen_image_21_turbo_7B",
        resolution: "1024x1024",
        num_inference_steps: 8,
        guidance_scale: 1.0,
        prompt_enhancer: "",
        custom_settings: { qwen21_kv_cache: "Disabled" },
      },
      nativeSettings: [
        { key: "guidance_scale", label: "CFG", type: "number", min: 1, max: 20, step: 0.1 },
        { key: "video_length", label: "Frames", type: "integer" }, // non-video model: excluded as core
        { key: "sample_solver", label: "Sampler", type: "string", choices: [{ label: "Turbo", value: "qwen21_turbo" }] },
        {
          key: "qwen21_kv_cache", label: "KV Cache", type: "string", custom: true,
          choices: [{ label: "Disabled", value: "Disabled" }, { label: "INT8", value: "INT8" }],
          description: "KV cache info",
        },
      ],
      resolutionChoices: [{ label: "1024x1024", value: "1024x1024" }],
      loraSupported: true,
    });

    expect(schema.videoOutput).toBe(false);
    expect(schema.byKey.resolution.choices).toHaveLength(1);
    expect(schema.byKey.guidance_scale.label).toBe("CFG");
    expect(schema.byKey.guidance_scale.min).toBe(1);
    expect(schema.byKey.video_length).toBeUndefined();
    expect(schema.byKey.qwen21_kv_cache.custom).toBe(true);
    expect(schema.byKey.qwen21_kv_cache.default).toBe("Disabled");
    expect(schema.byKey.qwen21_kv_cache.description).toBe("KV cache info");
  });

  it("applies frame bounds and video-only core fields for video models", () => {
    const schema = buildSchema({
      metadata: { outputs: ["video"], main_output: ["video"] },
      schemaMetadata: { frames_minimum: 1, frames_maximum: 81, frames_steps: 4, fps: 16 },
      defaults: { video_length: 81, force_fps: "16" },
      nativeSettings: [],
    });
    expect(schema.videoOutput).toBe(true);
    expect(schema.byKey.video_length.min).toBe(1);
    expect(schema.byKey.video_length.max).toBe(81);
    expect(schema.byKey.video_length.step).toBe(4);
    expect(schema.byKey.video_length.description).toContain("16 fps");
    expect(schema.byKey.force_fps).toBeDefined();
  });
});

describe("coerce & numeric choices", () => {
  it("validates numbers, integers, bounds and step rounding without clamping", () => {
    const d = baseDescriptor({ type: "integer", min: 1, max: 20, step: 2 });
    expect(coerce(d, 7)).toEqual({ ok: true, value: 8 }); // rounds to nearest step 2
    expect(roundToStep(0.30000000000000004, 0.1)).toBe(0.3);
    expect(coerce(d, "abc").ok).toBe(false);
    expect(coerce(d, "2.5").ok).toBe(false);
    expect(coerce(d, 0)).toEqual({ ok: false, error: "Guidance must be at least 1" });
    expect(coerce(d, 21)).toEqual({ ok: false, error: "Guidance must be at most 20" });
    expect(coerce(d, "").value).toBeUndefined();
    expect(coerce(d, "-").ok).toBe(false); // transient minus sign is rejected, never written to settings
  });

  it("coerces booleans, enum and string/number choices preserving numeric values", () => {
    expect(coerce(baseDescriptor({ type: "boolean" }), "on").value).toBe(true);
    expect(coerce(baseDescriptor({ type: "boolean" }), "false").value).toBe(false);

    const enumDesc = baseDescriptor({ type: "enum", choices: [{ label: "One", value: "a" }] });
    expect(coerce(enumDesc, "zzz").ok).toBe(false);
    expect(coerce(enumDesc, "a").value).toBe("a");

    const numericChoiceStringType = baseDescriptor({
      type: "string",
      choices: [{ label: "2x", value: 2 }, { label: "4x", value: 4 }],
    });
    const res = coerce(numericChoiceStringType, "4");
    expect(res.ok).toBe(true);
    expect(res.value).toBe(4);
    expect(typeof res.value).toBe("number");

    const stringChoice = baseDescriptor({ type: "string", choices: [{ label: "INT8", value: "INT8" }] });
    expect(coerce(stringChoice, "INT8").value).toBe("INT8");
  });
});

describe("effectiveControl", () => {
  it("resolves all fallback branches", () => {
    expect(effectiveControl(baseDescriptor({ type: "boolean", control: "number" }))).toBe("toggle");
    expect(effectiveControl(baseDescriptor({ control: "text", choices: [{ label: "A", value: "a" }] }))).toBe("select");
    expect(effectiveControl(baseDescriptor({ control: "slider", min: 0, max: null }))).toBe("number");
    expect(effectiveControl(baseDescriptor({ control: "slider", min: 0, max: 10 }))).toBe("slider");
    expect(effectiveControl(baseDescriptor({ type: "string", control: "stepper" }))).toBe("number");
    expect(effectiveControl(baseDescriptor({ type: "integer", control: "weird" }))).toBe("number");
    expect(effectiveControl(baseDescriptor({ type: "string", control: "weird" }))).toBe("text");
    expect(effectiveControl(baseDescriptor({ type: "string", control: "textarea" }))).toBe("textarea");
  });
});

describe("valuesEqual & reconcileForModel", () => {
  it("compares values with step epsilon and nested objects/arrays", () => {
    expect(valuesEqual(0.3, 0.300001, 0.1)).toBe(true);
    expect(valuesEqual(0.3, 0.35, 0.1)).toBe(false);
    expect(valuesEqual(null, "")).toBe(true);
    expect(valuesEqual([1, 2], [1, 2])).toBe(true);
    expect(valuesEqual({ a: 1 }, { a: 1, b: 2 })).toBe(false);
  });

  it("preserves unknown keys and studio_pose_camera across model switches", () => {
    const nextDefaults = { model_type: "m2", guidance_scale: 3, custom_settings: { shared: "default-shared" } };
    const next = buildSchema({
      metadata: { outputs: ["image"] },
      defaults: nextDefaults,
      nativeSettings: [{ key: "guidance_scale", type: "number", label: "Guidance", min: 1, max: 10, step: 1 }],
    });
    const previous = {
      model_type: "m1",
      prompt: "keep me",
      negative_prompt: "bad",
      video_length: 49, // unknown for next image model
      studio_pose_camera: { camera: { fov: 45 } },
      custom_settings: { old_custom: "x", shared: "y" },
    };
    const rec = reconcileForModel(previous, next, nextDefaults);
    expect(rec.settings.model_type).toBe("m2");
    expect(rec.settings.prompt).toBe("keep me");
    expect(rec.settings.video_length).toBe(49);
    expect(rec.settings.studio_pose_camera).toEqual({ camera: { fov: 45 } });
    expect(rec.conflicts).toContain("video_length");
    expect(rec.conflicts).toContain("custom_settings.old_custom");
    const cs = rec.settings.custom_settings as Record<string, unknown>;
    expect(cs.old_custom).toBe("x");
    expect(cs.shared).toBe("y"); // existing value preserved over new default
  });
});
