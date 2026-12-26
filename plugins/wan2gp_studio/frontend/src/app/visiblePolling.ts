// Visibility-gated polling helpers shared by TanStack Query refetchInterval callbacks.
// TanStack re-evaluates functional refetchInterval on every tick and on visibilitychange.
import { focusManager } from "@tanstack/react-query";

// In a WanGP tab this page is a same-origin iframe: hiding that tab leaves document.visibilityState "visible", so
// the host announces it with {wangpWebView: "hidden" | "shown"} (shared/gradio/app_navigation.js).
let hiddenByHost = false;

export function isDocumentVisible(visibility?: string): boolean {
  if (hiddenByHost) return false;
  if (typeof visibility === "string") return visibility === "visible";
  if (typeof document === "undefined") return true;
  return document.visibilityState !== "hidden";
}

export function visibleIntervalMs(intervalMs: number): () => number | false {
  return () => (isDocumentVisible() ? intervalMs : false);
}

interface HostBridgeTarget {
  addEventListener(type: "message", listener: (event: MessageEvent) => void): void;
  removeEventListener(type: "message", listener: (event: MessageEvent) => void): void;
  readonly parent: unknown; // the WanGP page while embedded
  readonly location: { origin: string };
  readonly document: { dispatchEvent(event: Event): void };
}

/** Pauses every visibility-gated poll while the WanGP tab holding this page is hidden. Returns the teardown. */
export function followHostVisibility(target: HostBridgeTarget = window): () => void {
  const onMessage = (event: MessageEvent) => {
    if (event.source !== target.parent || event.origin !== target.location.origin) return;
    const state = (event.data as { wangpWebView?: unknown } | null)?.wangpWebView;
    const hide = state === "hidden";
    if ((!hide && state !== "shown") || hide === hiddenByHost) return;
    hiddenByHost = hide;
    // undefined hands the decision back to document.visibilityState; the event re-reads it where polls are keyed on it.
    focusManager.setFocused(hide ? false : undefined);
    target.document.dispatchEvent(new Event("visibilitychange"));
  };
  target.addEventListener("message", onMessage);
  return () => target.removeEventListener("message", onMessage);
}
