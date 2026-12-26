import { useEffect, useMemo, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  cancelGraphRun,
  checkGraphCache,
  repeatGraphRun,
  retryGraphRun,
  startGraphRun,
  validateGraph,
  type GraphCacheCheckResponse,
  type GraphRunStarted,
  type GraphValidationResult,
} from "../../api/graphs";
import { jobsStore } from "../queue/jobsManager";
import { graphStore, useGraphStore } from "./graphStore";
import { formatApiError, formatCount } from "../../utils/format";
import { reactFlowToIr } from "./reactFlowAdapter";
import { isRunTerminal } from "./useRunStream";
import { cacheCheckKey, cachedNodeIds } from "./workflowCache";

const CACHE_CHECK_KEY = ["graph", "cache-check"] as const;

function describe(error: unknown): string {
  return formatApiError(error, "The request failed.");
}

function nodeTitle(nodeId: string): string {
  const node = graphStore.getState().nodes.find((n) => n.id === nodeId);
  return String(node?.data.title || node?.data.label || nodeId);
}

function toast(kind: "info" | "success" | "error", message: string): void {
  jobsStore.getState().pushToast(kind, message);
}

/** The latest ``value`` once it stopped changing for ``delayMs``: one cache check per burst of edits. */
function useDebouncedValue<T>(value: T, delayMs: number): T {
  const [debounced, setDebounced] = useState(value);
  useEffect(() => {
    const timer = window.setTimeout(() => setDebounced(value), delayMs);
    return () => window.clearTimeout(timer);
  }, [value, delayMs]);
  return debounced;
}

export interface WorkflowRuns {
  busy: boolean;
  runActive: boolean;
  /** The last run stopped at a node: it can be run again from there. */
  retryable: boolean;
  run: (upTo?: string) => Promise<void>;
  cancel: () => Promise<void>;
  repeat: () => Promise<void>;
  retry: () => Promise<void>;
}

/**
 * Starts, cancels, repeats and retries graph runs, and keeps the "cached" badges of the editor current:
 * while "Reuse cached outputs" is on, the server is asked which nodes a run would take from earlier runs.
 */
export function useWorkflowRuns({ onValidated }: { onValidated: (result: GraphValidationResult | null) => void }): WorkflowRuns {
  const queryClient = useQueryClient();
  const [busy, setBusy] = useState(false);
  const activeRunId = useGraphStore((s) => s.activeRunId);
  const runStatus = useGraphStore((s) => s.runStatus || "");
  const reuseCached = useGraphStore((s) => s.reuseCached);
  const nodes = useGraphStore((s) => s.nodes);
  const edges = useGraphStore((s) => s.edges);
  const runActive = Boolean(activeRunId) && !isRunTerminal(runStatus);
  const retryable = Boolean(activeRunId) && (runStatus === "failed" || runStatus === "cancelled");

  // Snapshot both the cache key and the IR it describes at the same moment so a live graph
  // edit during the debounce can never cache a fresh graph's answer under a stale key.
  const checkTarget = useDebouncedValue(
    useMemo(() => {
      const s = graphStore.getState();
      return {
        key: cacheCheckKey(nodes, edges),
        ir: reactFlowToIr(nodes, edges, { ...s.baseGraph, name: s.currentName }),
      };
    }, [nodes, edges]),
    400,
  );
  const cacheQuery = useQuery<GraphCacheCheckResponse>({
    queryKey: [...CACHE_CHECK_KEY, checkTarget.key],
    queryFn: () => checkGraphCache(checkTarget.ir),
    enabled: reuseCached,
    staleTime: 15_000,
    retry: false, // informational: a failed check just leaves the badges off
  });
  const cachedIds = useMemo(() => cachedNodeIds(cacheQuery.data), [cacheQuery.data]);
  useEffect(() => {
    graphStore.getState().setCachedNodes(reuseCached ? cachedIds : new Set<string>());
  }, [cachedIds, reuseCached]);
  useEffect(() => {
    // A finished run changed what later runs can take from the cache.
    if (activeRunId && isRunTerminal(runStatus)) void queryClient.invalidateQueries({ queryKey: CACHE_CHECK_KEY });
  }, [activeRunId, runStatus, queryClient]);

  const beginRun = (started: GraphRunStarted, message?: string) => {
    const store = graphStore.getState();
    store.resetRun();
    store.setRunInfo({ runId: started.run_id, status: started.status || "running", progress: 0, message: message ?? "Starting graph…" });
    for (const node of store.nodes) {
      store.setNodeStatus(node.id, started.nodes?.[node.id] ?? (node.data.enabled !== false ? "queued" : "skipped"));
    }
  };

  const guarded = async (action: () => Promise<void>, failure: string) => {
    setBusy(true);
    try {
      await action();
    } catch (error) {
      toast("error", `${failure}: ${describe(error)}`);
    } finally {
      setBusy(false);
    }
  };

  const run = (upTo?: string) =>
    guarded(async () => {
      if (graphStore.getState().nodes.length === 0) {
        toast("info", "Add a node or choose a template to start");
        return;
      }
      const ir = graphStore.getState().toIr();
      if (!upTo) {
        // A partial run is validated by the server for the nodes it covers; the rest may still be unfinished.
        const check = await validateGraph(ir);
        onValidated(check);
        if (!check.ok) {
          toast("error", `Workflow validation found ${formatCount(check.errors.length, "issue")}`);
          return;
        }
      }
      const started = await startGraphRun(ir, [], { reuseCached, upTo: upTo ?? null });
      beginRun(started, upTo ? `Running up to ${nodeTitle(upTo)}…` : undefined);
    }, upTo ? "Could not start the run up to this node" : "Could not start the workflow run");

  const cancel = () =>
    guarded(async () => {
      if (!activeRunId) return;
      await cancelGraphRun(activeRunId);
      toast("info", "Cancellation requested");
    }, "Could not cancel the run");

  const repeat = () =>
    guarded(async () => {
      if (!activeRunId) return;
      beginRun(await repeatGraphRun(activeRunId));
    }, "Could not run the workflow again");

  const retry = () =>
    guarded(async () => {
      if (!activeRunId) return;
      const started = await retryGraphRun(activeRunId, { graph: graphStore.getState().toIr(), reuseCached });
      beginRun(started, started.retry_from ? `Retrying from ${nodeTitle(started.retry_from)}…` : "Retrying…");
    }, "Could not retry the workflow");

  return { busy, runActive, retryable, run, cancel, repeat, retry };
}
