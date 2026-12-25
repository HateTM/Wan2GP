import { createStore } from "zustand/vanilla";
import { useStore } from "zustand";
import type { Edge, NodeChange, EdgeChange } from "@xyflow/react";
import { applyEdgeChanges, applyNodeChanges } from "@xyflow/react";
import type { GraphIR } from "../../api/graphs";
import { irToReactFlow, reactFlowToIr, type PortsResolver, type StudioFlowNode } from "./reactFlowAdapter";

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

  setGraph: (graph: GraphIR, portsResolver?: PortsResolver, slug?: string | null) => void;
  setNodes: (nodes: StudioFlowNode[]) => void;
  applyNodesChanges: (changes: NodeChange<StudioFlowNode>[]) => void;
  applyEdgesChanges: (changes: EdgeChange[]) => void;
  addEdge: (edge: Edge) => void;
  removeEdgesByTargetPort: (nodeId: string, port: string) => void;
  addNodes: (nodes: StudioFlowNode[], edges?: Edge[]) => void;
  removeSelectedNodes: (ids: string[]) => void;
  updateNodeParams: (nodeId: string, params: Record<string, unknown>) => void;
  updateNodePorts: (nodeId: string, ports: GraphEditorShape["nodes"][number]["data"]["ports"]) => void;
  setSelectedNode: (nodeId: string | null) => void;
  setCurrentSlug: (slug: string | null, name?: string) => void;
  setCurrentName: (name: string) => void;
  setDirty: (dirty: boolean) => void;
  setNodeStatus: (nodeId: string, status: string, progress?: number, fileName?: string) => void;
  setRunInfo: (info: { runId?: string | null; status?: string | null; progress?: number; message?: string; outputs?: string[]; errors?: string[]; partial?: boolean }) => void;
  resetRun: () => void;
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
      set((s) => ({ nodes: applyNodeChanges(changes, s.nodes), dirty: true }));
    },

    applyEdgesChanges: (changes) => {
      if (!changes.length) return;
      set((s) => ({ edges: applyEdgeChanges(changes, s.edges), dirty: true }));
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

    updateNodeParams: (nodeId, params) => {
      set((s) => ({
        nodes: s.nodes.map((n) => (n.id === nodeId ? { ...n, data: { ...n.data, params } } : n)),
        dirty: true,
      }));
    },

    updateNodePorts: (nodeId, ports) => {
      set((s) => ({
        nodes: s.nodes.map((n) => (n.id === nodeId ? { ...n, data: { ...n.data, ports } } : n)),
      }));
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
