import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { GraphRunSnapshot } from "../../api/graphs";

const { getGraphRunMock } = vi.hoisted(() => ({ getGraphRunMock: vi.fn() }));
vi.mock("../../api/graphs", () => ({
  getGraphRun: (...args: unknown[]) => getGraphRunMock(...args),
  graphRunEventsPath: (runId: string) => `graph/runs/${runId}/events`,
}));

import { RUN_FALLBACK_POLL_MS, pollRunUntilTerminal } from "./useRunStream";

function snapshot(status: string): GraphRunSnapshot {
  return { id: "run-1", status, progress: 0, message: "", nodes: {}, outputs: [], errors: [] };
}

describe("pollRunUntilTerminal", () => {
  beforeEach(() => {
    getGraphRunMock.mockReset();
    vi.useFakeTimers();
  });

  afterEach(() => {
    vi.useRealTimers();
  });

  it("polls until the run reaches a terminal status", async () => {
    getGraphRunMock
      .mockResolvedValueOnce(snapshot("running"))
      .mockResolvedValueOnce(snapshot("running"))
      .mockResolvedValueOnce(snapshot("completed"));
    const seen: string[] = [];
    const stop = pollRunUntilTerminal("run-1", (value) => seen.push(value.status), 1000);

    await vi.advanceTimersByTimeAsync(0);
    expect(seen).toEqual(["running"]);
    await vi.advanceTimersByTimeAsync(1000);
    expect(seen).toEqual(["running", "running"]);
    await vi.advanceTimersByTimeAsync(1000);
    expect(seen).toEqual(["running", "running", "completed"]);
    await vi.advanceTimersByTimeAsync(10000);
    expect(getGraphRunMock).toHaveBeenCalledTimes(3);
    stop();
  });

  it("retries after a failed poll and stops once terminal", async () => {
    getGraphRunMock
      .mockRejectedValueOnce(new Error("offline"))
      .mockResolvedValueOnce(snapshot("failed"));
    const seen: string[] = [];
    const stop = pollRunUntilTerminal("run-1", (value) => seen.push(value.status), RUN_FALLBACK_POLL_MS);

    await vi.advanceTimersByTimeAsync(0);
    expect(getGraphRunMock).toHaveBeenCalledTimes(1);
    await vi.advanceTimersByTimeAsync(RUN_FALLBACK_POLL_MS);
    expect(seen).toEqual(["failed"]);
    await vi.advanceTimersByTimeAsync(RUN_FALLBACK_POLL_MS * 4);
    expect(getGraphRunMock).toHaveBeenCalledTimes(2);
    stop();
  });

  it("stops polling when disposed", async () => {
    getGraphRunMock.mockResolvedValue(snapshot("running"));
    const stop = pollRunUntilTerminal("run-1", () => undefined, 1000);
    await vi.advanceTimersByTimeAsync(0);
    stop();
    await vi.advanceTimersByTimeAsync(5000);
    expect(getGraphRunMock).toHaveBeenCalledTimes(1);
  });
});
