import { useEffect, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { apiUrl } from "../../api/client";
import { listMedia } from "../../api/media";
import { useMediaUiStore } from "./mediaUiStore";

export function MediaDock() {
  const [open, setOpen] = useState(false);
  const openLightbox = useMediaUiStore((s) => s.openLightbox);
  const query = useQuery({
    queryKey: ["media", "dock"],
    queryFn: () => listMedia({ limit: 24 }),
    enabled: false, // never polls by itself; fetched explicitly on each expand
    staleTime: Infinity,
    gcTime: 60_000,
  });
  const { refetch } = query;

  useEffect(() => {
    if (open) void refetch();
  }, [open, refetch]);

  const items = query.data?.items ?? [];

  return (
    <div className={`media-dock${open ? " open" : ""}`} data-testid="media-dock">
      <button type="button" className="media-dock-bar" aria-expanded={open} onClick={() => setOpen((v) => !v)} data-testid="media-dock-toggle">
        <span>Media dock · last 24</span>
        <span className="muted">{open ? "▾ collapse" : "▸ expand"}</span>
      </button>
      {open ? (
        <div className="media-dock-strip" data-testid="media-dock-strip">
          {query.isFetching ? <span className="muted media-dock-loading">Loading…</span> : null}
          {items.map((item) => (
            <button key={item.id} type="button" className="media-dock-thumb" title={item.name} onClick={() => openLightbox(item.id)}>
              <img src={apiUrl(`media/${encodeURIComponent(item.id)}/thumbnail`)} alt={item.name} loading="lazy" />
            </button>
          ))}
          {!query.isFetching && items.length === 0 ? <span className="muted media-dock-loading">No media yet</span> : null}
        </div>
      ) : null}
    </div>
  );
}
