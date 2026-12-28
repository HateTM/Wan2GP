import { useEffect } from "react";
import { connectSse } from "../../api/sse";
import { getGraphRun, graphRunEventsPath, type GraphRunSnapshot } from "../../api/graphs";
import { graphStore } from "./graphStore";

const TERMINAL_STATUSES = new Set(["completed", "failed", "cancelled", "error"]);
export const RUN_FALLBACK_POLL_MS = 3000;

/** Keeps polling the run snapshot after SSE gives up, until the run reaches a terminal status. */
export function pollRunUntilTerminal(
  runId: string,
  onSnapshot: (snapshot: GraphRunSnapshot) => void,
  intervalMs = RUN_FALLBACK_POLL_MS,
): () => void {
  let stopped = false;
  let timer: ReturnType<typeof setTimeout> | null = null;

  const poll = () => {
    if (stopped) return;
    void getGraphRun(runId)
      .then((snapshot) => {
        if (stopped) return;
        onSnapshot(snapshot);
        if (!TERMINAL_STATUSES.has(snapshot.status)) schedule();
      })
      .catch(() => schedule());
  };

  const schedule = () => {
    if (stopped || timer !== null) return;
    timer = setTimeout(() => {
      timer = null;
      poll();
    }, intervalMs);
  };

  poll();
  return () => {
    stopped = true;
    if (timer !== null) clearTimeout(timer);
    timer = null;
  };
}

export function applyRunSnapshot(snapshot: GraphRunSnapshot): void {
  const store = graphStore.getState();
  store.setRunInfo({
    status: snapshot.status,
    progress: snapshot.progress,
    message: snapshot.message,
    outputs: snapshot.outputs || [],
    errors: snapshot.errors || [],
    partial: Boolean(snapshot.partial),
  });
  const progressMap = snapshot.node_progress || {};
  const nodeFiles = snapshot.node_files || {};
  for (const [nodeId, state] of Object.entries(snapshot.nodes || {})) {
    store.setNodeStatus(nodeId, state, progressMap[nodeId], nodeFiles[nodeId]);
  }
}

/**
 * Subscribes to SSE for the active graph run and updates only changed nodes
 * in the Zustand graph store (never replaces node params / selections).
 */
export function useRunStream(runId: string | null): void {
  useEffect(() => {
    if (!runId) return;
    let disposed = false;
    let closedByUs = false;
    let closeStream: (() => void) | null = null;
    let finalFetched = false;
    let finalRetries = 0;
    let retryTimer: ReturnType<typeof setTimeout> | null = null;
    let stopFallback: (() => void) | null = null;

    const syncFinal = () => {
      if (disposed || finalFetched) return;
      finalFetched = true;
      void getGraphRun(runId)
        .then((snapshot) => {
          finalRetries = 0;
          if (!disposed) applyRunSnapshot(snapshot);
        })
        .catch(() => {
          finalFetched = false;
          // Retry a transient fetch failure with backoff (up to 3 attempts) while mounted.
          if (!disposed && finalRetries < 3) {
            finalRetries += 1;
            retryTimer = setTimeout(syncFinal, 1000 * Math.pow(2, finalRetries - 1));
          }
        });
    };

    void getGraphRun(runId)
      .then((snapshot) => {
        if (disposed) return;
        applyRunSnapshot(snapshot);
        if (!TERMINAL_STATUSES.has(snapshot.status)) openStream();
      })
      .catch(() => {
        if (!disposed) openStream();
      });

    function openStream() {
      if (closedByUs || disposed) return;
      closeStream = connectSse(graphRunEventsPath(runId as string), {
      onMessage: (event) => {
        if (disposed) return;
        const envelope = event.data as { kind?: string; data?: Record<string, unknown> } | null;
        if (!envelope || typeof envelope !== "object") return;
        const kind = envelope.kind;
        const data = envelope.data || {};
        const store = graphStore.getState();
        if (kind === "node") {
          const nodeId = String(data.node_id || "");
          const state = String(data.state || data.status || "running");
          const progress = typeof data.progress === "number" ? data.progress : undefined;
          const fileName = typeof data.file_name === "string" ? data.file_name : undefined;
          if (nodeId) store.setNodeStatus(nodeId, state, progress, fileName);
        } else if (kind === "progress") {
          store.setRunInfo({
            progress: typeof data.progress === "number" ? data.progress : undefined,
            message: typeof data.message === "string" ? data.message : undefined,
          });
        } else if (kind === "complete") {
          const status = typeof data.status === "string" ? data.status : "completed";
          store.setRunInfo({
            status,
            outputs: Array.isArray(data.outputs) ? (data.outputs as string[]) : undefined,
            partial: typeof data.partial === "boolean" ? data.partial : undefined,
          });
          finalFetched = false;
          syncFinal();
        } else if (kind === "error") {
          store.setRunInfo({
            status: "failed",
            errors: Array.isArray(data.errors) ? (data.errors as string[]) : [String(data.message || "Graph failed")],
          });
          finalFetched = false;
          syncFinal();
        }
      },
      onEnd: () => {
        if (!disposed) syncFinal();
      },
      onGiveUp: () => {
        if (disposed) return;
        stopFallback?.();
        stopFallback = pollRunUntilTerminal(runId as string, applyRunSnapshot);
      },
      });
    }

    return () => {
      disposed = true;
      closedByUs = true;
      if (retryTimer !== null) clearTimeout(retryTimer);
      stopFallback?.();
      closeStream?.();
    };
  }, [runId]);
}

export function isRunTerminal(status: string | null | undefined): boolean {
  return Boolean(status && TERMINAL_STATUSES.has(status));
}
