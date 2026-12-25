// Bidirectional conversion between Studio Graph IR and React Flow nodes/edges.
import type { Edge, Node } from "@xyflow/react";
import type { GraphIR, GraphIREdge, GraphIRNode, GraphIRPort } from "../../api/graphs";

export interface WorkflowNodeData extends Record<string, unknown> {
  label: string;
  title: string;
  nodeType: string;
  enabled: boolean;
  params: Record<string, unknown>;
  ports: Record<string, GraphIRPort>;
  status?: string;
  progress?: number;
  lastOutputName?: string;
}

export type StudioFlowNode = Node<WorkflowNodeData>;
export type PortsResolver = (nodeType: string, modelType?: string) => Record<string, GraphIRPort>;

function clone<T>(value: T): T {
  return JSON.parse(JSON.stringify(value)) as T;
}

export function defaultPortsResolver(): PortsResolver {
  return () => ({});
}

export function irToReactFlow(
  graph: GraphIR,
  portsResolver: PortsResolver = defaultPortsResolver(),
): { nodes: StudioFlowNode[]; edges: Edge[] } {
  const nodes: StudioFlowNode[] = (graph.nodes || []).map((node) => {
    const params = clone(node.params || {});
    return {
      id: node.id,
      type: "studioNode",
      position: { x: Number(node.position?.x ?? 80), y: Number(node.position?.y ?? 120) },
      data: {
        label: node.title || node.type,
        title: node.title || node.type,
        nodeType: node.type,
        enabled: node.enabled !== false,
        params,
        ports: clone(portsResolver(node.type, params.model_type ? String(params.model_type) : undefined) || {}),
      },
    };
  });

  const edges: Edge[] = (graph.edges || []).map((edge) => ({
    id: edge.id,
    source: edge.source.node,
    target: edge.target.node,
    sourceHandle: edge.source.port,
    targetHandle: edge.target.port,
    type: "smoothstep",
  }));

  return { nodes, edges };
}

export function reactFlowToIr(
  nodes: StudioFlowNode[],
  edges: Edge[],
  base?: Partial<GraphIR>,
): GraphIR {
  const irNodes: GraphIRNode[] = nodes.map((node) => {
    const data = node.data || ({} as WorkflowNodeData);
    const params = clone(data.params || {});
    const poseCamera = (params.poseCamera && typeof params.poseCamera === "object") ? clone(params.poseCamera) : undefined;
    if (poseCamera) params.poseCamera = poseCamera;
    return {
      id: node.id,
      type: String(data.nodeType || "text"),
      title: String(data.title || data.label || data.nodeType || node.id),
      enabled: data.enabled !== false,
      position: { x: Number(node.position?.x ?? 0), y: Number(node.position?.y ?? 0) },
      params,
    };
  });

  const irEdges: GraphIREdge[] = edges.map((edge) => ({
    id: edge.id,
    source: { node: edge.source, port: edge.sourceHandle ?? "" },
    target: { node: edge.target, port: edge.targetHandle ?? "" },
  }));

  return {
    schema: "wan2gp-studio-graph",
    version: 1,
    ...(base?.id ? { id: base.id } : {}),
    name: base?.name || "Workflow",
    nodes: irNodes,
    edges: irEdges,
    groups: clone(base?.groups || []),
    graph_settings: clone(base?.graph_settings || {}),
  };
}
