import { useMemo, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { getModelDetail, listModels } from "../../api/models";
import type { ModelMetadataRecord } from "../../api/types";
import type { GraphCatalogResponse, GraphIRPort } from "../../api/graphs";
import { generateUiStore } from "../generate/generateUiStore";
import { graphStore } from "../workflow/graphStore";
import { jobsStore } from "../queue/jobsManager";
import "../views.css";

function availabilityBadge(m: ModelMetadataRecord): { label: string; cls: string } {
  const a = m.availability;
  if (a && typeof a === "object" && "status" in a) {
    const status = String((a as Record<string, unknown>).status || "unknown");
    const cls = status === "available" ? "vw-badge-ok" : status === "partial" ? "vw-badge-warn" : "vw-badge-err";
    return { label: status, cls };
  }
  if (typeof a === "boolean") return { label: a ? "available" : "missing", cls: a ? "vw-badge-ok" : "vw-badge-err" };
  return { label: "status n/a", cls: "vw-muted-badge" };
}

function mainOutputKind(m: ModelMetadataRecord | undefined): string {
  const raw = m?.main_output;
  const outs = Array.isArray(raw) ? raw : raw ? [raw] : [];
  if (outs.includes("video")) return "video";
  if (outs.includes("audio")) return "audio";
  return "image";
}

export function ModelsView() {
  const queryClient = useQueryClient();
  const [search, setSearch] = useState("");
  const [family, setFamily] = useState("");
  const [output, setOutput] = useState("");
  const [onlyAvailable, setOnlyAvailable] = useState(false);
  const [selectedModel, setSelectedModel] = useState<string | null>(null);

  const listQuery = useQuery({
    queryKey: ["models", "catalog-list"],
    queryFn: () => listModels({ limit: 500, availability: true }),
    staleTime: 30_000,
  });

  const models = useMemo(() => listQuery.data || [], [listQuery.data]);

  const families = useMemo(() => {
    const map = new Map<string, string>();
    for (const m of models) {
      if (m.family) map.set(m.family, m.family_label || m.family);
    }
    return Array.from(map.entries()).sort((a, b) => a[1].localeCompare(b[1]));
  }, [models]);

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    return models.filter((m) => {
      if (family && m.family !== family) return false;
      if (output && mainOutputKind(m) !== output) return false;
      if (onlyAvailable) {
        const a = m.availability;
        const ok = typeof a === "boolean" ? a : Boolean(a && typeof a === "object" && (a as Record<string, unknown>).available);
        if (!ok) return false;
      }
      if (!q) return true;
      return [m.name, m.model_type, m.family_label, m.family].filter(Boolean).some((s) => String(s).toLowerCase().includes(q));
    });
  }, [models, search, family, output, onlyAvailable]);

  const detailQuery = useQuery({
    queryKey: ["models", "detail", selectedModel],
    queryFn: () => getModelDetail(selectedModel as string),
    enabled: Boolean(selectedModel),
    staleTime: 60_000,
  });
  const detail = detailQuery.data;

  const openInGenerate = (modelType: string) => {
    generateUiStore.getState().setSelectedModel(modelType);
    window.location.hash = "#/generate";
  };

  const useInWorkflow = (model: ModelMetadataRecord) => {
    const modelType = String(model.model_type || "");
    if (!modelType) return;
    const kind = mainOutputKind(model);
    const nodeType = kind === "video" ? "generate_video" : kind === "audio" ? "generate_audio" : "generate_image";
    const cachedCatalog = queryClient.getQueryData<GraphCatalogResponse>(["graph", "catalog"]);
    const ports: Record<string, GraphIRPort> =
      cachedCatalog?.node_types.find((t) => t.type === nodeType)?.ports || {};

    const id = `gen_${Date.now().toString(36)}_${Math.random().toString(36).slice(2, 6)}`;
    const store = graphStore.getState();
    const existing = store.nodes.length;
    store.addNodes([
      {
        id,
        type: "studioNode",
        position: { x: 140 + (existing % 6) * 60, y: 140 + (existing % 6) * 50 },
        data: {
          label: `${kind === "video" ? "Generate Video" : kind === "audio" ? "Generate Audio" : "Generate Image"}`,
          title: model.name || modelType,
          nodeType,
          enabled: true,
          params: { model_type: modelType },
          ports,
        },
      },
    ]);
    store.setSelectedNode(id);
    jobsStore.getState().pushToast("success", `Added ${nodeType} node for ${modelType} to Workflow`);
    window.location.hash = "#/workflow";
  };

  const presets = detail?.presets?.settings || [];
  const loras = detail?.loras && Array.isArray(detail.loras.loras) ? (detail.loras.loras as unknown[]) : [];
  const detailAvailability = detail?.metadata?.availability as Record<string, unknown> | boolean | undefined;

  return (
    <div className="page-stack" data-testid="models-view">
      <div className="vw-toolbar">
        <input
          className="input vw-search"
          aria-label="Search models"
          type="search"
          placeholder="Search models by name, id or family…"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          data-testid="models-search"
        />
        <select className="input" aria-label="Filter by family" value={family} onChange={(e) => setFamily(e.target.value)}>
          <option value="">All families</option>
          {families.map(([key, label]) => (
            <option key={key} value={key}>{label}</option>
          ))}
        </select>
        <select className="input" aria-label="Filter by output" value={output} onChange={(e) => setOutput(e.target.value)}>
          <option value="">All outputs</option>
          <option value="image">Image</option>
          <option value="video">Video</option>
          <option value="audio">Audio</option>
        </select>
        <label className="checkbox-label" style={{ display: "flex", alignItems: "center", gap: 6, fontSize: 12.5 }}>
          <input type="checkbox" checked={onlyAvailable} onChange={(e) => setOnlyAvailable(e.target.checked)} />
          Only available
        </label>
        <button
          type="button"
          className="btn btn-secondary btn-sm"
          data-testid="models-refresh"
          onClick={() => void queryClient.invalidateQueries({ queryKey: ["models", "catalog-list"] })}
        >
          Refresh
        </button>
        <span className="muted" style={{ fontSize: 12 }} data-testid="models-count">
          {filtered.length} / {models.length} models
        </span>
      </div>

      <div className="vw-grid-2">
        <section className="card" style={{ padding: 12 }}>
          {listQuery.isLoading ? <p className="muted">Loading model catalog…</p> : null}
          {listQuery.error ? <p className="error-text">Catalog failed: {String(listQuery.error)}</p> : null}
          <div className="vw-list" data-testid="models-list">
            {filtered.map((m) => {
              const badge = availabilityBadge(m);
              const type = String(m.model_type || "");
              return (
                <button
                  key={type}
                  type="button"
                  className={`vw-list-item${selectedModel === type ? " active" : ""}`}
                  data-model-type={type}
                  onClick={() => setSelectedModel(type)}
                >
                  <span className="vw-list-item-title">
                    <span>{m.name || type}</span>
                    <span className={`vw-badge ${badge.cls}`}>{badge.label}</span>
                  </span>
                  <span className="vw-list-item-sub">{type} · {m.family_label || m.family || "unknown family"}</span>
                </button>
              );
            })}
            {!filtered.length && !listQuery.isLoading ? <p className="muted">No models match the current filters.</p> : null}
          </div>
        </section>

        <section className="card" data-testid="model-detail-panel">
          {!selectedModel ? (
            <p className="muted">Select a model to inspect availability, presets and LoRA inventory.</p>
          ) : detailQuery.isLoading ? (
            <p className="muted">Loading model details…</p>
          ) : detailQuery.error ? (
            <p className="error-text">Failed to load model: {String(detailQuery.error)}</p>
          ) : detail ? (
            <div>
              <div style={{ display: "flex", justifyContent: "space-between", gap: 10, flexWrap: "wrap", alignItems: "center" }}>
                <div>
                  <h2 style={{ marginBottom: 4 }}>{detail.metadata?.name || selectedModel}</h2>
                  <code className="muted">{selectedModel}</code>
                </div>
                {(() => {
                  const b = availabilityBadge({ availability: detailAvailability });
                  return <span className={`vw-badge ${b.cls}`} data-testid="model-availability-badge">{b.label}</span>;
                })()}
              </div>

              <dl className="kv" style={{ marginTop: 12 }}>
                <dt>Family</dt>
                <dd>{detail.metadata?.family_label || detail.metadata?.family || "—"}</dd>
                <dt>Main output</dt>
                <dd>{mainOutputKind(detail.metadata)}</dd>
                <dt>Files status</dt>
                <dd>
                  {detailAvailability && typeof detailAvailability === "object"
                    ? `${String(detailAvailability.status ?? "unknown")} (available=${String(detailAvailability.available)})`
                    : String(detailAvailability ?? "unknown")}
                </dd>
                <dt>Resolution choices</dt>
                <dd>{detail.resolution_choices?.length ?? 0} option(s)</dd>
                <dt>Native settings</dt>
                <dd>{detail.native_settings?.length ?? 0} parameter(s)</dd>
              </dl>

              <div className="vw-btn-row">
                <button
                  type="button"
                  className="btn btn-primary btn-sm"
                  data-testid="model-open-generate"
                  onClick={() => openInGenerate(selectedModel)}
                >
                  Open in Generate
                </button>
                <button
                  type="button"
                  className="btn btn-secondary btn-sm"
                  data-testid="model-use-workflow"
                  onClick={() => {
                    const meta = models.find((m) => m.model_type === selectedModel) || { ...detail.metadata, model_type: selectedModel };
                    useInWorkflow(meta);
                  }}
                >
                  Use in Workflow
                </button>
              </div>

              <div className="wf-section-title" style={{ marginTop: 18 }}>Presets ({presets.length})</div>
              {presets.length ? (
                <div className="pill-list" data-testid="model-presets">
                  {presets.slice(0, 40).map((p, i) => (
                    <span key={String(p.id || i)} className="chip" title={String(p.id || "")}>
                      {String(p.name || p.id || "preset")}
                    </span>
                  ))}
                </div>
              ) : (
                <p className="muted" style={{ fontSize: 12 }} data-testid="model-presets">No presets reported for this model.</p>
              )}

              <div className="wf-section-title" style={{ marginTop: 16 }}>
                LoRA inventory ({detail.loras?.supported ? loras.length : "not supported"})
              </div>
              {loras.length ? (
                <div className="vw-list" style={{ maxHeight: 220 }} data-testid="model-loras">
                  {loras.slice(0, 50).map((lora, i) => {
                    const label = typeof lora === "string" ? lora : JSON.stringify(lora);
                    return <div key={`${label}-${i}`} className="vw-list-item-sub" style={{ padding: "4px 0" }}>{label}</div>;
                  })}
                </div>
              ) : (
                <p className="muted" style={{ fontSize: 12 }} data-testid="model-loras">
                  {detail.loras?.supported ? "No LoRA files found locally." : "LoRA is not enabled for this model."}
                </p>
              )}
              <p className="muted" style={{ fontSize: 11, marginTop: 14 }}>
                Model files are read-only here; downloading and removal stay in the WanGP Models Manager.
              </p>
            </div>
          ) : null}
        </section>
      </div>
    </div>
  );
}
