import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { apiUrl } from "../../api/client";
import { getMediaDetail, listMedia } from "../../api/media";
import type { MediaCard } from "../../api/types";
import type { ExpectedMediaKind } from "../parameters/mediaRoles";

export interface PickedMedia {
  path: string;
  id: string;
  name: string;
}

export interface MediaPickerDialogProps {
  kind: ExpectedMediaKind;
  multiple?: boolean;
  maxItems?: number;
  onSelect: (items: PickedMedia[]) => void;
  onClose: () => void;
}

const PICKER_PAGE = 60;

export function MediaPickerDialog({ kind, multiple = false, maxItems, onSelect, onClose }: MediaPickerDialogProps) {
  const [pageIndex, setPageIndex] = useState(0);
  const [selected, setSelected] = useState<Record<string, MediaCard>>({});
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const limit = multiple ? (maxItems ?? 32) : 1;

  const queryKind = kind === "any" ? undefined : kind;
  const query = useQuery({
    queryKey: ["media", "picker", queryKind || "all", pageIndex],
    queryFn: () => listMedia({ kind: queryKind, limit: PICKER_PAGE, offset: pageIndex * PICKER_PAGE }),
    staleTime: 20_000,
    gcTime: 60_000,
  });

  const items = query.data?.items ?? [];
  const total = typeof query.data?.total === "number" ? query.data.total : 0;
  const selectedIds = Object.keys(selected);

  const toggle = (card: MediaCard) => {
    setSelected((prev) => {
      const next = { ...prev };
      if (next[card.id]) delete next[card.id];
      else {
        if (limit === 1) return { [card.id]: card };
        if (Object.keys(next).length >= limit) return next;
        next[card.id] = card;
      }
      return next;
    });
  };

  const confirm = async () => {
    if (!selectedIds.length || busy) return;
    setBusy(true);
    setError("");
    try {
      const details = await Promise.all(selectedIds.map((id) => getMediaDetail(id)));
      const picked: PickedMedia[] = [];
      for (const d of details) {
        if (d.item.path) picked.push({ path: d.item.path, id: d.item.id, name: d.item.name });
      }
      if (!picked.length) throw new Error("Selected items did not return a file path");
      onSelect(picked);
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="lightbox-backdrop picker-backdrop" role="dialog" aria-modal="true" aria-label="Choose from Media Center" onClick={onClose}>
      <div className="picker-dialog card" onClick={(event) => event.stopPropagation()} data-testid="media-picker-dialog">
        <header className="lightbox-head">
          <h3>Choose from Media Center <small className="muted">({kind}, max {limit})</small></h3>
          <button type="button" className="btn btn-xs btn-quiet" onClick={onClose} aria-label="Close picker">✕</button>
        </header>
        <div className="picker-grid">
          {items.map((card) => {
            const isSelected = Boolean(selected[card.id]);
            return (
              <button
                key={card.id}
                type="button"
                className={`picker-item${isSelected ? " selected" : ""}`}
                onClick={() => toggle(card)}
                data-picker-id={card.id}
              >
                <span className="picker-thumb">
                  <img src={apiUrl(`media/${encodeURIComponent(card.id)}/thumbnail`)} alt={card.name} loading="lazy" />
                </span>
                <small title={card.name}>{card.name}</small>
              </button>
            );
          })}
          {!query.isLoading && items.length === 0 ? <p className="muted">No files of this type in Media Center yet.</p> : null}
        </div>
        {error ? <p className="error-text" role="alert">{error}</p> : null}
        <footer className="lightbox-head picker-footer">
          <div className="picker-pager">
            <button type="button" className="btn btn-xs btn-quiet" disabled={pageIndex === 0} onClick={() => setPageIndex((p) => Math.max(0, p - 1))}>← Prev</button>
            <span className="muted">{items.length} shown · {total} total</span>
            <button type="button" className="btn btn-xs btn-quiet" disabled={(pageIndex + 1) * PICKER_PAGE >= total} onClick={() => setPageIndex((p) => p + 1)}>Next →</button>
          </div>
          <div className="picker-pager">
            <button type="button" className="btn btn-quiet btn-sm" onClick={onClose}>Cancel</button>
            <button type="button" className="btn btn-primary btn-sm" disabled={!selectedIds.length || busy} onClick={() => { void confirm(); }} data-testid="picker-confirm">
              {busy ? "Loading…" : `Select (${selectedIds.length})`}
            </button>
          </div>
        </footer>
      </div>
    </div>
  );
}
