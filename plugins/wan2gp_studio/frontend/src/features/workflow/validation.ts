// Client-side edge validation used by React Flow isValidConnection (prevents self-loops, cycles and type mismatches).
import type { Connection, Edge } from "@xyflow/react";
import type { GraphIRPort } from "../../api/graphs";

type NodeLike = { id: string; data?: { ports?: Record<string, GraphIRPort> } };

const TEXT_TYPES = new Set(["text", "prompt"]);
const MEDIA_COMPATIBLE: Record<string, Set<string>> = {
  image: new Set(["image", "media"]),
  mask: new Set(["mask"]),
  video: new Set(["video", "media"]),
  audio: new Set(["audio", "media"]),
  media: new Set(["image", "video", "audio", "media", "mask"]),
};

export function arePortTypesCompatible(src: GraphIRPort, dst: GraphIRPort): boolean {
  if (src.type === "config" || dst.type === "config") {
    if (src.type !== "config" || dst.type !== "config") return false;
    return !src.config_kind || !dst.config_kind || src.config_kind === dst.config_kind;
  }
  if (TEXT_TYPES.has(src.type) && TEXT_TYPES.has(dst.type)) return true;
  if (src.type in MEDIA_COMPATIBLE) {
    const allowed = MEDIA_COMPATIBLE[src.type];
    return allowed.has(dst.type);
  }
  return src.type === dst.type;
}

// BFS: is `toNode` reachable from `fromNode` along directed edges?
export function hasPath(fromNode: string, toNode: string, edges: Edge[]): boolean {
  if (fromNode === toNode) return true;
  const adjacency = new Map<string, string[]>();
  for (const edge of edges) {
    const list = adjacency.get(edge.source) || [];
    list.push(edge.target);
    adjacency.set(edge.source, list);
  }
  const queue = [fromNode];
  const visited = new Set<string>([fromNode]);
  while (queue.length) {
    const current = queue.shift()!;
    for (const next of adjacency.get(current) || []) {
      if (next === toNode) return true;
      if (!visited.has(next)) {
        visited.add(next);
        queue.push(next);
      }
    }
  }
  return false;
}

export function isValidConnection(
  connection: Connection | Edge,
  nodes: NodeLike[],
  edges: Edge[],
  nodePortsOverride?: Record<string, Record<string, GraphIRPort>>,
): boolean {
  const { source, target } = connection || ({} as Edge);
  if (!source || !target) return false;
  if (source === target) return false; // self-loop

  const srcNode = nodes.find((n) => n.id === source);
  const tgtNode = nodes.find((n) => n.id === target);
  if (!srcNode || !tgtNode) return false;

  // Cycle prevention: target must not already reach source.
  if (hasPath(target, source, edges)) return false;

  const sourceHandle = connection.sourceHandle || undefined;
  const targetHandle = connection.targetHandle || undefined;
  const srcPorts = nodePortsOverride?.[source] || srcNode.data?.ports || {};
  const tgtPorts = nodePortsOverride?.[target] || tgtNode.data?.ports || {};

  // If both nodes have declared ports, validate port existence and type compatibility.
  if (Object.keys(srcPorts).length || Object.keys(tgtPorts).length) {
    const sp = sourceHandle ? srcPorts[sourceHandle] : Object.values(srcPorts).find((p) => p.direction === "out");
    const tp = targetHandle ? tgtPorts[targetHandle] : Object.values(tgtPorts).find((p) => p.direction === "in");
    if (!sp || !tp) return false;
    if (sp.direction !== "out" || tp.direction !== "in") return false;
    if (!arePortTypesCompatible(sp, tp)) return false;
    // Duplicate identical edge disallowed.
    const duplicate = edges.some(
      (e) => e.source === source && e.target === target && (e.sourceHandle || "") === (connection.sourceHandle || "") && (e.targetHandle || "") === (connection.targetHandle || ""),
    );
    if (duplicate) return false;
  }

  return true;
}
