import { useState } from "react";
import { apiUrl } from "../../api/client";
import { listMedia } from "../../api/media";
import { useMediaUiStore } from "./mediaUiStore";

export function MediaDock({ onDismiss }: { onDismiss?: () => void }) {
  const [open, setOpen] = useState(false);
  const [expandedOnce, setExpandedOnce] = useState(false);
  const openLightbox = useMediaUiStore((s) => s.openLightbox);
  const [items, setItems] = useState<Array<{ id: string; name: string }>>([]);
  const [loading, setLoading] = useState(false);
  const [loaded, setLoaded] = useState(false);

  async function toggle() {
    const next = !open;
    setOpen(next);
    if (!next) return;
    if (!expandedOnce) {
      setExpandedOnce(true);
      setLoading(true);
      try {
        const res = await listMedia({ limit: 24 });
        setItems(res.items.map((item) => ({ id: item.id, name: item.name })));
      } catch {
        setItems([]);
      } finally {
        setLoading(false);
        setLoaded(true);
      }
    } else {
      setLoaded(true);
    }
  }

  return (
    <div className={`media-dock${open ? " open" : ""}`} data-testid="media-dock">
      <div className="media-dock-head">
        <button type="button" className="media-dock-bar" aria-expanded={open} onClick={() => { void toggle(); }} data-testid="media-dock-toggle">
          <span>Recent media</span>
          <span className="muted">{open ? "Collapse" : "Show recent"}</span>
        </button>
        {onDismiss ? (
          <button type="button" className="media-dock-dismiss" onClick={onDismiss} aria-label="Hide media dock">
            Hide
          </button>
        ) : null}
      </div>
      {open ? (
        <div className="media-dock-strip" data-testid="media-dock-strip">
          {loading ? <span className="muted media-dock-loading">Loading…</span> : null}
          {items.map((item) => (
            <button key={item.id} type="button" className="media-dock-thumb" title={item.name} aria-label={`Open ${item.name}`} onClick={() => openLightbox(item.id)}>
              <img src={apiUrl(`media/${encodeURIComponent(item.id)}/thumbnail`)} alt="" loading="lazy" />
            </button>
          ))}
          {loaded && !loading && items.length === 0 ? <span className="muted media-dock-loading">No media yet</span> : null}
        </div>
      ) : null}
    </div>
  );
}
