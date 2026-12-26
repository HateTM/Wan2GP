import { useEffect, useRef } from "react";
import { Sparkline, useLiveTelemetry, useTelemetryHistory } from "./telemetryLive";

export function SystemPopover({ onClose, triggerRef }: {
  onClose: () => void;
  /** The trigger element (GPU chip): clicks on it are handled by its own toggle, not outside-close. */
  triggerRef?: { current: HTMLElement | null };
}) {
  const ref = useRef<HTMLDivElement>(null);
  const query = useLiveTelemetry();
  const history = useTelemetryHistory();
  const sys = query.data?.system;
  const gpu = query.data?.gpu;

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    const onDown = (e: MouseEvent) => {
      const target = e.target as Node;
      if (triggerRef?.current?.contains(target)) return;
      if (ref.current && !ref.current.contains(target)) onClose();
    };
    document.addEventListener("keydown", onKey);
    document.addEventListener("mousedown", onDown);
    return () => {
      document.removeEventListener("keydown", onKey);
      document.removeEventListener("mousedown", onDown);
    };
  }, [onClose, triggerRef]);

  return (
    <div className="vw-popover" ref={ref} role="dialog" aria-label="System telemetry" data-testid="system-popover">
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 8 }}>
        <strong>System live telemetry</strong>
        <button type="button" className="btn btn-quiet btn-sm" data-testid="system-popover-close" onClick={onClose}>✕</button>
      </div>
      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 10, fontSize: 12 }}>
        <div>
          <div className="muted">CPU</div>
          <strong>{sys?.cpu_percent !== undefined ? `${sys.cpu_percent.toFixed(1)}%` : "—"}</strong>
          <Sparkline values={history.map((p) => p.cpu)} color="#7c9cff" />
        </div>
        <div>
          <div className="muted">RAM</div>
          <strong>{sys?.ram_percent !== undefined ? `${sys.ram_percent.toFixed(1)}%` : "—"}</strong>
          <Sparkline values={history.map((p) => p.ram)} color="#3fcf9b" />
        </div>
        <div>
          <div className="muted">GPU</div>
          <strong>{gpu?.available ? `${gpu.utilization_percent?.toFixed(0) ?? 0}%` : "unavailable"}</strong>
          <Sparkline values={history.map((p) => p.gpu)} color="#c07cff" />
        </div>
        <div>
          <div className="muted">VRAM / Temp</div>
          <strong>
            {gpu?.available
              ? `${gpu.vram_percent?.toFixed(0) ?? "?"}% · ${gpu.temperature_c !== undefined ? `${gpu.temperature_c.toFixed(0)}°C` : "no temp"}`
              : "unavailable"}
          </strong>
          <Sparkline values={history.map((p) => p.vram)} color="#e0a95f" />
        </div>
      </div>
      <p style={{ fontSize: 12, margin: "10px 0 0" }}>
        <a className="link" href="#/resources" onClick={onClose}>Open full Resource Center →</a>
      </p>
    </div>
  );
}
