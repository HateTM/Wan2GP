import { create } from "zustand";

export interface PendingWorkflowMedia {
  path: string;
  kind: string;
  name?: string;
  id?: string | null;
}

interface WorkflowUiShape {
  pendingMedia: PendingWorkflowMedia[];
  queueMedia: (items: PendingWorkflowMedia[]) => void;
  clearPendingMedia: () => void;
  pendingGraph: Record<string, unknown> | null;
  pendingRunId: string | null;
  requestOpenGraph: (graph: Record<string, unknown> | null, runId?: string | null) => void;
  clearPendingLoad: () => void;
  sideCollapsed: boolean;
  panelCollapsed: boolean;
  toggleSide: () => void;
  togglePanel: () => void;
}

export const useWorkflowUiStore = create<WorkflowUiShape>((set) => ({
  pendingMedia: [],
  queueMedia: (items) => set((s) => ({ pendingMedia: [...s.pendingMedia, ...items] })),
  clearPendingMedia: () => set({ pendingMedia: [] }),
  pendingGraph: null,
  pendingRunId: null,
  requestOpenGraph: (graph, runId = null) => set({ pendingGraph: graph, pendingRunId: runId }),
  clearPendingLoad: () => set({ pendingGraph: null, pendingRunId: null }),
  sideCollapsed: false,
  panelCollapsed: false,
  toggleSide: () => set((s) => ({ sideCollapsed: !s.sideCollapsed })),
  togglePanel: () => set((s) => ({ panelCollapsed: !s.panelCollapsed })),
}));
