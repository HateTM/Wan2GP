// Pure helpers for reusable macro (subgraph) nodes on the Workflow canvas (WF-004).
// Macros store a self-contained Studio IR subgraph plus a typed interface in params.subgraph.
import type { Edge } from "@xyflow/react";
import type {
  GraphIR,
  GraphIRNode,
  GraphIRPort,
  GraphMacroInterface,
  GraphSubgraphPayload,
} from "../../api/graphs";
import type { PortsResolver, StudioFlowNode } from "./reactFlowAdapter";

export const SUBGRAPH_NODE_TYPE = "subgraph";

function clone<T>(value: T): T {
  return JSON.parse(JSON.stringify(value)) as T;
}

export function macroSubgraph(params: Record<string, unknown> | undefined): GraphSubgraphPayload | undefined {
  const raw = params?.subgraph;
  if (!raw || typeof raw !== "object") return undefined;
  const sub = raw as Partial<GraphSubgraphPayload>;
  if (!sub.graph || typeof sub.graph !== "object" || !Array.isArray(sub.graph.nodes)) return undefined;
  const iface: GraphMacroInterface = {
    inputs: Array.isArray(sub.interface?.inputs) ? sub.interface.inputs : [],
    outputs: Array.isArray(sub.interface?.outputs) ? sub.interface.outputs : [],
  };
  return { interface: iface, graph: sub.graph };
}

export function macroPortsFromInterface(iface: GraphMacroInterface | undefined): Record<string, GraphIRPort> {
  const out: Record<string, GraphIRPort> = {};
  for (const entry of iface?.inputs || []) {
    if (!entry?.name) continue;
    const p: GraphIRPort = { direction: "in", type: entry.type || "media", optional: entry.optional !== false };
    if (entry.variadic) p.variadic = true;
    if (entry.config_kind) p.config_kind = entry.config_kind;
    out[entry.name] = p;
  }
  for (const entry of iface?.outputs || []) {
    if (!entry?.name) continue;
    const p: GraphIRPort = { direction: "out", type: entry.type || "media" };
    if (entry.config_kind) p.config_kind = entry.config_kind;
    out[entry.name] = p;
  }
  return out;
}

export function macroNodeCount(params: Record<string, unknown> | undefined): number {
  return macroSubgraph(params)?.graph.nodes.length ?? 0;
}

/** Port table for a flow node: macros read their interface, other types ask the catalog resolver. */
export function flowNodePorts(node: StudioFlowNode, resolver: PortsResolver): Record<string, GraphIRPort> {
  if (node.data.nodeType === SUBGRAPH_NODE_TYPE) {
    return macroPortsFromInterface(macroSubgraph(node.data.params)?.interface);
  }
  const mt = node.data.params?.model_type ? String(node.data.params.model_type) : undefined;
  return resolver(node.data.nodeType, mt);
}

function cleanPortName(raw: unknown, used: Set<string>, fallback: string): string {
  let base = String(raw || "").trim().replace(/[^A-Za-z0-9_]+/g, "_").replace(/^_+|_+$/g, "") || fallback;
  if (/^\d/.test(base)) base = `p_${base}`;
  let candidate = base;
  let i = 2;
  while (used.has(candidate)) candidate = `${base}_${i++}`;
  used.add(candidate);
  return candidate;
}

function flowNodeToIr(node: StudioFlowNode, position: { x: number; y: number }): GraphIRNode {
  return {
    id: node.id,
    type: node.data.nodeType,
    title: String(node.data.title || node.data.label || node.data.nodeType),
    enabled: node.data.enabled !== false,
    position,
    params: clone(node.data.params || {}),
  };
}

export interface CollapseOptions {
  id?: string;
  title?: string;
}

/** Collapse the selected flow nodes into one macro node; boundary edges re-anchor to macro ports. */
export function collapseFlowSelection(
  nodes: StudioFlowNode[],
  edges: Edge[],
  selectedIds: Iterable<string>,
  options: CollapseOptions = {},
): { nodes: StudioFlowNode[]; edges: Edge[]; macroId: string } | null {
  const wanted = new Set(selectedIds);
  const chosen = nodes.filter((n) => wanted.has(n.id));
  if (!chosen.length) return null;
  const chosenSet = new Set(chosen.map((n) => n.id));
  const existingIds = new Set(nodes.map((n) => n.id));
  let macroId = options.id || "macro_1";
  let seq = 1;
  while (existingIds.has(macroId)) macroId = `macro_${++seq}`;
  const title = options.title || `Macro (${chosen.length})`;

  const minX = Math.min(...chosen.map((n) => Number(n.position.x) || 0));
  const minY = Math.min(...chosen.map((n) => Number(n.position.y) || 0));
  const innerNodes = chosen.map((n) =>
    flowNodeToIr(n, { x: Number(n.position.x) - minX + 80, y: Number(n.position.y) - minY + 80 }),
  );
  const innerEdges = edges
    .filter((e) => chosenSet.has(e.source) && chosenSet.has(e.target))
    .map((e, idx) => ({
      id: e.id || `inner_e_${idx + 1}`,
      source: { node: e.source, port: e.sourceHandle || "" },
      target: { node: e.target, port: e.targetHandle || "" },
    }));

  const innerPort = (nid: string, port: string): GraphIRPort | undefined => {
    const flow = chosen.find((n) => n.id === nid);
    return flow?.data.ports?.[port];
  };

  const usedNames = new Set<string>();
  const inputs: GraphMacroInterface["inputs"] = [];
  const inputPortForTarget = new Map<string, string>();
  const outputs: GraphMacroInterface["outputs"] = [];
  const outputPortForSource = new Map<string, string>();

  for (const e of edges) {
    const targetIn = !chosenSet.has(e.source) && chosenSet.has(e.target);
    const sourceIn = chosenSet.has(e.source) && !chosenSet.has(e.target);
    if (targetIn) {
      const port = e.targetHandle || "";
      const key = `${e.target}\u0000${port}`;
      if (!inputPortForTarget.has(key)) {
        const ip = innerPort(e.target, port);
        const name = cleanPortName(port, usedNames, "input");
        inputPortForTarget.set(key, name);
        inputs.push({
          name,
          type: ip?.type || "media",
          targets: [{ node: e.target, port }],
          optional: ip?.optional !== false,
          ...(ip?.config_kind ? { config_kind: ip.config_kind } : {}),
        });
      }
    } else if (sourceIn) {
      const port = e.sourceHandle || "";
      const key = `${e.source}\u0000${port}`;
      if (!outputPortForSource.has(key)) {
        const op = innerPort(e.source, port);
        const name = cleanPortName(port, usedNames, "output");
        outputPortForSource.set(key, name);
        outputs.push({
          name,
          type: op?.type || "media",
          source: { node: e.source, port },
          ...(op?.config_kind ? { config_kind: op.config_kind } : {}),
        });
      }
    }
  }
  const iface: GraphMacroInterface = { inputs, outputs };
  const innerGraph: GraphIR = {
    schema: "wan2gp-studio-graph",
    version: 1,
    name: `${title} (inner)`,
    nodes: innerNodes,
    edges: innerEdges,
  };

  const macroFlowNode: StudioFlowNode = {
    id: macroId,
    type: "studioNode",
    position: { x: minX, y: minY },
    data: {
      label: title,
      title,
      nodeType: SUBGRAPH_NODE_TYPE,
      enabled: true,
      params: { subgraph: { interface: iface, graph: innerGraph } },
      ports: macroPortsFromInterface(iface),
    },
  };

  const nextEdges: Edge[] = [];
  const usedEdgeIds = new Set(edges.map((e) => e.id));
  const freshEdgeId = (base: string) => {
    let id = `${base}__macro`;
    let n = 2;
    while (usedEdgeIds.has(id)) id = `${base}__macro_${n++}`;
    usedEdgeIds.add(id);
    return id;
  };
  for (const e of edges) {
    const sIn = chosenSet.has(e.source);
    const tIn = chosenSet.has(e.target);
    if (sIn && tIn) continue;
    if (!sIn && tIn) {
      nextEdges.push({
        ...e,
        id: freshEdgeId(e.id),
        target: macroId,
        targetHandle: inputPortForTarget.get(`${e.target}\u0000${e.targetHandle || ""}`) || e.targetHandle,
      });
    } else if (sIn && !tIn) {
      nextEdges.push({
        ...e,
        id: freshEdgeId(e.id),
        source: macroId,
        sourceHandle: outputPortForSource.get(`${e.source}\u0000${e.sourceHandle || ""}`) || e.sourceHandle,
      });
    } else {
      nextEdges.push(e);
    }
  }

  const nextNodes = nodes.filter((n) => !chosenSet.has(n.id)).concat(macroFlowNode);
  return { nodes: nextNodes, edges: nextEdges, macroId };
}

/** Replace a macro node on the canvas with its inner nodes, rewiring outer edges back to inner ports. */
export function explodeFlowMacro(
  nodes: StudioFlowNode[],
  edges: Edge[],
  macroNodeId: string,
  resolver: PortsResolver,
): { nodes: StudioFlowNode[]; edges: Edge[] } | null {
  const macro = nodes.find((n) => n.id === macroNodeId);
  if (!macro || macro.data.nodeType !== SUBGRAPH_NODE_TYPE) return null;
  const sub = macroSubgraph(macro.data.params);
  if (!sub) return null;

  const existingOuterIds = new Set(nodes.filter((n) => n.id !== macroNodeId).map((n) => n.id));
  const idMap = new Map<string, string>();
  const usedIds = new Set(existingOuterIds);
  for (const n of sub.graph.nodes) {
    let candidate = usedIds.has(n.id) ? `${macroNodeId}_${n.id}` : n.id;
    const base = candidate;
    let suffix = 2;
    while (usedIds.has(candidate)) candidate = `${base}_${suffix++}`;
    usedIds.add(candidate);
    idMap.set(n.id, candidate);
  }

  const mx = Number(macro.position.x) || 0;
  const my = Number(macro.position.y) || 0;
  const innerFlowNodes: StudioFlowNode[] = sub.graph.nodes.map((irNode, idx) => {
    const id = idMap.get(irNode.id)!;
    const flowNode: StudioFlowNode = {
      id,
      type: "studioNode",
      position: {
        x: mx + Number(irNode.position?.x ?? 80 + idx * 20) - 80,
        y: my + Number(irNode.position?.y ?? 80) - 80,
      },
      data: {
        label: irNode.title || irNode.type,
        title: irNode.title || irNode.type,
        nodeType: irNode.type,
        enabled: irNode.enabled !== false,
        params: clone(irNode.params || {}),
        ports: {},
      },
    };
    flowNode.data.ports = flowNodePorts(flowNode, resolver);
    return flowNode;
  });

  const innerFlowEdges: Edge[] = (sub.graph.edges || [])
    .filter((e) => idMap.has(e.source.node) && idMap.has(e.target.node))
    .map((e) => ({
      id: `inner_${macroNodeId}_${e.id}`,
      source: idMap.get(e.source.node)!,
      sourceHandle: e.source.port,
      target: idMap.get(e.target.node)!,
      targetHandle: e.target.port,
      type: "smoothstep",
    }));

  const nextEdges: Edge[] = [];
  const usedOuterEdgeIds = new Set(edges.map((e) => e.id));
  let explodeSeq = 0;
  const pushEdge = (e: Edge) => {
    explodeSeq += 1;
    let id = `${e.id}_x${explodeSeq}`;
    while (usedOuterEdgeIds.has(id)) id = `${e.id}_x${explodeSeq}_${usedOuterEdgeIds.size}`;
    usedOuterEdgeIds.add(id);
    nextEdges.push({ ...e, id });
  };
  for (const e of edges) {
    if (e.target === macroNodeId) {
      const entry = sub.interface.inputs.find((p) => p.name === (e.targetHandle || ""));
      if (!entry) continue;
      for (const binding of entry.targets || []) {
        const newTarget = idMap.get(binding.node);
        if (newTarget) {
          pushEdge({ ...e, source: e.source, target: newTarget, targetHandle: binding.port });
        }
      }
    } else if (e.source === macroNodeId) {
      const entry = sub.interface.outputs.find((p) => p.name === (e.sourceHandle || ""));
      if (!entry) continue;
      const newSource = idMap.get(entry.source.node);
      if (newSource) {
        pushEdge({ ...e, source: newSource, sourceHandle: entry.source.port, target: e.target, targetHandle: e.targetHandle });
      }
    } else {
      nextEdges.push(e);
    }
  }

  return {
    nodes: nodes.filter((n) => n.id !== macroNodeId).concat(innerFlowNodes),
    edges: [...nextEdges, ...innerFlowEdges],
  };
}
