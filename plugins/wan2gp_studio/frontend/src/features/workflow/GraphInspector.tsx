import { lazy, Suspense, useEffect, useMemo, useState, type ComponentProps } from "react";
import { useQuery } from "@tanstack/react-query";
import type { Edge } from "@xyflow/react";
import { getModelDetail } from "../../api/models";
import { getNodePorts, type CatalogModelEntry, type GraphCatalogResponse, type GraphIRPort } from "../../api/graphs";
import { buildSchema, schemaInputFromDetail, type ParameterDescriptor } from "../parameters/schemaAdapter";
import {
  resetAllParameters,
  resetParameterField,
  resetParameterGroup,
  setParameterValue,
} from "../parameters/parameterState";
import { ParameterForm } from "../parameters/ParameterForm";
import { MediaPickerDialog, type PickedMedia } from "../media/MediaPickerDialog";
import { jobsStore } from "../queue/jobsManager";
import { graphStore, useGraphStore } from "./graphStore";
import type { StudioFlowNode } from "./reactFlowAdapter";
import type { ExpectedMediaKind } from "../parameters/mediaRoles";

const PoseCameraModal = lazy(() =>
  import("../pose-camera/PoseCameraModal").then((module) => ({ default: module.PoseCameraModal })),
);

export interface GraphInspectorProps {
  catalog: GraphCatalogResponse | undefined;
  portsResolver: (nodeType: string, modelType?: string) => Record<string, GraphIRPort>;
}

const GENERATION_TYPES = new Set([
  "generate_image",
  "generate_video",
  "generate_audio",
  "edit_image",
  "inpaint_image",
  "inpaint_video",
  "edit_video",
]);

export function isGenerationNodeType(nodeType: string): boolean {
  return GENERATION_TYPES.has(nodeType);
}

function selectableModelsForNode(
  catalog: GraphCatalogResponse | undefined,
  isGen: boolean,
  nodeType: string,
): CatalogModelEntry[] {
  const all = catalog?.models || [];
  if (!isGen) return all;
  const wanted =
    nodeType === "generate_video" || nodeType === "inpaint_video" || nodeType === "edit_video"
      ? "video"
      : nodeType === "generate_audio"
        ? "audio"
        : "image";
  const matching = all.filter((m) => {
    const outs = Array.isArray(m.main_output) ? m.main_output : m.main_output ? [m.main_output] : [];
    return outs.includes(wanted);
  });
  return matching.length > 0 ? matching : all;
}

function JsonParamsEditor({
  nodeId,
  params,
  onApply,
}: {
  nodeId: string;
  params: Record<string, unknown>;
  onApply: (next: Record<string, unknown>) => void;
}) {
  const [draft, setDraft] = useState(() => JSON.stringify(params, null, 2));
  const [error, setError] = useState("");
  const [dirty, setDirty] = useState(false);

  useEffect(() => {
    if (!dirty) setDraft(JSON.stringify(params, null, 2));
  }, [params, dirty]);

  return (
    <div className="field">
      <label className="field-label">params (JSON)</label>
      <textarea
        className="input wf-json-editor"
        data-testid="inspector-json-editor"
        value={draft}
        onChange={(e) => {
          setDraft(e.target.value);
          setDirty(true);
        }}
      />
      {error ? <div className="error-text">{error}</div> : null}
      <div className="btn-row" style={{ marginTop: 6 }}>
        <button
          type="button"
          className="btn btn-secondary btn-sm"
          onClick={() => {
            try {
              const parsed = JSON.parse(draft) as unknown;
              if (!parsed || typeof parsed !== "object" || Array.isArray(parsed)) {
                setError("params must be a JSON object");
                return;
              }
              setError("");
              setDirty(false);
              onApply(parsed as Record<string, unknown>);
            } catch (err) {
              setError(err instanceof Error ? err.message : String(err));
            }
          }}
        >
          Apply JSON
        </button>
        {dirty ? (
          <button
            type="button"
            className="btn btn-quiet btn-sm"
            onClick={() => {
              setDraft(JSON.stringify(params, null, 2));
              setDirty(false);
              setError("");
            }}
          >
            Revert
          </button>
        ) : null}
      </div>
      <span className="muted" style={{ fontSize: 10 }}>Node: {nodeId}</span>
    </div>
  );
}

function mediaKindForInput(nodeType: string): ExpectedMediaKind {
  if (nodeType.includes("image")) return "image";
  if (nodeType.includes("video")) return "video";
  if (nodeType.includes("audio")) return "audio";
  return "any";
}

export function GraphInspector({ catalog, portsResolver }: GraphInspectorProps) {
  const selectedNodeId = useGraphStore((s) => s.selectedNodeId);
  const node = useGraphStore((s) => (s.selectedNodeId ? s.nodes.find((n) => n.id === s.selectedNodeId) : undefined));
  const nodes = useGraphStore((s) => s.nodes);
  const edges = useGraphStore((s) => s.edges);
  const [poseOpen, setPoseOpen] = useState(false);
  const [pickerOpen, setPickerOpen] = useState(false);

  useEffect(() => {
    setPoseOpen(false);
    setPickerOpen(false);
  }, [node?.id]);

  const incoming = useMemo(
    () => (selectedNodeId ? edges.filter((e: Edge) => e.target === selectedNodeId) : []),
    [edges, selectedNodeId],
  );

  const params = node?.data.params || {};
  const modelType = String(params.model_type || catalog?.models?.[0]?.model_type || "");
  const nodeType = node?.data.nodeType || "";
  const isGen = isGenerationNodeType(nodeType);

  const detailQuery = useQuery({
    queryKey: ["models", "detail", modelType],
    queryFn: () => getModelDetail(modelType),
    enabled: isGen && Boolean(modelType),
    staleTime: 60_000,
  });
  const detail = detailQuery.data;

  const schema = useMemo(
    () => (detail && isGen ? buildSchema(schemaInputFromDetail(detail)) : null),
    [detail, isGen],
  );
  const defaults = useMemo<Record<string, unknown>>(
    () => ({ ...(detail?.defaults || {}), model_type: modelType }),
    [detail, modelType],
  );

  const connectedPortNames = useMemo(() => {
    const set = new Set<string>();
    for (const edge of incoming) if (edge.targetHandle) set.add(edge.targetHandle);
    return set;
  }, [incoming]);

  const inheritedKeys = useMemo(() => {
    if (!schema) return [];
    const keys = new Set<string>();
    for (const param of schema.params) {
      if (connectedPortNames.has(param.key)) keys.add(param.key);
    }
    for (const [portName, port] of Object.entries(node?.data.ports || {})) {
      if (port.attachment && connectedPortNames.has(portName)) keys.add(port.attachment);
    }
    if (connectedPortNames.has("prompt")) keys.add("prompt");
    const configPortOverrides: Record<string, string[]> = {
      resolution_config: ["resolution", "resolution_tier", "aspect_ratio"],
      sampling_config: ["num_inference_steps", "steps", "sample_solver", "cfg_scale", "guidance_scale", "flow_shift", "shift", "denoising_strength"],
      attention_config: ["override_attention", "attention_sparsity", "skip_steps_cache_type", "skip_steps_multiplier", "skip_steps_start_step_perc"],
      reference_composition: ["image_refs_relative_size"],
    };
    for (const [portName, overrides] of Object.entries(configPortOverrides)) {
      if (connectedPortNames.has(portName)) for (const k of overrides) keys.add(k);
    }
    return Array.from(keys);
  }, [schema, connectedPortNames, node?.data.ports]);

  if (!node) {
    return (
      <div className="wf-inspector muted" data-testid="graph-inspector-empty">
        Select a node on the canvas to edit its parameters and inspect input ports.
      </div>
    );
  }

  const selectableModels = selectableModelsForNode(catalog, isGen, nodeType);

  const store = graphStore.getState();
  const updateParams = (next: Record<string, unknown>) => store.updateNodeParams(node.id, next);
  const inputPorts = Object.entries(node.data.ports || {}).filter(([, p]) => p.direction === "in");

  const handleModelChange = (nextModel: string) => {
    const nextParams = { ...params, model_type: nextModel };
    const nextPorts = portsResolver(nodeType, nextModel);
    const removedPorts = store.updateNodePorts(node.id, nextPorts);
    store.updateNodeParams(node.id, nextParams);
    if (removedPorts.length > 0) {
      jobsStore.getState().pushToast(
        "info",
        `Removed incompatible connection(s) for ${nextModel}: ${removedPorts.join(", ")}`,
      );
    }
    const hasCatalogPorts = Boolean(
      (catalog?.models || []).find((m) => m.model_type === nextModel)?.ports_by_node?.[nodeType],
    );
    if (!hasCatalogPorts && nextModel) {
      void getNodePorts(nodeType, nextModel)
        .then((res) => {
          if (res?.ports && Object.keys(res.ports).length > 0) {
            const latest = graphStore.getState().nodes.find((n) => n.id === node.id);
            if (latest && String(latest.data.params.model_type || "") === nextModel) {
              const lateRemoved = graphStore.getState().updateNodePorts(node.id, res.ports);
              if (lateRemoved.length > 0) {
                jobsStore.getState().pushToast(
                  "info",
                  `Removed incompatible connection(s) for ${nextModel}: ${lateRemoved.join(", ")}`,
                );
              }
            }
          }
        })
        .catch(() => {});
    }
  };

  const firstGenModel = nodes.find((n: StudioFlowNode) => isGenerationNodeType(n.data.nodeType))?.data.params?.model_type;
  const poseModelType =
    isGen ? modelType : String(params.model_type || firstGenModel || catalog?.models?.[0]?.model_type || "");

  return (
    <div className="wf-inspector" data-testid="graph-inspector" data-node-id={node.id} data-node-type={nodeType}>
      <div className="field">
        <label className="field-label">Title</label>
        <input
          className="input"
          value={node.data.title}
          onChange={(e) => {
            const title = e.target.value;
            graphStore.getState().setNodes(
              graphStore.getState().nodes.map((n) =>
                n.id === node.id ? { ...n, data: { ...n.data, title, label: title } } : n,
              ),
            );
          }}
        />
      </div>

      <label className="checkbox-label" style={{ display: "flex", gap: 6, alignItems: "center", margin: "6px 0" }}>
        <input
          type="checkbox"
          checked={node.data.enabled !== false}
          onChange={(e) => {
            const enabled = e.target.checked;
            graphStore.getState().setNodes(
              graphStore.getState().nodes.map((n) =>
                n.id === node.id ? { ...n, data: { ...n.data, enabled } } : n,
              ),
            );
          }}
        />
        Enabled
      </label>

      <div className="wf-section-title">Input ports</div>
      <div className="wf-port-list" data-testid="inspector-input-ports">
        {inputPorts.length === 0 ? <div className="muted" style={{ fontSize: 11 }}>No input ports</div> : null}
        {inputPorts.map(([portName, port]) => {
          const edge = incoming.find((e) => (e.targetHandle || "") === portName);
          const attachmentKey = port.attachment;
          return (
            <div className="wf-port-item" key={portName} data-port={portName}>
              <div className="wf-port-item-left">
                <div>
                  <strong>{portName}</strong> <span className="muted">({port.type})</span>{" "}
                  {edge ? (
                    <span className="pf-badge pf-badge-inherited" data-state="inherited">
                      From node
                    </span>
                  ) : null}
                </div>
                {edge ? (
                  <span className="wf-port-value" title={`Connected from ${edge.source}`}>
                    Connected to {edge.source}
                  </span>
                ) : attachmentKey ? (
                  <input
                    className="input"
                    style={{ padding: "2px 6px", fontSize: 11 }}
                    placeholder={`${attachmentKey} file path`}
                    aria-label={`${portName} path`}
                    value={String(params[attachmentKey] || "")}
                    onChange={(e) => updateParams({ ...params, [attachmentKey]: e.target.value || undefined })}
                  />
                ) : null}
              </div>
              {edge ? (
                <button
                  type="button"
                  className="btn btn-quiet btn-sm"
                  title={`Disconnect ${portName}`}
                  onClick={() => store.removeEdgesByTargetPort(node.id, portName)}
                >
                  ×
                </button>
              ) : null}
            </div>
          );
        })}
      </div>

      {isGen ? (
        <>
          <div className="field" style={{ marginTop: 10 }}>
            <label className="field-label">Model</label>
            <select
              className="input"
              data-testid="inspector-model-select"
              value={modelType}
              onChange={(e) => handleModelChange(e.target.value)}
            >
              {selectableModels.map((m) => (
                <option key={m.model_type} value={m.model_type}>
                  {m.name || m.model_type}
                </option>
              ))}
              {modelType && !selectableModels.some((m) => m.model_type === modelType) ? (
                <option value={modelType}>{modelType}</option>
              ) : null}
            </select>
          </div>

          <div className="btn-row" style={{ margin: "6px 0" }}>
            <button
              type="button"
              className="btn btn-secondary btn-sm"
              data-testid="inspector-open-pose"
              disabled={!poseModelType}
              onClick={() => setPoseOpen(true)}
            >
              3D Pose &amp; Camera
            </button>
          </div>

          {detailQuery.isLoading ? <p className="muted">Loading model parameters…</p> : null}
          {detailQuery.error ? <p className="error-text">Model detail failed: {String(detailQuery.error)}</p> : null}

          {schema ? (
            <ParameterForm
              schema={schema}
              settings={params}
              defaults={defaults}
              inheritedKeys={inheritedKeys}
              showHeader={false}
              onChange={(descriptor: ParameterDescriptor, nextValue: unknown) =>
                updateParams(setParameterValue(params, descriptor, nextValue))
              }
              onResetField={(descriptor) => updateParams(resetParameterField(params, defaults, descriptor))}
              onResetGroup={(groupId) => updateParams(resetParameterGroup(params, defaults, schema.params, groupId))}
              onResetAll={() => {
                const next = resetAllParameters(params, defaults, schema);
                if (params.poseCamera) next.poseCamera = params.poseCamera;
                next.model_type = modelType;
                updateParams(next);
              }}
            />
          ) : null}

          <div className="field">
            <label className="field-label">Prompt override (prompt param)</label>
            <textarea
              className="input"
              data-testid="inspector-prompt-textarea"
              rows={2}
              disabled={connectedPortNames.has("prompt")}
              value={String(params.prompt || "")}
              onChange={(e) => updateParams({ ...params, prompt: e.target.value || undefined })}
            />
            {connectedPortNames.has("prompt") ? (
              <div>
                <span className="pf-badge pf-badge-inherited" data-state="inherited">
                  From node
                </span>
              </div>
            ) : null}
          </div>
        </>
      ) : null}

      {nodeType === "text" || nodeType === "prompt" ? (
        <div className="field" style={{ marginTop: 10 }}>
          <label className="field-label">Text</label>
          <textarea
            className="input"
            data-testid="inspector-text-input"
            rows={4}
            value={String(params.text ?? params.prompt ?? "")}
            onChange={(e) => updateParams({ ...params, text: e.target.value })}
          />
        </div>
      ) : null}

      {nodeType === "input_image" || nodeType === "load_media" ? (
        <div style={{ marginTop: 10 }}>
          <div className="btn-row">
            <button
              type="button"
              className="btn btn-secondary btn-sm"
              data-testid="inspector-open-pose"
              disabled={!poseModelType}
              onClick={() => setPoseOpen(true)}
            >
              3D Pose &amp; Camera
            </button>
          </div>
        </div>
      ) : null}

      {nodeType.startsWith("input_") ? (
        <div className="field" style={{ marginTop: 8 }}>
          <label className="field-label">File path</label>
          <input
            className="input"
            data-testid="inspector-path-input"
            value={String(params.path || "")}
            onChange={(e) => updateParams({ ...params, path: e.target.value })}
          />
          <button
            type="button"
            className="btn btn-quiet btn-sm"
            style={{ marginTop: 4 }}
            onClick={() => setPickerOpen(true)}
          >
            Choose from Media Center
          </button>
        </div>
      ) : null}

      {!isGen && nodeType !== "text" && nodeType !== "prompt" ? (
        <div style={{ marginTop: 10 }}>
          <JsonParamsEditor
            nodeId={node.id}
            params={params}
            onApply={(next) => updateParams(next)}
          />
        </div>
      ) : null}

      <div className="btn-row" style={{ marginTop: 12, borderTop: "1px solid rgba(255,255,255,0.07)", paddingTop: 10 }}>
        <button
          type="button"
          className="btn btn-danger btn-sm"
          data-testid="inspector-delete-node"
          onClick={() => store.removeSelectedNodes([node.id])}
        >
          Delete node
        </button>
      </div>

      {poseOpen && poseModelType ? (
        <Suspense fallback={<div className="pose-modal-backdrop"><div className="card pose-loading">Loading 3D engine…</div></div>}>
          {(() => {
            const genDetail = poseModelType === modelType ? detail : undefined;
            return (
              <PoseForNode
                key={`${node.id}-${poseModelType}`}
                modelType={poseModelType}
                knownDetail={genDetail}
                nodeParams={params}
                fallbackResolution={String(defaults.resolution || "1024x1024")}
                onApplyNodeParams={(patch, meta) => {
                  let nextParams = patch.params;
                  if (nodeType === "input_image" || nodeType === "load_media") {
                    nextParams = { ...nextParams, path: meta.path };
                  }
                  updateParams(nextParams);
                }}
                onClose={() => setPoseOpen(false)}
              />
            );
          })()}
        </Suspense>
      ) : null}

      {pickerOpen ? (
        <MediaPickerDialog
          kind={mediaKindForInput(nodeType)}
          onSelect={(items: PickedMedia[]) => {
            const first = items[0];
            if (first) updateParams({ ...params, path: first.path });
            setPickerOpen(false);
          }}
          onClose={() => setPickerOpen(false)}
        />
      ) : null}
    </div>
  );
}

function PoseForNode({
  modelType,
  knownDetail,
  nodeParams,
  fallbackResolution,
  onApplyNodeParams,
  onClose,
}: {
  modelType: string;
  knownDetail?: ComponentProps<typeof PoseCameraModal>["detail"];
  nodeParams: Record<string, unknown>;
  fallbackResolution: string;
  onApplyNodeParams: NonNullable<React.ComponentProps<typeof PoseCameraModal>["onApplyNodeParams"]>;
  onClose: () => void;
}) {
  const query = useQuery({
    queryKey: ["models", "detail", modelType],
    queryFn: () => getModelDetail(modelType),
    initialData: knownDetail,
    staleTime: 60_000,
  });
  if (!query.data) {
    return <div className="pose-modal-backdrop"><div className="card pose-loading">Loading model…</div></div>;
  }
  return (
    <PoseCameraModal
      modelType={modelType}
      detail={query.data}
      settings={nodeParams}
      resolution={String(nodeParams.resolution || fallbackResolution)}
      mode="nodeParams"
      onApplyNodeParams={onApplyNodeParams}
      onClose={onClose}
      onToast={(message, isError) => jobsStore.getState().pushToast(isError ? "error" : "info", message)}
    />
  );
}
