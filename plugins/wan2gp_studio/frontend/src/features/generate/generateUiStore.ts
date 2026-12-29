import { createStore } from "zustand/vanilla";
import { useStore } from "zustand";

export interface PendingAttachment {
  path: string;
  key: string;
  id?: string | null;
  name?: string;
}

export interface GenerateDraft {
  modelType: string;
  settings: Record<string, unknown>;
  presetId: string;
  updatedAt: number;
}

interface GenerateUiShape {
  selectedModel: string | null;
  setSelectedModel: (modelType: string | null) => void;
  pendingAttachments: PendingAttachment[];
  queueAttachments: (items: PendingAttachment[]) => void;
  clearPendingAttachments: () => void;
  draft: GenerateDraft | null;
  saveDraft: (draft: Omit<GenerateDraft, "updatedAt">) => void;
  clearDraft: () => void;
  pendingPresetId: string | null;
  setPendingPresetId: (presetId: string | null) => void;
  pendingPrompt: string | null;
  queuePrompt: (prompt: string) => void;
  clearPendingPrompt: () => void;
}

const STORAGE_KEY = "studio.generate.modelType";
const DRAFT_KEY = "studio.generate.draft.v1";

function readDraft(): GenerateDraft | null {
  if (typeof sessionStorage === "undefined") return null;
  try {
    const raw = sessionStorage.getItem(DRAFT_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw) as Partial<GenerateDraft> | null;
    if (
      !parsed
      || typeof parsed.modelType !== "string"
      || !parsed.modelType
      || !parsed.settings
      || typeof parsed.settings !== "object"
      || Array.isArray(parsed.settings)
    ) {
      return null;
    }
    return {
      modelType: parsed.modelType,
      settings: parsed.settings as Record<string, unknown>,
      presetId: typeof parsed.presetId === "string" ? parsed.presetId : "",
      updatedAt: typeof parsed.updatedAt === "number" ? parsed.updatedAt : Date.now(),
    };
  } catch {
    return null;
  }
}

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
  draft: readDraft(),
  saveDraft: (draft) => {
    const next: GenerateDraft = { ...draft, updatedAt: Date.now() };
    try {
      sessionStorage.setItem(DRAFT_KEY, JSON.stringify(next));
    } catch {
      // storage may be unavailable; keep the in-memory draft
    }
    set({ draft: next });
  },
  clearDraft: () => {
    try {
      sessionStorage.removeItem(DRAFT_KEY);
    } catch {
      // ignore storage failures
    }
    set({ draft: null });
  },
  pendingPresetId: null,
  setPendingPresetId: (presetId) => set({ pendingPresetId: presetId }),
  pendingPrompt: null,
  queuePrompt: (prompt) => set({ pendingPrompt: prompt }),
  clearPendingPrompt: () => set({ pendingPrompt: null }),
}));

export function useGenerateUiStore<T>(selector: (s: GenerateUiShape) => T): T {
  return useStore(generateUiStore, selector);
}
