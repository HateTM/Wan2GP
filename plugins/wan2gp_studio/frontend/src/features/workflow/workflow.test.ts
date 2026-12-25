import { describe, expect, it } from "vitest";
import type { GraphIR, GraphIRPort } from "../../api/graphs";
import { irToReactFlow, reactFlowToIr, type PortsResolver } from "./reactFlowAdapter";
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
