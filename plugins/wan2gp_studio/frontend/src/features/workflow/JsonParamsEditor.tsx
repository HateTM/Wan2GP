import { useEffect, useState } from "react";
import type { CatalogModelEntry, GraphCatalogResponse } from "../../api/graphs";
import type { ExpectedMediaKind } from "../parameters/mediaRoles";
import { formatApiError } from "../../utils/format";

export function selectableModelsForNode(
  catalog: GraphCatalogResponse | undefined,
  isGen: boolean,
  nodeType: string,
): CatalogModelEntry[] {
  const all = catalog?.models || [];
  if (!isGen) return all;
  const wanted =
    nodeType === "generate_video" || nodeType === "inpaint_video" || nodeType === "edit_video"
      ? "video"
      : nodeType === "generate_audio"
        ? "audio"
        : "image";
  const matching = all.filter((m) => {
    const outs = Array.isArray(m.main_output) ? m.main_output : m.main_output ? [m.main_output] : [];
    return outs.includes(wanted);
  });
  return matching.length > 0 ? matching : all;
}

export function mediaKindForInput(nodeType: string): ExpectedMediaKind {
  if (nodeType.includes("image")) return "image";
  if (nodeType.includes("video")) return "video";
  if (nodeType.includes("audio")) return "audio";
  return "any";
}

export function JsonParamsEditor({
  nodeId,
  params,
  onApply,
}: {
  nodeId: string;
  params: Record<string, unknown>;
  onApply: (next: Record<string, unknown>) => void;
}) {
  const [draft, setDraft] = useState(() => JSON.stringify(params, null, 2));
  const [error, setError] = useState("");
  const [dirty, setDirty] = useState(false);

  useEffect(() => {
    if (!dirty) setDraft(JSON.stringify(params, null, 2));
  }, [params, dirty]);

  return (
    <div className="field">
      <label className="field-label">params (JSON)</label>
      <textarea
        className="input wf-json-editor"
        data-testid="inspector-json-editor"
        value={draft}
        onChange={(e) => {
          setDraft(e.target.value);
          setDirty(true);
        }}
      />
      {error ? <div className="error-text" role="alert">{error}</div> : null}
      <div className="btn-row" style={{ marginTop: 6 }}>
        <button
          type="button"
          className="btn btn-secondary btn-sm"
          onClick={() => {
            try {
              const parsed = JSON.parse(draft) as unknown;
              if (!parsed || typeof parsed !== "object" || Array.isArray(parsed)) {
                setError("params must be a JSON object");
                return;
              }
              setError("");
              setDirty(false);
              onApply(parsed as Record<string, unknown>);
            } catch (err) {
              setError(formatApiError(err, "Params must be valid JSON."));
            }
          }}
        >
          Apply JSON
        </button>
        {dirty ? (
          <button
            type="button"
            className="btn btn-quiet btn-sm"
            onClick={() => {
              setDraft(JSON.stringify(params, null, 2));
              setDirty(false);
              setError("");
            }}
          >
            Revert
          </button>
        ) : null}
      </div>
      <span className="muted" style={{ fontSize: 11.5 }}>Node: {nodeId}</span>
    </div>
  );
}
