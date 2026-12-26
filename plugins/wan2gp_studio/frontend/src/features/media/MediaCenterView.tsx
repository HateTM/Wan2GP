import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { Thumbnail } from "./Thumbnail";
import { listMedia } from "../../api/media";
import type { MediaCard } from "../../api/types";
import {
  MAX_WINDOW_PAGES,
  PAGE,
  PageWindowCache,
  columnsForWidth,
  computeVirtualWindow,
} from "./windowCache";
import { useMediaUiStore } from "./mediaUiStore";
import { UploadCenter } from "./UploadCenter";
import { jobsStore } from "../queue/jobsManager";
import "./media.css";

const ROW_HEIGHT = 236;
const MAX_SELECTION = 1000;

export function MediaCenterView() {
  const queryClient = useQueryClient();
  const [kind, setKind] = useState("all");
  const [sort, setSort] = useState("date_desc");
  const [searchInput, setSearchInput] = useState("");
  const [q, setQ] = useState("");
  const [refreshNonce, setRefreshNonce] = useState(0);
  const [total, setTotal] = useState<number | null>(null);
  const [version, setVersion] = useState(0);
  const [scrollTop, setScrollTop] = useState(0);
  const [viewportHeight, setViewportHeight] = useState(700);
  const [columns, setColumns] = useState(5);
  const [selected, setSelected] = useState<Set<string>>(new Set());

  const cacheRef = useRef<PageWindowCache<MediaCard>>(new PageWindowCache<MediaCard>(PAGE, MAX_WINDOW_PAGES));
  const inFlightRef = useRef<Set<number>>(new Set());
  const epochRef = useRef(0);
  const scrollRef = useRef<HTMLDivElement>(null);

  // Debounce search input (300 ms setTimeout, no interval).
  useEffect(() => {
    const timer = window.setTimeout(() => setQ(searchInput.trim()), 300);
    return () => window.clearTimeout(timer);
  }, [searchInput]);

  // Reset cache on filter changes (scroll position and selection belong to a filter view).
  useEffect(() => {
    epochRef.current += 1;
    cacheRef.current.clear();
    inFlightRef.current.clear();
    setTotal(null);
    setSelected(new Set());
    setScrollTop(0);
    scrollRef.current?.scrollTo({ top: 0 });
  }, [kind, sort, q]);

  // Soft refresh on background media invalidations: drop cached pages so the visible window
  // reloads (refreshNonce is in the page-fetch effect below), without touching scroll/selection.
  useEffect(() => {
    epochRef.current += 1;
    cacheRef.current.clear();
    inFlightRef.current.clear();
    setVersion((v) => v + 1);
  }, [refreshNonce]);

  // Resize observer keeps columns in {2,4,5} so PAGE=200 is row-aligned.
  useEffect(() => {
    const el = scrollRef.current;
    if (!el || typeof ResizeObserver === "undefined") return;
    const update = () => {
      setColumns(columnsForWidth(el.clientWidth));
      setViewportHeight(el.clientHeight || 700);
    };
    update();
    const observer = new ResizeObserver(update);
    observer.observe(el);
    return () => observer.disconnect();
  }, []);

  const estimatedTotal = total ?? PAGE * 2;
  const win = useMemo(
    () => computeVirtualWindow(scrollTop, viewportHeight, ROW_HEIGHT, estimatedTotal, columns, 1),
    [scrollTop, viewportHeight, estimatedTotal, columns],
  );

  const startIndex = win.startIndex;
  const endIndex = win.endIndex;

  // Fetch missing pages intersecting the visible DOM window; hard-evict far pages from RAM.
  useEffect(() => {
    const cache = cacheRef.current;
    cache.setFocus(Math.floor(startIndex / PAGE) || 0);
    const missing = cache.missingPagesForRange(startIndex, Math.max(startIndex, endIndex));
    const toFetch = missing.filter((p) => !inFlightRef.current.has(p));
    if (!toFetch.length) return;
    const epoch = epochRef.current;
    for (const pageIndex of toFetch) {
      inFlightRef.current.add(pageIndex);
      const offset = pageIndex * PAGE;
      listMedia({ kind, q, sort, limit: PAGE, offset })
        .then((res) => {
          inFlightRef.current.delete(pageIndex);
          if (epochRef.current !== epoch) return; // filter changed while in flight
          cache.putPage(pageIndex, res.items, Math.floor(startIndex / PAGE));
          const nextTotal = typeof res.total === "number" ? res.total : res.items.length;
          setTotal(nextTotal);
          setVersion((v) => v + 1);
        })
        .catch((err) => {
          inFlightRef.current.delete(pageIndex);
          if (epochRef.current === epoch) {
            jobsStore.getState().pushToast("error", `Media load failed: ${err instanceof Error ? err.message : String(err)}`);
          }
        });
    }
    // version intentionally omitted: inFlightRef prevents duplicate requests.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [startIndex, endIndex, kind, q, sort, refreshNonce, columns]);

  // Re-fetch window when TanStack Query media cache is invalidated (job completion, uploads).
  useEffect(() => {
    const unsubscribe = queryClient.getQueryCache().subscribe((event) => {
      if (event.type !== "updated") return;
      const key = event.query.queryKey;
      if (key[0] === "media" && key[1] === "preview" && event.query.state.isInvalidated) {
        setRefreshNonce((n) => n + 1);
      }
    });
    return unsubscribe;
  }, [queryClient]);

  const toggleSelect = useCallback((id: string) => {
    setSelected((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else {
        if (next.size >= MAX_SELECTION) {
          jobsStore.getState().pushToast("error", `Selection is capped at ${MAX_SELECTION} items`);
          return prev;
        }
        next.add(id);
      }
      return next;
    });
  }, []);

  const openLightbox = useMediaUiStore((s) => s.openLightbox);

  const cards = useMemo(() => {
    if (endIndex < startIndex) return [];
    const out: Array<{ index: number; row: number; col: number; item?: MediaCard }> = [];
    for (let index = startIndex; index <= endIndex; index++) {
      const row = Math.floor(index / columns);
      const col = index % columns;
      if (row > win.endRow) break;
      out.push({ index, row, col, item: cacheRef.current.getItem(index) });
    }
    return out;
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [startIndex, endIndex, columns, win.endRow, version]);

  return (
    <div className="mc-page" data-testid="media-center-view">
      <div className="gen-page-head">
        <div>
          <h2>Media Center</h2>
          <p className="muted">
            {total === null ? "Loading library…" : total > 0 ? `${total} matching files. Open a result to reuse it in Generate or Workflow.` : null}
          </p>
        </div>
        <div className="mc-head-actions">
          <button type="button" className="btn btn-quiet btn-sm" onClick={() => setRefreshNonce((n) => n + 1)} data-testid="mc-refresh">Refresh</button>
        </div>
      </div>

      <div className="card mc-toolbar">
        <div className="mc-filters">
          <label>
            Type{" "}
            <select className="pf-select" value={kind} onChange={(e) => setKind(e.target.value)} data-testid="mc-kind-filter">
              <option value="all">All</option>
              <option value="image">Image</option>
              <option value="video">Video</option>
              <option value="audio">Audio</option>
              <option value="world">World</option>
            </select>
          </label>
          <label>
            Sort{" "}
            <select className="pf-select" value={sort} onChange={(e) => setSort(e.target.value)} data-testid="mc-sort">
              <option value="date_desc">Newest first</option>
              <option value="date_asc">Oldest first</option>
              <option value="name_asc">Name A→Z</option>
              <option value="name_desc">Name Z→A</option>
              <option value="size_desc">Largest</option>
              <option value="size_asc">Smallest</option>
            </select>
          </label>
          <input
            type="search"
            className="mc-search"
            placeholder="Search by name or prompt…"
            value={searchInput}
            onChange={(e) => setSearchInput(e.target.value)}
            aria-label="Search media"
            data-testid="mc-search"
          />
        </div>
        {selected.size > 0 && (
          <div className="mc-selection-info">
              <span data-testid="mc-selected-count">Selected {selected.size} / {MAX_SELECTION}</span>
              <button type="button" className="btn btn-xs btn-quiet" onClick={() => setSelected(new Set())}>Clear selection</button>
          </div>
        )}
      </div>

      <div className="mc-scroll card" ref={scrollRef} onScroll={(e) => setScrollTop(e.currentTarget.scrollTop)} data-testid="mc-scroll">
        <div className="mc-virtual-canvas" style={{ height: win.totalHeight, position: "relative" }} data-testid="mc-canvas">
          {cards.map(({ index, row, col, item }) => {
            const top = row * ROW_HEIGHT;
            const widthPct = 100 / columns;
            const style: React.CSSProperties = {
              position: "absolute",
              top,
              left: `${col * widthPct}%`,
              width: `${widthPct}%`,
              height: ROW_HEIGHT,
              padding: 5,
            };
            if (!item) {
              return (
                <div key={`skel-${index}`} className="mc-cell" style={style}>
                  <div className="mc-card mc-skeleton" data-skeleton="1" aria-busy="true">
                    <div className="mc-thumb-skel" />
                    <div className="mc-line-skel" />
                  </div>
                </div>
              );
            }
            const isSelected = selected.has(item.id);
            return (
              <div key={item.id} className="mc-cell" style={style}>
                <div
                  className={`mc-card${isSelected ? " selected" : ""}`}
                  data-testid="mc-card"
                  data-media-id={item.id}
                >
                  <label className="mc-check">
                    <input type="checkbox" checked={isSelected} onChange={() => toggleSelect(item.id)} aria-label={`Select ${item.name}`} />
                  </label>
                  <button type="button" className="mc-open" aria-label={`Open ${item.name}`} onClick={() => openLightbox(item.id)} />
                  <div className="mc-thumb">
                    <Thumbnail id={item.id} />
                    <span className="mc-kind-tag">{item.kind}</span>
                  </div>
                  <div className="mc-card-name" title={item.name}>{item.name}</div>
                  <div className="mc-card-sub muted">{((item.size ?? 0) / 1024).toFixed(0)} KiB</div>
                </div>
              </div>
            );
          })}
          {total === 0 && !inFlightRef.current.size ? (
            <div className="muted mc-empty">
              {kind === "all" && !q ? (
                <>
                  <p>Your library is empty. Create your first result or upload a file.</p>
                  <a className="link" href="#/generate">Generate</a> · <a className="link" href="#/workflow">Workflow</a>
                </>
              ) : (
                <>
                  <p>No media matched these filters.</p>
                  <button type="button" className="btn" onClick={() => {
                    setKind("all");
                    setSearchInput("");
                    setQ("");
                  }}>Clear filters</button>
                </>
              )}
            </div>
          ) : null}
        </div>
      </div>

      <UploadCenter
        onDrained={() => {
          setRefreshNonce((n) => n + 1);
          void queryClient.invalidateQueries({ queryKey: ["media", "preview"] });
        }}
      />
    </div>
  );
}
