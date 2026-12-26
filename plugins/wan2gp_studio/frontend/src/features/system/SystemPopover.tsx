import { useEffect, useRef } from "react";
import { cycleDialogFocus } from "../../components/ModalDialog";
import { formatApiError } from "../../utils/format";
import { Sparkline, useLiveTelemetry, useTelemetryHistory } from "./telemetryLive";

export function SystemPopover({ onClose, triggerRef, id = "system-telemetry-popover" }: {
  onClose: () => void;
  id?: string;
  /** The trigger element (GPU chip): clicks on it are handled by its own toggle, not outside-close. */
  triggerRef?: { current: HTMLElement | null };
}) {
  const ref = useRef<HTMLDivElement>(null);
  const closeRef = useRef<HTMLButtonElement>(null);
  const query = useLiveTelemetry();
  const history = useTelemetryHistory();
  const sys = query.data?.system;
  const gpu = query.data?.gpu;

  useEffect(() => {
    closeRef.current?.focus();
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        e.preventDefault();
        onClose();
        triggerRef?.current?.focus();
      }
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
    <div
      className="vw-popover"
      id={id}
      ref={ref}
      role="dialog"
      aria-label="System telemetry"
      data-testid="system-popover"
      onKeyDown={cycleDialogFocus}
    >
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 8, gap: 8 }}>
        <strong>System live telemetry</strong>
        <button
          ref={closeRef}
          type="button"
          className="btn btn-quiet btn-sm"
          data-testid="system-popover-close"
          aria-label="Close system telemetry"
          onClick={() => { onClose(); triggerRef?.current?.focus(); }}
        >
          ✕
        </button>
      </div>
      {query.error ? (
        <p className="error-text" role="alert">Telemetry unavailable: {formatApiError(query.error, "could not read live system stats.")}</p>
      ) : null}
      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 10, fontSize: 12 }}>
        <div>
          <div className="muted">CPU</div>
          <strong>{sys?.cpu_percent !== undefined ? `${sys.cpu_percent.toFixed(1)}%` : "Waiting for data"}</strong>
          <Sparkline values={history.map((p) => p.cpu)} color="#7c9cff" />
        </div>
        <div>
          <div className="muted">RAM</div>
          <strong>{sys?.ram_percent !== undefined ? `${sys.ram_percent.toFixed(1)}%` : "Waiting for data"}</strong>
          <Sparkline values={history.map((p) => p.ram)} color="#3fcf9b" />
        </div>
        <div>
          <div className="muted">GPU</div>
          <strong>{gpu?.available ? `${gpu.utilization_percent?.toFixed(0) ?? 0}%` : "Not reported"}</strong>
          <Sparkline values={history.map((p) => p.gpu)} color="#c07cff" />
        </div>
        <div>
          <div className="muted">VRAM / temperature</div>
          <strong>
            {gpu?.available
              ? `${gpu.vram_percent?.toFixed(0) ?? "?"}% · ${gpu.temperature_c !== undefined ? `${gpu.temperature_c.toFixed(0)}°C` : "temperature not reported"}`
              : "Not reported"}
          </strong>
          <Sparkline values={history.map((p) => p.vram)} color="#e0a95f" />
        </div>
      </div>
      <p style={{ fontSize: 12, margin: "10px 0 0" }}>
        <a className="link" href="#/resources" onClick={onClose}>Open Resource Center →</a>
      </p>
    </div>
  );
}
