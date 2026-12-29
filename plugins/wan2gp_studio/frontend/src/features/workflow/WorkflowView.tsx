import { lazy, Suspense, useCallback, useEffect, useMemo, useRef, useState } from "react";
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
  deleteGraphBlock,
  deleteGraphWorkflow,
  getGraphCatalog,
  getGraphRun,
  graphExportUrl,
  importGraph,
  listGraphTemplates,
  listGraphWorkflows,
  loadGraphWorkflow,
  renameGraphBlock,
  saveGraphBlock,
  saveGraphWorkflow,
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
import { ConfirmDialog, ModalDialog } from "../../components/ModalDialog";
import { FirstRunHint } from "../../components/FirstRunHint";
import { formatApiError } from "../../utils/format";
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
import { applyRunSnapshot, useRunStream } from "./useRunStream";
import { useWorkflowRuns } from "./useWorkflowRuns";
import { useWorkflowUiStore } from "./workflowUiStore";
import {
  EMPTY_GRAPH,
  defaultModelForType,
  downloadJsonFile,
  newId,
} from "./workflowUtils";
import { WorkflowSidebar } from "./WorkflowSidebar";
import { WorkflowToolbar } from "./WorkflowToolbar";
import { WorkflowNodeMenu, type WorkflowNodeMenuState } from "./WorkflowNodeMenu";
const WorkflowTemplatePicker = lazy(() =>
  import("./WorkflowTemplatePicker").then((m) => ({ default: m.WorkflowTemplatePicker })),
);
const WorkflowEmptyState = lazy(() =>
  import("./WorkflowTemplatePicker").then((m) => ({ default: m.WorkflowEmptyState })),
);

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
  const portsResolverRef = useRef(portsResolver);
  portsResolverRef.current = portsResolver;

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
  const reuseCached = useGraphStore((s) => s.reuseCached);
  const setReuseCached = useGraphStore((s) => s.setReuseCached);

  const [search, setSearch] = useState("");
  const [validation, setValidation] = useState<GraphValidationResult | null>(null);
  const [importReport, setImportReport] = useState<GraphImportReport | null>(null);
  const [saving, setSaving] = useState(false);
  const [nodeMenu, setNodeMenu] = useState<WorkflowNodeMenuState | null>(null);
  const closeNodeMenu = useCallback(() => setNodeMenu(null), []);
  const [templatesOpen, setTemplatesOpen] = useState(false);
  const closeTemplates = useCallback(() => setTemplatesOpen(false), []);
  const [pendingDiscard, setPendingDiscard] = useState<{ run: () => void; cancel?: () => void } | null>(null);
  const [dangerConfirm, setDangerConfirm] = useState<{
    title: string;
    description: string;
    confirmLabel: string;
    run: () => void;
  } | null>(null);
  const [blockDialog, setBlockDialog] = useState<
    | { mode: "save"; name: string }
    | { mode: "rename"; id: string; originalName: string; name: string }
    | null
  >(null);

  const confirmDiscard = useCallback((run: () => void, cancel?: () => void) => {
    if (!graphStore.getState().dirty) {
      run();
      return;
    }
    setPendingDiscard({ run, cancel });
  }, []);

  const { busy, runActive, retryable, run, cancel, repeat, retry } = useWorkflowRuns({ onValidated: setValidation });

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
  const sideCollapsed = useWorkflowUiStore((s) => s.sideCollapsed);
  const panelCollapsed = useWorkflowUiStore((s) => s.panelCollapsed);
  const toggleSide = useWorkflowUiStore((s) => s.toggleSide);
  const togglePanel = useWorkflowUiStore((s) => s.togglePanel);

  useEffect(() => {
    if (!pendingGraph) return;
    const load = () => {
      const graph = pendingGraph as unknown as GraphIR;
      graphStore.getState().setGraph(graph, portsResolver, null);
      clearPendingLoad();
      if (pendingRunId) {
        void getGraphRun(pendingRunId)
          .then((snapshot) => {
            graphStore.getState().setRunInfo({ runId: pendingRunId });
            applyRunSnapshot(snapshot);
          })
          .catch((err) => jobsStore.getState().pushToast("error", `Could not load run ${pendingRunId}: ${formatApiError(err)}`));
      }
    };
    confirmDiscard(load, clearPendingLoad);
  }, [pendingGraph, pendingRunId, portsResolver, clearPendingLoad, confirmDiscard]);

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
      jobsStore.getState().pushToast("error", formatApiError(err, "Could not validate the workflow."));
      return null;
    }
  };

  const handleSave = async () => {
    setSaving(true);
    try {
      const ir = graphStore.getState().toIr();
      const saved = currentSlug
        ? await updateGraphWorkflow(currentSlug, ir, ir.name)
        : await saveGraphWorkflow(ir, ir.name);
      graphStore.getState().setCurrentSlug(saved.slug, saved.name);
      await queryClient.invalidateQueries({ queryKey: ["graph", "workflows"] });
      jobsStore.getState().pushToast("success", `Saved workflow "${saved.name}"`);
    } catch (err) {
      jobsStore.getState().pushToast("error", formatApiError(err, "Could not save the workflow."));
    } finally {
      setSaving(false);
    }
  };

  const handleSaveAsCopy = async () => {
    setSaving(true);
    try {
      const ir = { ...graphStore.getState().toIr(), name: `${currentName} copy` };
      const saved = await saveGraphWorkflow(ir, ir.name);
      graphStore.getState().setCurrentSlug(saved.slug, saved.name);
      await queryClient.invalidateQueries({ queryKey: ["graph", "workflows"] });
      jobsStore.getState().pushToast("success", `Saved copy "${saved.name}"`);
    } catch (err) {
      jobsStore.getState().pushToast("error", formatApiError(err, "Could not save the copy."));
    } finally {
      setSaving(false);
    }
  };

  const handleOpenWorkflow = async (slug: string) => {
    try {
      const saved = await loadGraphWorkflow(slug);
      confirmDiscard(() => {
        graphStore.getState().setGraph(saved.graph, portsResolverRef.current, saved.slug);
        setValidation(null);
        setImportReport(null);
        window.setTimeout(() => void fitView({ padding: 0.2, duration: 250 }), 60);
      });
    } catch (err) {
      jobsStore.getState().pushToast("error", formatApiError(err, "Could not open the workflow."));
    }
  };

  const handleDeleteWorkflow = (slug: string) => {
    const item = (workflowsQuery.data || []).find((w) => w.slug === slug);
    setDangerConfirm({
      title: "Delete this workflow?",
      description: `Remove "${item?.name || slug}" from saved workflows? This cannot be undone.`,
      confirmLabel: "Delete workflow",
      run: () => {
        void (async () => {
          try {
            await deleteGraphWorkflow(slug);
            if (graphStore.getState().currentSlug === slug) {
              graphStore.getState().setCurrentSlug(null);
              graphStore.getState().setDirty(true);
            }
            await queryClient.invalidateQueries({ queryKey: ["graph", "workflows"] });
            jobsStore.getState().pushToast("success", `Deleted workflow "${item?.name || slug}"`);
          } catch (err) {
            jobsStore.getState().pushToast("error", formatApiError(err, "Could not delete the workflow."));
          }
        })();
      },
    });
  };

  const handleLoadTemplate = (template: GraphTemplateEntry) => {
    confirmDiscard(() => {
      setTemplatesOpen(false);
      graphStore.getState().setGraph(template.graph, portsResolver, null);
      setValidation(null);
      setImportReport(null);
      window.setTimeout(() => void fitView({ padding: 0.2, duration: 250 }), 60);
    });
  };

  const handleImportFile = async (file: File) => {
    try {
      const text = await file.text();
      const payload = JSON.parse(text) as unknown;
      const result = await importGraph(payload, file.name.replace(/\.json$/i, ""));
      confirmDiscard(() => {
        graphStore.getState().setGraph(result.graph, portsResolverRef.current, null);
        setImportReport(result.report || { node_count: result.graph.nodes.length });
        setValidation(null);
        jobsStore.getState().pushToast(
          "success",
          `Imported ${result.graph.nodes.length} ${result.graph.nodes.length === 1 ? "node" : "nodes"}`,
        );
      });
    } catch (err) {
      const report = err instanceof ApiError ? (err.report as GraphImportReport | undefined) : undefined;
      if (report) setImportReport({ ...report, validation_errors: report.validation_errors || [formatApiError(err)] });
      jobsStore.getState().pushToast("error", formatApiError(err, "Could not import the workflow."));
    }
  };

  const handleSaveBlock = () => {
    const store = graphStore.getState();
    const selectedIds = new Set(store.nodes.filter((n) => n.selected).map((n) => n.id));
    if (!selectedIds.size && store.selectedNodeId) selectedIds.add(store.selectedNodeId);
    if (!selectedIds.size) {
      jobsStore.getState().pushToast("info", "Select at least one node on the canvas first.");
      return;
    }
    setBlockDialog({ mode: "save", name: `Block (${selectedIds.size})` });
  };

  const performSaveBlock = async (rawName: string) => {
    const name = rawName.trim() || "Reusable block";
    const store = graphStore.getState();
    const selectedIds = new Set(store.nodes.filter((n) => n.selected).map((n) => n.id));
    if (!selectedIds.size && store.selectedNodeId) selectedIds.add(store.selectedNodeId);
    const subNodes = store.nodes.filter((n) => selectedIds.has(n.id));
    const subEdges = store.edges.filter((e) => selectedIds.has(e.source) && selectedIds.has(e.target));
    const ir = reactFlowToIr(subNodes, subEdges, { name });
    try {
      await saveGraphBlock(ir, name);
      await queryClient.invalidateQueries({ queryKey: ["graph", "catalog"] });
      jobsStore.getState().pushToast("success", `Saved reusable block "${name}"`);
    } catch (err) {
      jobsStore.getState().pushToast("error", formatApiError(err, "Could not save the reusable block."));
    }
  };

  const performRenameBlock = async (blockId: string, originalName: string, rawName: string) => {
    const name = rawName.trim();
    if (!name || name === originalName) return;
    try {
      await renameGraphBlock(blockId, name);
      await queryClient.invalidateQueries({ queryKey: ["graph", "catalog"] });
      jobsStore.getState().pushToast("success", `Renamed block to "${name}"`);
    } catch (err) {
      jobsStore.getState().pushToast("error", formatApiError(err, "Could not rename the reusable block."));
    }
  };

  const handleInsertBlock = (block: GraphBlockEntry) => {
    if (block.kind === "macro" && block.interface) {
      const macroIr: GraphIR = {
        schema: "wan2gp-studio-graph",
        version: 1,
        name: block.name,
        nodes: [{
          id: newId("macro"),
          type: "subgraph",
          title: block.name,
          enabled: true,
          position: { x: 120, y: 120 },
          params: { subgraph: { interface: block.interface, graph: block.graph } },
        }],
        edges: [],
      };
      const rf = irToReactFlow(macroIr, portsResolver);
      graphStore.getState().addNodes(rf.nodes, rf.edges);
      return;
    }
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

  const menuNodeName = nodeMenu
    ? String(nodes.find((n) => n.id === nodeMenu.nodeId)?.data.title || nodeMenu.nodeId)
    : "";

  useEffect(() => {
    if (!dirty) return;
    const onBeforeUnload = (event: BeforeUnloadEvent) => {
      event.preventDefault();
    };
    window.addEventListener("beforeunload", onBeforeUnload);
    return () => window.removeEventListener("beforeunload", onBeforeUnload);
  }, [dirty]);

  useEffect(() => {
    const onKeyDown = (event: KeyboardEvent) => {
      const target = event.target as HTMLElement | null;
      const editing = Boolean(
        target && (target.tagName === "INPUT" || target.tagName === "TEXTAREA" || target.tagName === "SELECT" || target.isContentEditable),
      );
      const mod = event.ctrlKey || event.metaKey;
      if (mod && event.key.toLowerCase() === "s") {
        event.preventDefault();
        if (!busy && !saving) void handleSave();
        return;
      }
      if (mod && event.key === "Enter") {
        event.preventDefault();
        if (!runActive && !busy && graphStore.getState().nodes.length) void run();
        return;
      }
      if (!mod && !event.altKey && (event.key === "Delete" || event.key === "Backspace") && !editing) {
        if (document.querySelector("dialog[open]")) return;
        const state = graphStore.getState();
        if (!state.selectedNodeId) return;
        const selected = state.nodes.find((n) => n.id === state.selectedNodeId);
        if (!selected) return;
        event.preventDefault();
        setDangerConfirm({
          title: "Delete this node?",
          description: `Remove "${selected.data.title}" and its connections from the workflow?`,
          confirmLabel: "Delete node",
          run: () => state.removeSelectedNodes([selected.id]),
        });
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  });

  const layoutClass = `wf-layout${sideCollapsed ? " wf-side-collapsed" : ""}${panelCollapsed ? " wf-panel-collapsed" : ""}`;

  return (
    <div className={layoutClass} data-testid="workflow-view">
      {!sideCollapsed ? (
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
        onSaveBlock={handleSaveBlock}
        onInsertBlock={handleInsertBlock}
        onRenameBlock={(block) => setBlockDialog({ mode: "rename", id: block.id, originalName: block.name, name: block.name })}
        onDeleteBlock={(blockId) => {
          const block = (catalog?.blocks || []).find((b) => b.id === blockId);
          setDangerConfirm({
            title: "Delete this reusable block?",
            description: `Remove reusable block "${block?.name || blockId}"? Nodes already placed on the canvas stay where they are.`,
            confirmLabel: "Delete block",
            run: () => {
              void deleteGraphBlock(blockId)
                .then(() => queryClient.invalidateQueries({ queryKey: ["graph", "catalog"] }))
                .catch((err) => jobsStore.getState().pushToast("error", formatApiError(err, "Could not delete the reusable block.")));
            },
          });
        }}
        onLoadTemplate={handleLoadTemplate}
        onOpenTemplates={() => setTemplatesOpen(true)}
        onOpenWorkflow={(slug) => void handleOpenWorkflow(slug)}
        onDeleteWorkflow={(slug) => void handleDeleteWorkflow(slug)}
      />
      ) : null}

      <div className="wf-center">
        <WorkflowToolbar
          currentName={currentName}
          currentSlug={currentSlug}
          dirty={dirty}
          busy={busy || saving}
          hasNodes={nodes.length > 0}
          runActive={runActive}
          activeRunId={activeRunId}
          retryable={retryable}
          reuseCached={reuseCached}
          fileInputRef={fileInputRef}
          onNameChange={(name) => graphStore.getState().setCurrentName(name)}
          onSave={() => void handleSave()}
          onSaveAsCopy={() => void handleSaveAsCopy()}
          onNew={() => {
            confirmDiscard(() => {
              graphStore.getState().setGraph(EMPTY_GRAPH, portsResolver, null);
              setValidation(null);
              setImportReport(null);
            });
          }}
          onOpenTemplates={() => setTemplatesOpen(true)}
          onCollapseToMacro={() => {
            const id = graphStore.getState().collapseSelectedToMacro();
            if (id) {
              jobsStore.getState().pushToast("success", "Collapsed selection into a macro node");
            } else {
              jobsStore.getState().pushToast("info", "Select nodes on the canvas to collapse them into a macro");
            }
          }}
          onValidate={() => void runValidate()}
          onRun={() => void run()}
          onCancel={() => void cancel()}
          onRepeat={() => void repeat()}
          onRetry={() => void retry()}
          onReuseCachedChange={setReuseCached}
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

        <FirstRunHint id="workflow" title="First time in Workflow?">
          Add nodes from the sidebar or start from a template, connect outputs to inputs, then press Run. Ctrl+S saves
          and Ctrl+Enter runs; Help &amp; shortcuts explains drafts and undo.
        </FirstRunHint>

        <ValidationReportBox validation={validation} empty={nodes.length === 0} onJumpToError={jumpToError} />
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
            onNodeContextMenu={(event, node) => {
              event.preventDefault();
              setNodeMenu({ nodeId: node.id, x: event.clientX, y: event.clientY });
            }}
            onPaneClick={() => {
              graphStore.getState().setSelectedNode(null);
              setNodeMenu(null);
            }}
            onPaneContextMenu={() => setNodeMenu(null)}
            fitView
            fitViewOptions={{ padding: 0.2, maxZoom: 1 }}
            minZoom={0.2}
            maxZoom={2.5}
            proOptions={{ hideAttribution: true }}
          >
            <Background />
            {nodes.length > 0 && (
              <MiniMap
                pannable
                zoomable
                bgColor="#10131b"
                maskColor="rgba(8, 11, 17, 0.78)"
                nodeColor="#38455c"
                nodeStrokeColor="#5b8cff"
                nodeStrokeWidth={1}
                nodeBorderRadius={4}
              />
            )}
            <Controls />
          </ReactFlow>
          {!nodes.length ? (
            <Suspense fallback={null}>
              <WorkflowEmptyState
                onOpen={() => setTemplatesOpen(true)}
                onAddNode={() => {
                  if (sideCollapsed) toggleSide();
                  window.requestAnimationFrame(() => document.querySelector<HTMLInputElement>('[data-testid="workflow-node-search"]')?.focus());
                }}
              />
            </Suspense>
          ) : null}
          <button
            type="button"
            className="wf-rail-toggle wf-rail-left"
            title={sideCollapsed ? "Show node palette" : "Hide node palette"}
            aria-label={sideCollapsed ? "Show node palette" : "Hide node palette"}
            onClick={toggleSide}
          >
            {sideCollapsed ? "»" : "«"}
          </button>
          <button
            type="button"
            className="wf-rail-toggle wf-rail-right"
            title={panelCollapsed ? "Show inspector" : "Hide inspector"}
            aria-label={panelCollapsed ? "Show inspector" : "Hide inspector"}
            onClick={togglePanel}
          >
            {panelCollapsed ? "«" : "»"}
          </button>
          <WorkflowNodeMenu
            menu={nodeMenu}
            nodeName={menuNodeName}
            runActive={runActive}
            isMacro={nodeMenu ? nodes.find((n) => n.id === nodeMenu.nodeId)?.data.nodeType === "subgraph" : false}
            onClose={closeNodeMenu}
            onRunUpTo={(nodeId) => void run(nodeId)}
            onExplodeMacro={(nodeId) => {
              if (graphStore.getState().explodeMacro(nodeId, portsResolver)) {
                jobsStore.getState().pushToast("info", "Expanded macro back into inner nodes");
              }
            }}
          />
        </div>
      </div>

      {templatesOpen ? (
        <Suspense fallback={null}>
          <WorkflowTemplatePicker
            templates={templatesQuery.data || []}
            models={catalog?.models || []}
            replacesCanvas={nodes.length > 0}
            onClose={closeTemplates}
            onPick={handleLoadTemplate}
          />
        </Suspense>
      ) : null}

      {pendingDiscard ? (
        <ConfirmDialog
          title="Discard unsaved changes?"
          description="The workflow on the canvas has changes that were not saved yet. Loading another workflow or template replaces them."
          confirmLabel="Discard and continue"
          cancelLabel="Keep editing"
          danger
          onConfirm={() => {
            const action = pendingDiscard;
            setPendingDiscard(null);
            action.run();
          }}
          onCancel={() => {
            const action = pendingDiscard;
            setPendingDiscard(null);
            action.cancel?.();
          }}
        />
      ) : null}

      {dangerConfirm ? (
        <ConfirmDialog
          title={dangerConfirm.title}
          description={dangerConfirm.description}
          confirmLabel={dangerConfirm.confirmLabel}
          cancelLabel="Cancel"
          danger
          onConfirm={() => {
            const action = dangerConfirm;
            setDangerConfirm(null);
            action.run();
          }}
          onCancel={() => setDangerConfirm(null)}
        />
      ) : null}

      {blockDialog ? (
        <ModalDialog
          className="lightbox-backdrop wf-dialog-backdrop"
          ariaLabel={blockDialog.mode === "save" ? "Save as reusable block" : "Rename reusable block"}
          onClose={() => setBlockDialog(null)}
        >
          <div className="card wf-dialog" data-testid="workflow-block-dialog">
            <h3>{blockDialog.mode === "save" ? "Save as reusable block" : "Rename reusable block"}</h3>
            <label className="field-label" htmlFor="wf-block-name">Block name</label>
            <input
              id="wf-block-name"
              className="input"
              data-autofocus
              value={blockDialog.name}
              onChange={(event) => {
                const name = event.target.value;
                setBlockDialog((prev) => (prev ? { ...prev, name } : prev));
              }}
              onKeyDown={(event) => {
                if (event.key === "Enter") {
                  event.preventDefault();
                  const dialog = blockDialog;
                  setBlockDialog(null);
                  if (dialog.mode === "save") void performSaveBlock(dialog.name);
                  else void performRenameBlock(dialog.id, dialog.originalName, dialog.name);
                }
              }}
            />
            <p className="muted">
              {blockDialog.mode === "save"
                ? "Give the selection a clear name so you can find it in Reusable blocks."
                : "Update the name shown under Reusable blocks."}
            </p>
            <div className="btn-row" style={{ justifyContent: "flex-end" }}>
              <button type="button" className="btn btn-quiet" onClick={() => setBlockDialog(null)}>Cancel</button>
              <button
                type="button"
                className="btn btn-primary"
                data-testid={blockDialog.mode === "save" ? "workflow-block-save" : "workflow-block-rename"}
                disabled={!blockDialog.name.trim()}
                onClick={() => {
                  const dialog = blockDialog;
                  setBlockDialog(null);
                  if (dialog.mode === "save") void performSaveBlock(dialog.name);
                  else void performRenameBlock(dialog.id, dialog.originalName, dialog.name);
                }}
              >
                {blockDialog.mode === "save" ? "Save block" : "Rename block"}
              </button>
            </div>
          </div>
        </ModalDialog>
      ) : null}

      {!panelCollapsed ? (
      <aside className="wf-panel" aria-label="Inspector and run status">
        <h3>Inspector</h3>
        <GraphInspector
          catalog={catalog}
          portsResolver={portsResolver}
          onRunUpTo={(nodeId) => void run(nodeId)}
          runActive={runActive || busy}
        />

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
      ) : null}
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
