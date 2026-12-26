import { Suspense, useEffect, useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import type { Edge } from "@xyflow/react";
import { getModelDetail } from "../../api/models";
import { getNodePorts, type GraphCatalogResponse, type GraphIRPort } from "../../api/graphs";
import { buildSchema, schemaInputFromDetail, type ParameterDescriptor } from "../parameters/schemaAdapter";
import {
  resetAllParameters,
  resetParameterField,
  resetParameterGroup,
  setParameterValue,
} from "../parameters/parameterState";
import { ParameterForm } from "../parameters/ParameterForm";
import { MediaPickerDialog, type PickedMedia } from "../media/MediaPickerDialog";
import { ConfirmDialog } from "../../components/ModalDialog";
import { formatApiError, formatCount, humanizeKey, slotLabel } from "../../utils/format";
import { jobsStore } from "../queue/jobsManager";
import { graphStore, useGraphStore } from "./graphStore";
import type { StudioFlowNode } from "./reactFlowAdapter";
import { JsonParamsEditor, mediaKindForInput, selectableModelsForNode } from "./JsonParamsEditor";
import { PoseForNode } from "./PoseForNode";
import { PostprocessEditor } from "./PostprocessEditor";
import { SubgraphInspector } from "./SubgraphInspector";

export interface GraphInspectorProps {
  catalog: GraphCatalogResponse | undefined;
  portsResolver: (nodeType: string, modelType?: string) => Record<string, GraphIRPort>;
  /** Run the selected node and everything it depends on (absent where the action is not offered). */
  onRunUpTo?: (nodeId: string) => void;
  runActive?: boolean;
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

const PORT_LABELS: Record<string, string> = {
  prompt: "Prompt",
  text: "Prompt text",
  image_start: "Start frame",
  image_end: "End frame",
  image_refs: "Reference images",
  image_guide: "Guide image",
  video_guide: "Guide video",
  video_source: "Source video",
  audio_guide: "Guide audio",
  audio_source: "Source audio",
  resolution_config: "Resolution",
  sampling_config: "Sampling",
  attention_config: "Attention",
  reference_composition: "Reference composition",
  first_frame: "First frame",
  last_frame: "Last frame",
};

function portLabel(portName: string, attachments?: string): string {
  return attachments ? slotLabel(attachments) : (PORT_LABELS[portName] || humanizeKey(portName));
}

export function isGenerationNodeType(nodeType: string): boolean {
  return GENERATION_TYPES.has(nodeType);
}

export function GraphInspector({ catalog, portsResolver, onRunUpTo, runActive = false }: GraphInspectorProps) {
  const selectedNodeId = useGraphStore((s) => s.selectedNodeId);
  const node = useGraphStore((s) => (s.selectedNodeId ? s.nodes.find((n) => n.id === s.selectedNodeId) : undefined));
  const nodes = useGraphStore((s) => s.nodes);
  const edges = useGraphStore((s) => s.edges);
  const [poseOpen, setPoseOpen] = useState(false);
  const [pickerOpen, setPickerOpen] = useState(false);
  const [confirmDelete, setConfirmDelete] = useState(false);

  useEffect(() => {
    setPoseOpen(false);
    setPickerOpen(false);
    setConfirmDelete(false);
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
        `Removed ${formatCount(removedPorts.length, "connection")} that no longer fit ${nextModel}: ${removedPorts.map((port) => portLabel(port)).join(", ")}`,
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
                  `Removed ${formatCount(lateRemoved.length, "connection")} that no longer fit ${nextModel}: ${lateRemoved.map((port) => portLabel(port)).join(", ")}`,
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

  if (nodeType === "subgraph") {
    return (
      <SubgraphInspector
        node={node}
        portsResolver={portsResolver}
        onRunUpTo={onRunUpTo}
        runActive={runActive}
      />
    );
  }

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

      <div className="wf-section-title">Inputs</div>
      <div className="wf-port-list" data-testid="inspector-input-ports">
        {inputPorts.length === 0 ? <div className="muted" style={{ fontSize: 11.5 }}>This node has no inputs.</div> : null}
        {inputPorts.map(([portName, port]) => {
          const edge = incoming.find((e) => (e.targetHandle || "") === portName);
          const attachmentKey = port.attachment;
          const label = portLabel(portName, attachmentKey);
          const sourceNode = edge ? nodes.find((n) => n.id === edge.source) : undefined;
          const sourceLabel = sourceNode?.data.title || edge?.source || "";
          return (
            <div className="wf-port-item" key={portName} data-port={portName}>
              <div className="wf-port-item-left">
                <div>
                  <strong>{label}</strong>{" "}
                  <span className="muted pf-mono-secondary">{attachmentKey ? portName : port.type}</span>{" "}
                  {edge ? (
                    <span className="pf-badge pf-badge-inherited" data-state="inherited">
                      From node
                    </span>
                  ) : null}
                </div>
                {edge ? (
                  <span className="wf-port-value" title={`Connected from ${edge.source}`}>
                    Connected from {sourceLabel} · inherited from connected node
                  </span>
                ) : attachmentKey ? (
                  <input
                    className="input"
                    style={{ padding: "2px 6px", fontSize: 11.5 }}
                    placeholder={`${label} file path`}
                    aria-label={`${label} file path`}
                    value={String(params[attachmentKey] || "")}
                    onChange={(e) => updateParams({ ...params, [attachmentKey]: e.target.value || undefined })}
                  />
                ) : null}
              </div>
              {edge ? (
                <button
                  type="button"
                  className="btn btn-quiet btn-sm"
                  title={`Disconnect ${label}`}
                  aria-label={`Disconnect ${label}`}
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
          {detailQuery.error ? <p className="error-text" role="alert">{formatApiError(detailQuery.error, "Could not load model parameters.")}</p> : null}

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
            <label className="field-label" htmlFor={`inspector-prompt-${node.id}`}>
              Prompt{connectedPortNames.has("prompt") ? " · inherited from connected node" : ""}
            </label>
            <textarea
              id={`inspector-prompt-${node.id}`}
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
              data-testid="inspector-open-pose-media"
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
          <button
            type="button"
            className="btn btn-secondary btn-sm"
            onClick={() => setPickerOpen(true)}
          >
            Choose from Media Center
          </button>
          <label className="field-label" htmlFor={`inspector-path-${node.id}`} style={{ marginTop: 8 }}>
            Or enter a file path
          </label>
          <input
            id={`inspector-path-${node.id}`}
            className="input"
            data-testid="inspector-path-input"
            placeholder="Path to a media file"
            value={String(params.path || "")}
            onChange={(e) => updateParams({ ...params, path: e.target.value })}
          />
        </div>
      ) : null}

      {nodeType === "postprocess" ? (
        <PostprocessEditor node={node} catalog={catalog?.processors} nodes={nodes} edges={edges} onUpdate={updateParams} />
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
        {onRunUpTo ? (
          <button
            type="button"
            className="btn btn-secondary btn-sm"
            data-testid="inspector-run-up-to"
            disabled={runActive || node.data.enabled === false}
            title="Run this node and everything it depends on; the nodes after it are left as they are"
            onClick={() => onRunUpTo(node.id)}
          >
            Run up to this node
          </button>
        ) : null}
        <button
          type="button"
          className="btn btn-danger btn-sm"
          data-testid="inspector-delete-node"
          onClick={() => setConfirmDelete(true)}
        >
          Delete node
        </button>
      </div>

      {confirmDelete ? (
        <ConfirmDialog
          title="Delete this node?"
          description={`Remove "${node.data.title}" and its connections from the workflow?`}
          confirmLabel="Delete node"
          cancelLabel="Keep node"
          danger
          onConfirm={() => {
            setConfirmDelete(false);
            store.removeSelectedNodes([node.id]);
          }}
          onCancel={() => setConfirmDelete(false)}
        />
      ) : null}

      {poseOpen && poseModelType ? (
        <Suspense fallback={<div className="pose-modal-backdrop"><div className="card pose-loading">Loading 3D engine…</div></div>}>
          <PoseForNode
            key={`${node.id}-${poseModelType}`}
            modelType={poseModelType}
            knownDetail={poseModelType === modelType ? detail : undefined}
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
