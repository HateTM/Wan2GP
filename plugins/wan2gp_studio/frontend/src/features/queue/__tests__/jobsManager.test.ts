import { afterEach, beforeEach, describe, expect, it } from "vitest";
import type { JobSnapshot } from "../../../api/types";
import type { SseOptions } from "../../../api/sse";
import {
  createJobSubscriptionManager,
  createJobsStore,
  selectActiveCount,
} from "../jobsManager";

function setup(fetchSnapshot?: (id: string) => Promise<JobSnapshot>) {
  const calls: Array<{ path: string; options: SseOptions }> = [];
  let closeCount = 0;
  let invalidations = 0;
  const { store, dispose } = createJobsStore(0);
  const manager = createJobSubscriptionManager({
    connect: (path, options) => {
      calls.push({ path, options });
      return () => { closeCount += 1; };
    },
    fetchJob: fetchSnapshot || (async (id) => ({
      id, status: "completed", progress: 100, generated_files: [], errors: [], created_at: 1,
    })),
    invalidatePreview: () => { invalidations += 1; },
    store,
  });
  return {
    manager,
    store,
    dispose,
    calls,
    getCloseCount: () => closeCount,
    getInvalidations: () => invalidations,
  };
}

describe("jobsManager subscriptions", () => {
  let cleanup: () => void;
  beforeEach(() => { cleanup = () => undefined; });
  afterEach(() => cleanup());

  it("opens one stream per job and tracks active counts", () => {
    const ctx = setup();
    cleanup = () => { ctx.manager.stopAll(); ctx.dispose(); };
    ctx.manager.startTracked("j1", "model_a");
    ctx.manager.start("j1");
    expect(ctx.calls.length).toBe(1);
    expect(ctx.calls[0].path).toBe("jobs/j1/events");
    expect(ctx.manager.isSubscribed("j1")).toBe(true);
    expect(ctx.manager.activeSubscriptionCount()).toBe(1);
    expect(selectActiveCount(ctx.store.getState())).toBe(1);

    const onMessage = ctx.calls[0].options.onMessage;
    onMessage({ id: 1, data: { kind: "progress", data: { progress: 42, phase: "denoising", status: "Denoising 8/20" } } });
    const job = ctx.store.getState().jobs.j1;
    expect(job.status).toBe("running");
    expect(job.progress).toBe(42);
    expect(job.phase).toBe("denoising");
    expect(selectActiveCount(ctx.store.getState())).toBe(1);
  });

  it("handles complete events with preview invalidation and one toast", () => {
    const ctx = setup();
    cleanup = () => { ctx.manager.stopAll(); ctx.dispose(); };
    ctx.manager.startTracked("j2", "model_b");
    const opts = ctx.calls[0].options;
    opts.onMessage({
      id: 1,
      data: {
        kind: "complete",
        data: { status: "completed", progress: 100, generated_files: ["/tmp/out.png"], errors: [], model_type: "model_b" },
      },
    });
    const state = ctx.store.getState();
    expect(state.jobs.j2.status).toBe("completed");
    expect(state.jobs.j2.generatedFiles).toEqual(["/tmp/out.png"]);
    expect(ctx.getInvalidations()).toBe(1);
    expect(state.toasts).toHaveLength(1);
    expect(state.toasts[0].kind).toBe("success");
    expect(selectActiveCount(state)).toBe(0);

    // Server follows complete with `end`; must not trigger a second fetch/toast.
    opts.onEnd?.();
    expect(ctx.manager.activeSubscriptionCount()).toBe(0);
    expect(ctx.store.getState().toasts).toHaveLength(1);
  });

  it("fetches one final snapshot on end when complete never arrived", async () => {
    let fetchCalls = 0;
    const ctx = setup(async (id) => {
      fetchCalls += 1;
      return {
        id, status: "failed", progress: 30, generated_files: [], errors: ["CUDA out of memory"], created_at: 1, message: "Failed",
      };
    });
    cleanup = () => { ctx.manager.stopAll(); ctx.dispose(); };
    ctx.manager.startTracked("j3", "heavy_model");
    ctx.calls[0].options.onEnd?.();
    await new Promise((resolve) => setTimeout(resolve, 0));
    expect(fetchCalls).toBe(1);
    const state = ctx.store.getState();
    expect(state.jobs.j3.status).toBe("failed");
    expect(state.jobs.j3.errors).toContain("CUDA out of memory");
    expect(state.toasts.some((toast) => toast.kind === "error" && toast.message.includes("CUDA out of memory"))).toBe(true);
  });

  it("cleans up an active job when SSE gives up, fetches a final snapshot and allows resubscribing", async () => {
    let fetchCalls = 0;
    const ctx = setup(async (id) => {
      fetchCalls += 1;
      return { id, status: "completed", progress: 100, generated_files: ["/out.png"], errors: [], created_at: 1 };
    });
    cleanup = () => { ctx.manager.stopAll(); ctx.dispose(); };
    ctx.manager.startTracked("jg", "model_g");
    expect(ctx.manager.isSubscribed("jg")).toBe(true);
    expect(ctx.store.getState().jobs.jg.message || "").not.toBe("Event stream disconnected");

    ctx.calls[0].options.onGiveUp?.();
    expect(ctx.manager.isSubscribed("jg")).toBe(false);
    expect(ctx.manager.activeSubscriptionCount()).toBe(0);
    await new Promise((resolve) => setTimeout(resolve, 0));
    expect(fetchCalls).toBe(1);
    expect(ctx.store.getState().jobs.jg.status).toBe("completed");
    expect(ctx.store.getState().toasts).toHaveLength(1);

    // A fresh start() works again because the active record was removed.
    ctx.manager.start("jg");
    expect(ctx.manager.isSubscribed("jg")).toBe(true);
    expect(ctx.calls.length).toBe(2);
  });

  it("gives up cleanly when the fallback snapshot fetch fails too", async () => {
    const ctx = setup(async () => { throw new Error("offline"); });
    cleanup = () => { ctx.manager.stopAll(); ctx.dispose(); };
    ctx.manager.startTracked("jg2", "model_g");
    ctx.calls[0].options.onMessage({ id: 1, data: { kind: "progress", data: { progress: 10, phase: "run", status: "running" } } });
    ctx.calls[0].options.onGiveUp?.();
    expect(ctx.manager.isSubscribed("jg2")).toBe(false);
    await new Promise((resolve) => setTimeout(resolve, 0));
    expect(ctx.store.getState().jobs.jg2.message).toBe("Event stream disconnected");
    ctx.manager.start("jg2");
    expect(ctx.manager.isSubscribed("jg2")).toBe(true);
  });

  it("stop() closes once and ignores late frames; multiple jobs are isolated", () => {
    const ctx = setup();
    cleanup = () => { ctx.manager.stopAll(); ctx.dispose(); };
    ctx.manager.startTracked("a", "m1");
    ctx.manager.startTracked("b", "m2");
    expect(selectActiveCount(ctx.store.getState())).toBe(2);

    ctx.manager.stop("a");
    ctx.manager.stop("a");
    expect(ctx.getCloseCount()).toBe(1);
    ctx.calls[0].options.onMessage({ id: 5, data: { kind: "progress", data: { progress: 99, phase: "late" } } });
    expect(ctx.store.getState().jobs.a.progress).toBe(0);
    expect(ctx.manager.isSubscribed("b")).toBe(true);
    // stop() unsubscribes locally without inventing a server status for job "a".
    expect(selectActiveCount(ctx.store.getState())).toBe(2);

    // Job "b" finishes via SSE and drops out of active count.
    ctx.calls[1].options.onMessage({
      id: 1,
      data: { kind: "complete", data: { status: "completed", progress: 100, generated_files: [], errors: [] } },
    });
    expect(selectActiveCount(ctx.store.getState())).toBe(1);

    // Manual toast dismissal removes only the targeted toast.
    ctx.store.getState().pushToast("info", "hello");
    const helloToast = ctx.store.getState().toasts.find((toast) => toast.message === "hello")!;
    expect(helloToast).toBeDefined();
    ctx.store.getState().dismissToast(helloToast.id);
    expect(ctx.store.getState().toasts.some((toast) => toast.id === helloToast.id)).toBe(false);
  });
});
