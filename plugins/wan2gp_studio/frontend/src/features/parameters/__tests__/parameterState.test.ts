import { describe, expect, it } from "vitest";
import { buildSchema, type ParameterDescriptor, type ParameterSchema } from "../schemaAdapter";
import {
  applyPresetSettings,
  getDefaultValue,
  getParameterValue,
  parameterStatus,
  prepareJobSettings,
  resetAllParameters,
  resetParameterField,
  resetParameterGroup,
  setParameterValue,
  unknownCustomKeys,
  unknownKeys,
  unsupportedKeys,
} from "../parameterState";

function makeFixture() {
  const defaults = {
    model_type: "vid_model",
    prompt: "factory prompt",
    negative_prompt: "",
    resolution: "832x480",
    video_length: 81,
    num_inference_steps: 30,
    guidance_scale: 5,
    custom_settings: { enh_extra: "auto" },
  };
  const schema: ParameterSchema = buildSchema({
    metadata: { main_output: ["video"] },
    schemaMetadata: { frames_minimum: 1, frames_maximum: 81, frames_steps: 4, fps: 16 },
    defaults,
    nativeSettings: [
      { key: "guidance_scale", label: "Guidance", type: "number", min: 0, max: 20, step: 0.5 },
      { key: "enh_extra", label: "Extra", type: "string", custom: true, choices: [{ label: "Auto", value: "auto" }, { label: "Off", value: "off" }] },
    ],
    resolutionChoices: [{ label: "832x480", value: "832x480" }],
  });
  return { schema, defaults, guidance: schema.byKey.guidance_scale, custom: schema.byKey.enh_extra, steps: schema.byKey.num_inference_steps };
}

describe("parameterState values and custom_settings", () => {
  it("reads and writes custom:true into settings.custom_settings immutably", () => {
    const { defaults, custom } = makeFixture();
    const initial = { model_type: "vid_model", guidance_scale: 7 };
    const updated = setParameterValue(initial, custom, "off");
    expect(updated).not.toBe(initial);
    expect(updated.custom_settings).toEqual({ enh_extra: "off" });
    expect((updated as Record<string, unknown>).enh_extra).toBeUndefined();
    expect(getParameterValue(updated, defaults, custom)).toBe("off");
    expect(getDefaultValue(defaults, custom)).toBe("auto");

    const removed = setParameterValue(updated, custom, undefined);
    expect(removed.custom_settings).toBeUndefined();
    expect(setParameterValue(removed, custom, undefined)).toBe(removed); // no-op returns same ref
    expect(getParameterValue(removed, defaults, custom)).toBe("auto");
  });

  it("setParameterValue for top-level keys keeps unrelated keys and avoids clones on no-op", () => {
    const { guidance } = makeFixture();
    const settings = { guidance_scale: 8, unknown_one: "keep", studio_pose_camera: { pose: "sit" } };
    expect(setParameterValue(settings, guidance, 8)).toBe(settings);
    const next = setParameterValue(settings, guidance, 9);
    expect(next.unknown_one).toBe("keep");
    expect(next.studio_pose_camera).toEqual({ pose: "sit" });
  });
});

describe("parameterStatus priority (all branches)", () => {
  it("covers default, modified, inherited, unsupported and precedence rules", () => {
    const { defaults, guidance, custom } = makeFixture();
    expect(parameterStatus({}, defaults, guidance)).toBe("default");
    const modified = { guidance_scale: 9 };
    expect(parameterStatus(modified, defaults, guidance)).toBe("modified");

    const opts = { inheritedKeys: ["guidance_scale"] };
    expect(parameterStatus(modified, defaults, guidance, opts)).toBe("inherited");

    const unsupportedOpts = { unsupportedKeys: ["guidance_scale"], inheritedKeys: ["guidance_scale"] };
    expect(parameterStatus(modified, defaults, guidance, unsupportedOpts)).toBe("unsupported");

    // custom status uses custom_settings.<key> lookup token
    const customMod = { custom_settings: { enh_extra: "off" } };
    expect(parameterStatus(customMod, defaults, custom, { unsupportedKeys: ["custom_settings.enh_extra"] })).toBe("unsupported");
    expect(parameterStatus(customMod, defaults, custom)).toBe("modified");
  });
});

describe("resets preserve unknown keys, attachments and studio_pose_camera", () => {
  it("resetField resets one field only and removes override when default is undefined", () => {
    const { defaults, guidance, steps } = makeFixture();
    const settings = { guidance_scale: 12, num_inference_steps: 5, unknown_key: 42, studio_pose_camera: { a: 1 } };
    const next = resetParameterField(settings, defaults, guidance);
    expect(next.guidance_scale).toBe(5);
    expect(next.num_inference_steps).toBe(5);
    expect(next.unknown_key).toBe(42);
    expect(next.studio_pose_camera).toEqual({ a: 1 });

    const ghost: ParameterDescriptor = { ...steps, key: "not_in_defaults", default: undefined };
    expect("not_in_defaults" in resetParameterField({ not_in_defaults: 99 }, defaults, ghost)).toBe(false);
  });

  it("resetGroup resets only fields in that group", () => {
    const { defaults, schema } = makeFixture();
    const settings = { resolution: "1280x720", guidance_scale: 12, num_inference_steps: 5 };
    const next = resetParameterGroup(settings, defaults, schema.params, "sampling");
    expect(next.resolution).toBe("1280x720");
    expect(next.guidance_scale).toBe(5);
    expect(next.num_inference_steps).toBe(30);
  });

  it("resetAll resets known settings while keeping unknown, attachments and custom unknowns", () => {
    const { defaults, schema } = makeFixture();
    const settings = {
      model_type: "vid_model",
      prompt: "user edited prompt",
      guidance_scale: 14,
      custom_settings: { enh_extra: "off", other_custom: "keep-custom" },
      image_refs: ["/tmp/ref1.png", "/tmp/ref2.png"],
      studio_pose_camera: { camera: { x: 1 } },
      other_model_only: [1, 2, 3],
    };
    const reset = resetAllParameters(settings, defaults, schema);
    expect(reset.prompt).toBe("factory prompt");
    expect(reset.guidance_scale).toBe(5);
    expect(reset.custom_settings).toEqual({ enh_extra: "auto", other_custom: "keep-custom" });
    expect(reset.image_refs).toEqual(["/tmp/ref1.png", "/tmp/ref2.png"]);
    expect(reset.studio_pose_camera).toEqual({ camera: { x: 1 } });
    expect(reset.other_model_only).toEqual([1, 2, 3]);

    // input object is not mutated
    expect(settings.guidance_scale).toBe(14);
  });
});

describe("unknown & unsupported reporting", () => {
  it("lists unknown keys including studio_pose_camera but badges only unsupported ones", () => {
    const { defaults, schema } = makeFixture();
    const settings = { foreign_key: 1, studio_pose_camera: { a: 1 }, image_refs: ["/r.png"], custom_settings: { strange: 2 } };
    expect(unknownKeys(settings, defaults, schema)).toEqual(["foreign_key", "studio_pose_camera"]);
    expect(unknownCustomKeys(settings, defaults, schema)).toEqual(["strange"]);
    expect(unsupportedKeys(settings, defaults, schema)).toEqual(["foreign_key", "custom_settings.strange"]);
  });
});

describe("presets and job payload", () => {
  it("applyPresetSettings changes only keys that differ from defaults", () => {
    const { defaults, schema } = makeFixture();
    const before = { guidance_scale: 12, prompt: "my prompt", unknown_keep: true };
    const preset = { guidance_scale: 6, resolution: "832x480", model_type: "vid_model" };
    const { settings, changedKeys } = applyPresetSettings(before, preset, defaults, schema);
    expect(changedKeys).toEqual(["guidance_scale"]);
    expect(settings.guidance_scale).toBe(6);
    expect(settings.prompt).toBe("my prompt");
    expect(settings.unknown_keep).toBe(true);
  });

  it("applyPresetSettings keeps user edits when the preset equals defaults (empty diff)", () => {
    const { defaults, schema } = makeFixture();
    const before = { ...defaults, guidance_scale: 11, prompt: "user prompt" };
    const preset = { guidance_scale: defaults.guidance_scale, prompt: defaults.prompt };
    const { settings, changedKeys } = applyPresetSettings(before, preset, defaults, schema);
    expect(changedKeys).toEqual([]);
    expect(settings.guidance_scale).toBe(11);
    expect(settings.prompt).toBe("user prompt");
  });

  it("prepareJobSettings sets model_type, cleans empty image_refs and keeps studio_pose_camera", () => {
    const original = {
      guidance_scale: 6,
      image_refs: [],
      custom_settings: {},
      studio_pose_camera: { pose: "stand" },
      extra_unknown: "kept",
    };
    const payload = prepareJobSettings(original, "target_model");
    expect(payload.model_type).toBe("target_model");
    expect("image_refs" in payload).toBe(false);
    expect("custom_settings" in payload).toBe(false);
    expect(payload.studio_pose_camera).toEqual({ pose: "stand" });
    expect(payload.extra_unknown).toBe("kept");

    const withRefs = prepareJobSettings({ image_refs: ["/a.png", "", "  "] }, "m");
    expect(withRefs.image_refs).toEqual(["/a.png"]);
    expect(Array.isArray(original.image_refs) && original.image_refs.length === 0).toBe(true);
  });
});
