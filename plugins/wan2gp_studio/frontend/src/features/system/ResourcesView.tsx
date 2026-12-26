import { Sparkline, useLiveTelemetry, useTelemetryHistory } from "./telemetryLive";
import { formatBytes } from "../../utils/format";
import "../views.css";

function fmtPct(value: number | undefined): string {
  return typeof value === "number" && Number.isFinite(value) ? `${value.toFixed(1)}%` : "Not reported";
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
      <div className="gen-page-head">
        <div>
          <h2>Resource Center</h2>
          <p className="muted">Live CPU, memory and GPU load · updates while this screen is visible.</p>
        </div>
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
        </section>

        <section className="card" data-testid="resource-ram">
          <h3>RAM</h3>
          <div className="vw-metric-value" data-testid="resource-ram-value">{fmtPct(sys?.ram_percent)}</div>
          <small className="muted">
            {sys?.ram_used_mb !== undefined && sys?.ram_total_mb !== undefined
              ? `${formatBytes(sys.ram_used_mb * 1024 * 1024)} of ${formatBytes(sys.ram_total_mb * 1024 * 1024)}`
              : "Memory size not reported"}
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
                  ? `${formatBytes(gpu.vram_used_mb * 1024 * 1024)} of ${formatBytes(gpu.vram_total_mb * 1024 * 1024)}`
                  : "VRAM size not reported"}
              </small>
              <Sparkline values={history.map((p) => p.vram)} color="#e0a95f" />
            </>
          ) : (
            <span className="vw-badge vw-muted-badge" data-testid="resource-vram-unavailable">Not available</span>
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
            <span className="vw-badge vw-muted-badge" data-testid="resource-gpu-unavailable">Not available</span>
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
              <span className="vw-badge vw-muted-badge">Not reported</span>
              <p className="muted" style={{ fontSize: 12, marginBottom: 0 }}>No temperature sensor reported.</p>
            </div>
          )}
        </section>
      </div>
    </div>
  );
}
