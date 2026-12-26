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
import { defaultPostprocessParams } from "./postprocessParams";
import { applyRunSnapshot, isRunTerminal, useRunStream } from "./useRunStream";
import { useWorkflowUiStore } from "./workflowUiStore";
import {
  EMPTY_GRAPH,
  defaultModelForType,
  downloadJsonFile,
  newId,
} from "./workflowUtils";
import { WorkflowSidebar } from "./WorkflowSidebar";
import { WorkflowToolbar } from "./WorkflowToolbar";
import {
  ImportReportBox,
  RunStatusCard,
  UnsupportedNodesPanel,
  ValidationReportBox,
} from "./WorkflowReports";

const EMPTY_UNSUPPORTED_NODES: NonNullable<GraphIR["unsupported"]>["nodes"] = [];
const EMPTY_UNSUPPORTED_EDGES: NonNullable<GraphIR["unsupported"]>["edges"] = [];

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
  const runStatus = useGraphStore((s) => s.runStatus || "");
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
      if (info.type === "postprocess") Object.assign(params, defaultPostprocessParams(catalog?.processors));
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

  const onConnect = useCallback((connection: Connection) => {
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
  }, []);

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
      <WorkflowSidebar
        search={search}
        onSearchChange={setSearch}
        availableTypes={availableTypes}
        catalogLoading={catalogQuery.isLoading}
        catalogError={catalogQuery.error}
        blocks={catalog?.blocks || []}
        templates={templatesQuery.data || []}
        workflows={workflowsQuery.data || []}
        onAddNode={(info) => graphStore.getState().addNodes([buildNodeFromType(info)])}
        onSaveBlock={() => void handleSaveBlock()}
        onInsertBlock={handleInsertBlock}
        onDeleteBlock={(blockId) => void deleteGraphBlock(blockId).then(() => queryClient.invalidateQueries({ queryKey: ["graph", "catalog"] }))}
        onLoadTemplate={handleLoadTemplate}
        onOpenWorkflow={(slug) => void handleOpenWorkflow(slug)}
        onDeleteWorkflow={(slug) => void handleDeleteWorkflow(slug)}
      />

      <div className="wf-center">
        <WorkflowToolbar
          currentName={currentName}
          currentSlug={currentSlug}
          dirty={dirty}
          busy={busy}
          runActive={runActive}
          activeRunId={activeRunId}
          fileInputRef={fileInputRef}
          onNameChange={(name) => graphStore.getState().setCurrentName(name)}
          onSave={() => void handleSave()}
          onSaveAsCopy={() => void handleSaveAsCopy()}
          onNew={() => {
            graphStore.getState().setGraph(EMPTY_GRAPH, portsResolver, null);
            setValidation(null);
            setImportReport(null);
          }}
          onValidate={() => void runValidate()}
          onRun={() => void handleRun()}
          onCancel={() => void handleCancel()}
          onRepeat={() => void handleRepeat()}
          onImportFile={(file) => void handleImportFile(file)}
          onExportStudio={() => {
            if (currentSlug && !dirty) {
              window.open(graphExportUrl(currentSlug, "studio"), "_blank", "noopener");
            } else {
              downloadJsonFile(`${currentName.replace(/\s+/g, "-").toLowerCase() || "workflow"}.studio.json`, graphStore.getState().toIr());
            }
          }}
          onExportComfy={() => {
            if (currentSlug) {
              window.open(graphExportUrl(currentSlug, "comfyui"), "_blank", "noopener");
              return;
            }
            jobsStore.getState().pushToast("info", "Save the workflow first to export ComfyUI format");
          }}
        />

        <ValidationReportBox validation={validation} onJumpToError={jumpToError} />
        <ImportReportBox report={importReport} nodeCount={nodes.length} edgeCount={edges.length} />
        <UnsupportedNodesPanel
          nodes={unsupportedNodes}
          edgeCount={unsupportedEdges.length}
          onRemove={(id) => graphStore.getState().removeUnsupportedNode(id)}
        />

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
        <RunStatusCard
          activeRunId={activeRunId}
          runStatus={runStatus}
          runProgress={runProgress}
          runMessage={runMessage}
          runOutputs={runOutputs}
          runErrors={runErrors}
          runPartial={runPartial}
        />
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
