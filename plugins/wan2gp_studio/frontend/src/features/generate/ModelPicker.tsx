import { useEffect, useMemo, useRef, useState } from "react";
import type { ModelMetadataRecord } from "../../api/types";
import { availabilityLabel, modelAvailabilityStatus, modelCategory, modelDisplayName } from "./modelUtils";

export interface ModelPickerProps {
  models: ModelMetadataRecord[];
  selectedModel: string | null;
  loading?: boolean;
  onSelect: (modelType: string) => void;
}

const FILTERS = [
  { id: "all", label: "All" },
  { id: "video", label: "Video" },
  { id: "image", label: "Image" },
  { id: "audio", label: "Audio" },
  { id: "3d", label: "3D" },
];

const MAX_RENDERED_ITEMS = 100;

export function ModelPicker({ models, selectedModel, loading, onSelect }: ModelPickerProps) {
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState("");
  const [filter, setFilter] = useState("all");
  const rootRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!open) return;
    const onPointer = (event: MouseEvent) => {
      if (rootRef.current && !rootRef.current.contains(event.target as Node)) setOpen(false);
    };
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") setOpen(false);
    };
    document.addEventListener("mousedown", onPointer);
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("mousedown", onPointer);
      document.removeEventListener("keydown", onKey);
    };
  }, [open]);

  const filtered = useMemo(() => {
    const needle = query.trim().toLowerCase();
    return models.filter((model) => {
      const type = String(model.model_type || "");
      const name = modelDisplayName(model);
      const family = String(model.family_label || model.family || "");
      if (filter !== "all" && modelCategory(model) !== filter) return false;
      if (!needle) return true;
      return `${type} ${name} ${family}`.toLowerCase().includes(needle);
    });
  }, [models, query, filter]);

  const selectedRecord = useMemo(
    () => models.find((m) => String(m.model_type || "") === String(selectedModel || "")),
    [models, selectedModel],
  );
  const availableCount = useMemo(
    () => models.filter((model) => modelAvailabilityStatus(model) === "available").length,
    [models],
  );

  const kind = selectedRecord ? modelCategory(selectedRecord) : "";
  const avail = selectedRecord ? modelAvailabilityStatus(selectedRecord) : "unknown";
  const displayName = selectedRecord ? modelDisplayName(selectedRecord) : selectedModel || "Pick a model";

  const choose = (modelType: string) => {
    setOpen(false);
    onSelect(modelType);
  };

  return (
    <div className="model-picker" ref={rootRef}>
      <button
        type="button"
        className="model-picker-card"
        aria-expanded={open}
        aria-controls="generate-model-pop"
        data-testid="model-picker-card"
        onClick={() => setOpen((value) => !value)}
      >
        <span className={`model-avatar kind-${kind || "other"}`} aria-hidden="true">
          {(displayName || "?").trim().charAt(0).toUpperCase()}
        </span>
        <span className="model-picker-text">
          <strong data-testid="model-picker-name">{loading && !selectedRecord ? "Loading models…" : displayName}</strong>
          <small data-testid="generate-current-model">{selectedModel || "Select a WanGP model"}</small>
        </span>
        {kind ? <span className={`chip model-kind-chip kind-${kind}`}>{kind.toUpperCase()}</span> : null}
        <span className="model-picker-chevron" aria-hidden="true">▾</span>
      </button>

      {selectedRecord ? (
        <div className="model-availability-row">
          <span className={`availability-dot avail-${avail}`} aria-hidden="true" />
          <span className="muted">{availabilityLabel(avail)}</span>
          <span className="muted">·</span>
          <span className="muted">{availableCount}/{models.length} models with files</span>
        </div>
      ) : null}

      {open ? (
        <div className="model-pop card" id="generate-model-pop" data-testid="model-pop">
          <input
            type="search"
            className="pf-text model-search"
            placeholder="Search model name, id or family…"
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            autoFocus
            aria-label="Search models"
            data-testid="model-search"
          />
          <div className="model-filter-chips" role="group" aria-label="Filter by output kind">
            {FILTERS.map((item) => (
              <button
                key={item.id}
                type="button"
                className={`filter-chip${filter === item.id ? " selected" : ""}`}
                data-filter={item.id}
                onClick={() => setFilter(item.id)}
              >
                {item.label}
              </button>
            ))}
          </div>
          <div className="model-pop-count muted">
            {filtered.length} match(es){filtered.length > MAX_RENDERED_ITEMS ? ` · showing first ${MAX_RENDERED_ITEMS}` : ""}
          </div>
          <div className="model-list" role="listbox" aria-label="Models">
            {filtered.length === 0 ? (
              <p className="empty-state muted">{models.length ? "No matching models." : "Model catalog is not loaded yet."}</p>
            ) : filtered.slice(0, MAX_RENDERED_ITEMS).map((model) => {
              const type = String(model.model_type || "");
              const mKind = modelCategory(model);
              const mAvail = modelAvailabilityStatus(model);
              const name = modelDisplayName(model);
              const isSelected = type === selectedModel;
              return (
                <button
                  type="button"
                  key={type}
                  role="option"
                  aria-selected={isSelected}
                  data-model={type}
                  className={`model-option${isSelected ? " selected" : ""}`}
                  onClick={() => choose(type)}
                >
                  <span className={`model-avatar sm kind-${mKind}`} aria-hidden="true">
                    {(name || "?").trim().charAt(0).toUpperCase()}
                  </span>
                  <span className="model-option-text">
                    <strong>{name}</strong>
                    <small>{type} · {model.family_label || model.family || ""}</small>
                  </span>
                  <span className={`availability-dot avail-${mAvail}`} title={availabilityLabel(mAvail)} />
                </button>
              );
            })}
          </div>
        </div>
      ) : null}
    </div>
  );
}
