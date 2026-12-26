import { useMemo, useState, type KeyboardEvent } from "react";
import { useQuery } from "@tanstack/react-query";
import { apiUrl } from "../../api/client";
import { getMediaDetail, listMedia } from "../../api/media";
import type { MediaCard } from "../../api/types";
import { ModalDialog } from "../../components/ModalDialog";
import { formatApiError, formatCount, kindLabel } from "../../utils/format";
import { KIND_LABEL, type ExpectedMediaKind } from "../parameters/mediaRoles";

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
  const [search, setSearch] = useState("");
  const limit = multiple ? (maxItems ?? 32) : 1;

  const queryKind = kind === "any" ? undefined : kind;
  const query = useQuery({
    queryKey: ["media", "picker", queryKind || "all", pageIndex],
    queryFn: () => listMedia({ kind: queryKind, limit: PICKER_PAGE, offset: pageIndex * PICKER_PAGE }),
    staleTime: 20_000,
    gcTime: 60_000,
  });

  const items = useMemo(() => {
    const all = query.data?.items ?? [];
    const needle = search.trim().toLowerCase();
    return needle ? all.filter((item) => item.name.toLowerCase().includes(needle)) : all;
  }, [query.data, search]);
  const total = typeof query.data?.total === "number" ? query.data.total : 0;
  const selectedIds = Object.keys(selected);
  const hasNextPage = (pageIndex + 1) * PICKER_PAGE < total;

  const onDialogKeyDown = (event: KeyboardEvent<HTMLDivElement>) => {
    if (event.target instanceof HTMLInputElement) return;
    if (event.key === "PageDown" && hasNextPage) {
      event.preventDefault();
      setPageIndex((p) => p + 1);
    } else if (event.key === "PageUp" && pageIndex > 0) {
      event.preventDefault();
      setPageIndex((p) => Math.max(0, p - 1));
    }
  };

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
      setError(formatApiError(err, "Could not attach the selected items."));
    } finally {
      setBusy(false);
    }
  };

  return (
    <ModalDialog className="lightbox-backdrop picker-backdrop" ariaLabel="Choose media from Library" onClose={onClose}>
      <div className="picker-dialog card" data-testid="media-picker-dialog" onKeyDown={onDialogKeyDown}>
        <header className="lightbox-head picker-head">
          <div>
            <h3>Choose from Library</h3>
            <small className="muted">
              {kind === "any" ? "Any media type" : `${kindLabel(KIND_LABEL[kind])} files only`} · up to {formatCount(limit, "item")}
            </small>
          </div>
          <button type="button" className="btn btn-xs btn-quiet" onClick={onClose} aria-label="Close picker">✕</button>
        </header>
        <div className="picker-search-row">
          <input
            type="search"
            className="input picker-search"
            placeholder="Filter this page by file name…"
            value={search}
            onChange={(event) => setSearch(event.target.value)}
            aria-label="Filter files on this page"
            data-autofocus
          />
        </div>
        <div className="picker-grid">
          {query.isLoading ? <p className="muted">Loading files…</p> : null}
          {query.error ? <p className="error-text" role="alert">{formatApiError(query.error, "Could not load Library files.")}</p> : null}
          {items.map((card) => {
            const isSelected = Boolean(selected[card.id]);
            return (
              <button
                key={card.id}
                type="button"
                aria-pressed={isSelected}
                className={`picker-item${isSelected ? " selected" : ""}`}
                onClick={() => toggle(card)}
                data-picker-id={card.id}
              >
                <span className="picker-thumb">
                  <img src={apiUrl(`media/${encodeURIComponent(card.id)}/thumbnail`)} alt="" loading="lazy" />
                </span>
                <small title={card.name}>{card.name}</small>
              </button>
            );
          })}
          {!query.isLoading && items.length === 0 ? (
            <p className="muted">{search.trim() ? "No files on this page match that filter." : `No ${kind === "any" ? "media" : kindLabel(KIND_LABEL[kind]).toLowerCase()} files in Library yet.`}</p>
          ) : null}
        </div>
        {error ? <p className="error-text" role="alert">{error}</p> : null}
        <footer className="lightbox-head picker-footer">
          <div className="picker-pager">
            <button type="button" className="btn btn-xs btn-quiet" disabled={pageIndex === 0} onClick={() => setPageIndex((p) => Math.max(0, p - 1))} aria-label="Previous page (Page Up)">← Prev</button>
            <span className="muted">{items.length} shown · {total} total · PgUp / PgDn to page</span>
            <button type="button" className="btn btn-xs btn-quiet" disabled={!hasNextPage} onClick={() => setPageIndex((p) => p + 1)} aria-label="Next page (Page Down)">Next →</button>
          </div>
          <div className="picker-pager">
            <button type="button" className="btn btn-quiet btn-sm" onClick={onClose}>Cancel</button>
            <button type="button" className="btn btn-primary btn-sm" disabled={!selectedIds.length || busy} onClick={() => { void confirm(); }} data-testid="picker-confirm">
              {busy ? "Loading…" : `Select (${selectedIds.length})`}
            </button>
          </div>
        </footer>
      </div>
    </ModalDialog>
  );
}
