import { useEffect, useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { listMedia } from "../../api/media";
import { apiUrl } from "../../api/client";
import type { MediaCard } from "../../api/types";

const TABS = [
  { id: "all", label: "All" },
  { id: "video", label: "Video" },
  { id: "image", label: "Image" },
  { id: "audio", label: "Audio" },
  { id: "world", label: "World" },
];

function fileUrl(item: MediaCard): string {
  return apiUrl(`media/${encodeURIComponent(item.id)}/file`);
}

function thumbUrl(item: MediaCard): string {
  return apiUrl(`media/${encodeURIComponent(item.id)}/thumbnail`);
}

function formatSize(bytes?: number): string {
  if (!bytes) return "";
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

function itemFacts(item: MediaCard | null): string {
  if (!item) return "";
  const parts: string[] = [item.kind || "media"];
  if (item.width && item.height) parts.push(`${item.width}×${item.height}`);
  if (item.duration) parts.push(`${Math.round(item.duration)}s`);
  const size = formatSize(item.size);
  if (size) parts.push(size);
  if (item.seed !== undefined && item.seed !== null) parts.push(`seed ${item.seed}`);
  return parts.join(" · ");
}

export function PreviewPanel({ panelRef }: { panelRef: React.RefObject<HTMLElement | null> }) {
  const [kind, setKind] = useState("all");
  const [selectedId, setSelectedId] = useState<string | null>(null);

  const query = useQuery({
    queryKey: ["media", "preview"],
    queryFn: () => listMedia({ limit: 24 }),
    gcTime: 60_000,
    staleTime: 30_000,
    refetchInterval: false,
    refetchIntervalInBackground: false,
  });

  const items = useMemo(() => {
    const all = Array.isArray(query.data?.items) ? query.data.items : [];
    return kind === "all" ? all : all.filter((item) => item.kind === kind);
  }, [query.data, kind]);

  useEffect(() => {
    if (!items.length) {
      setSelectedId(null);
      return;
    }
    if (!selectedId || !items.some((item) => item.id === selectedId)) {
      setSelectedId(items[0].id);
    }
  }, [items, selectedId]);

  const selected = items.find((item) => item.id === selectedId) || null;

  return (
    <section ref={panelRef} tabIndex={-1} aria-label="Recent results" className="card preview-panel" data-testid="preview-panel">
      <div className="preview-header">
        <div className="preview-tabs" role="tablist" aria-label="Preview kind filter">
          {TABS.map((tab) => (
            <button
              key={tab.id}
              type="button"
              role="tab"
              aria-selected={kind === tab.id}
              className={`preview-tab${kind === tab.id ? " selected" : ""}`}
              data-kind={tab.id}
              onClick={() => setKind(tab.id)}
            >
              {tab.label}
            </button>
          ))}
        </div>
        <button
          type="button"
          className="btn btn-xs btn-quiet"
          onClick={() => { void query.refetch(); }}
          title="Refresh recent results"
        >
          Refresh
        </button>
      </div>

      <div className="preview-stage" data-testid="preview-stage">
        {query.isLoading ? (
          <div className="preview-empty muted"><strong>Loading recent results…</strong></div>
        ) : query.error ? (
          <div className="preview-empty">
            <strong className="error-text">Media unavailable</strong>
            <span className="muted">{query.error instanceof Error ? query.error.message : String(query.error)}</span>
          </div>
        ) : !selected ? (
          <div className="preview-empty muted">
            <strong>No result yet</strong>
            <span>Run a generation above — the newest results appear here automatically when they complete.</span>
          </div>
        ) : selected.kind === "video" ? (
          <video
            key={selected.id}
            className="preview-media"
            controls
            playsInline
            preload="metadata"
            src={fileUrl(selected)}
            data-testid="preview-media-video"
          />
        ) : selected.kind === "audio" ? (
          <div className="preview-audio-wrap">
            <img className="preview-audio-poster" src={thumbUrl(selected)} alt="" loading="lazy" />
            <audio key={selected.id} controls src={fileUrl(selected)} data-testid="preview-media-audio" />
          </div>
        ) : selected.kind === "world" ? (
          <div className="preview-world-card">
            <img className="preview-world-poster" src={thumbUrl(selected)} alt={selected.name} loading="lazy" />
            <div className="preview-world-note">
              <strong>{selected.name}</strong>
              <span className="muted">Worlds are explored in WanGP's native Worlds gallery (no iframe embedding).</span>
              <a className="btn btn-quiet" href="/" target="_blank" rel="noreferrer" data-testid="preview-open-worlds">
                Open WanGP Worlds gallery ↗
              </a>
            </div>
          </div>
        ) : (
          <img
            key={selected.id}
            className="preview-media"
            src={fileUrl(selected)}
            alt={selected.name}
            data-testid="preview-media-image"
          />
        )}
      </div>

      {selected ? (
        <div className="preview-meta-row">
          <div className="preview-caption">
            <strong>{selected.name}</strong>
            <small className="muted">{itemFacts(selected)}</small>
          </div>
          <a className="btn btn-xs btn-quiet" href={fileUrl(selected)} target="_blank" rel="noreferrer">Open file ↗</a>
        </div>
      ) : null}

      {items.length > 0 ? (
        <div className="preview-strip" data-testid="preview-strip">
          {items.slice(0, 24).map((item) => (
            <button
              key={item.id}
              type="button"
              className={`preview-thumb${item.id === selected?.id ? " selected" : ""}`}
              data-media={item.id}
              title={item.name}
              aria-label={`Select ${item.name}`}
              onClick={() => setSelectedId(item.id)}
            >
              <img src={thumbUrl(item)} alt="" loading="lazy" />
              {item.kind !== "image" ? <span className="preview-thumb-badge">{item.kind === "video" ? "▶" : item.kind === "audio" ? "♪" : "◎"}</span> : null}
            </button>
          ))}
        </div>
      ) : null}
    </section>
  );
}
