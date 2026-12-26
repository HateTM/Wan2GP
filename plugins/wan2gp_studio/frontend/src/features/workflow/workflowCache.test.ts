import { describe, expect, it } from "vitest";
import type { Edge } from "@xyflow/react";
import type { GraphCacheCheckResponse } from "../../api/graphs";
import { createGraphStore } from "./graphStore";
import type { StudioFlowNode } from "./reactFlowAdapter";
import {
  REUSE_CACHED_SETTING,
  cacheCheckKey,
  cachedNodeIds,
  loadReuseCached,
  nodeStateLabel,
  saveReuseCached,
} from "./workflowCache";

function node(id: string, nodeType = "generate_image", params: Record<string, unknown> = {}): StudioFlowNode {
  return {
    id,
    type: "studioNode",
    position: { x: 0, y: 0 },
    data: { label: id, title: id, nodeType, enabled: true, params, ports: {} },
  };
}

function edge(id: string, source: string, sourceHandle: string, target: string, targetHandle: string): Edge {
  return { id, source, target, sourceHandle, targetHandle };
}

function memoryStorage() {
  const data = new Map<string, string>();
  return {
    data,
    getItem: (key: string) => data.get(key) ?? null,
    setItem: (key: string, value: string) => {
      data.set(key, value);
    },
  };
}

describe("cacheCheckKey", () => {
  const nodes = [node("t", "text", { text: "cat" }), node("g", "generate_image", { model_type: "m", seed: 7 })];
  const edges = [edge("e1", "t", "text", "g", "prompt")];

  it("follows what the server hashes and ignores layout, titles and run state", () => {
    const key = cacheCheckKey(nodes, edges);
    const moved: StudioFlowNode[] = [
      { ...nodes[0], position: { x: 900, y: 10 }, data: { ...nodes[0].data, title: "Renamed", label: "Renamed", status: "reused", cached: true } },
      { ...nodes[1], selected: true },
    ];
    expect(cacheCheckKey(moved, edges)).toBe(key);
    expect(cacheCheckKey([{ ...nodes[0], data: { ...nodes[0].data, params: { text: "dog" } } }, nodes[1]], edges)).not.toBe(key);
    expect(cacheCheckKey([nodes[0], { ...nodes[1], data: { ...nodes[1].data, enabled: false } }], edges)).not.toBe(key);
    expect(cacheCheckKey(nodes, [edge("e1", "t", "text", "g", "image_start")])).not.toBe(key);
    expect(cacheCheckKey(nodes, [])).not.toBe(key);
  });

  it("keeps the edge order, as the server does for the values reaching one port", () => {
    const a = node("a", "input_video", { path: "a.mp4" });
    const b = node("b", "input_video", { path: "b.mp4" });
    const c = node("c", "ffmpeg_concat");
    const first = [edge("e1", "a", "video", "c", "videos"), edge("e2", "b", "video", "c", "videos")];
    expect(cacheCheckKey([a, b, c], first)).not.toBe(cacheCheckKey([a, b, c], [...first].reverse()));
  });
});

describe("cachedNodeIds", () => {
  it("collects the nodes the report marks as reusable", () => {
    const report: GraphCacheCheckResponse = {
      nodes: {
        t: { hash: "a", cached: true, volatile: false },
        g: { hash: "b", cached: false, volatile: true },
        p: { hash: "c", cached: true, volatile: false },
      },
    };
    expect([...cachedNodeIds(report)].sort()).toEqual(["p", "t"]);
    expect(cachedNodeIds(undefined).size).toBe(0);
  });
});

describe("nodeStateLabel", () => {
  it("names the states a run reports without running the node", () => {
    expect(nodeStateLabel("reused")).toBe("reused");
    expect(nodeStateLabel("excluded")).toBe("not run");
    expect(nodeStateLabel("done")).toBeUndefined();
  });
});

describe("reuse toggle persistence", () => {
  it("is off until the user turns it on", () => {
    expect(loadReuseCached(null)).toBe(false);
    const storage = memoryStorage();
    expect(loadReuseCached(storage)).toBe(false);
    saveReuseCached(true, storage);
    expect(storage.data.get(REUSE_CACHED_SETTING)).toBe("1");
    expect(loadReuseCached(storage)).toBe(true);
    saveReuseCached(false, storage);
    expect(loadReuseCached(storage)).toBe(false);
    const refusing = { getItem: () => { throw new Error("refused"); }, setItem: () => { throw new Error("refused"); } };
    expect(loadReuseCached(refusing)).toBe(false);
    expect(() => saveReuseCached(true, refusing)).not.toThrow();
  });
});

describe("graphStore cached badges", () => {
  it("marks only the nodes whose cached flag changed and keeps their references otherwise", () => {
    const store = createGraphStore();
    store.getState().setNodes([node("t", "text"), node("g")]);
    const before = store.getState().nodes;
    store.getState().setCachedNodes(new Set(["g"]));
    const marked = store.getState().nodes;
    expect(marked[0]).toBe(before[0]);
    expect(marked[1].data.cached).toBe(true);
    store.getState().setCachedNodes(new Set(["g"]));
    expect(store.getState().nodes).toBe(marked); // nothing changed
    store.getState().setNodeStatus("g", "reused", 100, "out.png");
    expect(store.getState().nodes[1].data.cached).toBe(true); // the badge logic decides what to show
    expect(store.getState().nodes[1].data.status).toBe("reused");
    store.getState().resetRun();
    expect(store.getState().nodes[1].data.status).toBeUndefined();
    expect(store.getState().nodes[1].data.cached).toBe(true);
  });

  it("keeps the reuse toggle across graphs and run resets", () => {
    const store = createGraphStore();
    expect(store.getState().reuseCached).toBe(false);
    store.getState().setReuseCached(true);
    expect(store.getState().reuseCached).toBe(true);
    store.getState().resetRun();
    store.getState().setGraph({ schema: "wan2gp-studio-graph", version: 1, name: "x", nodes: [], edges: [] });
    expect(store.getState().reuseCached).toBe(true);
    store.getState().setReuseCached(false);
    expect(store.getState().reuseCached).toBe(false);
  });
});
