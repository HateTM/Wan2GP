import { lazy, Suspense } from "react";
import { useQuery } from "@tanstack/react-query";
import { getEnvironment, getHealth, getTelemetry } from "../api/system";
import { getModelsSummary } from "../api/models";
import { GenerateView } from "../features/generate/GenerateView";
import { QueueTasksPoller, QueueView } from "../features/queue/QueueView";
import { MediaCenterView } from "../features/media/MediaCenterView";
import { MediaDock } from "../features/media/MediaDock";
import { MediaLightboxHost } from "../features/media/Lightbox";
import { ActiveJobsChip, ToastRegion } from "../features/queue/JobMonitor";
import { ROUTES, useHashRoute, type RouteDef } from "./routes";

const WorkflowView = lazy(() =>
  import("../features/workflow/WorkflowView").then((module) => ({ default: module.WorkflowView })),
);

function useVisiblePolling(intervalMs: number, enabled = true) {
  return {
    refetchInterval: intervalMs,
    refetchIntervalInBackground: false,
    enabled,
  } as const;
}

function RuntimePill() {
  const health = useQuery({ queryKey: ["system", "health"], queryFn: getHealth, ...useVisiblePolling(30_000) });
  const ok = health.data?.status === "ok";
  const text = health.isLoading
    ? "Connecting…"
    : ok
      ? `WanGP · session ${health.data?.session ?? "?"}`
      : "WanGP unavailable";
  return (
    <span className="runtime-pill" title={health.error ? String(health.error) : "WanGP WebUI runtime"}>
      <i className={ok ? "dot-ok" : "dot-bad"} />
      {text}
    </span>
  );
}

function GpuChip() {
  const telemetry = useQuery({
    queryKey: ["system", "telemetry-chip"],
    queryFn: getTelemetry,
    ...useVisiblePolling(15_000),
  });
  const gpu = telemetry.data?.gpu;
  const label = gpu?.available ? `GPU ${Math.round(gpu.utilization_percent ?? 0)}%` : "GPU —";
  const title = gpu?.available
    ? `${gpu.name ?? "GPU"} · VRAM ${Math.round(gpu.vram_percent ?? 0)}%${gpu.vram_used_mb ? ` (${Math.round(gpu.vram_used_mb)} / ${Math.round(gpu.vram_total_mb ?? 0)} MiB)` : ""}`
    : "GPU telemetry unavailable";
  return (
    <span className="gpu-chip" title={title}>
      {label}
      {gpu?.available && gpu.vram_percent !== undefined ? <small> · VRAM {Math.round(gpu.vram_percent)}%</small> : null}
    </span>
  );
}

function DashboardStageOne() {
  const health = useQuery({ queryKey: ["system", "health"], queryFn: getHealth });
  const summary = useQuery({ queryKey: ["models", "summary"], queryFn: getModelsSummary });
  const environment = useQuery({ queryKey: ["system", "environment"], queryFn: getEnvironment });

  return (
    <div className="page-stack">
      <div className="cards-grid">
        <section className="card">
          <h3>Runtime API</h3>
          {health.isLoading ? (
            <p className="muted">Checking /api/health…</p>
          ) : health.error ? (
            <p className="error-text">Health check failed: {String(health.error)}</p>
          ) : (
            <dl className="kv">
              <dt>Status</dt>
              <dd>{health.data?.status}</dd>
              <dt>Core / runtime</dt>
              <dd>
                {environment.data?.core.version ?? "?"} · {environment.data?.core.runtime ?? health.data?.runtime}
              </dd>
              <dt>Session</dt>
              <dd>{health.data?.session}</dd>
              <dt>Plugin version</dt>
              <dd>{health.data?.version}</dd>
            </dl>
          )}
        </section>

        <section className="card">
          <h3>Model catalog</h3>
          {summary.isLoading ? (
            <p className="muted">Loading /api/models/summary…</p>
          ) : summary.error ? (
            <p className="error-text">Summary failed: {String(summary.error)}</p>
          ) : (
            <>
              <div className="stat-row">
                <strong>{summary.data?.total ?? 0}</strong>
                <span>models · {summary.data?.available ?? 0} available</span>
              </div>
              <div className="pill-list">
                {Object.entries(summary.data?.by_output ?? {}).map(([kind, bucket]) => (
                  <span className="chip" key={kind}>
                    {kind}: {bucket.available}/{bucket.total}
                  </span>
                ))}
              </div>
            </>
          )}
        </section>

        <section className="card">
          <h3>Environment / plugins</h3>
          {environment.isLoading ? (
            <p className="muted">Loading /api/environment…</p>
          ) : environment.error ? (
            <p className="error-text">Environment failed: {String(environment.error)}</p>
          ) : (
            <>
              <p className="muted">
                {environment.data?.plugins.filter((p) => p.state === "enabled").length ?? 0} enabled plugins reported by WanGP
              </p>
              <div className="pill-list">
                {(environment.data?.plugins ?? []).slice(0, 16).map((p) => (
                  <span className={`chip chip-${p.state}`} key={p.id} title={`${p.integration} · ${p.license ?? "n/a"}`}>
                    {p.id}
                  </span>
                ))}
              </div>
            </>
          )}
        </section>
      </div>

      <section className="card">
        <h2>Stage 1 foundation — live from LAN</h2>
        <p className="muted">
          This screen is served by the new React SPA at <code>/studio/</code> directly. API requests go to{" "}
          <code>&lt;meta name="studio-api-base"&gt;</code> (never to root <code>/api/...</code>). Open this URL from another
          device in your LAN to verify cross-machine reachability.
        </p>
        <p>
          <a className="link" href="#/generate">Open Generate workspace →</a>
          {" · "}
          <a className="link" href="/">
            Open main WanGP WebUI
          </a>
        </p>
      </section>
    </div>
  );
}

function PlannedStage({ route }: { route: RouteDef }) {
  return (
    <section className="card placeholder-card" data-testid="planned-stage">
      <span className="stage-badge">Stage {route.stage} of 7</span>
      <h2>{route.label}</h2>
      <p className="muted">
        The {route.label} workspace is scheduled for implementation stage {route.stage}. The runtime API and routing
        shell are already active.
      </p>
      <p>
        <a className="link" href="/">
          Use main WanGP WebUI for this section right now →
        </a>
      </p>
    </section>
  );
}

export function App() {
  const [current, navigate] = useHashRoute();

  return (
    <div className="app-root">
      <header className="top-strip">
        <a className="brand" href="#/dashboard" onClick={() => navigate(ROUTES[0])}>
          <span className="brand-mark">W</span>
          <span>
            <strong>WanGP</strong>
            <small>STUDIO</small>
          </span>
        </a>
        <nav className="nav-strip" aria-label="Studio sections">
          {ROUTES.map((route) => (
            <a
              key={route.key}
              href={route.hash}
              className={`nav-link${route.key === current.key ? " active" : ""}`}
              aria-current={route.key === current.key ? "page" : undefined}
            >
              {route.label}
            </a>
          ))}
        </nav>
      </header>

      <div className="context-bar">
        <div className="breadcrumbs">
          <span>Studio</span>
          <span className="sep">/</span>
          <strong>{current.label}</strong>
        </div>
        <div className="context-actions">
          <ActiveJobsChip />
          <RuntimePill />
          <GpuChip />
        </div>
      </div>

      <main className="main-content" style={{ paddingBottom: 48 }}>
        {current.key === "dashboard"
          ? <DashboardStageOne />
          : current.key === "generate"
            ? <GenerateView />
            : current.key === "queue"
              ? <QueueView />
              : current.key === "gallery"
                ? <MediaCenterView />
                : current.key === "workflow"
                  ? (
                    <Suspense fallback={<section className="card"><p className="muted">Loading Workflow editor…</p></section>}>
                      <WorkflowView />
                    </Suspense>
                  )
                  : <PlannedStage route={current} />}
      </main>
      <MediaDock />
      <MediaLightboxHost />
      <QueueTasksPoller activeOnScreen={current.key === "queue"} />
      <ToastRegion />
    </div>
  );
}
