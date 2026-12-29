import { describe, expect, it } from "vitest";
import { EdgeChangeset, NodeChangeset } from "@xyflow/react";
import type { GraphCatalogResponse, GraphIR, GraphIRPort } from "../../api/graphs";
import { createCatalogPortsResolver, irToReactFlow, reactFlowToIr, type PortsResolver } from "./reactFlowAdapter";
import { isValidConnection } from "./validation";
import { createGraphStore } from "./graphStore";

const sampleGraph: GraphIR = {
  schema: "wan2gp-studio-graph",
  version: 1,
  id: "g-test",
  name: "Round trip",
  graph_settings: { unload_models: true },
  nodes: [
    {
      id: "p1",
      type: "text",
      title: "Prompt node",
      enabled: true,
      position: { x: 100, y: 200 },
      params: { text: "sunset" },
    },
    {
      id: "g1",
      type: "generate_image",
      title: "Generator",
      enabled: true,
      position: { x: 420, y: 180 },
      params: {
        model_type: "fake_model",
        prompt: "sunset",
        poseCamera: {
          version: 1,
          mapKind: "pose",
          joints: { shoulderL: { x: 1, y: 2, z: 3 } },
        },
      },
    },
  ],
  edges: [
    { id: "e1", source: { node: "p1", port: "text" }, target: { node: "g1", port: "prompt" } },
  ],
};

const portsResolver: PortsResolver = (nodeType): Record<string, GraphIRPort> =>
  nodeType === "text"
    ? { text: { direction: "out", type: "text" } }
    : {
        prompt: { direction: "in", type: "prompt", optional: true },
        image_start: { direction: "in", type: "image", optional: true, attachment: "image_start" },
        output: { direction: "out", type: "image" },
      };

describe("React Flow IR adapter", () => {
  it("round-trips without losing sourceHandle/targetHandle, position or params.poseCamera", () => {
    const { nodes, edges } = irToReactFlow(sampleGraph, portsResolver);
    expect(edges[0].sourceHandle).toBe("text");
    expect(edges[0].targetHandle).toBe("prompt");
    const back = reactFlowToIr(nodes, edges, sampleGraph);
    expect(back.nodes).toEqual(sampleGraph.nodes);
    expect(back.edges).toEqual(sampleGraph.edges);
    expect(back.graph_settings).toEqual({ unload_models: true });
  });

  it("marks dirty only for structural node/edge changes, not selection or dimensions", () => {
    const store = createGraphStore();
    store.getState().setGraph(sampleGraph, portsResolver);
    expect(store.getState().dirty).toBe(false);

    store.getState().applyNodesChanges(new NodeChangeset([
      { type: "select", id: "p1", selected: true },
      { type: "dimensions", id: "g1", dimensions: { width: 238, height: 140 } },
    ]));
    expect(store.getState().dirty).toBe(false);

    store.getState().applyEdgesChanges(new EdgeChangeset([{ type: "select", id: "e1", selected: true }]));
    expect(store.getState().dirty).toBe(false);

    store.getState().applyNodesChanges(new NodeChangeset([{ type: "position", id: "p1", position: { x: 120, y: 210 } }]));
    expect(store.getState().dirty).toBe(true);

    store.getState().setDirty(false);
    store.getState().applyEdgesChanges(new EdgeChangeset([{ type: "remove", id: "e1" }]));
    expect(store.getState().dirty).toBe(true);
  });

  it("keeps untouched node object references when updating one node status", () => {
    const store = createGraphStore();
    store.getState().setGraph(sampleGraph, portsResolver);
    const before = store.getState().nodes;
    store.getState().setNodeStatus("g1", "running", 25);
    const after = store.getState().nodes;
    expect(after).not.toBe(before);
    expect(after[0]).toBe(before[0]); // untouched node keeps exact reference
    expect(after[1]).not.toBe(before[1]);
    expect(after[1].data.status).toBe("running");
    // Identical repeated update is a no-op and preserves array reference.
    store.getState().setNodeStatus("g1", "running", 25);
    expect(store.getState().nodes).toBe(after);
  });
});

describe("isValidConnection", () => {
  it("rejects self-loops, direct and indirect cycles and incompatible port types", () => {
    const { nodes, edges } = irToReactFlow(sampleGraph, portsResolver);
    // self-loop
    expect(isValidConnection({ source: "g1", target: "g1", sourceHandle: "output", targetHandle: "image_start" }, nodes, edges)).toBe(false);
    // valid connection output(image) -> image_start(image)
    expect(isValidConnection({ source: "g1", target: "p1", sourceHandle: "output", targetHandle: "prompt" }, nodes, edges)).toBe(false); // image -> prompt mismatch
    expect(isValidConnection({ source: "g1", target: "p2" as never, sourceHandle: "output", targetHandle: "prompt" }, nodes, edges)).toBe(false);

    // cycle A -> B -> C -> A
    const nA = { id: "A", data: { ports: { out: { direction: "out" as const, type: "image" }, in: { direction: "in" as const, type: "image" } } } };
    const nB = { id: "B", data: { ports: { out: { direction: "out" as const, type: "image" }, in: { direction: "in" as const, type: "image" } } } };
    const nC = { id: "C", data: { ports: { out: { direction: "out" as const, type: "image" }, in: { direction: "in" as const, type: "image" } } } };
    const threeNodes = [nA, nB, nC];
    const ab = { id: "ab", source: "A", target: "B", sourceHandle: "out", targetHandle: "in" };
    const bc = { id: "bc", source: "B", target: "C", sourceHandle: "out", targetHandle: "in" };
    expect(isValidConnection(ab, threeNodes, [])).toBe(true);
    expect(isValidConnection(bc, threeNodes, [ab])).toBe(true);
    // Indirect cycle C -> A must be rejected when A->B->C already exists.
    expect(isValidConnection({ source: "C", target: "A", sourceHandle: "out", targetHandle: "in" }, threeNodes, [ab, bc])).toBe(false);
    // Direct cycle B -> A rejected too.
    expect(isValidConnection({ source: "B", target: "A", sourceHandle: "out", targetHandle: "in" }, threeNodes, [ab])).toBe(false);
    // Text output to image_start rejected by port type.
    const txtNode = { id: "T", data: { ports: { text: { direction: "out" as const, type: "text" } } } };
    expect(isValidConnection({ source: "T", target: "A", sourceHandle: "text", targetHandle: "in" }, [...threeNodes, txtNode], [])).toBe(false);
  });
});

describe("model-aware portsResolver and graphStore port sync", () => {
  const mockCatalog: GraphCatalogResponse = {
    schema: "wan2gp-studio-graph",
    version: 1,
    node_types: [
      { type: "input_image", title: "Image Input", category: "input", available: true, ports: { image: { direction: "out", type: "image" } } },
      {
        type: "generate_image",
        title: "Generate Image",
        category: "generation",
        available: true,
        ports: {
          prompt: { direction: "in", type: "prompt", optional: true },
          image_start: { direction: "in", type: "image", optional: true },
          image_end: { direction: "in", type: "image", optional: true },
          image_refs: { direction: "in", type: "image", optional: true, variadic: true },
          output: { direction: "out", type: "image" },
        },
      },
    ],
    models: [
      {
        model_type: "i2v_se",
        name: "SE Model",
        main_output: ["image"],
        ports_by_node: {
          generate_image: {
            prompt: { direction: "in", type: "prompt", optional: true },
            image_start: { direction: "in", type: "image", optional: true },
            image_end: { direction: "in", type: "image", optional: true },
            output: { direction: "out", type: "image" },
          },
        },
      },
      {
        model_type: "kontext_refs",
        name: "Kontext Refs",
        main_output: ["image"],
        ports_by_node: {
          generate_image: {
            prompt: { direction: "in", type: "prompt", optional: true },
            image_refs: { direction: "in", type: "image", optional: true, variadic: true },
            output: { direction: "out", type: "image" },
          },
        },
      },
    ],
    blocks: [],
  };

  it("resolves model-specific ports by modelType and falls back to node_types when unknown", () => {
    const resolver = createCatalogPortsResolver(mockCatalog);
    expect(Object.keys(resolver("generate_image", "i2v_se")).sort()).toEqual(["image_end", "image_start", "output", "prompt"]);
    expect(Object.keys(resolver("generate_image", "kontext_refs")).sort()).toEqual(["image_refs", "output", "prompt"]);
    expect(Object.keys(resolver("generate_image", "unknown_model")).sort()).toEqual(["image_end", "image_refs", "image_start", "output", "prompt"]);
  });

  it("prunes edges attached to removed ports when switching models and marks dirty", () => {
    const resolver = createCatalogPortsResolver(mockCatalog);
    const store = createGraphStore();
    const graph: GraphIR = {
      schema: "wan2gp-studio-graph",
      version: 1,
      name: "Switch test",
      nodes: [
        { id: "img1", type: "input_image", title: "Image", enabled: true, position: { x: 0, y: 0 }, params: { path: "/a.png" } },
        { id: "gen1", type: "generate_image", title: "Gen", enabled: true, position: { x: 200, y: 0 }, params: { model_type: "i2v_se" } },
      ],
      edges: [{ id: "e1", source: { node: "img1", port: "image" }, target: { node: "gen1", port: "image_start" } }],
    };
    store.getState().setGraph(graph, resolver);
    expect(store.getState().edges).toHaveLength(1);

    const removed = store.getState().updateNodePorts("gen1", resolver("generate_image", "kontext_refs"));
    expect(removed).toEqual(["image_start"]);
    expect(store.getState().edges).toHaveLength(0);
    expect(store.getState().dirty).toBe(true);
    expect(Object.keys(store.getState().nodes[1].data.ports)).toContain("image_refs");
    expect(Object.keys(store.getState().nodes[1].data.ports)).not.toContain("image_start");
  });

  it("syncNodePorts upgrades nodes passively without flipping dirty or mutating untouched nodes", () => {
    const resolver = createCatalogPortsResolver(mockCatalog);
    const store = createGraphStore();
    const graph: GraphIR = {
      schema: "wan2gp-studio-graph",
      version: 1,
      name: "Passive sync",
      nodes: [
        { id: "img1", type: "input_image", title: "Image", enabled: true, position: { x: 0, y: 0 }, params: {} },
        { id: "gen1", type: "generate_image", title: "Gen", enabled: true, position: { x: 200, y: 0 }, params: { model_type: "kontext_refs" } },
      ],
      edges: [{ id: "e1", source: { node: "img1", port: "image" }, target: { node: "gen1", port: "image_refs" } }],
    };
    // Load graph before catalog was available (generic ports on gen1 including image_start).
    store.getState().setGraph(graph, () => ({}));
    store.getState().syncNodePorts(resolver);
    expect(store.getState().dirty).toBe(false);
    expect(Object.keys(store.getState().nodes[1].data.ports)).toEqual(["prompt", "image_refs", "output"]);
    expect(store.getState().edges).toHaveLength(1);
  });

  it("preserves unsupported ComfyUI nodes/edges through toIr() and allows explicit removal", () => {
    const resolver = createCatalogPortsResolver(mockCatalog);
    const store = createGraphStore();
    const graph: GraphIR = {
      schema: "wan2gp-studio-graph",
      version: 1,
      name: "Lossless unsupported",
      nodes: [
        { id: "c1", type: "text", title: "Prompt", enabled: true, position: { x: 0, y: 0 }, params: { text: "hi" } },
      ],
      edges: [],
      unsupported: {
        nodes: [
          { id: "c5", class_type: "FaceDetailer", title: "FaceDetailer", reason: "unsupported" },
          { id: "c6", class_type: "ControlNetApplyAdvanced", title: "ControlNetApplyAdvanced", reason: "unsupported" },
        ],
        edges: [
          { id: "ul5", source: { node: "c1", port: "text" }, target: { node: "c5", port: "image" }, type: "*" },
          { id: "ul6", source: { node: "c5", port: "image" }, target: { node: "c6", port: "positive" }, type: "*" },
        ],
      },
    };
    store.getState().setGraph(graph, resolver);
    expect(store.getState().toIr().unsupported?.nodes).toHaveLength(2);
    expect(store.getState().toIr().unsupported?.edges).toHaveLength(2);

    store.getState().removeUnsupportedNode("c5");
    const after = store.getState().toIr();
    expect(store.getState().dirty).toBe(true);
    expect(after.unsupported?.nodes.map((n) => n.id)).toEqual(["c6"]);
    expect(after.unsupported?.edges).toEqual([]);
  });
});
