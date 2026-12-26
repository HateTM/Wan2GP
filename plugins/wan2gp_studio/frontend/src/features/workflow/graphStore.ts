import { createStore } from "zustand/vanilla";
import { useStore } from "zustand";
import type { Edge, NodeChange, EdgeChange } from "@xyflow/react";
import { applyEdgeChanges, applyNodeChanges } from "@xyflow/react";
import type { GraphIR, GraphIRPort } from "../../api/graphs";
import { irToReactFlow, reactFlowToIr, type PortsResolver, type StudioFlowNode } from "./reactFlowAdapter";
import { loadReuseCached, saveReuseCached } from "./workflowCache";
import { collapseFlowSelection, explodeFlowMacro, flowNodePorts } from "./subgraph";

export interface GraphEditorShape {
  nodes: StudioFlowNode[];
  edges: Edge[];
  baseGraph: GraphIR;
  selectedNodeId: string | null;
  currentSlug: string | null;
  currentName: string;
  dirty: boolean;
  activeRunId: string | null;
  runStatus: string | null;
  runProgress: number;
  runMessage: string;
  runOutputs: string[];
  runErrors: string[];
  runPartial: boolean;
  /** "Reuse cached outputs": unchanged nodes take the output of an earlier run instead of running. */
  reuseCached: boolean;

  setGraph: (graph: GraphIR, portsResolver?: PortsResolver, slug?: string | null) => void;
  setNodes: (nodes: StudioFlowNode[]) => void;
  applyNodesChanges: (changes: NodeChange<StudioFlowNode>[]) => void;
  applyEdgesChanges: (changes: EdgeChange[]) => void;
  addEdge: (edge: Edge) => void;
  removeEdgesByTargetPort: (nodeId: string, port: string) => void;
  addNodes: (nodes: StudioFlowNode[], edges?: Edge[]) => void;
  removeSelectedNodes: (ids: string[]) => void;
  collapseSelectedToMacro: (title?: string) => string | null;
  explodeMacro: (nodeId: string, portsResolver: PortsResolver) => boolean;
  updateNodeParams: (nodeId: string, params: Record<string, unknown>) => void;
  updateNodePorts: (nodeId: string, ports: GraphEditorShape["nodes"][number]["data"]["ports"]) => string[];
  syncNodePorts: (portsResolver: PortsResolver) => void;
  removeUnsupportedNode: (unsupportedId: string) => void;
  setSelectedNode: (nodeId: string | null) => void;
  setCurrentSlug: (slug: string | null, name?: string) => void;
  setCurrentName: (name: string) => void;
  setDirty: (dirty: boolean) => void;
  setNodeStatus: (nodeId: string, status: string, progress?: number, fileName?: string) => void;
  setNodeCached: (nodeId: string, cached: boolean) => void;
  setCachedNodes: (cachedIds: ReadonlySet<string>) => void;
  setRunInfo: (info: { runId?: string | null; status?: string | null; progress?: number; message?: string; outputs?: string[]; errors?: string[]; partial?: boolean }) => void;
  resetRun: () => void;
  setReuseCached: (reuseCached: boolean) => void;
  toIr: () => GraphIR;
}

const EMPTY_IR: GraphIR = {
  schema: "wan2gp-studio-graph",
  version: 1,
  name: "Untitled workflow",
  nodes: [],
  edges: [],
};

export function createGraphStore() {
  return createStore<GraphEditorShape>((set, get) => ({
    nodes: [],
    edges: [],
    baseGraph: EMPTY_IR,
    selectedNodeId: null,
    currentSlug: null,
    currentName: "Untitled workflow",
    dirty: false,
    activeRunId: null,
    runStatus: null,
    runProgress: 0,
    runMessage: "",
    runOutputs: [],
    runErrors: [],
    runPartial: false,
    reuseCached: loadReuseCached(),

    setGraph: (graph, portsResolver, slug = null) => {
      const { nodes, edges } = irToReactFlow(graph, portsResolver);
      set({
        nodes,
        edges,
        baseGraph: { ...graph, id: graph.id || undefined, graph_settings: graph.graph_settings || {} },
        currentSlug: slug,
        currentName: graph.name || "Workflow",
        selectedNodeId: null,
        dirty: false,
        activeRunId: null,
        runStatus: null,
        runProgress: 0,
        runMessage: "",
        runOutputs: [],
        runErrors: [],
        runPartial: false,
      });
    },

    setNodes: (nodes) => set({ nodes, dirty: true }),

    applyNodesChanges: (changes) => {
      if (!changes.length) return;
      // Selection and dimension-only measurements do not change the graph document.
      const marksDirty = changes.some((c) => c.type !== "select" && c.type !== "dimensions");
      set((s) => {
        const nextNodes = applyNodeChanges(changes, s.nodes);
        return marksDirty ? { nodes: nextNodes, dirty: true } : { nodes: nextNodes };
      });
    },

    applyEdgesChanges: (changes) => {
      if (!changes.length) return;
      const marksDirty = changes.some((c) => c.type !== "select");
      set((s) => {
        const nextEdges = applyEdgeChanges(changes, s.edges);
        return marksDirty ? { edges: nextEdges, dirty: true } : { edges: nextEdges };
      });
    },

    addEdge: (edge) => {
      set((s) => {
        const exists = s.edges.some((e) => e.id === edge.id);
        return exists ? s : { edges: [...s.edges, edge], dirty: true };
      });
    },

    removeEdgesByTargetPort: (nodeId, port) => {
      set((s) => {
        const next = s.edges.filter((e) => !(e.target === nodeId && (e.targetHandle || "") === port));
        return next.length === s.edges.length ? s : { edges: next, dirty: true };
      });
    },

    addNodes: (newNodes, newEdges = []) => {
      if (!newNodes.length && !newEdges.length) return;
      set((s) => ({ nodes: [...s.nodes, ...newNodes], edges: [...s.edges, ...newEdges], dirty: true }));
    },

    removeSelectedNodes: (ids) => {
      if (!ids.length) return;
      const drop = new Set(ids);
      set((s) => ({
        nodes: s.nodes.filter((n) => !drop.has(n.id)),
        edges: s.edges.filter((e) => !drop.has(e.source) && !drop.has(e.target)),
        selectedNodeId: s.selectedNodeId && drop.has(s.selectedNodeId) ? null : s.selectedNodeId,
        dirty: true,
      }));
    },

    collapseSelectedToMacro: (title) => {
      const s = get();
      const selectedIds = new Set(s.nodes.filter((n) => n.selected).map((n) => n.id));
      if (!selectedIds.size && s.selectedNodeId) selectedIds.add(s.selectedNodeId);
      const result = collapseFlowSelection(s.nodes, s.edges, selectedIds, { title });
      if (!result) return null;
      set({
        nodes: result.nodes.map((n) => ({ ...n, selected: n.id === result.macroId })),
        edges: result.edges,
        selectedNodeId: result.macroId,
        dirty: true,
      });
      return result.macroId;
    },

    explodeMacro: (nodeId, portsResolver) => {
      const s = get();
      const result = explodeFlowMacro(s.nodes, s.edges, nodeId, portsResolver);
      if (!result) return false;
      set({ nodes: result.nodes, edges: result.edges, selectedNodeId: null, dirty: true });
      return true;
    },

    updateNodeParams: (nodeId, params) => {
      set((s) => ({
        nodes: s.nodes.map((n) => (n.id === nodeId ? { ...n, data: { ...n.data, params } } : n)),
        dirty: true,
      }));
    },

    updateNodePorts: (nodeId, ports) => {
      const removedPorts: string[] = [];
      set((s) => {
        const nextNodes = s.nodes.map((n) => (n.id === nodeId ? { ...n, data: { ...n.data, ports } } : n));
        if (!Object.keys(ports || {}).length) {
          return { nodes: nextNodes };
        }
        const nextEdges = s.edges.filter((e) => {
          if (e.target === nodeId && e.targetHandle && !(e.targetHandle in ports)) {
            removedPorts.push(e.targetHandle);
            return false;
          }
          if (e.source === nodeId && e.sourceHandle && !(e.sourceHandle in ports)) {
            removedPorts.push(e.sourceHandle);
            return false;
          }
          return true;
        });
        if (nextEdges.length !== s.edges.length) {
          return { nodes: nextNodes, edges: nextEdges, dirty: true };
        }
        return { nodes: nextNodes };
      });
      return Array.from(new Set(removedPorts));
    },

    syncNodePorts: (portsResolver) => {
      set((s) => {
        if (!s.nodes.length) return s;
        let nodesChanged = false;
        const updatedPortsByNode = new Map<string, Record<string, GraphIRPort>>();
        const nextNodes = s.nodes.map((n) => {
          if (n.data.nodeType === "deferred") return n;
          const resolved = flowNodePorts(n, portsResolver);
          if (!Object.keys(resolved).length && n.data.nodeType !== "subgraph") return n;
          updatedPortsByNode.set(n.id, resolved);
          if (JSON.stringify(n.data.ports || {}) === JSON.stringify(resolved)) return n;
          nodesChanged = true;
          return { ...n, data: { ...n.data, ports: resolved } };
        });
        if (!nodesChanged) return s;
        const nextEdges = s.edges.filter((e) => {
          if (e.targetHandle) {
            const tPorts = updatedPortsByNode.get(e.target);
            if (tPorts && !(e.targetHandle in tPorts)) return false;
          }
          if (e.sourceHandle) {
            const sPorts = updatedPortsByNode.get(e.source);
            if (sPorts && !(e.sourceHandle in sPorts)) return false;
          }
          return true;
        });
        return nextEdges.length !== s.edges.length ? { nodes: nextNodes, edges: nextEdges } : { nodes: nextNodes };
      });
    },

    removeUnsupportedNode: (unsupportedId) => {
      set((s) => {
        const current = s.baseGraph.unsupported;
        if (!current?.nodes?.length) return s;
        const nextNodes = current.nodes.filter((n) => n.id !== unsupportedId);
        if (nextNodes.length === current.nodes.length) return s;
        const nextEdges = (current.edges || []).filter(
          (e) => e.source?.node !== unsupportedId && e.target?.node !== unsupportedId,
        );
        const nextUnsupported =
          nextNodes.length || nextEdges.length ? { nodes: nextNodes, edges: nextEdges } : undefined;
        const nextBase: GraphIR = { ...s.baseGraph };
        if (nextUnsupported) {
          nextBase.unsupported = nextUnsupported;
        } else {
          delete nextBase.unsupported;
        }
        return { baseGraph: nextBase, dirty: true };
      });
    },

    setSelectedNode: (nodeId) => set({ selectedNodeId: nodeId }),

    setCurrentSlug: (slug, name) =>
      set((s) => ({ currentSlug: slug, currentName: name ?? s.currentName, dirty: false })),

    setCurrentName: (name) => set({ currentName: name, dirty: true }),

    setDirty: (dirty) => set({ dirty }),

    setNodeStatus: (nodeId, status, progress, fileName) => {
      set((s) => {
        const target = s.nodes.find((n) => n.id === nodeId);
        if (!target) return s;
        const nextProg = progress !== undefined ? progress : target.data.progress;
        const nextFile = fileName || target.data.lastOutputName;
        if (target.data.status === status && target.data.progress === nextProg && target.data.lastOutputName === nextFile) return s;
        return {
          nodes: s.nodes.map((n) =>
            n.id === nodeId ? { ...n, data: { ...n.data, status, progress: nextProg, lastOutputName: nextFile } } : n,
          ),
        };
      });
    },

    setNodeCached: (nodeId, cached) => {
      set((s) => {
        const target = s.nodes.find((n) => n.id === nodeId);
        if (!target || Boolean(target.data.cached) === cached) return s;
        return {
          nodes: s.nodes.map((n) => (n.id === nodeId ? { ...n, data: { ...n.data, cached } } : n)),
        };
      });
    },

    setCachedNodes: (cachedIds) => {
      set((s) => {
        let changed = false;
        const nodes = s.nodes.map((n) => {
          const cached = cachedIds.has(n.id);
          if (Boolean(n.data.cached) === cached) return n;
          changed = true;
          return { ...n, data: { ...n.data, cached } };
        });
        return changed ? { nodes } : s;
      });
    },

    setRunInfo: (info) =>
      set(() => ({
        ...(info.runId !== undefined ? { activeRunId: info.runId } : {}),
        ...(info.status !== undefined ? { runStatus: info.status } : {}),
        ...(info.progress !== undefined ? { runProgress: info.progress } : {}),
        ...(info.message !== undefined ? { runMessage: info.message } : {}),
        ...(info.outputs !== undefined ? { runOutputs: info.outputs } : {}),
        ...(info.errors !== undefined ? { runErrors: info.errors } : {}),
        ...(info.partial !== undefined ? { runPartial: info.partial } : {}),
      })),

    setReuseCached: (reuseCached) => {
      saveReuseCached(reuseCached);
      set({ reuseCached });
    },

    resetRun: () =>
      set({
        activeRunId: null,
        runStatus: null,
        runProgress: 0,
        runMessage: "",
        runOutputs: [],
        runErrors: [],
        runPartial: false,
        nodes: get().nodes.map((n) =>
          n.data.status ? { ...n, data: { ...n.data, status: undefined, progress: undefined, lastOutputName: undefined } } : n,
        ),
      }),

    toIr: () => {
      const s = get();
      return reactFlowToIr(s.nodes, s.edges, { ...s.baseGraph, name: s.currentName });
    },
  }));
}

export const graphStore = createGraphStore();
export type GraphStoreApi = typeof graphStore;

export function useGraphStore<T>(selector: (s: GraphEditorShape) => T): T {
  return useStore(graphStore, selector);
}
