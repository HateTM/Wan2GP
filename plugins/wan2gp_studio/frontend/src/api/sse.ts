import { apiUrl } from "./client";

export interface SseMessage {
  id: number;
  data: unknown;
}

export interface SseOptions {
  onMessage: (event: SseMessage) => void;
  onEnd?: () => void;
  onError?: (err: Event) => void;
  /** Called once when maxReconnectAttempts is exhausted and the stream gives up permanently. */
  onGiveUp?: () => void;
  initialCursor?: number;
  reconnectMs?: number;
  maxReconnectAttempts?: number;
}

interface MinimalEventSource {
  onmessage: ((event: MessageEvent) => void) | null;
  onerror: ((event: Event) => void) | null;
  addEventListener: (type: string, listener: () => void) => void;
  close: () => void;
}

type EventSourceFactory = (url: string) => MinimalEventSource;

const defaultFactory: EventSourceFactory = (url) => new EventSource(url);

/**
 * SSE wrapper over browser EventSource.
 *
 * - Manual reconnects pass the last seen event id via `?cursor=` (EventSource
 *   cannot set the `Last-Event-ID` header itself; browser-initiated reconnects
 *   on the same socket send `Last-Event-ID` natively).
 * - On server `event: end` the socket is closed and marked closed BEFORE any
 *   reconnect logic runs, preventing endless reconnect loops on finished jobs.
 * - Every handler closes over its own socket instance (`current`), never over
 *   the mutable outer variable.
 */
export function connectSseWithFactory(
  path: string,
  opts: SseOptions,
  factory: EventSourceFactory,
): () => void {
  let cursor = opts.initialCursor ?? 0;
  let closed = false;
  let current: MinimalEventSource | null = null;
  let timer: ReturnType<typeof setTimeout> | null = null;
  let attempts = 0;
  const baseDelay = opts.reconnectMs ?? 1500;
  const maxAttempts = opts.maxReconnectAttempts ?? 5;

  const scheduleReconnect = () => {
    if (closed || timer !== null) return;
    if (attempts >= maxAttempts) {
      closed = true;
      opts.onGiveUp?.();
      return;
    }
    attempts += 1;
    const delay = Math.min(baseDelay * Math.pow(1.5, attempts - 1), 10000);
    timer = setTimeout(() => {
      timer = null;
      open();
    }, delay);
  };

  const open = () => {
    if (closed) return;
    const sep = path.includes("?") ? "&" : "?";
    const socket = factory(`${apiUrl(path)}${sep}cursor=${cursor}`);
    current = socket;

    socket.onmessage = (event) => {
      if (closed || current !== socket) return;
      attempts = 0; // a live frame proves the stream is healthy again
      const parsedId = Number(event.lastEventId || 0);
      if (Number.isFinite(parsedId) && parsedId > cursor) cursor = parsedId;
      let payload: unknown = event.data;
      try {
        payload = JSON.parse(event.data);
      } catch {
        payload = event.data;
      }
      opts.onMessage({ id: cursor, data: payload });
    };

    socket.addEventListener("end", () => {
      if (closed) return;
      closed = true;
      socket.close();
      if (timer !== null) {
        clearTimeout(timer);
        timer = null;
      }
      opts.onEnd?.();
    });

    socket.onerror = (err) => {
      if (closed || current !== socket) return;
      socket.close();
      opts.onError?.(err);
      scheduleReconnect();
    };
  };

  open();

  return () => {
    closed = true;
    if (timer !== null) {
      clearTimeout(timer);
      timer = null;
    }
    current?.close();
  };
}

export function connectSse(path: string, opts: SseOptions): () => void {
  return connectSseWithFactory(path, opts, defaultFactory);
}
