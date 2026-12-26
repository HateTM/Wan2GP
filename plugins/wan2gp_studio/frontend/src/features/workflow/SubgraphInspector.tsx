import { useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { saveGraphBlock } from "../../api/graphs";
import { ConfirmDialog } from "../../components/ModalDialog";
import { formatApiError, formatCount } from "../../utils/format";
import { jobsStore } from "../queue/jobsManager";
import { graphStore } from "./graphStore";
import type { PortsResolver, StudioFlowNode } from "./reactFlowAdapter";
import { macroNodeCount, macroSubgraph } from "./subgraph";

function parseOverrideValue(raw: string): unknown {
  const text = raw.trim();
  if (text === "true") return true;
  if (text === "false") return false;
  if (text !== "" && Number.isFinite(Number(text))) return Number(text);
  return raw;
}

export function SubgraphInspector({
  node,
  portsResolver,
  onRunUpTo,
  runActive = false,
}: {
  node: StudioFlowNode;
  portsResolver: PortsResolver;
  onRunUpTo?: (nodeId: string) => void;
  runActive?: boolean;
}) {
  const queryClient = useQueryClient();
  const sub = macroSubgraph(node.data.params);
  const params = node.data.params || {};
  const overrides = (params.overrides && typeof params.overrides === "object" ? params.overrides : {}) as Record<string, unknown>;
  const innerNodes = sub?.graph.nodes || [];
  const [newKey, setNewKey] = useState("");
  const [newValue, setNewValue] = useState("");
  const [saving, setSaving] = useState(false);
  const [confirmDelete, setConfirmDelete] = useState(false);

  const updateParams = (next: Record<string, unknown>) => {
    graphStore.getState().updateNodeParams(node.id, next);
  };

  const saveRecipe = async () => {
    if (!sub) return;
    setSaving(true);
    try {
      const block = await saveGraphBlock(sub.graph, node.data.title, sub.interface);
      await queryClient.invalidateQueries({ queryKey: ["graph", "catalog"] });
      jobsStore.getState().pushToast("success", `Saved recipe "${block.name}". Find it under Reusable blocks.`);
    } catch (error) {
      jobsStore.getState().pushToast("error", formatApiError(error, "Could not save the recipe."));
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="wf-inspector" data-testid="graph-inspector" data-node-id={node.id} data-node-type="subgraph">
      <div className="field">
        <label className="field-label">Macro title</label>
        <input
          className="input"
          data-testid="macro-title-input"
          value={node.data.title}
          onChange={(e) => {
            const title = e.target.value;
            graphStore.getState().setNodes(
              graphStore.getState().nodes.map((n) =>
                n.id === node.id ? { ...n, data: { ...n.data, title, label: title } } : n,
              ),
            );
          }}
        />
      </div>

      <label className="checkbox-label" style={{ display: "flex", gap: 6, alignItems: "center", margin: "6px 0" }}>
        <input
          type="checkbox"
          checked={node.data.enabled !== false}
          onChange={(e) => {
            const enabled = e.target.checked;
            graphStore.getState().setNodes(
              graphStore.getState().nodes.map((n) => (n.id === node.id ? { ...n, data: { ...n.data, enabled } } : n)),
            );
          }}
        />
        Enabled
      </label>

      <div className="wf-node-meta" data-testid="macro-node-count">
        Embedded macro · {formatCount(macroNodeCount(params), "node")} — expands when you validate or run.
      </div>

      <div className="wf-section-title">Macro interface</div>
      <div className="wf-port-list" data-testid="macro-interface">
        {!(sub?.interface.inputs.length || sub?.interface.outputs.length) ? (
          <div className="muted" style={{ fontSize: 11.5 }}>No exposed inputs or outputs — this macro runs as one self-contained chain.</div>
        ) : null}
        {(sub?.interface.inputs || []).map((p) => (
          <div className="wf-port-item" key={`in-${p.name}`} data-port={p.name}>
            <span><strong>{p.name}</strong> <span className="muted">({p.type}{p.optional ? "" : " *"})</span></span>
          </div>
        ))}
        {(sub?.interface.outputs || []).map((p) => (
          <div className="wf-port-item" key={`out-${p.name}`} data-port={p.name}>
            <span>↦ <strong>{p.name}</strong> <span className="muted">({p.type})</span></span>
          </div>
        ))}
      </div>

      <div className="wf-section-title">Inner nodes</div>
      <div className="wf-port-list" data-testid="macro-inner-nodes">
        {innerNodes.map((n) => (
          <div key={n.id} className="muted" style={{ fontSize: 11.5 }} data-inner-id={n.id}>
            {n.title} <span className="pf-mono-secondary">{n.type}</span>
          </div>
        ))}
      </div>

      <div className="wf-section-title">Parameter overrides</div>
      <div data-testid="macro-overrides" style={{ display: "flex", flexDirection: "column", gap: 4, fontSize: 11.5 }}>
        {Object.entries(overrides).map(([key, value]) => (
          <div key={key} style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 4 }}>
            <span><code>{key}</code> = {String(value)}</span>
            <button
              type="button"
              className="btn btn-quiet btn-sm"
              aria-label={`Remove override ${key}`}
              onClick={() => {
                const next = { ...overrides };
                delete next[key];
                updateParams({ ...params, overrides: next });
              }}
            >
              ×
            </button>
          </div>
        ))}
        <div style={{ display: "flex", gap: 4, flexWrap: "wrap" }}>
          <input
            className="input"
            style={{ flex: "1 1 110px", fontSize: 11.5, padding: "2px 6px" }}
            placeholder="innerId.param (e.g. gen.prompt)"
            aria-label="Override parameter key"
            value={newKey}
            onChange={(e) => setNewKey(e.target.value)}
          />
          <input
            className="input"
            style={{ flex: "1 1 90px", fontSize: 11.5, padding: "2px 6px" }}
            placeholder="Value"
            aria-label="Override parameter value"
            value={newValue}
            onChange={(e) => setNewValue(e.target.value)}
          />
          <button
            type="button"
            className="btn btn-secondary btn-sm"
            data-testid="macro-add-override"
            disabled={!newKey.includes(".")}
            onClick={() => {
              const clean = newKey.trim();
              updateParams({ ...params, overrides: { ...overrides, [clean]: parseOverrideValue(newValue) } });
              setNewKey("");
              setNewValue("");
            }}
          >
            Add
          </button>
        </div>
      </div>

      <div className="btn-row" style={{ marginTop: 12, flexWrap: "wrap", gap: 6 }}>
        <button
          type="button"
          className="btn btn-primary btn-sm"
          data-testid="macro-expand-btn"
          onClick={() => graphStore.getState().explodeMacro(node.id, portsResolver)}
        >
          Expand macro (ungroup)
        </button>
        <button
          type="button"
          className="btn btn-secondary btn-sm"
          data-testid="macro-save-recipe-btn"
          disabled={saving || !sub}
          onClick={() => void saveRecipe()}
        >
          Save as recipe
        </button>
      </div>

      <div className="btn-row" style={{ marginTop: 10, borderTop: "1px solid rgba(255,255,255,0.07)", paddingTop: 10 }}>
        {onRunUpTo ? (
          <button
            type="button"
            className="btn btn-secondary btn-sm"
            data-testid="inspector-run-up-to"
            disabled={runActive || node.data.enabled === false}
            onClick={() => onRunUpTo(node.id)}
          >
            Run up to this node
          </button>
        ) : null}
        <button
          type="button"
          className="btn btn-danger btn-sm"
          data-testid="inspector-delete-node"
          onClick={() => setConfirmDelete(true)}
        >
          Delete node
        </button>
      </div>

      {confirmDelete ? (
        <ConfirmDialog
          title="Delete this macro?"
          description={`Remove "${node.data.title}" from the workflow? Inner nodes stay inside the reusable recipe if you saved it.`}
          confirmLabel="Delete node"
          cancelLabel="Keep node"
          danger
          onConfirm={() => {
            setConfirmDelete(false);
            graphStore.getState().removeSelectedNodes([node.id]);
          }}
          onCancel={() => setConfirmDelete(false)}
        />
      ) : null}
    </div>
  );
}
