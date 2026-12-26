import { useEffect, useMemo, useRef, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { listMedia } from "../../api/media";
import { apiUrl } from "../../api/client";
import type { MediaCard } from "../../api/types";
import { useMediaUiStore } from "../media/mediaUiStore";
import { generateUiStore } from "./generateUiStore";
import { formatApiError, formatBytes, formatDuration, kindLabel } from "../../utils/format";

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

function itemFacts(item: MediaCard | null): string {
  if (!item) return "";
  const parts: string[] = [kindLabel(item.kind)];
  if (item.width && item.height) parts.push(`${item.width}×${item.height}`);
  if (item.duration) parts.push(formatDuration(item.duration));
  if (item.size) parts.push(formatBytes(item.size));
  if (item.seed !== undefined && item.seed !== null) parts.push(`seed ${item.seed}`);
  return parts.join(" · ");
}

function sendToGenerate(item: MediaCard) {
  if (!item.path) return;
  const key = item.kind === "video" ? "video_guide" : item.kind === "audio" ? "audio_guide" : "image_guide";
  generateUiStore.getState().queueAttachments([{ path: item.path, key, id: item.id, name: item.name }]);
  window.location.hash = "#/generate";
}

export function PreviewPanel({ panelRef }: { panelRef: React.RefObject<HTMLElement | null> }) {
  const [kind, setKind] = useState("all");
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const tabRefs = useRef<Record<string, HTMLButtonElement | null>>({});
  const previousTopId = useRef<string | null>(null);
  const openLightbox = useMediaUiStore((s) => s.openLightbox);

  const query = useQuery({
    queryKey: ["media", "preview"],
    queryFn: () => listMedia({ limit: 24 }),
    gcTime: 60_000,
    staleTime: 30_000,
    refetchInterval: false,
    refetchIntervalInBackground: false,
  });

  const allItems = useMemo(() => {
    const all = Array.isArray(query.data?.items) ? query.data.items : [];
    return all;
  }, [query.data]);

  const items = useMemo(() => {
    return kind === "all" ? allItems : allItems.filter((item) => item.kind === kind);
  }, [allItems, kind]);

  useEffect(() => {
    const topId = allItems[0]?.id ?? null;
    if (topId && previousTopId.current && topId !== previousTopId.current) {
      setSelectedId(topId);
    }
    previousTopId.current = topId;
  }, [allItems]);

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

  const onTabKeyDown = (event: React.KeyboardEvent<HTMLButtonElement>, index: number) => {
    let next = index;
    if (event.key === "ArrowRight") next = (index + 1) % TABS.length;
    else if (event.key === "ArrowLeft") next = (index - 1 + TABS.length) % TABS.length;
    else if (event.key === "Home") next = 0;
    else if (event.key === "End") next = TABS.length - 1;
    else return;
    event.preventDefault();
    const target = TABS[next];
    setKind(target.id);
    tabRefs.current[target.id]?.focus();
  };

  return (
    <section ref={panelRef} tabIndex={-1} aria-label="Recent results" className="card preview-panel" data-testid="preview-panel">
      <div className="preview-header">
        <div className="preview-tabs" role="tablist" aria-label="Preview kind filter">
          {TABS.map((tab, index) => (
            <button
              key={tab.id}
              ref={(el) => { tabRefs.current[tab.id] = el; }}
              type="button"
              role="tab"
              id={`preview-tab-${tab.id}`}
              aria-selected={kind === tab.id}
              aria-controls="preview-stage-panel"
              tabIndex={kind === tab.id ? 0 : -1}
              className={`preview-tab${kind === tab.id ? " selected" : ""}`}
              data-kind={tab.id}
              onClick={() => setKind(tab.id)}
              onKeyDown={(event) => onTabKeyDown(event, index)}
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
          aria-label="Refresh recent results"
        >
          Refresh
        </button>
      </div>

      <div className="preview-stage" id="preview-stage-panel" role="tabpanel" aria-label="Selected result" data-testid="preview-stage">
        {query.isLoading ? (
          <div className="preview-empty muted"><strong>Loading results…</strong></div>
        ) : query.error ? (
          <div className="preview-empty">
            <strong className="error-text">Could not load media</strong>
            <span className="muted">{formatApiError(query.error, "Library is not responding.")}</span>
            <button type="button" className="btn btn-xs btn-quiet" onClick={() => { void query.refetch(); }}>Try again</button>
          </div>
        ) : !selected ? (
          <div className="preview-empty muted">
            <strong>No results yet</strong>
            <span>Run a generation above — new results appear here when they finish.</span>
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
              <span className="muted">Worlds are explored in WanGP's native Worlds gallery.</span>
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
          <div className="preview-quick-actions">
            <button type="button" className="btn btn-xs btn-quiet" onClick={() => openLightbox(selected.id)}>
              Open preview
            </button>
            {selected.kind !== "world" && selected.path ? (
              <button type="button" className="btn btn-xs btn-quiet" onClick={() => sendToGenerate(selected)}>
                Use in Generate
              </button>
            ) : null}
            <a className="btn btn-xs btn-quiet" href={fileUrl(selected)} target="_blank" rel="noreferrer">Open file ↗</a>
          </div>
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
              aria-pressed={item.id === selected?.id}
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
