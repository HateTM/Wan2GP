import { afterEach, beforeEach, describe, expect, it } from "vitest";
import {
  MAX_SCENE_HISTORY,
  SCENE_HISTORY_STORAGE_KEY,
  clearSceneHistory,
  deleteSceneHistoryEntry,
  loadSceneHistory,
  mergeSceneHistory,
  normalizeSceneHistory,
  pushSceneHistory,
  sceneResultVersions,
  serializeSceneHistoryEntry,
  type SceneHistoryEntry,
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
    startImage: "",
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
    expect(loaded[0].startImage).toBe("");
    expect(loaded[1].result).toBeNull();
  });

  it("persists the start frame through snapshots, backend entries and serialization", () => {
    const pushed = pushSceneHistory([], snapshot({ startImage: "/assets/start.png" }), "Scene");
    expect(pushed[0].startImage).toBe("/assets/start.png");
    expect(loadSceneHistory()[0].startImage).toBe("/assets/start.png");

    const remote = normalizeSceneHistory([
      {
        id: "hist-start",
        at: 1767000000000,
        label: "Start frame",
        form: {},
        text: "Prompt",
        refs: [],
        startImage: "images/start.png",
      },
      {
        id: "hist-object-start",
        at: 1767000001000,
        label: "Start frame object",
        form: {},
        text: "Prompt",
        refs: [],
        startImage: { path: "images/object-start.png" },
      },
    ]);
    expect(remote[0].startImage).toBe("images/start.png");
    expect(remote[1].startImage).toBe("images/object-start.png");
    expect(serializeSceneHistoryEntry(remote[0]).startImage).toBe("images/start.png");
  });

  it("normalizes backend entries and serializes them for the API", () => {
    const remote = normalizeSceneHistory([
      {
        id: "hist-1",
        at: 1767000000000,
        label: "Enhanced",
        form: { cast: "fm", toys: true },
        text: "Backend prompt",
        refs: ["images/a.png"],
        pose: null,
        extraPoses: [],
        result: null,
      },
      { id: "hist-1", at: 1, label: "Duplicate", text: "Ignore me" },
      { id: "", at: 2, label: "No id", text: "Ignore me" },
      { id: "hist-2", at: 3, label: "No text" },
    ]);
    expect(remote).toHaveLength(1);
    expect(remote[0]).toMatchObject({
      id: "hist-1",
      label: "Enhanced",
      prompt: "Backend prompt",
      form: { cast: "fm", toys: true },
      refs: [{ path: "images/a.png", name: "a.png" }],
      pose: null,
      extraPoses: [],
      result: null,
    });
    const serialized = serializeSceneHistoryEntry(remote[0]);
    expect(serialized.text).toBe("Backend prompt");
    expect(serialized.prompt).toBeUndefined();
    expect(serialized.id).toBe("hist-1");
    expect(serialized.refs).toEqual(["images/a.png"]);
  });

  it("lists result versions once, bound to the producing scene snapshot", () => {
    const result = {
      jobId: "job-1",
      modelType: "h3",
      modelName: "H3 Ref2VA",
      kind: "video" as const,
      path: "/assets/out-1.mp4",
      at: 2000,
    };
    const secondResult = {
      jobId: "job-2",
      modelType: "h3",
      modelName: "H3 Ref2VA",
      kind: "image" as const,
      path: "/assets/out-2.png",
      at: 4000,
    };
    const entries: SceneHistoryEntry[] = [
      { id: "later", at: 3500, label: "Later edit", ...snapshot({ prompt: "Edited prompt", result }) },
      { id: "second", at: 4000, label: "Generation result", ...snapshot({ prompt: "Second prompt", result: secondResult }) },
      { id: "produced", at: 2500, label: "Generation result", ...snapshot({ prompt: "Producing prompt", result }) },
      { id: "plain", at: 1000, label: "Scene", ...snapshot() },
    ];
    const versions = sceneResultVersions(entries);
    expect(versions.map((item) => item.result.path)).toEqual(["/assets/out-2.png", "/assets/out-1.mp4"]);
    expect(versions[1].entry.id).toBe("produced");
    expect(versions[1].entry.prompt).toBe("Producing prompt");
  });

  it("merges remote and local history by id and reports unsynced local entries", () => {
    const localFirst = pushSceneHistory([], snapshot({ prompt: "Local older" }), "Local older");
    const localSecond = pushSceneHistory(localFirst, snapshot({ prompt: "Local newer" }), "Local newer");
    // Exercise stable tie ordering independent of the wall clock.
    localSecond[0].at = localFirst[0].at;
    const remoteEntry = {
      ...localFirst[0],
      id: "remote-only",
      at: localFirst[0].at + 5000,
      prompt: "Remote prompt",
    };
    const remoteDuplicate = {
      ...localFirst[0],
      prompt: "Remote wins",
    };
    const merged = mergeSceneHistory([remoteEntry, remoteDuplicate], localSecond);
    expect(merged.entries.map((entry) => entry.id)).toEqual([
      "remote-only",
      localFirst[0].id,
      localSecond[0].id,
    ]);
    expect(merged.entries[1].prompt).toBe("Remote wins");
    expect(merged.missingLocal.map((entry) => entry.id)).toEqual([localSecond[0].id]);
  });
});
