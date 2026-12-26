import { apiFetch, apiUrl, postJson, deleteJson } from "./client";
import type { ChoiceItem, NativeSettingDescriptor } from "./types";

export interface GraphIRNode {
  id: string;
  type: string;
  title: string;
  enabled: boolean;
  position: { x: number; y: number };
  params: Record<string, unknown>;
  [key: string]: unknown;
}

export interface GraphIREdge {
  id: string;
  source: { node: string; port: string };
  target: { node: string; port: string };
}

export interface GraphUnsupportedNode {
  id: string;
  source_id?: string;
  class_type: string;
  title?: string;
  position?: { x: number; y: number };
  enabled?: boolean;
  reason?: string;
  format?: string;
  inputs?: unknown[];
  outputs?: unknown[];
  widgets_values?: unknown[];
  raw_inputs?: Record<string, unknown>;
  properties?: Record<string, unknown>;
  [key: string]: unknown;
}

export interface GraphUnsupportedEdge {
  id: string;
  source: { node: string; raw_node?: string; port: string; slot?: number };
  target: { node: string; raw_node?: string; port: string; slot?: number };
  type?: string;
}

export interface GraphUnsupportedPayload {
  nodes: GraphUnsupportedNode[];
  edges: GraphUnsupportedEdge[];
}

export interface GraphIR {
  schema: string;
  version: number;
  id?: string;
  name: string;
  nodes: GraphIRNode[];
  edges: GraphIREdge[];
  groups?: unknown[];
  graph_settings?: Record<string, unknown>;
  ui?: Record<string, unknown>;
  unsupported?: GraphUnsupportedPayload;
  [key: string]: unknown;
}

export interface GraphIRPort {
  direction: "in" | "out" | string;
  type: string;
  optional?: boolean;
  variadic?: boolean;
  attachment?: string;
  config_kind?: string;
}

export interface GraphNodeTypeInfo {
  type: string;
  title: string;
  category: string;
  available: boolean;
  deferred?: boolean;
  reason?: string;
  ports: Record<string, GraphIRPort>;
}

export interface CatalogModelEntry {
  model_type: string;
  name: string;
  family?: string;
  main_output?: string | string[];
  inputs?: string[];
  media_inputs?: Record<string, unknown>;
  capabilities?: Record<string, unknown>;
  native_settings?: NativeSettingDescriptor[];
  resolution_choices?: ChoiceItem[];
  ports_by_node?: Record<string, Record<string, GraphIRPort>>;
}

export type ProcessorStatus = "enabled" | "unknown" | "disabled";
export type WeightStatus = "installed" | "missing" | "not_required" | "unknown";

/** One setting of a WanGP post-processor, as the processor declares it (``multiplier`` carries the scale). */
export interface ProcessorParameter {
  name: string;
  label?: string;
  type: string;
  description?: string;
  required?: boolean;
  default?: unknown;
  enum?: unknown[];
  minimum?: number;
  maximum?: number;
  step?: number;
  component?: string;
  /** Set for a file input, e.g. "audio" for a voice sample. */
  media_type?: string;
  setting?: string;
  ui?: unknown;
}

export interface WeightsStatus {
  status: WeightStatus;
  missing: string[];
}

export interface ProcessorProcess {
  id: string;
  type: string;
  label: string;
  description?: string;
  /** Media kinds the processor accepts: "image", "video", "audio". */
  media: string[];
  status: ProcessorStatus;
  reason_disabled?: string;
  category?: string;
  realtime?: boolean;
  default_multiplier?: number;
  parameters: ProcessorParameter[];
  weights: WeightsStatus;
}

/** A control preprocessor (DWPose, depth, ...): applied by WanGP inside generation, listed with its weights. */
export interface GuidePreprocessor {
  id: string;
  label: string;
  media: string[];
  generation_only?: boolean;
  weights: WeightsStatus;
}

export interface ProcessorCatalog {
  source: "live" | "none" | "error" | string;
  generated_at: number;
  errors: string[];
  process_types: Array<{ id: string; label: string; media: string[] }>;
  processes: ProcessorProcess[];
  preprocessors: GuidePreprocessor[];
}

export interface GraphMacroBinding {
  node: string;
  port: string;
}

export interface GraphMacroInput {
  name: string;
  type: string;
  targets: GraphMacroBinding[];
  optional?: boolean;
  variadic?: boolean;
  config_kind?: string;
}

export interface GraphMacroOutput {
  name: string;
  type: string;
  source: GraphMacroBinding;
  config_kind?: string;
}

export interface GraphMacroInterface {
  inputs: GraphMacroInput[];
  outputs: GraphMacroOutput[];
}

export interface GraphSubgraphPayload {
  interface: GraphMacroInterface;
  graph: GraphIR;
}

export interface GraphBlockEntry {
  id: string;
  name: string;
  updated_at: number;
  graph: GraphIR;
  kind?: string;
  interface?: GraphMacroInterface;
}

export interface GraphCatalogResponse {
  schema: string;
  version: number;
  node_types: GraphNodeTypeInfo[];
  models: CatalogModelEntry[];
  blocks: GraphBlockEntry[];
  processors?: ProcessorCatalog;
}

export interface GraphWorkflowSummary {
  slug: string;
  id: string;
  name: string;
  updated_at: number;
  node_count: number;
}

export interface GraphSavedWorkflow {
  slug: string;
  id: string;
  name: string;
  updated_at: number;
  graph: GraphIR;
}

export interface GraphImportReport {
  format?: string;
  migrated?: boolean;
  partial?: boolean;
  lossless_preserved?: boolean;
  preserved_unsupported_count?: number;
  preserved_edge_count?: number;
  mapped_nodes?: Array<{ source_id: string; from: string; to: string; node_id: string }>;
  unsupported_nodes?: Array<{ id?: string; source_id?: string; type?: string; class_type?: string; reason?: string; preserved?: boolean }>;
  warnings?: string[];
  validation_errors?: string[];
  node_count?: number;
  edge_count?: number;
  [key: string]: unknown;
}

export interface GraphImportResponse {
  graph: GraphIR;
  report: GraphImportReport;
  name?: string;
  node_count?: number;
}

export interface GraphValidationResult {
  ok: boolean;
  errors: string[];
  warnings: string[];
}

/** A starter graph with its models and processors bound to this installation by the server. */
export interface GraphTemplateEntry {
  id: string;
  name: string;
  description?: string;
  category: string;
  category_label?: string;
  graph: GraphIR;
  /** Every model and processor the template needs is installed and enabled. */
  ready?: boolean;
  missing?: string[];
  /** Inputs the bound models have no port for, and processors no catalog reports. */
  notes?: string[];
  /** Node id to the model_type the server bound to it. */
  models?: Record<string, string>;
  /** Node titles in graph order: the chain the template builds. */
  steps?: string[];
}

export interface GraphRunSnapshot {
  id: string;
  engine?: string;
  status: string;
  progress: number;
  message: string;
  phase?: string;
  nodes: Record<string, string>;
  node_progress?: Record<string, number>;
  node_files?: Record<string, string>;
  /** Completed node outputs the run kept as its checkpoint (per node: hash, values, files). */
  node_outputs?: Record<string, unknown>;
  node_hashes?: Record<string, string>;
  /** Nodes whose output this run took from an earlier run instead of running. */
  reused?: string[];
  outputs: string[];
  variables?: Record<string, string>;
  errors: string[];
  partial?: boolean;
  graph_name?: string;
  graph?: GraphIR;
  created_at?: number;
  updated_at?: number;
  reuse_cached?: boolean;
  up_to?: string | null;
  retry_of?: string | null;
  failed_node?: string | null;
}

/** How a run starts: ``reuseCached`` lets unchanged nodes take earlier outputs, ``upTo`` stops the run at a node. */
export interface GraphRunOptions {
  reuseCached?: boolean;
  upTo?: string | null;
}

export interface GraphRunStarted {
  run_id: string;
  status: string;
  nodes: Record<string, string>;
  up_to?: string | null;
  retry_of?: string | null;
  /** The first node a retry runs (everything before it is taken from the retried run). */
  retry_from?: string;
}

export interface GraphCacheNodeInfo {
  hash: string;
  cached: boolean;
  volatile: boolean;
}

export interface GraphCacheCheckResponse {
  nodes: Record<string, GraphCacheNodeInfo>;
}

export interface GraphNodePortsResponse {
  node_type: string;
  model_type: string;
  available: boolean;
  reason?: string;
  ports: Record<string, GraphIRPort>;
}

export function getGraphStatus(): Promise<{ state: string; engine: string; version: number }> {
  return apiFetch("graph/status", { timeoutMs: 10000 });
}

export function getGraphCatalog(): Promise<GraphCatalogResponse> {
  return apiFetch("graph/catalog", { timeoutMs: 30000 });
}

/** WanGP's registered post-processors; ``refresh`` rebuilds the server-side snapshot. */
export function getGraphProcessors(refresh = false): Promise<ProcessorCatalog> {
  return apiFetch(`graph/processors${refresh ? "?refresh=true" : ""}`, { timeoutMs: 30000 });
}

export function getNodePorts(nodeType: string, modelType?: string): Promise<GraphNodePortsResponse> {
  const params = new URLSearchParams({ node_type: nodeType });
  if (modelType && modelType.trim()) params.set("model_type", modelType.trim());
  return apiFetch(`graph/ports?${params.toString()}`, { timeoutMs: 15000 });
}

export function listGraphWorkflows(): Promise<GraphWorkflowSummary[]> {
  return apiFetch("graph/workflows", { timeoutMs: 15000 });
}

export function loadGraphWorkflow(slug: string): Promise<GraphSavedWorkflow> {
  return apiFetch(`graph/workflows/${encodeURIComponent(slug)}`, { timeoutMs: 15000 });
}

export function saveGraphWorkflow(graph: GraphIR, name?: string): Promise<GraphSavedWorkflow> {
  return postJson("graph/workflows", { graph, ...(name ? { name } : {}) }, 20000);
}

export function updateGraphWorkflow(slug: string, graph: GraphIR, name?: string): Promise<GraphSavedWorkflow> {
  return apiFetch(`graph/workflows/${encodeURIComponent(slug)}`, {
    method: "PUT",
    body: JSON.stringify({ graph, ...(name ? { name } : {}) }),
    timeoutMs: 20000,
  });
}

export function deleteGraphWorkflow(slug: string): Promise<{ deleted: string }> {
  return deleteJson(`graph/workflows/${encodeURIComponent(slug)}`);
}

export function graphExportUrl(slug: string, format: "studio" | "comfyui"): string {
  return apiUrl(`graph/workflows/${encodeURIComponent(slug)}/export?format=${format}`);
}

export function importGraph(payload: unknown, name?: string): Promise<GraphImportResponse> {
  return postJson("graph/import", name ? { graph: payload, name } : payload, 30000);
}

export function validateGraph(graph: GraphIR): Promise<GraphValidationResult> {
  return postJson("graph/validate", { graph }, 20000);
}

export function saveGraphBlock(graph: GraphIR, name?: string, iface?: GraphMacroInterface): Promise<GraphBlockEntry> {
  return postJson("graph/blocks", {
    graph,
    ...(name ? { name } : {}),
    ...(iface ? { interface: iface } : {}),
  }, 20000);
}

export function renameGraphBlock(blockId: string, name: string): Promise<GraphBlockEntry> {
  return apiFetch(`graph/blocks/${encodeURIComponent(blockId)}`, {
    method: "PATCH",
    body: JSON.stringify({ name }),
    timeoutMs: 10000,
  });
}

export function deleteGraphBlock(blockId: string): Promise<{ deleted: string }> {
  return deleteJson(`graph/blocks/${encodeURIComponent(blockId)}`);
}

export function listGraphTemplates(): Promise<GraphTemplateEntry[]> {
  return apiFetch("graph/templates", { timeoutMs: 15000 });
}

export function startGraphRun(
  graph: GraphIR,
  inputs: unknown = [],
  options: GraphRunOptions = {},
): Promise<GraphRunStarted> {
  return postJson(
    "graph/runs",
    { graph, inputs, reuse_cached: Boolean(options.reuseCached), ...(options.upTo ? { up_to: options.upTo } : {}) },
    60000,
  );
}

/** Run a failed or cancelled run again from the node it stopped at; ``graph`` defaults to the run's own. */
export function retryGraphRun(
  runId: string,
  options: { graph?: GraphIR; inputs?: unknown; reuseCached?: boolean } = {},
): Promise<GraphRunStarted> {
  return postJson(
    `graph/runs/${encodeURIComponent(runId)}/retry`,
    { graph: options.graph, inputs: options.inputs ?? [], reuse_cached: Boolean(options.reuseCached) },
    30000,
  );
}

/** Which nodes a run with "Reuse cached outputs" on would take from earlier runs instead of running. */
export function checkGraphCache(graph: GraphIR): Promise<GraphCacheCheckResponse> {
  return postJson("graph/cache/check", { graph }, 30000);
}

export function getGraphRun(runId: string): Promise<GraphRunSnapshot> {
  return apiFetch(`graph/runs/${encodeURIComponent(runId)}`, { timeoutMs: 15000 });
}

export function graphRunEventsPath(runId: string): string {
  return `graph/runs/${encodeURIComponent(runId)}/events`;
}

export function cancelGraphRun(runId: string): Promise<{ run_id: string; status: string }> {
  return postJson(`graph/runs/${encodeURIComponent(runId)}/cancel`, {}, 15000);
}

export function repeatGraphRun(runId: string): Promise<GraphRunStarted> {
  return postJson(`graph/runs/${encodeURIComponent(runId)}/repeat`, {}, 30000);
}
