import { createStore } from "zustand/vanilla";
import { useStore } from "zustand";
import type { ScenePoseState } from "../scene-studio/types";

export interface PendingAttachment {
  path: string;
  key: string;
  id?: string | null;
  name?: string;
}

export interface SceneHandoff {
  prompt: string;
  imageRefs: string[];
  startImage?: string | null;
  droppedRefs?: boolean;
  droppedStartImage?: boolean;
  pose?: ScenePoseState | null;
  poses?: ScenePoseState[];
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
  drafts: Record<string, GenerateDraft>;
  saveDraft: (draft: Omit<GenerateDraft, "updatedAt">) => void;
  clearDraft: (modelType?: string) => void;
  pendingPresetId: string | null;
  setPendingPresetId: (presetId: string | null) => void;
  pendingSceneHandoff: SceneHandoff | null;
  queueSceneHandoff: (handoff: SceneHandoff) => void;
  clearSceneHandoff: () => void;
}

const STORAGE_KEY = "studio.generate.modelType";
const DRAFTS_KEY = "studio.generate.drafts.v1";

function parseDraft(value: unknown): GenerateDraft | null {
  if (!value || typeof value !== "object" || Array.isArray(value)) return null;
  const parsed = value as Partial<GenerateDraft>;
  if (
    typeof parsed.modelType !== "string"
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
}

function readDrafts(): Record<string, GenerateDraft> {
  if (typeof sessionStorage === "undefined") return {};
  const drafts: Record<string, GenerateDraft> = {};
  try {
    const raw = sessionStorage.getItem(DRAFTS_KEY);
    if (raw) {
      const parsed = JSON.parse(raw) as Record<string, unknown> | null;
      if (parsed && typeof parsed === "object" && !Array.isArray(parsed)) {
        for (const value of Object.values(parsed)) {
          const draft = parseDraft(value);
          if (draft) drafts[draft.modelType] = draft;
        }
      }
    }
  } catch {
    return drafts;
  }
  return drafts;
}

function latestDraft(drafts: Record<string, GenerateDraft>): GenerateDraft | null {
  let latest: GenerateDraft | null = null;
  for (const draft of Object.values(drafts)) {
    if (!latest || draft.updatedAt > latest.updatedAt) latest = draft;
  }
  return latest;
}

export const generateUiStore = createStore<GenerateUiShape>((set) => {
  const initialDrafts = readDrafts();
  return {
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
    draft: latestDraft(initialDrafts),
    drafts: initialDrafts,
    saveDraft: (draft) => {
      const next: GenerateDraft = { ...draft, updatedAt: Date.now() };
      set((state) => {
        // Older tabs share one draft per model; avoid resurrecting a stale model entry.
        const drafts = { ...state.drafts, [next.modelType]: next };
        try {
          sessionStorage.setItem(DRAFTS_KEY, JSON.stringify(drafts));
        } catch {
          // storage may be unavailable; keep the in-memory draft
        }
        return { drafts, draft: next };
      });
    },
    clearDraft: (modelType) => {
      set((state) => {
        const drafts = { ...state.drafts };
        if (modelType) delete drafts[modelType];
        else for (const key of Object.keys(drafts)) delete drafts[key];
        try {
          if (Object.keys(drafts).length) sessionStorage.setItem(DRAFTS_KEY, JSON.stringify(drafts));
          else sessionStorage.removeItem(DRAFTS_KEY);
        } catch {
          // ignore storage failures
        }
        return { drafts, draft: latestDraft(drafts) };
      });
    },
  pendingPresetId: null,
  setPendingPresetId: (presetId) => set({ pendingPresetId: presetId }),
  pendingSceneHandoff: null,
  queueSceneHandoff: (handoff) => set({ pendingSceneHandoff: handoff }),
  clearSceneHandoff: () => set({ pendingSceneHandoff: null }),
  };
});

export function useGenerateUiStore<T>(selector: (s: GenerateUiShape) => T): T {
  return useStore(generateUiStore, selector);
}
