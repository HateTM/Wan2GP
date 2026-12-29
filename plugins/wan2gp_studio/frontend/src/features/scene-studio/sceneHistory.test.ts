import { afterEach, beforeEach, describe, expect, it } from "vitest";
import {
  MAX_SCENE_HISTORY,
  SCENE_HISTORY_STORAGE_KEY,
  clearSceneHistory,
  deleteSceneHistoryEntry,
  loadSceneHistory,
  pushSceneHistory,
  type SceneSnapshot,
} from "./sceneHistory";

function memoryStorage(): Storage {
  const data = new Map<string, string>();
  return {
    get length() {
      return data.size;
    },
    clear: () => data.clear(),
    getItem: (key: string) => data.get(key) ?? null,
    key: (index: number) => Array.from(data.keys())[index] ?? null,
    removeItem: (key: string) => {
      data.delete(key);
    },
    setItem: (key: string, value: string) => {
      data.set(key, String(value));
    },
  };
}

function snapshot(overrides: Partial<SceneSnapshot> = {}): SceneSnapshot {
  return {
    form: { cast: "fm", mode: "seq" },
    prompt: "Scene prompt",
    refs: [{ path: "/assets/ref.png", name: "ref.png" }],
    pose: null,
    extraPoses: [],
    result: null,
    ...overrides,
  };
}

describe("scene history", () => {
  let original: unknown;

  beforeEach(() => {
    original = (globalThis as { localStorage?: unknown }).localStorage;
    (globalThis as { localStorage?: unknown }).localStorage = memoryStorage();
  });

  afterEach(() => {
    if (original === undefined) delete (globalThis as { localStorage?: unknown }).localStorage;
    else (globalThis as { localStorage?: unknown }).localStorage = original;
  });

  it("pushes, loads, deletes and clears snapshots", () => {
    const first = pushSceneHistory([], snapshot(), "New scene");
    expect(first).toHaveLength(1);
    const second = pushSceneHistory(first, snapshot({ prompt: "Second" }), "Enhanced");
    expect(second).toHaveLength(2);
    expect(second[0].label).toBe("Enhanced");
    expect(second[0].prompt).toBe("Second");

    const loaded = loadSceneHistory();
    expect(loaded).toHaveLength(2);
    expect(loaded[0].form).toEqual({ cast: "fm", mode: "seq" });
    expect(loaded[1].prompt).toBe("Scene prompt");

    const afterDelete = deleteSceneHistoryEntry(loaded, loaded[0].id);
    expect(afterDelete).toHaveLength(1);
    expect(loadSceneHistory()).toHaveLength(1);

    expect(clearSceneHistory()).toEqual([]);
    expect(loadSceneHistory()).toEqual([]);
  });

  it("dedupes identical consecutive snapshots and caps the list", () => {
    const first = pushSceneHistory([], snapshot(), "Scene");
    expect(pushSceneHistory(first, snapshot(), "Scene again")).toBe(first);
    let current = first;
    for (let index = 0; index < MAX_SCENE_HISTORY + 3; index += 1) {
      current = pushSceneHistory(current, snapshot({ prompt: `Prompt ${index}` }), `Step ${index}`);
    }
    expect(current).toHaveLength(MAX_SCENE_HISTORY);
    expect(current[0].prompt).toBe(`Prompt ${MAX_SCENE_HISTORY + 2}`);
  });

  it("ignores corrupt storage and invalid entries", () => {
    localStorage.setItem(SCENE_HISTORY_STORAGE_KEY, "{bad json");
    expect(loadSceneHistory()).toEqual([]);
    localStorage.setItem(SCENE_HISTORY_STORAGE_KEY, JSON.stringify([
      null,
      { id: "", label: "missing id", prompt: "x" },
      { id: "ok", at: 5, label: "Valid", prompt: "hello", refs: [{ path: "/a.png" }, { path: "/a.png" }] },
      { id: "ok", at: 6, label: "Duplicate", prompt: "dup" },
      { id: "bad-result", at: 7, label: "Bad result", prompt: "x", result: { jobId: 1 } },
    ]));
    const loaded = loadSceneHistory();
    expect(loaded).toHaveLength(2);
    expect(loaded[0].label).toBe("Valid");
    expect(loaded[0].refs).toEqual([{ path: "/a.png", name: "a.png" }]);
    expect(loaded[1].result).toBeNull();
  });
});
