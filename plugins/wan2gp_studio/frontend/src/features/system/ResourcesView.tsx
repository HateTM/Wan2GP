import { Sparkline, useLiveTelemetry, useTelemetryHistory } from "./telemetryLive";
import "../views.css";

function fmtPct(value: number | undefined): string {
  return typeof value === "number" && Number.isFinite(value) ? `${value.toFixed(1)}%` : "unavailable";
}

export function ResourcesView() {
  const query = useLiveTelemetry();
  const history = useTelemetryHistory();
  const snap = query.data;
  const sys = snap?.system;
  const gpu = snap?.gpu;
  const gpuOk = Boolean(gpu?.available);
  const temp = gpuOk ? gpu?.temperature_c : undefined;

  return (
    <div className="page-stack" data-testid="resources-view">
      <div className="vw-toolbar">
        <h2 style={{ margin: 0, fontSize: 17 }}>Resource Center</h2>
        <span className="muted" style={{ fontSize: 12 }}>
          Updates every 2 s while this screen is open and the tab is visible
        </span>
        {snap?.timestamp ? (
          <span className="muted" style={{ fontSize: 12 }} data-testid="resources-updated-at">
            Updated {new Date(snap.timestamp * 1000).toLocaleTimeString()}
          </span>
        ) : null}
      </div>

      <div className="vw-metrics-grid">
        <section className="card" data-testid="resource-cpu">
          <h3>CPU</h3>
          <div className="vw-metric-value" data-testid="resource-cpu-value">{fmtPct(sys?.cpu_percent)}</div>
          <Sparkline values={history.map((p) => p.cpu)} color="#7c9cff" />
          <small className="muted">{history.length} {history.length === 1 ? "sample" : "samples"} buffered (max 60)</small>
        </section>

        <section className="card" data-testid="resource-ram">
          <h3>RAM</h3>
          <div className="vw-metric-value" data-testid="resource-ram-value">{fmtPct(sys?.ram_percent)}</div>
          <small className="muted">
            {sys?.ram_used_mb !== undefined && sys?.ram_total_mb !== undefined
              ? `${Math.round(sys.ram_used_mb)} / ${Math.round(sys.ram_total_mb)} MB`
              : "Memory size unavailable"}
          </small>
          <Sparkline values={history.map((p) => p.ram)} color="#3fcf9b" />
        </section>

        <section className="card" data-testid="resource-vram">
          <h3>VRAM</h3>
          {gpuOk ? (
            <>
              <div className="vw-metric-value" data-testid="resource-vram-value">{fmtPct(gpu?.vram_percent)}</div>
              <small className="muted">
                {gpu?.vram_used_mb !== undefined && gpu?.vram_total_mb !== undefined
                  ? `${Math.round(gpu.vram_used_mb)} / ${Math.round(gpu.vram_total_mb)} MiB`
                  : "VRAM size unavailable"}
              </small>
              <Sparkline values={history.map((p) => p.vram)} color="#e0a95f" />
            </>
          ) : (
            <span className="vw-badge vw-muted-badge" data-testid="resource-vram-unavailable">unavailable</span>
          )}
        </section>

        <section className="card" data-testid="resource-gpu">
          <h3>GPU load</h3>
          {gpuOk ? (
            <>
              <div className="vw-metric-value" data-testid="resource-gpu-value">{fmtPct(gpu?.utilization_percent)}</div>
              <small className="muted">{gpu?.name || "GPU"}</small>
              <Sparkline values={history.map((p) => p.gpu)} color="#c07cff" />
            </>
          ) : (
            <span className="vw-badge vw-muted-badge" data-testid="resource-gpu-unavailable">unavailable</span>
          )}
        </section>

        <section className="card" data-testid="resource-temp">
          <h3>Temperature</h3>
          {typeof temp === "number" && Number.isFinite(temp) ? (
            <>
              <div className="vw-metric-value" data-testid="resource-temp-value">{temp.toFixed(0)}°C</div>
              <Sparkline values={history.map((p) => p.temp)} color="#ef6f7a" maxValue={110} />
            </>
          ) : (
            <div data-testid="resource-temp-unavailable">
              <span className="vw-badge vw-muted-badge">unavailable</span>
              <p className="muted" style={{ fontSize: 12, marginBottom: 0 }}>NVML temperature reading is not exposed by this host.</p>
            </div>
          )}
        </section>
      </div>
    </div>
  );
}
