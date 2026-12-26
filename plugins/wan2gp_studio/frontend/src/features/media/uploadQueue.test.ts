import { describe, expect, it } from "vitest";
import { UploadQueue, type UploadExecutor } from "./uploadQueue";

function deferred<T>() {
  let resolve!: (value: T) => void;
  let reject!: (reason?: unknown) => void;
  const promise = new Promise<T>((res, rej) => {
    resolve = res;
    reject = rej;
  });
  return { promise, resolve, reject };
}

function makeFile(name: string, type = "image/png"): File {
  return new File(["x".repeat(64)], name, { type });
}

describe("UploadQueue", () => {
  it("never runs more than 2 concurrent uploads, aborts via cancel, retries and drains once", async () => {
    let nextCall = 0;
    let liveRequests = 0;
    let peakLive = 0;
    let abortedCount = 0;
    const gates = new Map<number, ReturnType<typeof deferred<{ item: Record<string, unknown> }>>>();
    const drainCalls: number[] = [];

    const executor: UploadExecutor = (_file, onProgress, signal) => {
      const index = nextCall++;
      liveRequests += 1;
      peakLive = Math.max(peakLive, liveRequests);
      onProgress(35);
      const gate = deferred<{ item: Record<string, unknown> }>();
      gates.set(index, gate);
      let settled = false;
      signal.addEventListener("abort", () => {
        if (settled) return;
        settled = true;
        liveRequests -= 1;
        abortedCount += 1;
        gate.reject(new DOMException("aborted", "AbortError"));
      }, { once: true });
      return gate.promise.finally(() => {
        if (!settled) {
          settled = true;
          liveRequests -= 1;
        }
      });
    };

    const queue = new UploadQueue({
      concurrency: 2,
      executor,
      onDrain: (items) => drainCalls.push(items.length),
    });

    const badFile = new File(["hello"], "notes.txt", { type: "text/plain" });
    const added = queue.enqueue([
      makeFile("a.png"), makeFile("b.png"), makeFile("c.png"), makeFile("d.png"), badFile,
    ]);
    expect(added.length).toBe(5);
    expect(queue.activeCount()).toBe(2);
    expect(liveRequests).toBe(2);

    // Cancel one uploading item: its XHR aborts and a queued item starts in its place.
    queue.cancel(added[1].id);
    await new Promise((r) => setTimeout(r, 5));
    expect(abortedCount).toBe(1);
    expect(liveRequests).toBeLessThanOrEqual(2);
    expect(queue.activeCount()).toBeLessThanOrEqual(2);

    // Drain every remaining request until no more gates appear.
    const deadline = Date.now() + 2000;
    while ((queue.activeCount() > 0 || liveRequests > 0) && Date.now() < deadline) {
      for (const [key, gate] of Array.from(gates.entries())) {
        gates.delete(key);
        gate.resolve({ item: { id: `id-${key}`, path: `/out/${key}.png` } });
      }
      await new Promise((r) => setTimeout(r, 2));
      expect(liveRequests).toBeLessThanOrEqual(2);
      expect(queue.activeCount()).toBeLessThanOrEqual(2);
    }

    expect(queue.activeCount()).toBe(0);
    expect(liveRequests).toBe(0);
    expect(drainCalls.length).toBe(1); // one gallery refresh when batch drains

    const snapshot = queue.getSnapshot();
    expect(snapshot.find((i) => i.name === "notes.txt")?.status).toBe("error");
    const cancelledItem = snapshot.find((i) => i.status === "cancelled");
    expect(cancelledItem).toBeTruthy();

    // Retry the cancelled item and resolve it cleanly.
    queue.retry(cancelledItem!.id);
    await new Promise((r) => setTimeout(r, 5));
    expect(liveRequests).toBe(1);
    for (const [key, gate] of Array.from(gates.entries())) {
      gates.delete(key);
      gate.resolve({ item: { id: `r-${key}`, path: `/out/r-${key}.png` } });
    }
    await new Promise((r) => setTimeout(r, 10));
    expect(liveRequests).toBe(0);
    expect(queue.getSnapshot().find((i) => i.id === cancelledItem!.id)?.status).toBe("done");
  });

  it("dispose() aborts active uploads, cancels pending ones and never pumps again", async () => {
    let calls = 0;
    let aborted = 0;
    const gate = deferred<{ item: Record<string, unknown> }>();
    const queue = new UploadQueue({
      concurrency: 1,
      executor: (_file, _onProgress, signal) => {
        calls += 1;
        signal.addEventListener("abort", () => {
          aborted += 1;
          gate.reject(new DOMException("aborted", "AbortError"));
        }, { once: true });
        return gate.promise;
      },
    });

    const added = queue.enqueue([makeFile("a.png"), makeFile("b.png"), makeFile("c.png")]);
    expect(calls).toBe(1);
    queue.dispose();
    expect(aborted).toBe(1);
    const snapshot = queue.getSnapshot();
    expect(snapshot.find((i) => i.id === added[1].id)?.status).toBe("cancelled");
    expect(snapshot.find((i) => i.id === added[2].id)?.status).toBe("cancelled");

    await new Promise((r) => setTimeout(r, 10));
    expect(calls).toBe(1); // pump() from the settled promise must not start queued files
    expect(queue.enqueue([makeFile("d.png")])).toEqual([]);
    queue.retry(added[1].id);
    await new Promise((r) => setTimeout(r, 5));
    expect(calls).toBe(1);
  });

  it("rejects files larger than 536870912 bytes before any network call", () => {
    let calls = 0;
    const queue = new UploadQueue({
      executor: async () => {
        calls += 1;
        return { item: {} };
      },
    });
    const huge = new File([""], "huge.png", { type: "image/png" });
    Object.defineProperty(huge, "size", { value: 536_870_913 });
    queue.enqueue([huge]);
    expect(calls).toBe(0);
    expect(queue.getSnapshot()[0].status).toBe("error");
  });
});
