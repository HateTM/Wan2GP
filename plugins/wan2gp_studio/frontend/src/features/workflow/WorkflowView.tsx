import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Background,
  Controls,
  MiniMap,
  ReactFlow,
  ReactFlowProvider,
  useReactFlow,
  type Connection,
} from "@xyflow/react";
import "@xyflow/react/dist/style.css";
import "./workflow.css";
import {
  cancelGraphRun,
  deleteGraphBlock,
  deleteGraphWorkflow,
  getGraphCatalog,
  getGraphRun,
  graphExportUrl,
  importGraph,
  listGraphTemplates,
  listGraphWorkflows,
  loadGraphWorkflow,
  repeatGraphRun,
  saveGraphBlock,
  saveGraphWorkflow,
  startGraphRun,
  updateGraphWorkflow,
  validateGraph,
  type GraphBlockEntry,
  type GraphIR,
  type GraphImportReport,
  type GraphNodeTypeInfo,
  type GraphTemplateEntry,
  type GraphValidationResult,
} from "../../api/graphs";
import { ApiError } from "../../api/client";
import { jobsStore } from "../queue/jobsManager";
import { graphStore, useGraphStore } from "./graphStore";
import { isValidConnection } from "./validation";
import {
  createCatalogPortsResolver,
  irToReactFlow,
  reactFlowToIr,
  type PortsResolver,
  type StudioFlowNode,
} from "./reactFlowAdapter";
import { workflowNodeTypes } from "./WorkflowNodeCard";
import { GraphInspector, isGenerationNodeType } from "./GraphInspector";
import { applyRunSnapshot, isRunTerminal, useRunStream } from "./useRunStream";
import { useWorkflowUiStore } from "./workflowUiStore";

const EMPTY_UNSUPPORTED_NODES: NonNullable<GraphIR["unsupported"]>["nodes"] = [];
const EMPTY_UNSUPPORTED_EDGES: NonNullable<GraphIR["unsupported"]>["edges"] = [];

const EMPTY_GRAPH: GraphIR = {
  schema: "wan2gp-studio-graph",
  version: 1,
  name: "Untitled workflow",
  nodes: [],
  edges: [],
};

function newId(prefix: string): string {
  return `${prefix}_${Date.now().toString(36)}_${Math.random().toString(36).slice(2, 8)}`;
}

function defaultModelForType(catalogModels: Array<{ model_type: string; name: string; main_output?: string | string[] }>, nodeType: string): string {
  if (!catalogModels.length) return "";
  const wanted =
    nodeType === "generate_video" || nodeType === "inpaint_video" || nodeType === "edit_video"
      ? "video"
      : nodeType === "generate_audio"
        ? "audio"
        : "image";
  const match = catalogModels.find((m) => {
    const outs = Array.isArray(m.main_output) ? m.main_output : m.main_output ? [m.main_output] : [];
    return outs.includes(wanted);
  });
  return (match || catalogModels[0]).model_type;
}

function downloadJsonFile(filename: string, data: unknown): void {
  const blob = new Blob([JSON.stringify(data, null, 2)], { type: "application/json" });
  const url = URL.createObjectURL(blob);
  try {
    const link = document.createElement("a");
    link.href = url;
    link.download = filename;
    document.body.appendChild(link);
    link.click();
    link.remove();
  } finally {
    URL.revokeObjectURL(url);
  }
}

function basename(path: string): string {
  const parts = String(path).split(/[\\/]/);
  return parts[parts.length - 1] || path;
}

function WorkflowWorkspace() {
  const queryClient = useQueryClient();
  const { fitView } = useReactFlow();
  const fileInputRef = useRef<HTMLInputElement>(null);
  const cascadeRef = useRef(0);

  const catalogQuery = useQuery({ queryKey: ["graph", "catalog"], queryFn: getGraphCatalog, staleTime: 60_000 });
  const templatesQuery = useQuery({ queryKey: ["graph", "templates"], queryFn: listGraphTemplates, staleTime: 300_000 });
  const workflowsQuery = useQuery({ queryKey: ["graph", "workflows"], queryFn: listGraphWorkflows });
  const catalog = catalogQuery.data;

  const portsResolver: PortsResolver = useMemo(() => createCatalogPortsResolver(catalog), [catalog]);

  const nodes = useGraphStore((s) => s.nodes);
  const edges = useGraphStore((s) => s.edges);
  const unsupportedNodes = useGraphStore((s) => s.baseGraph.unsupported?.nodes || EMPTY_UNSUPPORTED_NODES);
  const unsupportedEdges = useGraphStore((s) => s.baseGraph.unsupported?.edges || EMPTY_UNSUPPORTED_EDGES);
  const currentSlug = useGraphStore((s) => s.currentSlug);
  const currentName = useGraphStore((s) => s.currentName);
  const dirty = useGraphStore((s) => s.dirty);
  const activeRunId = useGraphStore((s) => s.activeRunId);
  const runStatus = useGraphStore((s) => s.runStatus);
  const runProgress = useGraphStore((s) => s.runProgress);
  const runMessage = useGraphStore((s) => s.runMessage);
  const runOutputs = useGraphStore((s) => s.runOutputs);
  const runErrors = useGraphStore((s) => s.runErrors);
  const runPartial = useGraphStore((s) => s.runPartial);

  const [search, setSearch] = useState("");
  const [validation, setValidation] = useState<GraphValidationResult | null>(null);
  const [importReport, setImportReport] = useState<GraphImportReport | null>(null);
  const [busy, setBusy] = useState(false);

  useRunStream(activeRunId);

  // Synchronize model-aware port metadata once catalog arrives or refreshes.
  useEffect(() => {
    if (!catalog) return;
    graphStore.getState().syncNodePorts(portsResolver);
  }, [catalog, portsResolver]);

  const pendingGraph = useWorkflowUiStore((s) => s.pendingGraph);
  const pendingRunId = useWorkflowUiStore((s) => s.pendingRunId);
  const pendingMedia = useWorkflowUiStore((s) => s.pendingMedia);
  const clearPendingLoad = useWorkflowUiStore((s) => s.clearPendingLoad);
  const clearPendingMedia = useWorkflowUiStore((s) => s.clearPendingMedia);

  useEffect(() => {
    if (!pendingGraph) return;
    const graph = pendingGraph as unknown as GraphIR;
    graphStore.getState().setGraph(graph, portsResolver, null);
    clearPendingLoad();
    if (pendingRunId) {
      void getGraphRun(pendingRunId)
        .then((snapshot) => {
          graphStore.getState().setRunInfo({ runId: pendingRunId });
          applyRunSnapshot(snapshot);
        })
        .catch((err) => jobsStore.getState().pushToast("error", `Failed to load run ${pendingRunId}: ${String(err)}`));
    }
  }, [pendingGraph, pendingRunId, portsResolver, clearPendingLoad]);

  useEffect(() => {
    if (!pendingMedia.length) return;
    const items = pendingMedia;
    clearPendingMedia();
    const store = graphStore.getState();
    const created: StudioFlowNode[] = items.map((item, index) => {
      const nodeType = item.kind === "video" ? "input_video" : item.kind === "audio" ? "input_audio" : "input_image";
      const info = catalog?.node_types.find((t) => t.type === nodeType);
      cascadeRef.current += 1;
      const offset = (cascadeRef.current % 8) * 28;
      return {
        id: newId("node"),
        type: "studioNode",
        position: { x: 100 + offset, y: 120 + offset + index * 20 },
        data: {
          label: info?.title || nodeType,
          title: info?.title || nodeType,
          nodeType,
          enabled: true,
          params: { path: item.path },
          ports: portsResolver(nodeType),
        },
      };
    });
    store.addNodes(created);
  }, [pendingMedia, catalog, portsResolver, clearPendingMedia]);

  const buildNodeFromType = useCallback(
    (info: GraphNodeTypeInfo, position?: { x: number; y: number }): StudioFlowNode => {
      cascadeRef.current += 1;
      const offset = (cascadeRef.current % 10) * 28;
      const params: Record<string, unknown> = {};
      if (isGenerationNodeType(info.type)) {
        params.model_type = defaultModelForType(catalog?.models || [], info.type);
      }
      if (info.type === "text") params.text = "A studio workflow prompt";
      return {
        id: newId("node"),
        type: "studioNode",
        position: position || { x: 120 + offset, y: 110 + offset },
        data: {
          label: info.title,
          title: info.title,
          nodeType: info.type,
          enabled: true,
          params,
          ports: portsResolver(info.type, params.model_type ? String(params.model_type) : undefined),
        },
      };
    },
    [catalog, portsResolver],
  );

  const onConnect = useCallback(
    (connection: Connection) => {
      const state = graphStore.getState();
      if (isValidConnection(connection, state.nodes, state.edges)) {
        state.addEdge({
          id: newId("edge"),
          source: connection.source,
          target: connection.target,
          sourceHandle: connection.sourceHandle,
          targetHandle: connection.targetHandle,
          type: "smoothstep",
        });
      } else {
        jobsStore.getState().pushToast("info", "Connection rejected: incompatible port types, cycle or duplicate edge");
      }
    },
    [],
  );

  const runValidate = async (): Promise<GraphValidationResult | null> => {
    try {
      const result = await validateGraph(graphStore.getState().toIr());
      setValidation(result);
      return result;
    } catch (err) {
      jobsStore.getState().pushToast("error", `Validation request failed: ${err instanceof ApiError ? err.message : String(err)}`);
      return null;
    }
  };

  const handleRun = async () => {
    setBusy(true);
    try {
      const ir = graphStore.getState().toIr();
      const check = await validateGraph(ir);
      setValidation(check);
      if (!check.ok) {
        jobsStore.getState().pushToast("error", `Graph has ${check.errors.length} validation error(s)`);
        return;
      }
      const started = await startGraphRun(ir, []);
      graphStore.getState().resetRun();
      graphStore.getState().setRunInfo({
        runId: started.run_id,
        status: started.status || "running",
        progress: 0,
        message: "Starting graph…",
      });
      // Seed queued status for active nodes.
      for (const node of graphStore.getState().nodes) {
        if (node.data.enabled !== false) graphStore.getState().setNodeStatus(node.id, "queued");
      }
    } catch (err) {
      jobsStore.getState().pushToast("error", `Run failed to start: ${err instanceof Error ? err.message : String(err)}`);
    } finally {
      setBusy(false);
    }
  };

  const handleCancel = async () => {
    if (!activeRunId) return;
    try {
      await cancelGraphRun(activeRunId);
      jobsStore.getState().pushToast("info", "Cancellation requested");
    } catch (err) {
      jobsStore.getState().pushToast("error", `Cancel failed: ${err instanceof Error ? err.message : String(err)}`);
    }
  };

  const handleRepeat = async () => {
    if (!activeRunId) return;
    setBusy(true);
    try {
      const started = await repeatGraphRun(activeRunId);
      graphStore.getState().resetRun();
      graphStore.getState().setRunInfo({ runId: started.run_id, status: started.status || "running", progress: 0 });
      for (const node of graphStore.getState().nodes) {
        if (node.data.enabled !== false) graphStore.getState().setNodeStatus(node.id, "queued");
      }
    } catch (err) {
      jobsStore.getState().pushToast("error", `Repeat failed: ${err instanceof Error ? err.message : String(err)}`);
    } finally {
      setBusy(false);
    }
  };

  const handleSave = async () => {
    setBusy(true);
    try {
      const ir = graphStore.getState().toIr();
      const saved = currentSlug
        ? await updateGraphWorkflow(currentSlug, ir, ir.name)
        : await saveGraphWorkflow(ir, ir.name);
      graphStore.getState().setCurrentSlug(saved.slug, saved.name);
      await queryClient.invalidateQueries({ queryKey: ["graph", "workflows"] });
      jobsStore.getState().pushToast("success", `Saved workflow '${saved.name}' (${saved.slug})`);
    } catch (err) {
      jobsStore.getState().pushToast("error", `Save failed: ${err instanceof Error ? err.message : String(err)}`);
    } finally {
      setBusy(false);
    }
  };

  const handleSaveAsCopy = async () => {
    setBusy(true);
    try {
      const ir = { ...graphStore.getState().toIr(), name: `${currentName} copy` };
      const saved = await saveGraphWorkflow(ir, ir.name);
      graphStore.getState().setCurrentSlug(saved.slug, saved.name);
      await queryClient.invalidateQueries({ queryKey: ["graph", "workflows"] });
      jobsStore.getState().pushToast("success", `Saved copy '${saved.name}' (${saved.slug})`);
    } catch (err) {
      jobsStore.getState().pushToast("error", `Save copy failed: ${err instanceof Error ? err.message : String(err)}`);
    } finally {
      setBusy(false);
    }
  };

  const handleOpenWorkflow = async (slug: string) => {
    try {
      const saved = await loadGraphWorkflow(slug);
      graphStore.getState().setGraph(saved.graph, portsResolver, saved.slug);
      setValidation(null);
      setImportReport(null);
      window.setTimeout(() => void fitView({ padding: 0.2, duration: 250 }), 60);
    } catch (err) {
      jobsStore.getState().pushToast("error", `Open failed: ${err instanceof Error ? err.message : String(err)}`);
    }
  };

  const handleDeleteWorkflow = async (slug: string) => {
    try {
      await deleteGraphWorkflow(slug);
      if (graphStore.getState().currentSlug === slug) graphStore.getState().setCurrentSlug(null);
      await queryClient.invalidateQueries({ queryKey: ["graph", "workflows"] });
    } catch (err) {
      jobsStore.getState().pushToast("error", `Delete failed: ${err instanceof Error ? err.message : String(err)}`);
    }
  };

  const handleLoadTemplate = (template: GraphTemplateEntry) => {
    graphStore.getState().setGraph(template.graph, portsResolver, null);
    setValidation(null);
    setImportReport(null);
    window.setTimeout(() => void fitView({ padding: 0.2, duration: 250 }), 60);
  };

  const handleImportFile = async (file: File) => {
    try {
      const text = await file.text();
      const payload = JSON.parse(text) as unknown;
      const result = await importGraph(payload, file.name.replace(/\.json$/i, ""));
      graphStore.getState().setGraph(result.graph, portsResolver, null);
      setImportReport(result.report || { node_count: result.graph.nodes.length });
      setValidation(null);
      jobsStore.getState().pushToast("success", `Imported ${result.graph.nodes.length} node(s)`);
    } catch (err) {
      const report = err instanceof ApiError ? (err.report as GraphImportReport | undefined) : undefined;
      if (report) setImportReport({ ...report, validation_errors: report.validation_errors || [err instanceof Error ? err.message : String(err)] });
      jobsStore.getState().pushToast("error", `Import failed: ${err instanceof Error ? err.message : String(err)}`);
    }
  };

  const handleSaveBlock = async () => {
    const store = graphStore.getState();
    const selectedIds = new Set(store.nodes.filter((n) => n.selected).map((n) => n.id));
    if (!selectedIds.size && store.selectedNodeId) selectedIds.add(store.selectedNodeId);
    if (!selectedIds.size) {
      jobsStore.getState().pushToast("info", "Select at least one node first");
      return;
    }
    const subNodes = store.nodes.filter((n) => selectedIds.has(n.id));
    const subEdges = store.edges.filter((e) => selectedIds.has(e.source) && selectedIds.has(e.target));
    const ir = reactFlowToIr(subNodes, subEdges, { name: `Block (${subNodes.length})` });
    try {
      await saveGraphBlock(ir, ir.name);
      await queryClient.invalidateQueries({ queryKey: ["graph", "catalog"] });
      jobsStore.getState().pushToast("success", `Block '${ir.name}' saved`);
    } catch (err) {
      jobsStore.getState().pushToast("error", `Block save failed: ${err instanceof Error ? err.message : String(err)}`);
    }
  };

  const handleInsertBlock = (block: GraphBlockEntry) => {
    const idMap = new Map<string, string>();
    const raw = block.graph;
    raw.nodes.forEach((node, index) => idMap.set(node.id, `b_${index}_${newId("n")}`));
    const clonedIr: GraphIR = {
      ...raw,
      nodes: raw.nodes.map((node, index) => ({
        ...node,
        id: idMap.get(node.id)!,
        position: { x: Number(node.position?.x || 0) + 80 + index * 18, y: Number(node.position?.y || 0) + 80 + index * 18 },
      })),
      edges: raw.edges
        .filter((e) => idMap.has(e.source.node) && idMap.has(e.target.node))
        .map((edge) => ({
          id: newId("e"),
          source: { node: idMap.get(edge.source.node)!, port: edge.source.port },
          target: { node: idMap.get(edge.target.node)!, port: edge.target.port },
        })),
    };
    const rf = irToReactFlow(clonedIr, portsResolver);
    graphStore.getState().addNodes(rf.nodes, rf.edges);
  };

  const jumpToError = (message: string) => {
    const match = /node\s+['"]?([\w-]+)['"]?/i.exec(message);
    const allNodes = graphStore.getState().nodes;
    const found = match ? allNodes.find((n) => n.id === match[1] || message.includes(n.id)) : undefined;
    if (found) {
      graphStore.getState().setSelectedNode(found.id);
      void fitView({ nodes: [{ id: found.id }], duration: 300, maxZoom: 1.2 });
    }
  };

  const availableTypes = useMemo(() => {
    const query = search.trim().toLowerCase();
    return (catalog?.node_types || []).filter(
      (t) => t.available && (!query || t.title.toLowerCase().includes(query) || t.type.toLowerCase().includes(query)),
    );
  }, [catalog, search]);

  const runActive = Boolean(activeRunId) && !isRunTerminal(runStatus);

  return (
    <div className="wf-layout" data-testid="workflow-view">
      <aside className="wf-panel" aria-label="Node palette and library">
        <div className="wf-section-title">Add node</div>
        <input
          className="input"
          type="search"
          placeholder="Search node types…"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          data-testid="workflow-node-search"
        />
        <div className="wf-type-list">
          {availableTypes.map((info) => (
            <button
              key={info.type}
              type="button"
              className="wf-type-btn"
              data-node-type={info.type}
              onClick={() => graphStore.getState().addNodes([buildNodeFromType(info)])}
            >
              <span>{info.title}</span>
              <small>{info.type}</small>
            </button>
          ))}
          {catalogQuery.isLoading ? <p className="muted">Loading catalog…</p> : null}
          {catalogQuery.error ? <p className="error-text">Catalog failed: {String(catalogQuery.error)}</p> : null}
        </div>

        <div className="wf-section-title">Reusable blocks</div>
        <button type="button" className="btn btn-secondary btn-sm" onClick={() => void handleSaveBlock()}>
          Save selection as block
        </button>
        <div style={{ display: "flex", flexDirection: "column", gap: 4 }}>
          {(catalog?.blocks || []).map((block) => (
            <div className="wf-library-item" key={block.id}>
              <button type="button" className="btn btn-quiet btn-sm" onClick={() => handleInsertBlock(block)}>
                + {block.name}
              </button>
              <button
                type="button"
                className="btn btn-quiet btn-sm"
                title="Delete block"
                onClick={() => void deleteGraphBlock(block.id).then(() => queryClient.invalidateQueries({ queryKey: ["graph", "catalog"] }))}
              >
                ×
              </button>
            </div>
          ))}
        </div>

        <div className="wf-section-title">Templates</div>
        <div style={{ display: "flex", flexDirection: "column", gap: 4 }}>
          {(templatesQuery.data || []).map((template) => (
            <button
              key={template.id}
              type="button"
              className="btn btn-quiet btn-sm"
              style={{ textAlign: "left" }}
              data-template-id={template.id}
              onClick={() => handleLoadTemplate(template)}
            >
              {template.name}
            </button>
          ))}
        </div>

        <div className="wf-section-title">Saved workflows</div>
        <div style={{ display: "flex", flexDirection: "column", gap: 5 }}>
          {(workflowsQuery.data || []).map((item) => (
            <div className="wf-library-item" key={item.slug} data-workflow-slug={item.slug}>
              <button type="button" className="btn btn-quiet btn-sm" onClick={() => void handleOpenWorkflow(item.slug)}>
                {item.name}
              </button>
              <button type="button" className="btn btn-quiet btn-sm" onClick={() => void handleDeleteWorkflow(item.slug)}>
                ×
              </button>
            </div>
          ))}
          {!(workflowsQuery.data || []).length ? <span className="muted" style={{ fontSize: 11 }}>No saved workflows yet</span> : null}
        </div>
      </aside>

      <div className="wf-center">
        <div className="wf-toolbar">
          <input
            className="input wf-name-input"
            aria-label="Workflow name"
            value={currentName}
            onChange={(e) => graphStore.getState().setCurrentName(e.target.value)}
          />
          <button type="button" className="btn btn-primary btn-sm" data-testid="workflow-save" onClick={() => void handleSave()} disabled={busy}>
            Save
          </button>
          <button type="button" className="btn btn-secondary btn-sm" onClick={() => void handleSaveAsCopy()} disabled={busy}>
            Save copy
          </button>
          <button
            type="button"
            className="btn btn-quiet btn-sm"
            onClick={() => {
              graphStore.getState().setGraph(EMPTY_GRAPH, portsResolver, null);
              setValidation(null);
              setImportReport(null);
            }}
          >
            New
          </button>
          <span className="spacer" />
          <button type="button" className="btn btn-secondary btn-sm" data-testid="workflow-validate" onClick={() => void runValidate()}>
            Validate
          </button>
          <button
            type="button"
            className="btn btn-primary btn-sm"
            data-testid="workflow-run"
            onClick={() => void handleRun()}
            disabled={busy || runActive}
          >
            Run
          </button>
          <button type="button" className="btn btn-secondary btn-sm" data-testid="workflow-cancel" onClick={() => void handleCancel()} disabled={!runActive}>
            Cancel
          </button>
          <button type="button" className="btn btn-secondary btn-sm" data-testid="workflow-repeat" onClick={() => void handleRepeat()} disabled={!activeRunId || runActive || busy}>
            Repeat
          </button>
          <input
            ref={fileInputRef}
            type="file"
            accept=".json,application/json"
            style={{ display: "none" }}
            data-testid="workflow-import-input"
            onChange={(e) => {
              const file = e.target.files?.[0];
              if (file) void handleImportFile(file);
              e.target.value = "";
            }}
          />
          <button type="button" className="btn btn-quiet btn-sm" data-testid="workflow-import-btn" onClick={() => fileInputRef.current?.click()}>
            Import JSON
          </button>
          <button
            type="button"
            className="btn btn-quiet btn-sm"
            data-testid="workflow-export-studio"
            onClick={() => {
              if (currentSlug && !dirty) {
                window.open(graphExportUrl(currentSlug, "studio"), "_blank", "noopener");
              } else {
                downloadJsonFile(`${currentName.replace(/\s+/g, "-").toLowerCase() || "workflow"}.studio.json`, graphStore.getState().toIr());
              }
            }}
          >
            Export Studio
          </button>
          <button
            type="button"
            className="btn btn-quiet btn-sm"
            data-testid="workflow-export-comfy"
            onClick={() => {
              if (currentSlug) {
                window.open(graphExportUrl(currentSlug, "comfyui"), "_blank", "noopener");
                return;
              }
              jobsStore.getState().pushToast("info", "Save the workflow first to export ComfyUI format");
            }}
          >
            Export ComfyUI
          </button>
        </div>

        {validation ? (
          <div className="wf-report-box" data-testid="workflow-validation-report" data-ok={String(validation.ok)}>
            <strong>{validation.ok ? "Validation OK" : `Validation failed (${validation.errors.length})`}</strong>
            {validation.warnings.length ? <div className="muted">Warnings: {validation.warnings.length}</div> : null}
            {validation.errors.length ? (
              <ul>
                {validation.errors.map((message, i) => (
                  <li key={i}>
                    <button type="button" className="btn-link" style={{ color: "#ff8787", background: "none", border: 0, padding: 0, cursor: "pointer", textAlign: "left" }} onClick={() => jumpToError(message)}>
                      {message}
                    </button>
                  </li>
                ))}
              </ul>
            ) : null}
          </div>
        ) : null}

        {importReport ? (
          <div className="wf-report-box" data-testid="workflow-import-report">
            <strong>
              Import report: {importReport.node_count ?? nodes.length} node(s), {importReport.edge_count ?? edges.length} edge(s)
              {importReport.partial ? " (partial)" : ""}
              {importReport.migrated ? " (migrated legacy)" : ""}
              {importReport.lossless_preserved ? " · lossless preserved" : ""}
            </strong>
            {importReport.mapped_nodes?.length ? (
              <div className="muted">
                Mapped {importReport.mapped_nodes.length} ComfyUI node(s) to Studio IR
              </div>
            ) : null}
            {importReport.unsupported_nodes?.length ? (
              <ul>
                {importReport.unsupported_nodes.map((u, i) => (
                  <li key={i} data-testid="import-unsupported-item">
                    {u.class_type || u.type || "unknown"}: {u.reason || "unsupported"}
                  </li>
                ))}
              </ul>
            ) : (
              <div className="muted">No unsupported nodes skipped</div>
            )}
            {importReport.validation_errors?.length ? (
              <ul>
                {importReport.validation_errors.map((msg, i) => (
                  <li key={`ve-${i}`} className="error-text">{msg}</li>
                ))}
              </ul>
            ) : null}
          </div>
        ) : null}

        {unsupportedNodes.length > 0 ? (
          <div className="wf-report-box" data-testid="workflow-unsupported-panel">
            <strong>
              Preserved unsupported ComfyUI nodes: {unsupportedNodes.length}
              {unsupportedEdges.length > 0 ? ` (${unsupportedEdges.length} preserved link(s))` : ""}
            </strong>
            <ul>
              {unsupportedNodes.map((u) => (
                <li key={u.id} data-testid="workflow-unsupported-item" style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 8 }}>
                  <span>
                    <strong>{u.class_type}</strong>
                    {u.title && u.title !== u.class_type ? ` (${u.title})` : ""}: {u.reason || "preserved for lossless export"}
                  </span>
                  <button
                    type="button"
                    className="btn btn-quiet btn-sm"
                    title="Remove preserved unsupported node"
                    data-remove-unsupported={u.id}
                    onClick={() => graphStore.getState().removeUnsupportedNode(u.id)}
                  >
                    ×
                  </button>
                </li>
              ))}
            </ul>
          </div>
        ) : null}

        <div className="wf-canvas-wrap">
          <ReactFlow
            nodes={nodes}
            edges={edges}
            nodeTypes={workflowNodeTypes}
            onNodesChange={(changes) => graphStore.getState().applyNodesChanges(changes)}
            onEdgesChange={(changes) => graphStore.getState().applyEdgesChanges(changes)}
            onConnect={onConnect}
            isValidConnection={(conn) => isValidConnection(conn, graphStore.getState().nodes, graphStore.getState().edges)}
            onNodeClick={(_, node) => graphStore.getState().setSelectedNode(node.id)}
            onPaneClick={() => graphStore.getState().setSelectedNode(null)}
            fitView
            fitViewOptions={{ padding: 0.2, maxZoom: 1 }}
            minZoom={0.2}
            maxZoom={2.5}
            proOptions={{ hideAttribution: true }}
          >
            <Background />
            <MiniMap pannable zoomable />
            <Controls />
          </ReactFlow>
        </div>
      </div>

      <aside className="wf-panel" aria-label="Inspector and run status">
        <h3>Inspector</h3>
        <GraphInspector catalog={catalog} portsResolver={portsResolver} />

        <div className="wf-section-title">Run status</div>
        <div className="card" style={{ padding: 10 }} data-testid="graph-run-status" data-status={runStatus || "idle"} data-run-id={activeRunId || ""}>
          <div className="stat-row" style={{ justifyContent: "space-between" }}>
            <strong>{runStatus || "Idle"}</strong>
            {runPartial ? <span className="chip" data-testid="run-partial-badge">partial</span> : null}
            {activeRunId ? <span className="muted" style={{ fontSize: 11 }}>{Math.round(runProgress)}%</span> : null}
          </div>
          {runMessage ? <p className="muted" style={{ margin: "4px 0", fontSize: 12 }}>{runMessage}</p> : null}
          {runOutputs.length ? (
            <div className="wf-run-outputs" data-testid="graph-run-outputs">
              {runOutputs.map((path) => (
                <div key={path} className="wf-run-file" title={path}>{basename(path)}</div>
              ))}
            </div>
          ) : (
            <div className="muted" style={{ fontSize: 11 }}>No output files yet</div>
          )}
          {runErrors.length ? (
            <ul className="error-text" style={{ marginTop: 6, fontSize: 11 }}>
              {runErrors.map((e, i) => <li key={i}>{e}</li>)}
            </ul>
          ) : null}
        </div>
      </aside>
    </div>
  );
}

export function WorkflowView() {
  return (
    <ReactFlowProvider>
      <WorkflowWorkspace />
    </ReactFlowProvider>
  );
}

export default WorkflowView;
