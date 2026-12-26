import { useQuery } from "@tanstack/react-query";
import { apiUrl } from "../../api/client";
import { Thumbnail } from "../media/Thumbnail";
import { pluginStateLabel, sessionLabel } from "../system/statusLabels";
import { listMedia } from "../../api/media";
import { listTasks } from "../../api/jobs";
import { getModelsSummary } from "../../api/models";
import { getEnvironment, getHealth, getTelemetry } from "../../api/system";
import { visibleIntervalMs } from "../../app/visiblePolling";
import "../views.css";

export function DashboardView({ enabled = true }: { enabled?: boolean }) {
  const health = useQuery({ queryKey: ["system", "health"], queryFn: getHealth });
  const summary = useQuery({ queryKey: ["models", "summary"], queryFn: getModelsSummary });
  const environment = useQuery({ queryKey: ["system", "environment"], queryFn: getEnvironment });
  const gpuTelemetry = useQuery({
    queryKey: ["system", "telemetry-chip"],
    queryFn: getTelemetry,
    refetchInterval: visibleIntervalMs(15_000),
    refetchIntervalInBackground: false,
    enabled,
  });
  const tasksQuery = useQuery({
    queryKey: ["tasks", "dashboard"],
    queryFn: () => listTasks(true),
    refetchInterval: visibleIntervalMs(5_000),
    refetchIntervalInBackground: false,
    enabled: enabled && typeof document !== "undefined",
  });
  const mediaQuery = useQuery({
    queryKey: ["media", "dashboard-latest"],
    queryFn: () => listMedia({ limit: 8 }),
    enabled,
    staleTime: 15_000,
  });

  const tasks = tasksQuery.data || [];
  const activeTasks = tasks.filter((t) => ["queued", "running", "submitting"].includes(t.status));
  const media = mediaQuery.data?.items || [];
  const gpu = gpuTelemetry.data?.gpu;

  return (
    <div className="page-stack" data-testid="dashboard-view">
      <div className="cards-grid">
        <section className="card" data-testid="dash-runtime-card">
          <h3>Runtime status</h3>
          <dl className="kv">
            <dt>API</dt>
            <dd>{health.isLoading ? "Checking…" : health.data?.status || "unavailable"}</dd>
            <dt>Core / runtime</dt>
            <dd>{environment.data?.core.version ?? "?"} · {environment.data?.core.runtime ?? health.data?.runtime}</dd>
            <dt>Session</dt>
            <dd>{sessionLabel(health.data?.session)}</dd>
            <dt>Plugin version</dt>
            <dd>{health.data?.version || "?"}</dd>
          </dl>
        </section>

        <section className="card" data-testid="dash-models-card">
          <h3>Models by output</h3>
          <div className="stat-row">
            <strong>{summary.data?.total ?? 0}</strong>
            <span>models · {summary.data?.available ?? 0} available</span>
          </div>
          <div className="pill-list">
            {Object.entries(summary.data?.by_output || {}).map(([kind, bucket]) => (
              <span className="chip" key={kind}>{kind}: {bucket.available}/{bucket.total}</span>
            ))}
          </div>
          <p style={{ marginTop: 10, fontSize: 12 }}>
            <a className="link" href="#/models">Browse Models catalog →</a>
          </p>
        </section>

        <section className="card" data-testid="dash-gpu-card">
          <h3>GPU snapshot</h3>
          <div className="stat-row">
            <strong>{gpu?.available ? `${Math.round(gpu.utilization_percent ?? 0)}%` : "—"}</strong>
            <span>{gpu?.available ? `VRAM ${Math.round(gpu.vram_percent ?? 0)}%` : "GPU telemetry unavailable"}</span>
          </div>
          <p className="muted" style={{ fontSize: 12 }}>{gpu?.name || "No NVML telemetry"}</p>
          <p style={{ fontSize: 12 }}><a className="link" href="#/resources">Open Resource Center →</a></p>
        </section>

        <section className="card" data-testid="dash-plugins-card">
          <h3>Environment / plugins</h3>
          <p className="muted" style={{ fontSize: 12 }}>
            {environment.data
              ? `${environment.data.plugins.length} detected · ${environment.data.plugins.filter((p) => p.state === "enabled").length} enabled`
              : "Plugin status unavailable"}
          </p>
          <div className="pill-list">
            {(environment.data?.plugins || []).slice(0, 10).map((p) => (
              <span className={`chip chip-${p.state}`} key={p.id}>{p.id} · {pluginStateLabel(p.state)}</span>
            ))}
          </div>
          <p style={{ marginTop: 10, fontSize: 12 }}><a className="link" href="#/plugins">Plugin health →</a></p>
        </section>
      </div>

      <section className="card" data-testid="dash-active-tasks">
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap" }}>
          <h3 style={{ margin: 0 }}>Active tasks ({activeTasks.length})</h3>
          <a className="link" href="#/queue" style={{ fontSize: 12 }}>Open Queue ({tasks.length} total) →</a>
        </div>
        {activeTasks.length ? (
          <div className="vw-list" style={{ marginTop: 10, maxHeight: 220 }}>
            {activeTasks.map((t) => (
              <div key={t.id} className="vw-list-item" data-task-id={t.id}>
                <span className="vw-list-item-title">
                  <span>{t.name || t.id}</span>
                  <span className="vw-badge vw-badge-warn">{t.status} {Math.round(t.progress || 0)}%</span>
                </span>
                <span className="vw-list-item-sub">{t.phase || t.message || t.kind}</span>
              </div>
            ))}
          </div>
        ) : (
          <p className="muted" style={{ fontSize: 12, marginBottom: 0 }}>No queued or running tasks right now.</p>
        )}
      </section>

      <section className="card" data-testid="dash-latest-media">
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
          <h3 style={{ margin: 0 }}>Latest outputs</h3>
          <a className="link" href="#/gallery" style={{ fontSize: 12 }}>Open Media Center →</a>
        </div>
        {media.length ? (
          <div className="vw-thumbs" style={{ marginTop: 10 }}>
            {media.map((item) => (
              <div
                key={item.id}
                className="vw-thumb-card"
                title={item.path || item.name}
              >
                {item.kind === "image" ? (
                  <Thumbnail id={item.id} />
                ) : (
                  <div style={{ height: 96, display: "flex", alignItems: "center", justifyContent: "center", background: "#0d1119", color: "var(--muted)" }}>
                    {item.kind || "media"}
                  </div>
                )}
                <a className="link" href={apiUrl(`media/${encodeURIComponent(item.id)}/file`)} target="_blank" rel="noopener noreferrer">
                  <span>{item.name}</span>
                </a>
              </div>
            ))}
          </div>
        ) : (
          <p className="muted" style={{ fontSize: 12 }}>No generated media in the index yet.</p>
        )}
      </section>
    </div>
  );
}
