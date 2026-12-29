import { lazy, Suspense, useCallback, useEffect, useRef, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { getHealth, getTelemetry } from "../api/system";
import { formatApiError } from "../utils/format";
import { sessionLabel } from "../features/system/statusLabels";
import { GenerateView } from "../features/generate/GenerateView";
import { QueueTasksPoller, QueueView } from "../features/queue/QueueView";
import { MediaCenterView } from "../features/media/MediaCenterView";
import { MediaDock } from "../features/media/MediaDock";
import { MediaLightboxHost } from "../features/media/Lightbox";
import { ActiveJobsChip, ToastRegion } from "../features/queue/JobMonitor";
import { TelemetryLivePoller } from "../features/system/telemetryLive";
import { SystemPopover } from "../features/system/SystemPopover";
import { HelpDialog } from "../components/HelpDialog";
import { CommandPalette } from "../components/CommandPalette";
import { ROUTES, useHashRoute, type RouteDef } from "./routes";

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
const BenchmarkView = lazy(() => import("../features/benchmark/BenchmarkView"));
const SceneStudioView = lazy(() =>
  import("../features/scene-studio/SceneStudioView").then((module) => ({ default: module.SceneStudioView })),
);

const DOCK_HIDDEN_ROUTES = new Set(["generate", "gallery", "workflow", "scene-studio"]);
const DOCK_DISMISSED_KEY = "studio.mediaDock.dismissed";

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
      ? `WanGP · ${sessionLabel(health.data?.session)}`
      : "WanGP unavailable";
  return (
    <span className="runtime-pill" title={health.error ? formatApiError(health.error, "WanGP runtime is not responding.") : `WanGP WebUI runtime · Cockpit ${health.data?.version ?? ""}`}>
      <i className={ok ? "dot-ok" : "dot-bad"} aria-hidden="true" />
      {text}
      {health.data?.version ? <small className="muted" data-testid="topbar-plugin-version"> · v{health.data.version}</small> : null}
    </span>
  );
}

function GpuChip({ onClick, expanded, popoverId }: { onClick: () => void; expanded: boolean; popoverId: string }) {
  const telemetry = useQuery({
    queryKey: ["system", "telemetry-chip"],
    queryFn: getTelemetry,
    ...useVisiblePolling(15_000),
    staleTime: 10_000,
  });
  const gpu = telemetry.data?.gpu;
  const util = gpu?.utilization_percent;
  const dotClass =
    gpu?.available
      ? (util ?? 0) < 60
        ? "gpu-dot-ok"
        : (util ?? 0) < 85
          ? "gpu-dot-warn"
          : "gpu-dot-hot"
      : "gpu-dot-off";
  const label = gpu?.available ? `GPU ${Math.round(util ?? 0)}%` : "GPU —";
  const title = gpu?.available
    ? `${gpu.name ?? "GPU"} · VRAM ${Math.round(gpu.vram_percent ?? 0)}% — click for live telemetry`
    : "GPU telemetry unavailable — click for system status";
  return (
    <button
      type="button"
      className="gpu-chip vw-gpu-btn"
      onClick={onClick}
      title={title}
      aria-haspopup="dialog"
      aria-expanded={expanded}
      aria-controls={expanded ? popoverId : undefined}
      data-testid="gpu-chip"
    >
      <span className={`gpu-chip-dot ${dotClass}`} aria-hidden="true" />
      {label}
      {gpu?.available && gpu.vram_percent !== undefined ? <small> · VRAM {Math.round(gpu.vram_percent)}%</small> : null}
    </button>
  );
}

function groupRoutes() {
  const groups: Array<{ id: string; label: string; routes: RouteDef[] }> = [
    { id: "create", label: "Create", routes: [] },
    { id: "library", label: "Library", routes: [] },
    { id: "manage", label: "Manage", routes: [] },
    { id: "system", label: "System", routes: [] },
  ];
  for (const route of ROUTES) {
    groups.find((group) => group.id === route.group)?.routes.push(route);
  }
  return groups;
}

const NAV_GROUPS = groupRoutes();
const SYSTEM_ROUTES = NAV_GROUPS.find((group) => group.id === "system")?.routes ?? [];
const SYSTEM_MENU_ROUTES = SYSTEM_ROUTES.filter((route) => !route.developer);
const DEVELOPER_ROUTES = SYSTEM_ROUTES.filter((route) => route.developer);
const MORE_ROUTES = NAV_GROUPS.filter((group) => group.id !== "system").flatMap((group) => group.routes);

function readDockDismissed(): boolean {
  try {
    return localStorage.getItem(DOCK_DISMISSED_KEY) === "1";
  } catch {
    return false;
  }
}

export function App() {
  const [current] = useHashRoute();
  const navRef = useRef<HTMLElement>(null);
  const [sysMenuOpen, setSysMenuOpen] = useState(false);
  const sysMenuWrapRef = useRef<HTMLDivElement>(null);
  const [moreMenuOpen, setMoreMenuOpen] = useState(false);
  const moreMenuWrapRef = useRef<HTMLDivElement>(null);
  const [helpOpen, setHelpOpen] = useState(false);
  const [paletteOpen, setPaletteOpen] = useState(false);
  const [sysPopoverOpen, setSysPopoverOpen] = useState(false);
  const [dockDismissed, setDockDismissed] = useState(readDockDismissed);

  const isSystemRoute = current.group === "system";
  const isFlowRoute = !isSystemRoute;
  const showDock = !dockDismissed && !DOCK_HIDDEN_ROUTES.has(current.key);

  const revealActiveNav = useCallback(() => {
    const nav = navRef.current;
    const active = nav?.querySelector<HTMLElement>(".nav-link.active");
    if (!nav || !active) return;
    const bounds = nav.getBoundingClientRect();
    const link = active.getBoundingClientRect();
    if (link.left < bounds.left) nav.scrollLeft += link.left - bounds.left;
    if (link.right > bounds.right) nav.scrollLeft += link.right - bounds.right;
  }, []);

  useEffect(() => {
    revealActiveNav();
    const nav = navRef.current;
    if (!nav) return;
    const observer = new ResizeObserver(revealActiveNav);
    observer.observe(nav);
    return () => observer.disconnect();
  }, [current.key, revealActiveNav]);

  useEffect(() => {
    if (isSystemRoute) setSysMenuOpen(false);
    setMoreMenuOpen(false);
  }, [current.key, isSystemRoute]);

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "k") {
        event.preventDefault();
        if (paletteOpen) {
          setPaletteOpen(false);
          return;
        }
        setHelpOpen(false);
        setSysMenuOpen(false);
        setMoreMenuOpen(false);
        setSysPopoverOpen(false);
        setPaletteOpen(true);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [paletteOpen]);

  useEffect(() => {
    if (!sysMenuOpen && !moreMenuOpen) return;
    const onDown = (event: MouseEvent) => {
      if (sysMenuOpen && sysMenuWrapRef.current && !sysMenuWrapRef.current.contains(event.target as Node)) {
        setSysMenuOpen(false);
      }
      if (moreMenuOpen && moreMenuWrapRef.current && !moreMenuWrapRef.current.contains(event.target as Node)) {
        setMoreMenuOpen(false);
      }
    };
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        setSysMenuOpen(false);
        setMoreMenuOpen(false);
      }
    };
    document.addEventListener("mousedown", onDown);
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("mousedown", onDown);
      document.removeEventListener("keydown", onKey);
    };
  }, [sysMenuOpen, moreMenuOpen]);

  const dismissDock = useCallback(() => {
    setDockDismissed(true);
    try {
      localStorage.setItem(DOCK_DISMISSED_KEY, "1");
    } catch {
      // ignore unavailable storage
    }
  }, []);

  const restoreDock = useCallback(() => {
    setDockDismissed(false);
    try {
      localStorage.removeItem(DOCK_DISMISSED_KEY);
    } catch {
      // ignore unavailable storage
    }
  }, []);

  const gpuChipTriggerRef = useRef<HTMLSpanElement>(null);

  return (
    <div className="app-root">
      <header className="top-strip">
        <a className="brand" href="#/generate" aria-label="WanGP Cockpit — Generate">
          <span className="brand-mark" aria-hidden="true">W</span>
          <span>
            <strong>WanGP</strong>
            <small>COCKPIT</small>
          </span>
        </a>
        <nav
          ref={navRef}
          className="nav-strip"
          aria-label="Cockpit sections"
          onFocus={(event) => {
            const target = event.target as HTMLElement;
            if (target.classList.contains("nav-link")) {
              target.scrollIntoView({ block: "nearest", inline: "nearest" });
            }
          }}
        >
          {NAV_GROUPS.filter((group) => group.id !== "system").map((group) => (
            <div className={`nav-group nav-group-${group.id}`} role="group" aria-label={group.label} key={group.id}>
              <span className="nav-group-label" aria-hidden="true">{group.label}</span>
              {group.routes.map((route) => (
                <a
                  key={route.key}
                  href={route.hash}
                  className={`nav-link${route.key === current.key ? " active" : ""}`}
                  aria-current={route.key === current.key ? "page" : undefined}
                >
                  {route.label}
                </a>
              ))}
            </div>
          ))}
          <div className="nav-group nav-more-wrap" ref={moreMenuWrapRef}>
            <button
              type="button"
              className={`nav-link nav-system-trigger nav-more-trigger${moreMenuOpen ? " open" : ""}${isFlowRoute ? " active" : ""}`}
              aria-haspopup="menu"
              aria-expanded={moreMenuOpen}
              aria-controls="nav-more-menu"
              onClick={() => setMoreMenuOpen((open) => !open)}
            >
              More{isFlowRoute ? ` · ${current.label}` : ""}
            </button>
            {moreMenuOpen ? (
              <div id="nav-more-menu" className="nav-system-menu" role="menu" aria-label="Cockpit sections">
                {MORE_ROUTES.map((route) => (
                  <a
                    key={route.key}
                    href={route.hash}
                    role="menuitem"
                    className={`nav-menu-link${route.key === current.key ? " active" : ""}`}
                    onClick={() => setMoreMenuOpen(false)}
                  >
                    {route.label}
                  </a>
                ))}
              </div>
            ) : null}
          </div>
          <div className="nav-group nav-system-wrap" ref={sysMenuWrapRef}>
            <button
              type="button"
              className={`nav-link nav-system-trigger${sysMenuOpen ? " open" : ""}${isSystemRoute ? " active" : ""}`}
              aria-haspopup="menu"
              aria-expanded={sysMenuOpen}
              aria-controls="nav-system-menu"
              aria-current={isSystemRoute ? "page" : undefined}
              onClick={() => setSysMenuOpen((open) => !open)}
            >
              System{isSystemRoute ? ` · ${current.label}` : ""}
            </button>
            {sysMenuOpen ? (
              <div id="nav-system-menu" className="nav-system-menu card" role="menu" aria-label="System">
                {SYSTEM_MENU_ROUTES.map((route) => (
                  <a
                    key={route.key}
                    href={route.hash}
                    role="menuitem"
                    className={`nav-menu-link${route.key === current.key ? " active" : ""}`}
                    onClick={() => setSysMenuOpen(false)}
                  >
                    {route.label}
                  </a>
                ))}
                {DEVELOPER_ROUTES.length > 0 ? (
                  <>
                    <div className="nav-menu-section-label">Developer tools</div>
                    {DEVELOPER_ROUTES.map((route) => (
                      <a
                        key={route.key}
                        href={route.hash}
                        role="menuitem"
                        className={`nav-menu-link${route.key === current.key ? " active" : ""}`}
                        onClick={() => setSysMenuOpen(false)}
                      >
                        {route.label}
                        <span className="beta-badge">beta</span>
                      </a>
                    ))}
                  </>
                ) : null}
                <hr />
                {dockDismissed ? (
                  <button type="button" role="menuitem" className="nav-menu-link nav-menu-button" onClick={() => { restoreDock(); setSysMenuOpen(false); }}>
                    Show media dock
                  </button>
                ) : null}
                <button type="button" role="menuitem" className="nav-menu-link nav-menu-button" onClick={() => { setSysMenuOpen(false); setHelpOpen(true); }}>
                  Help & shortcuts
                </button>
              </div>
            ) : null}
          </div>
        </nav>
      </header>

      <div className="context-bar">
        <div className="context-lead">
          <button type="button" className="context-help-btn" onClick={() => setHelpOpen(true)} data-testid="help-open">
            Help &amp; shortcuts
          </button>
          <button
            type="button"
            className="context-help-btn context-command-btn"
            onClick={() => setPaletteOpen(true)}
            data-testid="command-open"
          >
            Search or jump <kbd>Ctrl K</kbd>
          </button>
          <span className="muted context-shortcut-hint">Ctrl+K commands · Ctrl+Enter runs · drafts stay in this tab</span>
        </div>
        <div className="context-actions">
          <ActiveJobsChip />
          <RuntimePill />
          <span ref={gpuChipTriggerRef} style={{ display: "inline-flex" }}>
            <GpuChip
              expanded={sysPopoverOpen}
              popoverId="system-telemetry-popover"
              onClick={() => setSysPopoverOpen((v) => !v)}
            />
          </span>
        </div>
      </div>

      {sysPopoverOpen ? (
        <SystemPopover id="system-telemetry-popover" onClose={() => setSysPopoverOpen(false)} triggerRef={gpuChipTriggerRef} />
      ) : null}
      {helpOpen ? <HelpDialog onClose={() => setHelpOpen(false)} /> : null}
      {paletteOpen ? (
        <CommandPalette
          currentKey={current.key}
          dockDismissed={dockDismissed}
          onToggleDock={() => {
            if (dockDismissed) restoreDock();
            else dismissDock();
          }}
          onOpenHelp={() => setHelpOpen(true)}
          onClose={() => setPaletteOpen(false)}
        />
      ) : null}

      <main
        className="main-content"
        data-view={current.key}
        style={showDock ? { paddingBottom: 48 } : undefined}
      >
        <Suspense fallback={<section className="card"><p className="muted">Loading…</p></section>}>
          {current.key === "benchmark" ? <BenchmarkView /> : current.key === "dashboard"
            ? <DashboardView enabled={current.key === "dashboard"} />
            : current.key === "generate"
              ? <GenerateView />
              : current.key === "queue"
                ? <QueueView />
                : current.key === "gallery"
                  ? <MediaCenterView />
                  : current.key === "workflow"
                    ? <WorkflowView />
                    : current.key === "scene-studio"
                      ? <SceneStudioView />
                      : current.key === "models"
                        ? <ModelsView />
                      : current.key === "resources"
                        ? <ResourcesView />
                        : current.key === "plugins"
                          ? <PluginsView />
                          : <SettingsView />}
        </Suspense>
      </main>
      {showDock ? <MediaDock onDismiss={dismissDock} /> : null}
      <MediaLightboxHost />
      <QueueTasksPoller activeOnScreen={current.key === "queue"} />
      <TelemetryLivePoller active={current.key === "resources" || sysPopoverOpen} />
      <ToastRegion />
    </div>
  );
}
