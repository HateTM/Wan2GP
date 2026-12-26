import type { GraphIR } from "../../api/graphs";

export const EMPTY_GRAPH: GraphIR = {
  schema: "wan2gp-studio-graph",
  version: 1,
  name: "Untitled workflow",
  nodes: [],
  edges: [],
};

export function newId(prefix: string): string {
  return `${prefix}_${Date.now().toString(36)}_${Math.random().toString(36).slice(2, 8)}`;
}

export function defaultModelForType(
  catalogModels: Array<{ model_type: string; name: string; main_output?: string | string[] }>,
  nodeType: string,
): string {
  if (!catalogModels.length) return "";
  const wanted =
    nodeType === "generate_video" || nodeType === "inpaint_video" || nodeType === "edit_video"
      ? "video"
      : nodeType === "generate_audio"
        ? "audio"
        : "image";
  const match = catalogModels.find((m) => {
    const outs = Array.isArray(m.main_output) ? m.main_output : m.main_output ? [m.main_output] : [];
    return outs.includes(wanted);
  });
  return (match || catalogModels[0]).model_type;
}

export function downloadJsonFile(filename: string, data: unknown): void {
  const blob = new Blob([JSON.stringify(data, null, 2)], { type: "application/json" });
  const url = URL.createObjectURL(blob);
  try {
    const link = document.createElement("a");
    link.href = url;
    link.download = filename;
    document.body.appendChild(link);
    link.click();
    link.remove();
  } finally {
    URL.revokeObjectURL(url);
  }
}

export function basename(path: string): string {
  const parts = String(path).split(/[\\/]/);
  return parts[parts.length - 1] || path;
}
