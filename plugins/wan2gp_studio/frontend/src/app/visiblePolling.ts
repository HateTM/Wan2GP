// Visibility-gated polling helpers shared by TanStack Query refetchInterval callbacks.
// TanStack re-evaluates functional refetchInterval on every tick and on visibilitychange.

export function isDocumentVisible(visibility?: string): boolean {
  if (typeof visibility === "string") return visibility === "visible";
  if (typeof document === "undefined") return true;
  return document.visibilityState !== "hidden";
}

export function visibleIntervalMs(intervalMs: number): () => number | false {
  return () => (isDocumentVisible() ? intervalMs : false);
}
