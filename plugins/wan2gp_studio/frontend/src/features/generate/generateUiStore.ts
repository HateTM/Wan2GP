import { createStore } from "zustand/vanilla";
import { useStore } from "zustand";

export interface PendingAttachment {
  path: string;
  key: string;
  id?: string | null;
  name?: string;
}

interface GenerateUiShape {
  selectedModel: string | null;
  setSelectedModel: (modelType: string | null) => void;
  pendingAttachments: PendingAttachment[];
  queueAttachments: (items: PendingAttachment[]) => void;
  clearPendingAttachments: () => void;
}

const STORAGE_KEY = "studio.generate.modelType";

export const generateUiStore = createStore<GenerateUiShape>((set) => ({
  selectedModel: null,
  setSelectedModel: (modelType) => {
    if (modelType) {
      try {
        localStorage.setItem(STORAGE_KEY, modelType);
      } catch {
        // storage may be unavailable; non-fatal
      }
    }
    set({ selectedModel: modelType });
  },
  pendingAttachments: [],
  queueAttachments: (items) =>
    set((state) => ({ pendingAttachments: [...state.pendingAttachments, ...items] })),
  clearPendingAttachments: () => set({ pendingAttachments: [] }),
}));

export function useGenerateUiStore<T>(selector: (s: GenerateUiShape) => T): T {
  return useStore(generateUiStore, selector);
}
