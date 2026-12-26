// Global job subscription manager for Studio SPA (Stage 2).
// One SSE stream per active job via sse.ts, backed by a vanilla Zustand store so
// subscriptions live outside React renders and survive route changes. React
// components subscribe through narrow selectors via useJobsStore.
import { useStore } from "zustand";
import { createStore, type StoreApi } from "zustand/vanilla";
import type { JobSnapshot, TaskStatus } from "../../api/types";
import { getJob, jobEventsPath } from "../../api/jobs";
import { connectSse, type SseOptions } from "../../api/sse";
import { queryClient } from "../../app/providers";

export const TERMINAL_STATUSES: ReadonlySet<string> = new Set(["completed", "failed", "cancelled"]);

export interface TrackedJob {
  id: string;
  modelType: string;
  status: TaskStatus;
  progress: number;
  phase: string;
  message: string;
  generatedFiles: string[];
  errors: string[];
  startedAt: number;
  finishedAt?: number;
}

export interface AppToast {
  id: string;
  kind: "success" | "error" | "info";
  message: string;
  createdAt: number;
}

export interface JobsStoreShape {
  jobs: Record<string, TrackedJob>;
  order: string[];
  serverActiveCount: number;
  setServerActiveCount: (count: number) => void;
  toasts: AppToast[];
  pushToast: (kind: AppToast["kind"], message: string) => void;
  dismissToast: (id: string) => void;
  pauseToast: (id: string) => void;
  resumeToast: (id: string) => void;
  upsertJob: (job: TrackedJob) => void;
  removeJob: (id: string) => void;
}

interface ToastTimer {
  handle: ReturnType<typeof setTimeout> | null;
  remaining: number;
  startedAt: number;
}

export function createJobsStore(toastTimeoutMs = 6500): { store: StoreApi<JobsStoreShape>; dispose: () => void } {
  const timers = new Map<string, ToastTimer>();
  let toastSeq = 0;
  const clearToastTimer = (id: string) => {
    const entry = timers.get(id);
    if (!entry) return;
    if (entry.handle !== null) clearTimeout(entry.handle);
    timers.delete(id);
  };
  const scheduleToast = (id: string, delay: number, onDone: () => void) => {
    const handle = setTimeout(() => {
      timers.delete(id);
      onDone();
    }, delay);
    timers.set(id, { handle, remaining: delay, startedAt: Date.now() });
  };

  const store = createStore<JobsStoreShape>((set, get) => ({
    jobs: {},
    order: [],
    serverActiveCount: 0,
    setServerActiveCount: (count) => {
      const clean = Math.max(0, Math.floor(Number(count) || 0));
      if (get().serverActiveCount === clean) return;
      set({ serverActiveCount: clean });
    },
    toasts: [],
    pushToast: (kind, message) => {
      toastSeq += 1;
      const id = `toast-${Date.now()}-${toastSeq}`;
      set((state) => ({ toasts: [...state.toasts.slice(-4), { id, kind, message, createdAt: Date.now() }] }));
      // Errors stay until dismissed so a failure is not missed.
      if (toastTimeoutMs > 0 && kind !== "error") {
        scheduleToast(id, toastTimeoutMs, () => get().dismissToast(id));
      }
    },
    dismissToast: (id) => {
      clearToastTimer(id);
      set((state) => ({ toasts: state.toasts.filter((toast) => toast.id !== id) }));
    },
    pauseToast: (id) => {
      const entry = timers.get(id);
      if (!entry || entry.handle === null) return;
      clearTimeout(entry.handle);
      const elapsed = Date.now() - entry.startedAt;
      timers.set(id, { handle: null, remaining: Math.max(0, entry.remaining - elapsed), startedAt: 0 });
    },
    resumeToast: (id) => {
      const entry = timers.get(id);
      if (!entry || entry.handle !== null) return;
      scheduleToast(id, entry.remaining, () => get().dismissToast(id));
    },
    upsertJob: (job) => {
      set((state) => {
        const exists = Boolean(state.jobs[job.id]);
        const nextOrder = exists ? state.order : [job.id, ...state.order].slice(0, 30);
        if (exists && state.jobs[job.id] === job) return state;
        return { jobs: { ...state.jobs, [job.id]: job }, order: nextOrder };
      });
    },
    removeJob: (id) => {
      set((state) => {
        if (!state.jobs[id]) return state;
        const jobs = { ...state.jobs };
        delete jobs[id];
        return { jobs, order: state.order.filter((item) => item !== id) };
      });
    },
  }));

  return {
    store,
    dispose: () => {
      for (const id of Array.from(timers.keys())) clearToastTimer(id);
    },
  };
}

const singleton = createJobsStore();
export const jobsStore = singleton.store;

export function useJobsStore<T>(selector: (state: JobsStoreShape) => T): T {
  return useStore(jobsStore, selector);
}

export function selectActiveCount(state: JobsStoreShape): number {
  let count = 0;
  for (const id of state.order) {
    if (!TERMINAL_STATUSES.has(state.jobs[id].status)) count += 1;
  }
  return Math.max(count, state.serverActiveCount);
}

export function isActiveStatus(status: TaskStatus): boolean {
  return !TERMINAL_STATUSES.has(status);
}

export interface SubscriptionDeps {
  connect: (path: string, options: SseOptions) => () => void;
  fetchJob: (jobId: string) => Promise<JobSnapshot>;
  invalidatePreview: () => void;
  store: StoreApi<JobsStoreShape>;
  now?: () => number;
}

interface InternalTrack {
  closeStream: () => void;
  settled: boolean;
  jobId: string;
}

export function createJobSubscriptionManager(deps: SubscriptionDeps) {
  const active = new Map<string, InternalTrack>();

  const patchJob = (jobId: string, patch: Partial<TrackedJob>) => {
    const state = deps.store.getState();
    const prev = state.jobs[jobId];
    const base: TrackedJob = prev || {
      id: jobId,
      modelType: "",
      status: "queued",
      progress: 0,
      phase: "queued",
      message: "Submitted to WanGP queue",
      generatedFiles: [],
      errors: [],
      startedAt: (deps.now ? deps.now() : Date.now()) / 1000,
    };
    const next = { ...base, ...patch };
    // Avoid replacing store references when nothing meaningful changed.
    if (
      prev
      && prev.status === next.status
      && prev.progress === next.progress
      && prev.phase === next.phase
      && prev.message === next.message
      && prev.generatedFiles === next.generatedFiles
      && prev.errors === next.errors
      && prev.finishedAt === next.finishedAt
    ) {
      return prev;
    }
    state.upsertJob(next);
    return next;
  };

  const applySnapshot = (snapshot: JobSnapshot): TrackedJob => {
    const prev = deps.store.getState().jobs[snapshot.id];
    const terminal = TERMINAL_STATUSES.has(snapshot.status);
    const next: TrackedJob = {
      id: snapshot.id,
      modelType: snapshot.model_type || prev?.modelType || "",
      status: snapshot.status,
      progress: Math.max(0, Math.min(100, Number(snapshot.progress) || 0)),
      phase: snapshot.phase || prev?.phase || "",
      message: snapshot.message || prev?.message || "",
      generatedFiles: Array.isArray(snapshot.generated_files) ? snapshot.generated_files.slice() : (prev?.generatedFiles || []),
      errors: Array.isArray(snapshot.errors) ? snapshot.errors.slice() : (prev?.errors || []),
      startedAt: prev?.startedAt || snapshot.created_at || (deps.now ? deps.now() / 1000 : 0),
      finishedAt: terminal ? (prev?.finishedAt || Date.now()) : prev?.finishedAt,
    };
    deps.store.getState().upsertJob(next);
    return next;
  };

  const notifyTerminal = (job: TrackedJob, settledToastFlag: { done: boolean }) => {
    if (settledToastFlag.done) return;
    settledToastFlag.done = true;
    deps.invalidatePreview();
    const label = job.modelType || job.id.slice(0, 8);
    if (job.status === "completed") {
      deps.store.getState().pushToast("success", `Generation completed (${label})`);
    } else if (job.status === "cancelled") {
      deps.store.getState().pushToast("info", `Generation cancelled (${label})`);
    } else if (job.status === "failed") {
      const detail = job.errors[0] ? `: ${job.errors[0]}` : "";
      deps.store.getState().pushToast("error", `Generation failed (${label})${detail}`);
    }
  };

  const cleanup = (jobId: string, closeStream: boolean) => {
    const track = active.get(jobId);
    if (!track) return;
    if (active.get(jobId) !== track) return;
    active.delete(jobId);
    if (closeStream) track.closeStream();
  };

  const start = (jobId: string, meta: { modelType?: string } = {}): void => {
    if (active.has(jobId)) return; // idempotent: never open two streams for one job
    const flag = { done: false };
    patchJob(jobId, {
      modelType: meta.modelType || deps.store.getState().jobs[jobId]?.modelType || "",
      status: deps.store.getState().jobs[jobId]?.status || "queued",
    });

    let streamClose: () => void = () => undefined;
    const track: InternalTrack = { closeStream: () => streamClose(), settled: false, jobId };
    active.set(jobId, track);

    streamClose = deps.connect(jobEventsPath(jobId), {
      onMessage: (message) => {
        if (!active.has(jobId) || active.get(jobId) !== track) return;
        const envelope = (message.data && typeof message.data === "object" ? message.data : {}) as {
          kind?: string;
          data?: Record<string, unknown>;
        };
        const kind = String(envelope.kind || "");
        const data = (envelope.data && typeof envelope.data === "object" ? envelope.data : {}) as Record<string, unknown>;

        if (kind === "queued") {
          patchJob(jobId, { status: "queued", message: "Waiting in WanGP queue" });
        } else if (kind === "progress") {
          patchJob(jobId, {
            status: "running",
            progress: Math.max(0, Math.min(100, Number(data.progress) || 0)),
            phase: String(data.phase || "running"),
            message: String(data.status || data.phase || "running"),
          });
        } else if (kind === "status") {
          patchJob(jobId, { message: String(data.message || "") });
        } else if (kind === "error") {
          const messageText = String(data.message || "WanGP reported an error");
          const prevErrors = deps.store.getState().jobs[jobId]?.errors || [];
          patchJob(jobId, { errors: prevErrors.includes(messageText) ? prevErrors : [...prevErrors, messageText] });
        } else if (kind === "complete") {
          const snapshotLike: JobSnapshot = {
            id: jobId,
            model_type: (data.model_type as string) || undefined,
            status: (data.status as TaskStatus) || "completed",
            progress: Number(data.progress ?? 100),
            phase: (data.phase as string) || undefined,
            message: (data.message as string) || undefined,
            created_at: Number(data.created_at) || 0,
            generated_files: Array.isArray(data.generated_files) ? (data.generated_files as string[]) : [],
            errors: Array.isArray(data.errors) ? (data.errors as string[]) : [],
          };
          const updated = applySnapshot(snapshotLike);
          if (TERMINAL_STATUSES.has(updated.status)) {
            track.settled = true;
            notifyTerminal(updated, flag);
          }
        }
      },
      onEnd: () => {
        if (active.get(jobId) !== track) return;
        cleanup(jobId, true); // already closed inside sse.ts; close is idempotent there
        if (!track.settled && !flag.done) {
          // Stream ended without a complete event (e.g. terminal error path):
          // fetch one final snapshot instead of polling.
          deps.fetchJob(jobId)
            .then((snapshot) => {
              const updated = applySnapshot(snapshot);
              if (TERMINAL_STATUSES.has(updated.status)) notifyTerminal(updated, flag);
            })
            .catch(() => {
              flag.done = true;
            });
        }
      },
      onError: () => {
        if (!active.has(jobId)) return;
        const current = deps.store.getState().jobs[jobId];
        if (current && !TERMINAL_STATUSES.has(current.status)) {
          patchJob(jobId, { message: "Reconnecting to job events…" });
        }
      },
      onGiveUp: () => {
        if (active.get(jobId) !== track) return;
        cleanup(jobId, true);
        // Reconnect attempts exhausted: drop from active (so start() can resubscribe)
        // and try one direct snapshot fetch so the card does not hang forever.
        if (!track.settled && !flag.done) {
          deps.fetchJob(jobId)
            .then((snapshot) => {
              const updated = applySnapshot(snapshot);
              if (TERMINAL_STATUSES.has(updated.status)) notifyTerminal(updated, flag);
              else patchJob(jobId, { message: "Event stream disconnected" });
            })
            .catch(() => {
              flag.done = true;
              patchJob(jobId, { message: "Event stream disconnected" });
            });
        }
      },
    });
  };

  const stop = (jobId: string) => {
    cleanup(jobId, true);
  };

  const stopAll = () => {
    for (const jobId of Array.from(active.keys())) cleanup(jobId, true);
  };

  const startTracked = (jobId: string, modelType: string) => {
    deps.store.getState().upsertJob({
      id: jobId,
      modelType,
      status: "queued",
      progress: 0,
      phase: "queued",
      message: "Submitted to WanGP queue",
      generatedFiles: [],
      errors: [],
      startedAt: Date.now() / 1000,
    });
    start(jobId, { modelType });
  };

  return {
    start,
    startTracked,
    stop,
    stopAll,
    isSubscribed: (jobId: string) => active.has(jobId),
    activeSubscriptionCount: () => active.size,
  };
}

// Default singleton wired to real API and the shared QueryClient.
export const jobSubscriptions = createJobSubscriptionManager({
  connect: (path, options) => connectSse(path, options),
  fetchJob: (jobId) => getJob(jobId),
  invalidatePreview: () => {
    void queryClient.invalidateQueries({ queryKey: ["media", "preview"] });
  },
  store: jobsStore,
});
