import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";
import type { Edge } from "@xyflow/react";
import type { GraphIRPort, ProcessorCatalog, ProcessorProcess } from "../../api/graphs";
import type { StudioFlowNode } from "./reactFlowAdapter";
import {
  changeProcess,
  defaultParameters,
  defaultPostprocessParams,
  findProcess,
  formatScale,
  hasInput,
  parameterLabel,
  pickProcess,
  processesForType,
  readPostprocessState,
  setParameterValue,
  sourceMediaKind,
  sourcePath,
  splitMethodValue,
  writePostprocessState,
} from "./postprocessParams";

// The same catalog the Python suite and the Playwright E2E read: one contract for the SPA and the engine.
const catalog = JSON.parse(
  readFileSync(fileURLToPath(new URL("../../../../tests/fixtures/processors/catalog_sample.json", import.meta.url)), "utf8"),
) as ProcessorCatalog;

const scaled = catalog.processes.filter((p) => p.type !== "soundtrack" && p.type !== "audio_edit").map((p) => p.id);
const parameter = (processId: string, name: string) =>
  (findProcess(catalog, "spatial_upsampling", processId) ?? ({} as ProcessorProcess)).parameters?.find((p) => p.name === name);

describe("processor catalog lookups", () => {
  it("lists the processors of a stage, optionally for one kind of media", () => {
    expect(processesForType(catalog, "temporal_upsampling").map((p) => p.id)).toEqual(["rife"]);
    expect(processesForType(catalog, "spatial_upsampling", "image").map((p) => p.id)).toEqual(["lanczos", "seedvr2", "flashvsr"]);
    expect(processesForType(catalog, "audio_edit").map((p) => p.id)).toEqual(["remove_vocals"]);
    expect(processesForType(undefined, "spatial_upsampling")).toEqual([]);
  });

  it("picks a selectable processor, disabled ones last", () => {
    expect(pickProcess(catalog, "spatial_upsampling")?.id).toBe("lanczos");
    expect(pickProcess(catalog, "spatial_upsampling", "video")?.id).toBe("lanczos");
    expect(pickProcess({ ...catalog, processes: [findProcess(catalog, "spatial_upsampling", "flashvsr")!] }, "spatial_upsampling")?.status).toBe("disabled");
    expect(pickProcess(catalog, "soundtrack")?.id).toBe("mmaudio");
  });
});

describe("splitMethodValue", () => {
  it.each([
    ["seedvr2", { id: "seedvr2" }], // a known id is never split
    ["flashvsr", { id: "flashvsr" }],
    ["SeedVR2 * 4", { id: "seedvr2", scale: 4 }],
    ["lanczos*1.5", { id: "lanczos", scale: 1.5 }],
    ["lanczos2", { id: "lanczos", scale: 2 }], // the formerly concatenated encoding
    ["rife4", { id: "rife", scale: 4 }],
    ["lanczos1.5", { id: "lanczos", scale: 1.5 }],
    ["unknown7", { id: "unknown7" }],
    ["rife*fast", { id: "rife*fast" }],
    ["", { id: "" }],
  ])("splits %j", (value, expected) => {
    expect(splitMethodValue(value, scaled)).toEqual(expected);
  });

  it("leaves a legacy value alone without a catalog", () => {
    expect(splitMethodValue("lanczos2", [])).toEqual({ id: "lanczos2" });
  });
});

describe("readPostprocessState", () => {
  it("reads canonical params", () => {
    expect(readPostprocessState({ process_type: "spatial_upsampling", method: "seedvr2", parameters: { multiplier: 4 } }, catalog)).toEqual({
      processType: "spatial_upsampling",
      processId: "seedvr2",
      parameters: { multiplier: 4 },
    });
  });

  it("decodes legacy values and top-level keys the way the engine does", () => {
    expect(readPostprocessState({ process_type: "spatial_upsampling", method: "lanczos2" }, catalog).parameters).toEqual({ multiplier: 2 });
    // A ComfyUI import: the declared multiplier wins over the one glued into the method.
    expect(readPostprocessState({ process_type: "temporal_upsampling", method: "rife4", parameters: { multiplier: 2 } }, catalog).parameters).toEqual({ multiplier: 2 });
    expect(readPostprocessState({ process_type: "soundtrack", method: "mmaudio", prompt: "ocean waves" }, catalog).parameters).toEqual({ prompt: "ocean waves" });
    expect(readPostprocessState({ process_type: "voice_replacement", method: "seedvc_one_speaker", replace_voice_sample: "voice.wav" }, catalog).parameters).toEqual({ voice_sample: "voice.wav" });
    expect(readPostprocessState({ process_type: "spatial_upsampling", spatial_upsampling: "seedvr2*4" }, catalog)).toEqual({
      processType: "spatial_upsampling",
      processId: "seedvr2",
      parameters: { multiplier: 4 },
    });
  });

  it("shows the raw method when no catalog is available", () => {
    expect(readPostprocessState({ process_type: "temporal_upsampling", method: "rife4", parameters: { custom: 1 } })).toEqual({
      processType: "temporal_upsampling",
      processId: "rife4",
      parameters: { custom: 1 },
    });
  });
});

describe("writePostprocessState", () => {
  it("serializes the canonical triple and drops the keys it replaces", () => {
    const legacy = {
      process_type: "spatial_upsampling", spatial_upsampling: "lanczos2", prompt: "old",
      media_source: "clip.mp4", replace_voice_sample: "voice.wav",
    };
    expect(writePostprocessState(legacy, { processType: "spatial_upsampling", processId: "seedvr2", parameters: { multiplier: 2 } })).toEqual({
      process_type: "spatial_upsampling", method: "seedvr2", parameters: { multiplier: 2 }, media_source: "clip.mp4",
    });
    // The JSON the Python suite resolves to "seedvr2*4".
    const params = writePostprocessState({}, changeProcess({ processType: "", processId: "", parameters: {} }, findProcess(catalog, "spatial_upsampling", "seedvr2")));
    expect(params).toEqual({ process_type: "spatial_upsampling", method: "seedvr2", parameters: { multiplier: 2, prompt: "" } });
    expect(writePostprocessState({}, { processType: "audio_edit", processId: "remove_vocals", parameters: {} })).toEqual({
      process_type: "audio_edit", method: "remove_vocals", parameters: {},
    });
  });

  it("round-trips through readPostprocessState", () => {
    const state = { processType: "soundtrack", processId: "mmaudio", parameters: { prompt: "rain", seed: 7 } };
    expect(readPostprocessState(writePostprocessState({}, state), catalog)).toEqual(state);
  });
});

describe("parameters", () => {
  it("starts a processor with its default scale and declared defaults only", () => {
    expect(defaultParameters(findProcess(catalog, "spatial_upsampling", "seedvr2"))).toEqual({ multiplier: 2, prompt: "" });
    expect(defaultParameters(findProcess(catalog, "spatial_upsampling", "ltx25_refine"))).toEqual({
      multiplier: 1, refine_prompt: "", refine_gentle: true, refine_tiles_per_call: 0,
    });
    expect(defaultParameters(findProcess(catalog, "soundtrack", "mmaudio"))).toEqual({ seed: -1 });
    expect(defaultParameters(findProcess(catalog, "audio_edit", "remove_vocals"))).toEqual({});
    expect(defaultParameters(undefined)).toEqual({});
  });

  it("keeps an enum member's type and coerces the other values", () => {
    const multiplier = parameter("seedvr2", "multiplier")!;
    expect(setParameterValue({ multiplier: 2 }, multiplier, "4")).toEqual({ multiplier: 4 });
    expect(setParameterValue({}, multiplier, "1.5")).toEqual({ multiplier: 1.5 });
    expect(setParameterValue({}, parameter("h3facerefine", "face_count")!, "3.6")).toEqual({ face_count: 4 });
    expect(setParameterValue({}, parameter("h3facerefine", "face_strength")!, "0.75")).toEqual({ face_strength: 0.75 });
    expect(setParameterValue({}, parameter("ltx25_refine", "refine_gentle")!, false)).toEqual({ refine_gentle: false });
    expect(setParameterValue({}, parameter("h3facerefine", "reference_images")!, "a.png\nb.png;\n")).toEqual({ reference_images: ["a.png", "b.png"] });
    expect(setParameterValue({}, parameter("seedvr2", "prompt")!, " sharp ")).toEqual({ prompt: " sharp " });
    // A number a control could not parse leaves the parameters unchanged.
    expect(setParameterValue({ multiplier: 2 }, multiplier, "")).toEqual({ multiplier: 2 });
  });

  it("carries a prompt over to the new processor and resets the rest", () => {
    const before = { processType: "spatial_upsampling", processId: "seedvr2", parameters: { multiplier: 4, prompt: "a fox" } };
    expect(changeProcess(before, findProcess(catalog, "spatial_upsampling", "h3facerefine"))).toEqual({
      processType: "spatial_upsampling",
      processId: "h3facerefine",
      parameters: { face_count: 1, face_strength: 0.5, prompt: "a fox", reference_images: [] },
    });
    expect(changeProcess(before, findProcess(catalog, "temporal_upsampling", "rife"))).toEqual({
      processType: "temporal_upsampling",
      processId: "rife",
      parameters: { multiplier: 2 },
    });
  });

  it("labels the scale and formats it", () => {
    expect(parameterLabel(parameter("seedvr2", "multiplier")!)).toBe("Scale");
    expect(parameterLabel({ name: "refine_tiles_per_call", type: "integer" })).toBe("Refine tiles per call");
    expect([1, 1.5, 2, 4].map(formatScale)).toEqual(["x1", "x1.5", "x2", "x4"]);
  });
});

describe("a new postprocess node", () => {
  it("starts from the first stage with a selectable processor", () => {
    expect(defaultPostprocessParams(catalog)).toEqual({ process_type: "spatial_upsampling", method: "lanczos", parameters: { multiplier: 2 } });
    expect(defaultPostprocessParams(undefined)).toEqual({});
  });
});

describe("wired inputs", () => {
  const ports = (type: string): Record<string, GraphIRPort> => ({ output: { direction: "out", type } });
  const node = (id: string, type: string): StudioFlowNode => ({ id, type: "studioNode", position: { x: 0, y: 0 }, data: { label: id, title: id, nodeType: "generate_video", enabled: true, params: {}, ports: ports(type) } });
  const nodes = [node("gen", "video"), node("pic", "image"), { ...node("pp", "media"), data: { ...node("pp", "media").data, ports: { media: { direction: "in", type: "media" } } } }];
  const edge = (source: string, target: string, sourceHandle?: string, targetHandle?: string): Edge => ({ id: `${source}-${targetHandle}`, source, target, sourceHandle, targetHandle });

  it("knows the kind of media feeding the media input", () => {
    expect(sourceMediaKind(nodes[2], nodes, [edge("gen", "pp", "output", "media")])).toBe("video");
    expect(sourceMediaKind(nodes[2], nodes, [edge("pic", "pp", "output", "media")])).toBe("image");
    expect(sourceMediaKind(nodes[2], nodes, [])).toBeUndefined();
  });

  it("tells whether an input is connected and reads the typed source path", () => {
    expect(hasInput([edge("gen", "pp", "output", "audio")], "pp", "audio")).toBe(true);
    expect(hasInput([edge("gen", "pp", "output", "audio")], "pp", "media")).toBe(false);
    expect(sourcePath({ video_source: " clip.mp4 " })).toBe(" clip.mp4 ");
    expect(sourcePath({ media_source: "a.mp4", video_source: "b.mp4" })).toBe("a.mp4");
    expect(sourcePath({})).toBe("");
  });
});
