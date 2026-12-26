// Postprocess node params against the WanGP processor catalog. Pure logic: the editor and the tests share it.
import type { Edge } from "@xyflow/react";
import type { ProcessorCatalog, ProcessorParameter, ProcessorProcess } from "../../api/graphs";
import type { StudioFlowNode } from "./reactFlowAdapter";

export const PROCESS_TYPE = "process_type";
export const METHOD = "method";
export const PARAMETERS = "parameters";
export const MULTIPLIER = "multiplier";
/** Keys that held the processor before the catalog; still read, never written. */
const LEGACY_METHOD_KEYS = ["temporal_upsampling", "spatial_upsampling"];
/** Top-level keys of graphs saved before processor inputs moved into ``parameters``. */
const LEGACY_PARAMETER_KEYS: Record<string, string> = {
  prompt: "prompt",
  replace_voice_sample: "voice_sample",
  replace_voice_sample2: "voice_sample2",
};
/** Keys naming the file to process when the node's ``media`` input is not connected (first one wins). */
export const SOURCE_KEYS = ["media_source", "video_source", "audio_source"];
const CONCATENATED_SCALE = /^(.*?)(\d+(?:\.\d+)?)$/;

export type MediaKind = "image" | "video" | "audio";

export interface PostprocessState {
  processType: string;
  /** The catalog process id; ``""`` until a processor is chosen. */
  processId: string;
  parameters: Record<string, unknown>;
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return Boolean(value) && typeof value === "object" && !Array.isArray(value);
}

export function findProcess(
  catalog: ProcessorCatalog | undefined,
  processType: string,
  processId: string,
): ProcessorProcess | undefined {
  return catalog?.processes.find((process) => process.type === processType && process.id === processId);
}

/** The processors of one stage; with ``mediaKind``, the ones that accept that kind of media. */
export function processesForType(
  catalog: ProcessorCatalog | undefined,
  processType: string,
  mediaKind?: MediaKind,
): ProcessorProcess[] {
  const ofType = (catalog?.processes ?? []).filter((process) => process.type === processType);
  return mediaKind ? ofType.filter((process) => process.media.includes(mediaKind)) : ofType;
}

/**
 * Split a serialized WanGP processor value into its id and scale: ``seedvr2*4``, or the formerly
 * concatenated ``rife4`` / ``lanczos1.5``. A value that is itself a known id (``seedvr2``, ``dlss5``) is never split.
 */
export function splitMethodValue(value: string, knownIds: string[]): { id: string; scale?: number } {
  const text = value.trim();
  if (!text) return { id: "" };
  const known = new Map(knownIds.map((id) => [id.toLowerCase(), id]));
  const key = text.toLowerCase().replace(/\s*\*\s*/g, "*");
  if (known.has(key)) return { id: known.get(key) as string };
  const star = key.lastIndexOf("*");
  if (star > 0 && key.slice(star + 1) !== "") {
    const head = known.get(key.slice(0, star));
    const scale = Number(key.slice(star + 1));
    return head && Number.isFinite(scale) ? { id: head, scale } : { id: text };
  }
  const match = CONCATENATED_SCALE.exec(key);
  const head = match ? known.get(match[1]) : undefined;
  const scale = match ? Number(match[2]) : NaN;
  return head && Number.isFinite(scale) ? { id: head, scale } : { id: text };
}

export function parameterLabel(parameter: ProcessorParameter): string {
  if (parameter.label) return parameter.label;
  if (parameter.name === MULTIPLIER) return "Scale";
  return parameter.name.replace(/_/g, " ").replace(/^\w/, (char) => char.toUpperCase());
}

export function formatScale(value: unknown): string {
  const number = Number(value);
  return `x${Number.isInteger(number) ? number : number.toString()}`;
}

/** The first processor of a stage that can be selected, preferring ones that accept ``mediaKind``. */
export function pickProcess(
  catalog: ProcessorCatalog | undefined,
  processType: string,
  mediaKind?: MediaKind,
): ProcessorProcess | undefined {
  const usable = (process: ProcessorProcess) => process.status !== "disabled";
  return (
    processesForType(catalog, processType, mediaKind).find(usable) ??
    processesForType(catalog, processType).find(usable) ??
    processesForType(catalog, processType)[0]
  );
}

/** The parameters a processor starts with: its default scale and the defaults it declares. */
export function defaultParameters(process: ProcessorProcess | undefined): Record<string, unknown> {
  const out: Record<string, unknown> = {};
  for (const parameter of process?.parameters ?? []) {
    if (parameter.name === MULTIPLIER) {
      const choices = parameter.enum ?? [];
      const preferred = process?.default_multiplier;
      const first = choices.length ? choices[0] : 1;
      out[MULTIPLIER] = preferred !== undefined && choices.includes(preferred) ? preferred : first;
    } else if (parameter.default !== undefined && parameter.default !== null) {
      out[parameter.name] = parameter.default;
    }
  }
  return out;
}

/** What a control shows for a parameter the node has not set. */
export function displayValue(parameter: ProcessorParameter, value: unknown): unknown {
  if (value !== undefined && value !== null) return value;
  if (parameter.enum?.length) return parameter.enum[0];
  if (typeof parameter.minimum === "number") return parameter.minimum;
  if (parameter.type === "boolean") return false;
  if (parameter.type === "array") return [];
  if (parameter.type === "object") return {};
  return "";
}

/** Read a node's params as a processor state, legacy encodings and keys included. */
export function readPostprocessState(params: Record<string, unknown>, catalog?: ProcessorCatalog): PostprocessState {
  const processType = String(params[PROCESS_TYPE] ?? "");
  const rawMethod = [METHOD, ...LEGACY_METHOD_KEYS]
    .map((key) => params[key])
    .find((value) => typeof value === "string" && value.trim() !== "");
  const known = processesForType(catalog, processType).map((process) => process.id);
  const { id: processId, scale } = splitMethodValue(typeof rawMethod === "string" ? rawMethod : "", known);
  const parameters: Record<string, unknown> = {};
  for (const [legacyKey, name] of Object.entries(LEGACY_PARAMETER_KEYS)) {
    const legacy = params[legacyKey];
    if (legacy !== undefined && legacy !== "" && legacy !== null) parameters[name] = legacy;
  }
  if (isRecord(params[PARAMETERS])) Object.assign(parameters, params[PARAMETERS]);
  const hasScale = Boolean(findProcess(catalog, processType, processId)?.parameters.some((p) => p.name === MULTIPLIER));
  if (hasScale && scale !== undefined && (parameters[MULTIPLIER] === undefined || parameters[MULTIPLIER] === "")) {
    parameters[MULTIPLIER] = scale;
  }
  return { processType, processId, parameters };
}

/** Serialize a processor state into node params; keys the catalog does not own (a source path) are kept. */
export function writePostprocessState(
  params: Record<string, unknown>,
  state: PostprocessState,
): Record<string, unknown> {
  const next: Record<string, unknown> = { ...params };
  for (const key of [...LEGACY_METHOD_KEYS, ...Object.keys(LEGACY_PARAMETER_KEYS)]) delete next[key];
  next[PROCESS_TYPE] = state.processType;
  next[METHOD] = state.processId;
  next[PARAMETERS] = { ...state.parameters };
  return next;
}

/** Coerce what a control produced into the parameter's type (an enum choice keeps the enum member's type). */
export function setParameterValue(
  parameters: Record<string, unknown>,
  parameter: ProcessorParameter,
  raw: unknown,
): Record<string, unknown> {
  const choice = parameter.enum?.find((item) => String(item) === String(raw));
  let value: unknown = choice;
  if (choice === undefined) {
    switch (parameter.type) {
      case "number":
      case "integer": {
        // An emptied input is "no value": Number("") would silently become 0.
        const text = String(raw ?? "").trim();
        const number = text === "" ? NaN : Number(text);
        value = Number.isFinite(number) ? (parameter.type === "integer" ? Math.round(number) : number) : undefined;
        break;
      }
      case "boolean":
        value = typeof raw === "string" ? raw.trim().toLowerCase() === "true" : Boolean(raw);
        break;
      case "array":
        value = Array.isArray(raw)
          ? raw
          : typeof raw === "string"
            ? raw.split(/[\n;]+/).map((item) => item.trim()).filter(Boolean)
            : [];
        break;
      case "object":
        value = isRecord(raw) ? raw : {};
        break;
      default:
        value = typeof raw === "string" ? raw : String(raw ?? "");
    }
  }
  return value === undefined ? parameters : { ...parameters, [parameter.name]: value };
}

/** Switch to another processor: its defaults, keeping a prompt both processors declare. */
export function changeProcess(state: PostprocessState, process: ProcessorProcess | undefined): PostprocessState {
  const parameters = defaultParameters(process);
  const declaresPrompt = (candidate: ProcessorProcess | undefined) =>
    Boolean(candidate?.parameters.some((p) => p.name === "prompt"));
  if (declaresPrompt(process) && state.parameters.prompt !== undefined) parameters.prompt = state.parameters.prompt;
  return { processType: process?.type ?? state.processType, processId: process?.id ?? "", parameters };
}

/** Params for a newly added postprocess node: the first stage with a selectable processor and its defaults. */
export function defaultPostprocessParams(catalog: ProcessorCatalog | undefined, mediaKind?: MediaKind): Record<string, unknown> {
  for (const stage of catalog?.process_types ?? []) {
    const process = pickProcess(catalog, stage.id, mediaKind);
    if (process && process.status !== "disabled") return writePostprocessState({}, changeProcess({ processType: stage.id, processId: "", parameters: {} }, process));
  }
  return {};
}

/** The kind of media feeding the node's ``media`` input, when the wired output says so. */
export function sourceMediaKind(node: StudioFlowNode, nodes: StudioFlowNode[], edges: Edge[]): MediaKind | undefined {
  const edge = edges.find((candidate) => candidate.target === node.id && candidate.targetHandle === "media");
  if (!edge) return undefined;
  const type = nodes.find((candidate) => candidate.id === edge.source)?.data.ports?.[edge.sourceHandle ?? ""]?.type;
  return type === "image" || type === "video" || type === "audio" ? type : undefined;
}

export function hasInput(edges: Edge[], nodeId: string, port: string): boolean {
  return edges.some((edge) => edge.target === nodeId && edge.targetHandle === port);
}

/** The typed source path of a node whose ``media`` input is not connected. */
export function sourcePath(params: Record<string, unknown>): string {
  for (const key of SOURCE_KEYS) {
    const value = params[key];
    if (typeof value === "string" && value.trim()) return value;
  }
  return "";
}
