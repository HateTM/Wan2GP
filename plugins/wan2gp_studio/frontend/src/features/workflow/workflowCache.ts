// Pure logic behind step memoization in the workflow editor: the cache-check key, the reuse toggle and
// the node states a run reports. Nothing here touches React or the network.
import type { Edge } from "@xyflow/react";
import type { GraphCacheCheckResponse } from "../../api/graphs";
import type { StudioFlowNode } from "./reactFlowAdapter";

/** localStorage key of the "Reuse cached outputs" toggle; off until the user turns it on. */
export const REUSE_CACHED_SETTING = "wangp.cockpit.workflow.reuseCached";

type StorageLike = Pick<Storage, "getItem" | "setItem">;

function settingsStorage(): StorageLike | null {
  try {
    return typeof localStorage !== "undefined" ? localStorage : null;
  } catch {
    return null; // storage is refused (privacy mode, sandboxed frame)
  }
}

export function loadReuseCached(storage: StorageLike | null = settingsStorage()): boolean {
  try {
    return storage?.getItem(REUSE_CACHED_SETTING) === "1";
  } catch {
    return false;
  }
}

export function saveReuseCached(value: boolean, storage: StorageLike | null = settingsStorage()): void {
  try {
    storage?.setItem(REUSE_CACHED_SETTING, value ? "1" : "0");
  } catch {
    // the toggle simply is not remembered
  }
}

/**
 * Key of what the server hashes for the cache check: each node's type, enabled flag and params, then the
 * edges in their order. Titles and positions are left out, so moving a node is not a new question.
 */
export function cacheCheckKey(nodes: StudioFlowNode[], edges: Edge[]): string {
  const nodePart = nodes.map((node) => JSON.stringify([node.data.nodeType, node.data.enabled !== false, node.data.params ?? {}])).join("|");
  const edgePart = edges.map((edge) => `${edge.source}.${edge.sourceHandle ?? ""}->${edge.target}.${edge.targetHandle ?? ""}`).join("|");
  return `${nodePart}#${edgePart}`;
}

/** Ids of the nodes the report says a run would take from the cache. */
export function cachedNodeIds(report: GraphCacheCheckResponse | undefined): Set<string> {
  const ids = new Set<string>();
  for (const [nodeId, info] of Object.entries(report?.nodes ?? {})) {
    if (info.cached) ids.add(nodeId);
  }
  return ids;
}

/** Node states of a run that did not execute the node itself. */
export const NOT_RUN_STATES: ReadonlySet<string> = new Set(["skipped", "excluded"]);

/** Short label of a node state on the card; ``undefined`` when the raw state reads well enough. */
export function nodeStateLabel(status: string): string | undefined {
  switch (status) {
    case "reused":
      return "reused";
    case "excluded":
      return "not run";
    default:
      return undefined;
  }
}
