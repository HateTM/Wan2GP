import { useQuery } from "@tanstack/react-query";
import { Thumbnail } from "../media/Thumbnail";
import { useMediaUiStore } from "../media/mediaUiStore";
import { pluginStateLabel } from "../system/statusLabels";
import { listMedia } from "../../api/media";
import { getModelsSummary } from "../../api/models";
import { getEnvironment } from "../../api/system";
import { formatCount, kindLabel } from "../../utils/format";
import "../views.css";

export function DashboardView({ enabled = true }: { enabled?: boolean }) {
  const summary = useQuery({ queryKey: ["models", "summary"], queryFn: getModelsSummary });
  const environment = useQuery({ queryKey: ["system", "environment"], queryFn: getEnvironment });
  const mediaQuery = useQuery({
    queryKey: ["media", "dashboard-latest"],
    queryFn: () => listMedia({ limit: 8 }),
    enabled,
    staleTime: 15_000,
  });
  const openLightbox = useMediaUiStore((s) => s.openLightbox);

  const media = mediaQuery.data?.items || [];

  return (
    <div className="page-stack" data-testid="dashboard-view">
      <div className="gen-page-head">
        <div>
          <h2>Dashboard</h2>
          <p className="muted">Model readiness, installed plugins and recent outputs. Runtime and active jobs stay in the header.</p>
        </div>
        <div className="vw-btn-row" style={{ marginTop: 0 }}>
          <a className="btn btn-primary btn-sm" href="#/generate">Open Generate</a>
          <a className="btn btn-secondary btn-sm" href="#/workflow">Open Workflow</a>
        </div>
      </div>

      <div className="cards-grid">
        <section className="card" data-testid="dash-models-card">
          <h3>Models by output</h3>
          <div className="stat-row">
            <strong>{summary.data?.total ?? 0}</strong>
            <span>models · {summary.data?.available ?? 0} ready</span>
          </div>
          <div className="pill-list">
            {Object.entries(summary.data?.by_output || {}).map(([kind, bucket]) => (
              <span className="chip" key={kind}>{kindLabel(kind)}: {bucket.available}/{bucket.total}</span>
            ))}
          </div>
          <p className="dash-card-link">
            <a className="link" href="#/models">Browse Models catalog →</a>
          </p>
        </section>

        <section className="card" data-testid="dash-plugins-card">
          <h3>Environment and plugins</h3>
          <p className="muted dash-card-copy">
            {environment.data
              ? `${formatCount(environment.data.plugins.length, "plugin")} detected · ${environment.data.plugins.filter((p) => p.state === "enabled").length} enabled`
              : "Plugin status not available"}
          </p>
          <div className="pill-list">
            {(environment.data?.plugins || []).slice(0, 10).map((p) => (
              <span className={`chip chip-${p.state}`} key={p.id}>{p.id} · {pluginStateLabel(p.state)}</span>
            ))}
          </div>
          <p className="dash-card-link"><a className="link" href="#/plugins">Plugin health →</a></p>
        </section>
      </div>

      <section className="card" data-testid="dash-latest-media">
        <div className="dash-section-head">
          <h3>Latest outputs</h3>
          <a className="link dash-card-link" href="#/gallery">Open Media Center →</a>
        </div>
        {media.length ? (
          <div className="vw-thumbs dash-thumbs">
            {media.map((item) => (
              <div key={item.id} className="vw-thumb-card" title={item.path || item.name}>
                <button
                  type="button"
                  className="vw-thumb-open"
                  aria-label={`Open ${item.name}`}
                  onClick={() => openLightbox(item.id)}
                >
                  <Thumbnail id={item.id} />
                  <span className="vw-thumb-kind">{kindLabel(item.kind)}</span>
                </button>
                <button type="button" className="link vw-thumb-name" onClick={() => openLightbox(item.id)}>
                  <span>{item.name}</span>
                </button>
              </div>
            ))}
          </div>
        ) : (
          <p className="muted dash-card-copy">No generated media in the library yet.</p>
        )}
      </section>
    </div>
  );
}
