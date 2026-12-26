import { lazy, Suspense, useEffect, useRef, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { getHealth, getTelemetry } from "../api/system";
import { sessionLabel } from "../features/system/statusLabels";
import { GenerateView } from "../features/generate/GenerateView";
import { QueueTasksPoller, QueueView } from "../features/queue/QueueView";
import { MediaCenterView } from "../features/media/MediaCenterView";
import { MediaDock } from "../features/media/MediaDock";
import { MediaLightboxHost } from "../features/media/Lightbox";
import { ActiveJobsChip, ToastRegion } from "../features/queue/JobMonitor";
import { TelemetryLivePoller } from "../features/system/telemetryLive";
import { SystemPopover } from "../features/system/SystemPopover";
import { visibleIntervalMs } from "./visiblePolling";
import { ROUTES, useHashRoute } from "./routes";

const WorkflowView = lazy(() =>
  import("../features/workflow/WorkflowView").then((module) => ({ default: module.WorkflowView })),
);
const DashboardView = lazy(() =>
  import("../features/dashboard/DashboardView").then((module) => ({ default: module.DashboardView })),
);
const ModelsView = lazy(() =>
  import("../features/models/ModelsView").then((module) => ({ default: module.ModelsView })),
);
const ResourcesView = lazy(() =>
  import("../features/system/ResourcesView").then((module) => ({ default: module.ResourcesView })),
);
const PluginsView = lazy(() =>
  import("../features/plugins/PluginsView").then((module) => ({ default: module.PluginsView })),
);
const SettingsView = lazy(() =>
  import("../features/settings/SettingsView").then((module) => ({ default: module.SettingsView })),
);

function useVisiblePolling(intervalMs: number, enabled = true) {
  return {
    refetchInterval: visibleIntervalMs(intervalMs),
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
      ? `WanGP · ${sessionLabel(health.data?.session)}`
      : "WanGP unavailable";
  return (
    <span className="runtime-pill" title={health.error ? String(health.error) : `WanGP WebUI runtime · Cockpit ${health.data?.version ?? ""}`}>
      <i className={ok ? "dot-ok" : "dot-bad"} />
      {text}
      {health.data?.version ? <small className="muted" data-testid="topbar-plugin-version"> · v{health.data.version}</small> : null}
    </span>
  );
}

function GpuChip({ onClick }: { onClick: () => void }) {
  const telemetry = useQuery({
    queryKey: ["system", "telemetry-chip"],
    queryFn: getTelemetry,
    ...useVisiblePolling(15_000),
    staleTime: 10_000,
  });
  const gpu = telemetry.data?.gpu;
  const util = gpu?.utilization_percent;
  const dotColor =
    gpu?.available
      ? (util ?? 0) < 60
        ? "#3fcf9b"
        : (util ?? 0) < 85
          ? "#e0a95f"
          : "#ef6f7a"
      : "#6b768c";
  const label = gpu?.available ? `GPU ${Math.round(util ?? 0)}%` : "GPU —";
  const title = gpu?.available
    ? `${gpu.name ?? "GPU"} · VRAM ${Math.round(gpu.vram_percent ?? 0)}% — click for live telemetry`
    : "GPU telemetry unavailable — click for system status";
  return (
    <button type="button" className="gpu-chip vw-gpu-btn" onClick={onClick} title={title} data-testid="gpu-chip">
      <span className="gpu-chip-dot" style={{ display: "inline-block", width: 7, height: 7, borderRadius: "50%", background: dotColor, marginRight: 5 }} />
      {label}
      {gpu?.available && gpu.vram_percent !== undefined ? <small> · VRAM {Math.round(gpu.vram_percent)}%</small> : null}
    </button>
  );
}

export function App() {
  const [current] = useHashRoute();
  const navRef = useRef<HTMLElement>(null);
  useEffect(() => {
    const nav = navRef.current;
    const active = nav?.querySelector<HTMLElement>(".nav-link.active");
    if (!nav || !active) return;
    const reveal = () => {
      const bounds = nav.getBoundingClientRect();
      const link = active.getBoundingClientRect();
      if (link.left < bounds.left) nav.scrollLeft += link.left - bounds.left;
      if (link.right > bounds.right) nav.scrollLeft += link.right - bounds.right;
    };
    reveal();
    const observer = new ResizeObserver(reveal);
    observer.observe(nav);
    return () => observer.disconnect();
  }, [current.key]);
  const [sysPopoverOpen, setSysPopoverOpen] = useState(false);
  const gpuChipTriggerRef = useRef<HTMLSpanElement>(null);

  return (
    <div className="app-root">
      <header className="top-strip">
        <a className="brand" href="#/dashboard">
          <span className="brand-mark">W</span>
          <span>
            <strong>WanGP</strong>
            <small>COCKPIT</small>
          </span>
        </a>
        <nav ref={navRef} className="nav-strip" aria-label="Cockpit sections">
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
          <span>Cockpit</span>
          <span className="sep">/</span>
          <strong>{current.label}</strong>
        </div>
        <div className="context-actions">
          <ActiveJobsChip />
          <RuntimePill />
          <span ref={gpuChipTriggerRef} style={{ display: "inline-flex" }}>
            <GpuChip onClick={() => setSysPopoverOpen((v) => !v)} />
          </span>
        </div>
      </div>

      {sysPopoverOpen ? <SystemPopover onClose={() => setSysPopoverOpen(false)} triggerRef={gpuChipTriggerRef} /> : null}

      <main className="main-content" style={{ paddingBottom: 48 }}>
        <Suspense fallback={<section className="card"><p className="muted">Loading workspace…</p></section>}>
          {current.key === "dashboard"
            ? <DashboardView enabled={current.key === "dashboard"} />
            : current.key === "generate"
              ? <GenerateView />
              : current.key === "queue"
                ? <QueueView />
                : current.key === "gallery"
                  ? <MediaCenterView />
                  : current.key === "workflow"
                    ? <WorkflowView />
                    : current.key === "models"
                      ? <ModelsView />
                      : current.key === "resources"
                        ? <ResourcesView />
                        : current.key === "plugins"
                          ? <PluginsView />
                          : <SettingsView />}
        </Suspense>
      </main>
      <MediaDock />
      <MediaLightboxHost />
      <QueueTasksPoller activeOnScreen={current.key === "queue"} />
      <TelemetryLivePoller active={current.key === "resources" || sysPopoverOpen} />
      <ToastRegion />
    </div>
  );
}
