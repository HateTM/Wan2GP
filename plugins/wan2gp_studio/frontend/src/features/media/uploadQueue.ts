// Concurrency-limited upload queue (max 2 simultaneous XHR by default), pure and unit-testable.
import { validateMediaFile, type ExpectedMediaKind } from "../parameters/mediaRoles";

export type UploadStatus = "pending" | "uploading" | "done" | "error" | "cancelled";

export interface UploadItem {
  id: string;
  file: File;
  name: string;
  size: number;
  status: UploadStatus;
  progress: number;
  error?: string;
  resultPath?: string;
  resultId?: string | null;
}

export type UploadExecutor = (
  file: File,
  onProgress: (percent: number) => void,
  signal: AbortSignal,
) => Promise<{ item: Record<string, unknown> }>;

export interface UploadQueueOptions {
  concurrency?: number;
  expectedKind?: ExpectedMediaKind;
  executor: UploadExecutor;
  onDrain?: (items: UploadItem[]) => void;
}

let seq = 0;

export class UploadQueue {
  private items: UploadItem[] = [];
  private controllers = new Map<string, AbortController>();
  private activeIds = new Set<string>();
  private listeners = new Set<() => void>();
  private dirtyBatch = false;
  private disposed = false;
  private options: UploadQueueOptions;
  readonly concurrency: number;

  constructor(options: UploadQueueOptions) {
    this.options = options;
    this.concurrency = Math.max(1, Math.floor(options.concurrency ?? 2));
  }

  subscribe = (listener: () => void): (() => void) => {
    this.listeners.add(listener);
    return () => {
      this.listeners.delete(listener);
    };
  };

  getSnapshot = (): UploadItem[] => this.items;

  private emit() {
    for (const l of this.listeners) l();
  }

  private replace(id: string, patch: Partial<UploadItem>) {
    let changed = false;
    this.items = this.items.map((item) => {
      if (item.id !== id) return item;
      changed = true;
      return { ...item, ...patch };
    });
    if (changed) this.emit();
  }

  enqueue(files: FileList | File[]): UploadItem[] {
    if (this.disposed) return [];
    const list = Array.from(files);
    const added: UploadItem[] = [];
    for (const file of list) {
      seq += 1;
      const check = validateMediaFile(file, this.options.expectedKind ?? "any");
      const entry: UploadItem = {
        id: `upl-${Date.now()}-${seq}`,
        file,
        name: file.name,
        size: file.size,
        status: check.ok ? "pending" : "error",
        progress: 0,
        ...(!check.ok ? { error: check.error } : {}),
      };
      added.push(entry);
      this.items = [...this.items, entry];
    }
    if (added.some((item) => item.status === "pending")) this.dirtyBatch = true;
    this.emit();
    this.pump();
    return added;
  }

  cancel(id: string): void {
    const item = this.items.find((i) => i.id === id);
    if (!item) return;
    if (item.status === "pending") {
      this.replace(id, { status: "cancelled" });
      this.checkDrain();
      this.pump();
    } else if (item.status === "uploading") {
      // Abort closes the underlying XHR synchronously; status is finalized in the promise handler.
      this.controllers.get(id)?.abort();
    }
  }

  retry(id: string): void {
    if (this.disposed) return;
    const item = this.items.find((i) => i.id === id);
    if (!item || (item.status !== "error" && item.status !== "cancelled")) return;
    const check = validateMediaFile(item.file, this.options.expectedKind ?? "any");
    if (!check.ok) {
      this.replace(id, { status: "error", error: check.error });
      return;
    }
    this.dirtyBatch = true;
    this.replace(id, { status: "pending", progress: 0, error: undefined });
    this.pump();
  }

  clearFinished(): void {
    this.items = this.items.filter((item) => item.status === "uploading" || item.status === "pending");
    this.emit();
  }

  activeCount(): number {
    return this.activeIds.size;
  }

  dispose(): void {
    if (this.disposed) return;
    this.disposed = true;
    for (const controller of this.controllers.values()) controller.abort();
    this.controllers.clear();
    this.items = this.items.map((item) =>
      item.status === "pending" ? { ...item, status: "cancelled" as const } : item,
    );
    this.emit();
    this.listeners.clear();
  }

  private pump(): void {
    if (this.disposed) return;
    while (!this.disposed && this.activeIds.size < this.concurrency) {
      const next = this.items.find((item) => item.status === "pending");
      if (!next) break;
      const id = next.id;
      this.activeIds.add(id);
      const controller = new AbortController();
      this.controllers.set(id, controller);
      this.replace(id, { status: "uploading", progress: 0, error: undefined });

      this.options
        .executor(
          next.file,
          (pct) => {
            if (!this.activeIds.has(id)) return;
            const cleanPct = Math.max(0, Math.min(100, Math.round(pct)));
            const current = this.items.find((i) => i.id === id);
            if (current && current.status === "uploading") this.replace(id, { progress: cleanPct });
          },
          controller.signal,
        )
        .then((response) => {
          const path = String(response.item?.path || "");
          const resultId = response.item?.id ? String(response.item.id) : null;
          this.replace(id, { status: "done", progress: 100, resultPath: path, resultId });
        })
        .catch((error) => {
          if (controller.signal.aborted || (error as { name?: string })?.name === "AbortError") {
            this.replace(id, { status: "cancelled", error: "Upload cancelled" });
          } else {
            this.replace(id, { status: "error", error: error instanceof Error ? error.message : String(error) });
          }
        })
        .finally(() => {
          this.activeIds.delete(id);
          this.controllers.delete(id);
          if (this.disposed) return;
          this.checkDrain();
          this.pump();
        });
    }
  }

  private checkDrain(): void {
    if (this.activeIds.size === 0 && !this.items.some((item) => item.status === "pending") && this.dirtyBatch) {
      this.dirtyBatch = false;
      this.options.onDrain?.(this.items.slice());
    }
  }
}
