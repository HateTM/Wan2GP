import { memo } from "react";
import { Handle, Position, type NodeProps } from "@xyflow/react";
import type { StudioFlowNode } from "./reactFlowAdapter";
import { nodeStateLabel } from "./workflowCache";
import { macroNodeCount } from "./subgraph";

const PORT_CLASS: Record<string, string> = {
  image: "wf-port-image",
  mask: "wf-port-mask",
  video: "wf-port-video",
  audio: "wf-port-audio",
  text: "wf-port-text",
  prompt: "wf-port-text",
  config: "wf-port-config",
  media: "wf-port-media",
};

function portClass(type: string): string {
  return PORT_CLASS[type] || "wf-port-default";
}

function shortText(value: unknown, max = 72): string {
  const text = typeof value === "string" ? value : value == null ? "" : String(value);
  const clean = text.replace(/\s+/g, " ").trim();
  return clean.length > max ? `${clean.slice(0, max - 1)}…` : clean;
}

export const WorkflowNodeCard = memo(function WorkflowNodeCard({ data, selected }: NodeProps<StudioFlowNode>) {
  const ports = Object.entries(data.ports || {});
  const inputs = ports.filter(([, p]) => p.direction === "in");
  const outputs = ports.filter(([, p]) => p.direction === "out");
  const status = data.status || "idle";
  const summary = shortText(data.params?.prompt ?? data.params?.text ?? data.params?.path ?? "");
  // "cached" announces what the next run would reuse; a node this run already took from the cache says "reused".
  const showCached = Boolean(data.cached) && status !== "reused" && data.enabled !== false;

  return (
    <div
      className={`wf-node${selected ? " selected" : ""}${data.enabled === false ? " disabled" : ""} wf-status-${status}`}
      data-node-status={status}
      data-node-type={data.nodeType}
      data-node-cached={showCached ? "true" : "false"}
    >
      <div className="wf-node-header">
        <span className="wf-node-title">{data.label || data.title || data.nodeType}</span>
        {showCached ? (
          <span className="wf-status-badge wf-badge-cached" title="Unchanged since its last run: the next run takes this output from the cache">
            cached
          </span>
        ) : null}
        {status !== "idle" ? (
          <span className={`wf-status-badge wf-badge-${status}`}>
            {nodeStateLabel(status) ?? status}
            {status === "running" && data.progress !== undefined ? ` ${Math.round(data.progress)}%` : ""}
          </span>
        ) : null}
      </div>

      {data.enabled === false ? (
        <div className="wf-node-note">Skipped (disabled)</div>
      ) : status === "excluded" ? (
        <div className="wf-node-note">Not run (outside the run-up-to scope)</div>
      ) : null}

      {(inputs.length > 0 || outputs.length > 0) && (
        <div className="wf-node-ports">
          <div className="wf-node-ports-col">
            {inputs.map(([name, port]) => (
              <div key={`in-${name}`} className="wf-port-row" title={`${name} (${port.type})`}>
                <Handle
                  type="target"
                  position={Position.Left}
                  id={name}
                  className={`wf-handle ${portClass(port.type)}`}
                />
                <span className="wf-port-label">
                  {name}
                  {port.optional ? "" : " *"}
                </span>
              </div>
            ))}
          </div>
          <div className="wf-node-ports-col wf-ports-out">
            {outputs.map(([name, port]) => (
              <div key={`out-${name}`} className="wf-port-row" title={`${name} (${port.type})`}>
                <span className="wf-port-label">{name}</span>
                <Handle
                  type="source"
                  position={Position.Right}
                  id={name}
                  className={`wf-handle ${portClass(port.type)}`}
                />
              </div>
            ))}
          </div>
        </div>
      )}

      <div className="wf-node-body">
        {data.nodeType === "subgraph" ? (
          <div className="wf-node-meta" data-testid="macro-card-summary">Macro · {macroNodeCount(data.params)} inner nodes</div>
        ) : null}
        {data.params?.model_type ? <div className="wf-node-meta">{shortText(data.params.model_type, 34)}</div> : null}
        {summary ? <div className="wf-node-summary">{summary}</div> : null}
        {data.lastOutputName ? <div className="wf-node-output" title={data.lastOutputName}>{data.lastOutputName}</div> : null}
      </div>
    </div>
  );
});

export const workflowNodeTypes = { studioNode: WorkflowNodeCard };
