import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { connectSseWithFactory } from "../sse";

class FakeEventSource {
  static instances: FakeEventSource[] = [];
  onmessage: ((event: MessageEvent) => void) | null = null;
  onerror: ((event: Event) => void) | null = null;
  closed = false;
  private listeners: Record<string, Array<() => void>> = {};

  constructor(public readonly url: string) {
    FakeEventSource.instances.push(this);
  }

  addEventListener(type: string, listener: () => void): void {
    (this.listeners[type] ||= []).push(listener);
  }

  emitEnd(): void {
    for (const fn of this.listeners["end"] || []) fn();
  }

  close(): void {
    this.closed = true;
  }
}

describe("connectSse", () => {
  beforeEach(() => {
    FakeEventSource.instances = [];
    vi.useFakeTimers();
  });

  afterEach(() => {
    vi.useRealTimers();
  });

  it("reconnects with cursor query param and closes permanently on server end", () => {
    const onEnd = vi.fn();
    const ids: number[] = [];
    const close = connectSseWithFactory(
      "jobs/j1/events",
      {
        onMessage: (event) => ids.push(event.id),
        onEnd,
        reconnectMs: 1000,
      },
      (url) => new FakeEventSource(url),
    );

    expect(FakeEventSource.instances).toHaveLength(1);
    const first = FakeEventSource.instances[0];
    expect(first.url.endsWith("jobs/j1/events?cursor=0")).toBe(true);

    first.onmessage?.({ data: JSON.stringify({ kind: "progress" }), lastEventId: "7" } as unknown as MessageEvent);
    expect(ids).toEqual([7]);

    first.onerror?.(new Event("error"));
    expect(first.closed).toBe(true);
    expect(FakeEventSource.instances).toHaveLength(1);

    vi.advanceTimersByTime(1000);
    expect(FakeEventSource.instances).toHaveLength(2);
    const second = FakeEventSource.instances[1];
    expect(second.url).toContain("cursor=7");

    second.emitEnd();
    expect(onEnd).toHaveBeenCalledTimes(1);
    expect(second.closed).toBe(true);

    second.onerror?.(new Event("error"));
    vi.advanceTimersByTime(60000);
    expect(FakeEventSource.instances).toHaveLength(2);
    close();
  });

  it("uses &cursor= when path already has query and stops timer on dispose", () => {
    const close = connectSseWithFactory(
      "graph/runs/r1/events?full=1",
      { onMessage: () => undefined, reconnectMs: 500 },
      (url) => new FakeEventSource(url),
    );
    const first = FakeEventSource.instances[0];
    expect(first.url).toContain("?full=1&cursor=0");
    first.onerror?.(new Event("error"));

    close();
    vi.advanceTimersByTime(10000);
    expect(FakeEventSource.instances).toHaveLength(1);
  });

  it("stops reconnecting after maxReconnectAttempts and notifies onGiveUp once", () => {
    const onGiveUp = vi.fn();
    const onEnd = vi.fn();
    connectSseWithFactory(
      "jobs/j2/events",
      { onMessage: () => undefined, reconnectMs: 100, maxReconnectAttempts: 3, onGiveUp, onEnd },
      (url) => new FakeEventSource(url),
    );
    // Initial + up to 3 reconnect attempts that all immediately fail with no message in between
    for (let i = 0; i < 10; i++) {
      const latest = FakeEventSource.instances[FakeEventSource.instances.length - 1];
      latest.onerror?.(new Event("error"));
      vi.advanceTimersByTime(60000);
    }
    // 1 initial open + 3 reconnect opens; give-up is reported once, without pretending it was a clean end.
    expect(FakeEventSource.instances.length).toBe(4);
    expect(onGiveUp).toHaveBeenCalledTimes(1);
    expect(onEnd).not.toHaveBeenCalled();
  });
});

describe("connectSse multiple drop-and-resume cycles", () => {
  beforeEach(() => {
    FakeEventSource.instances = [];
    vi.useFakeTimers();
  });

  afterEach(() => {
    vi.useRealTimers();
  });

  it("never duplicates event ids across repeated reconnects with ?cursor= and ends exactly once", () => {
    const received: number[] = [];
    const onEnd = vi.fn();
    const close = connectSseWithFactory(
      "graph/runs/r9/events",
      { onMessage: (m) => received.push(m.id), onEnd, reconnectMs: 100 },
      (url) => new FakeEventSource(url),
    );

    const emitId = (socket: FakeEventSource, id: number) =>
      socket.onmessage?.({ data: JSON.stringify({ id }), lastEventId: String(id) } as unknown as MessageEvent);

    // Socket 1 receives 10, 11 then drops; socket 2 gets cursor=11 and receives 12, 13 then drops;
    // socket 3 gets cursor=13 and receives 14 then server end.
    emitId(FakeEventSource.instances[0], 10);
    emitId(FakeEventSource.instances[0], 11);
    FakeEventSource.instances[0].onerror?.(new Event("error"));
    vi.advanceTimersByTime(120);

    expect(FakeEventSource.instances).toHaveLength(2);
    expect(FakeEventSource.instances[1].url).toContain("cursor=11");

    emitId(FakeEventSource.instances[1], 12);
    emitId(FakeEventSource.instances[1], 13);
    FakeEventSource.instances[1].onerror?.(new Event("error"));
    vi.advanceTimersByTime(200);

    expect(FakeEventSource.instances).toHaveLength(3);
    expect(FakeEventSource.instances[2].url).toContain("cursor=13");

    emitId(FakeEventSource.instances[2], 14);
    FakeEventSource.instances[2].emitEnd();
    FakeEventSource.instances[2].emitEnd(); // duplicate end frame must not fire onEnd twice

    expect(received).toEqual([10, 11, 12, 13, 14]);
    expect(new Set(received).size).toBe(received.length);
    expect(onEnd).toHaveBeenCalledTimes(1);
    expect(FakeEventSource.instances[2].closed).toBe(true);
    close();
  });
});
