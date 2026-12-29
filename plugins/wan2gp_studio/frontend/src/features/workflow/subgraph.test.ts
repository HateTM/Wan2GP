import { describe, expect, it } from "vitest";
import { NodeChangeset, type Edge } from "@xyflow/react";
import type { GraphIR, GraphIRPort } from "../../api/graphs";
import { createGraphStore } from "./graphStore";
import { irToReactFlow, type PortsResolver, type StudioFlowNode } from "./reactFlowAdapter";
import {
  collapseFlowSelection,
  explodeFlowMacro,
  macroNodeCount,
  macroPortsFromInterface,
  macroSubgraph,
} from "./subgraph";
import { isValidConnection } from "./validation";

const PORTS: Record<string, Record<string, GraphIRPort>> = {
  text: { text: { direction: "out", type: "text" } },
  prompt_enhancer: {
    prompt: { direction: "in", type: "prompt", optional: true },
    text: { direction: "out", type: "text" },
  },
  generate_image: {
    prompt: { direction: "in", type: "prompt", optional: true },
    image_start: { direction: "in", type: "image", optional: true },
    output: { direction: "out", type: "image" },
  },
  input_image: { image: { direction: "out", type: "image" } },
};

const resolver: PortsResolver = (nodeType) => JSON.parse(JSON.stringify(PORTS[nodeType] || {})) as Record<string, GraphIRPort>;

function makeNode(id: string, nodeType: string, x = 0, y = 0, params: Record<string, unknown> = {}): StudioFlowNode {
  return {
    id,
    type: "studioNode",
    position: { x, y },
    data: { label: id, title: id, nodeType, enabled: true, params, ports: resolver(nodeType) },
  };
}

function edge(id: string, source: string, sourceHandle: string, target: string, targetHandle: string): Edge {
  return { id, source, sourceHandle, target, targetHandle, type: "smoothstep" };
}

describe("subgraph macro helpers (WF-004)", () => {
  it("macroPortsFromInterface builds typed in/out ports with defaults", () => {
    const ports = macroPortsFromInterface({
      inputs: [{ name: "prompt", type: "prompt", targets: [{ node: "a", port: "prompt" }] }],
      outputs: [{ name: "image", type: "image", source: { node: "a", port: "output" } }],
    });
    expect(ports.prompt).toEqual({ direction: "in", type: "prompt", optional: true });
    expect(ports.image).toEqual({ direction: "out", type: "image" });
  });

  it("collapses selected nodes with boundary ports and rewires outer edges", () => {
    const nodes = [
      makeNode("t", "text", 0, 0),
      makeNode("enh", "prompt_enhancer", 200, 0),
      makeNode("gen", "generate_image", 420, 0, { model_type: "m" }),
    ];
    const edges = [
      edge("e1", "t", "text", "enh", "prompt"),
      edge("e2", "enh", "text", "gen", "prompt"),
    ];
    const res = collapseFlowSelection(nodes, edges, ["enh", "gen"], { id: "m1", title: "Enh & Gen" });
    expect(res).not.toBeNull();
    expect(res!.nodes.map((n) => n.id)).toEqual(["t", "m1"]);
    expect(res!.macroId).toBe("m1");
    const macro = res!.nodes.find((n) => n.id === "m1")!;
    expect(macro.data.ports).toHaveProperty("prompt");
    expect(macro.data.ports).not.toHaveProperty("output"); // gen.output has no consumer outside selection
    expect(res!.edges).toHaveLength(1);
    expect(res!.edges[0]).toMatchObject({ source: "t", target: "m1", targetHandle: "prompt" });
    const sub = macroSubgraph(macro.data.params)!;
    expect(sub.graph.nodes.map((n) => n.id).sort()).toEqual(["enh", "gen"]);
    expect(sub.graph.edges).toHaveLength(1);
    expect(macroNodeCount(macro.data.params)).toBe(2);
  });

  it("exposes output boundary ports and explodes back preserving topology", () => {
    const nodes = [
      makeNode("img", "input_image", 0, 0),
      makeNode("gen", "generate_image", 200, 0, { model_type: "m", seed: 4 }),
      makeNode("gen2", "generate_image", 500, 0, { model_type: "m" }),
    ];
    const edges = [edge("e1", "img", "image", "gen", "image_start"), edge("e2", "gen", "output", "gen2", "image_start")];
    const collapsed = collapseFlowSelection(nodes, edges, ["gen"], { id: "m_gen", title: "Single Gen" })!;
    const macro = collapsed.nodes.find((n) => n.id === "m_gen")!;
    expect(macro.data.ports.image_start).toBeDefined();
    expect(macro.data.ports.output).toBeDefined();
    const extraImg = makeNode("img2", "input_image", -200, 100);
    const testNodes = [...collapsed.nodes, extraImg];
    expect(isValidConnection({ source: "img2", target: "m_gen", sourceHandle: "image", targetHandle: "image_start" }, testNodes, collapsed.edges)).toBe(true);
    expect(isValidConnection({ source: "img2", target: "m_gen", sourceHandle: "image", targetHandle: "output" }, testNodes, collapsed.edges)).toBe(false);

    const exploded = explodeFlowMacro(collapsed.nodes, collapsed.edges, "m_gen", resolver)!;
    expect(exploded.nodes.map((n) => n.id).sort()).toEqual(["gen", "gen2", "img"]);
    const pairs = exploded.edges.map((e) => `${e.source}.${e.sourceHandle}->${e.target}.${e.targetHandle}`).sort();
    expect(pairs).toEqual(["gen.output->gen2.image_start", "img.image->gen.image_start"]);
  });

  it("rewires macro sourceHandle to the inner port when macro port name differs", () => {
    const innerGraph: GraphIR = {
      schema: "wan2gp-studio-graph",
      version: 1,
      name: "renamed-out",
      nodes: [
        { id: "a", type: "generate_image", title: "A", enabled: true, position: { x: 80, y: 80 }, params: { model_type: "m" } },
      ],
      edges: [],
    };
    const iface = {
      inputs: [],
      outputs: [{ name: "image_2", type: "image", source: { node: "a", port: "output" } }],
    };
    const macro: StudioFlowNode = {
      id: "m1", type: "studioNode", position: { x: 100, y: 100 },
      data: {
        label: "M", title: "M", nodeType: "subgraph", enabled: true,
        params: { subgraph: { graph: innerGraph, interface: iface } },
        ports: macroPortsFromInterface(iface),
      },
    };
    const consumer = makeNode("c", "generate_image", 400, 100, { model_type: "m" });
    const outer = [edge("out1", "m1", "image_2", "c", "image_start")];
    const exploded = explodeFlowMacro([macro, consumer], outer, "m1", resolver)!;
    const bridged = exploded.edges.find((e) => e.target === "c")!;
    expect(bridged).toBeDefined();
    expect(bridged.sourceHandle).toBe("output");
    expect(bridged.targetHandle).toBe("image_start");
  });

  it("explodes fan-out macro input into multiple inner target edges", () => {
    const innerGraph: GraphIR = {
      schema: "wan2gp-studio-graph",
      version: 1,
      name: "fanout",
      nodes: [
        { id: "a", type: "generate_image", title: "A", enabled: true, position: { x: 80, y: 80 }, params: { model_type: "m" } },
        { id: "b", type: "generate_image", title: "B", enabled: true, position: { x: 80, y: 200 }, params: { model_type: "m" } },
      ],
      edges: [],
    };
    const macro: StudioFlowNode = {
      id: "mf", type: "studioNode", position: { x: 100, y: 100 },
      data: {
        label: "Fan", title: "Fan", nodeType: "subgraph", enabled: true,
        params: { subgraph: { graph: innerGraph, interface: {
          inputs: [{ name: "prompt", type: "prompt", targets: [{ node: "a", port: "prompt" }, { node: "b", port: "prompt" }] }],
          outputs: [],
        } } },
        ports: macroPortsFromInterface({ inputs: [{ name: "prompt", type: "prompt", targets: [] }], outputs: [] }),
      },
    };
    macro.data.ports = macroPortsFromInterface(macroSubgraph(macro.data.params)!.interface);
    const src = makeNode("src", "text", 0, 0);
    const exploded = explodeFlowMacro([src, macro], [edge("in", "src", "text", "mf", "prompt")], "mf", resolver)!;
    const targets = exploded.edges.map((e) => `${e.source}->${e.target}.${e.targetHandle}`).sort();
    expect(targets).toEqual(["src->a.prompt", "src->b.prompt"]);
  });

  it("store methods collapse/explode and syncNodePorts keeps interface ports", () => {
    const store = createGraphStore();
    store.getState().setGraph({
      schema: "wan2gp-studio-graph", version: 1, name: "W",
      nodes: [
        { id: "t", type: "text", title: "T", enabled: true, position: { x: -200, y: 0 }, params: { text: "hi" } },
        { id: "a", type: "generate_image", title: "A", enabled: true, position: { x: 0, y: 0 }, params: { model_type: "m" } },
        { id: "b", type: "generate_image", title: "B", enabled: true, position: { x: 200, y: 0 }, params: { model_type: "m" } },
      ],
      edges: [{ id: "e1", source: { node: "t", port: "text" }, target: { node: "a", port: "prompt" } }],
    }, resolver);
    store.getState().applyNodesChanges(new NodeChangeset([
      { type: "select", id: "t", selected: false },
      { type: "select", id: "a", selected: true },
      { type: "select", id: "b", selected: true },
    ]));
    const macroId = store.getState().collapseSelectedToMacro("Both");
    expect(macroId).toBeTruthy();
    expect(store.getState().nodes.map((n) => n.id).sort()).toEqual([macroId!, "t"].sort());
    expect(store.getState().nodes.find((n) => n.id === macroId)!.data.ports).toHaveProperty("prompt");

    // Catalog has no entry for "subgraph": syncNodePorts must not wipe interface ports.
    store.getState().syncNodePorts(resolver);
    expect(store.getState().nodes.find((n) => n.id === macroId)!.data.ports).toHaveProperty("prompt");

    const ir = store.getState().toIr();
    expect(ir.nodes.find((n) => n.type === "subgraph")).toBeDefined();
    const rf = irToReactFlow(ir, resolver);
    expect(rf.nodes.find((n) => n.id === macroId)!.data.ports.prompt).toBeDefined();

    expect(store.getState().explodeMacro(macroId!, resolver)).toBe(true);
    expect(store.getState().nodes.map((n) => n.id).sort()).toEqual(["a", "b", "t"]);
  });
});
