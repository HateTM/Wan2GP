import type { GraphImportReport, GraphIR, GraphValidationResult } from "../../api/graphs";
import { formatCount } from "../../utils/format";
import { basename } from "./workflowUtils";

type UnsupportedNodeList = NonNullable<GraphIR["unsupported"]>["nodes"];

export function ValidationReportBox({
  validation,
  empty,
  onJumpToError,
}: {
  validation: GraphValidationResult | null;
  empty: boolean;
  onJumpToError: (message: string) => void;
}) {
  if (!validation) return null;
  return (
    <div className="wf-report-box" data-testid="workflow-validation-report" data-ok={String(validation.ok)}>
      <strong>
        {!validation.ok
          ? `Validation failed (${formatCount(validation.errors.length, "issue")})`
          : empty ? "Empty draft. Add a node or choose a template to run." : "Validation passed"}
      </strong>
      {validation.warnings.length ? <div className="muted">{formatCount(validation.warnings.length, "warning")}</div> : null}
      {validation.errors.length ? (
        <ul>
          {validation.errors.map((message, i) => (
            <li key={i}>
              <button
                type="button"
                className="btn-link"
                style={{ color: "#ff8787", background: "none", border: 0, padding: 0, cursor: "pointer", textAlign: "left" }}
                onClick={() => onJumpToError(message)}
              >
                {message}
              </button>
            </li>
          ))}
        </ul>
      ) : null}
    </div>
  );
}

export function ImportReportBox({
  report,
  nodeCount,
  edgeCount,
}: {
  report: GraphImportReport | null;
  nodeCount: number;
  edgeCount: number;
}) {
  if (!report) return null;
  return (
    <div className="wf-report-box" data-testid="workflow-import-report">
      <strong>
        Imported {formatCount(report.node_count ?? nodeCount, "node")} and {formatCount(report.edge_count ?? edgeCount, "connection")}
        {report.partial ? " (partial)" : ""}
        {report.migrated ? " (converted from legacy)" : ""}
        {report.lossless_preserved ? " · ComfyUI export stays lossless" : ""}
      </strong>
      {report.mapped_nodes?.length ? (
        <div className="muted">
          Mapped {formatCount(report.mapped_nodes.length, "ComfyUI node")}
        </div>
      ) : null}
      {report.unsupported_nodes?.length ? (
        <ul>
          {report.unsupported_nodes.map((u, i) => (
            <li key={i} data-testid="import-unsupported-item">
              {u.class_type || u.type || "unknown"}: {u.reason || "not supported"}
            </li>
          ))}
        </ul>
      ) : (
        <div className="muted">No nodes were skipped.</div>
      )}
      {report.validation_errors?.length ? (
        <ul>
          {report.validation_errors.map((msg, i) => (
            <li key={`ve-${i}`} className="error-text">{msg}</li>
          ))}
        </ul>
      ) : null}
    </div>
  );
}

export function UnsupportedNodesPanel({
  nodes,
  edgeCount,
  onRemove,
}: {
  nodes: UnsupportedNodeList;
  edgeCount: number;
  onRemove: (id: string) => void;
}) {
  if (!nodes.length) return null;
  return (
    <div className="wf-report-box" data-testid="workflow-unsupported-panel">
      <strong>
        Kept {formatCount(nodes.length, "unsupported ComfyUI node")}
        {edgeCount > 0 ? ` and ${formatCount(edgeCount, "connection")}` : ""}
      </strong>
      <ul>
        {nodes.map((u) => (
          <li
            key={u.id}
            data-testid="workflow-unsupported-item"
            style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 8 }}
          >
            <span>
              <strong>{u.class_type}</strong>
              {u.title && u.title !== u.class_type ? ` (${u.title})` : ""}: {u.reason || "kept so ComfyUI export stays lossless"}
            </span>
            <button
              type="button"
              className="btn btn-quiet btn-sm"
              title="Remove preserved unsupported node"
              aria-label={`Remove ${u.class_type}`}
              data-remove-unsupported={u.id}
              onClick={() => onRemove(u.id)}
            >
              ×
            </button>
          </li>
        ))}
      </ul>
    </div>
  );
}

export function RunStatusCard({
  activeRunId,
  runStatus,
  runProgress,
  runMessage,
  runOutputs,
  runErrors,
  runPartial,
}: {
  activeRunId: string | null;
  runStatus: string;
  runProgress: number;
  runMessage: string;
  runOutputs: string[];
  runErrors: string[];
  runPartial: boolean;
}) {
  const statusText = runStatus
    ? runStatus.charAt(0).toUpperCase() + runStatus.slice(1).replace(/_/g, " ")
    : "Idle";
  return (
    <div
      className="card"
      style={{ padding: 10 }}
      data-testid="graph-run-status"
      data-status={runStatus || "idle"}
      data-run-id={activeRunId || ""}
    >
      <div className="stat-row" style={{ justifyContent: "space-between" }}>
        <strong>{statusText}</strong>
        {runPartial ? <span className="chip" data-testid="run-partial-badge">Partial output</span> : null}
        {activeRunId ? <span className="muted" style={{ fontSize: 11.5 }}>{Math.round(runProgress)}%</span> : null}
      </div>
      {runMessage ? <p className="muted" style={{ margin: "4px 0", fontSize: 12 }}>{runMessage}</p> : null}
      {runOutputs.length ? (
        <div className="wf-run-outputs" data-testid="graph-run-outputs">
          {runOutputs.map((path) => (
            <div key={path} className="wf-run-file" title={path}>{basename(path)}</div>
          ))}
        </div>
      ) : (
        <div className="muted" style={{ fontSize: 11.5 }}>No output files yet</div>
      )}
      {runErrors.length ? (
        <ul className="error-text" role="alert" style={{ marginTop: 6, fontSize: 11.5 }}>
          {runErrors.map((e, i) => <li key={i}>{e}</li>)}
        </ul>
      ) : null}
    </div>
  );
}
