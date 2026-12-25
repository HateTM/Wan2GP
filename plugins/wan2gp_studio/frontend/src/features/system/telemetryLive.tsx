import { useEffect, useRef } from "react";
import { useQuery } from "@tanstack/react-query";
import { createStore } from "zustand/vanilla";
import { useStore } from "zustand";
import { getTelemetry } from "../../api/system";
import type { TelemetrySnapshot } from "../../api/types";
import { visibleIntervalMs } from "../../app/visiblePolling";

export const LIVE_TELEMETRY_KEY = ["system", "telemetry-live"] as const;

export interface TelemetryPoint {
  at: number;
  cpu?: number;
  ram?: number;
  vram?: number;
  gpu?: number;
  temp?: number;
}

const MAX_HISTORY = 60;

const telemetryHistoryStore = createStore<{ history: TelemetryPoint[] }>(() => ({ history: [] }));

export function pushTelemetryPoint(point: TelemetryPoint): void {
  telemetryHistoryStore.setState((s) => ({ history: [...s.history, point].slice(-MAX_HISTORY) }));
}

export function useTelemetryHistory(): TelemetryPoint[] {
  return useStore(telemetryHistoryStore, (s) => s.history);
}

export function useLiveTelemetry() {
  // Cache-only subscription: the single timer lives in TelemetryLivePoller.
  return useQuery<TelemetrySnapshot>({
    queryKey: LIVE_TELEMETRY_KEY,
    queryFn: getTelemetry,
    enabled: false,
    staleTime: Infinity,
  });
}

/**
 * Single 2-second live telemetry timer for Resource Center + SystemPopover.
 * Mounted once in App with active=(resources screen || popover open).
 */
export function TelemetryLivePoller({ active }: { active: boolean }) {
  const query = useQuery<TelemetrySnapshot>({
    queryKey: LIVE_TELEMETRY_KEY,
    queryFn: getTelemetry,
    enabled: active,
    refetchInterval: visibleIntervalMs(2000),
    refetchIntervalInBackground: false,
    staleTime: 500,
  });
  const lastStampRef = useRef(0);

  useEffect(() => {
    if (!active || !query.data || query.dataUpdatedAt === lastStampRef.current) return;
    lastStampRef.current = query.dataUpdatedAt;
    const snap = query.data;
    pushTelemetryPoint({
      at: snap.timestamp ? snap.timestamp * 1000 : Date.now(),
      cpu: snap.system?.cpu_percent,
      ram: snap.system?.ram_percent,
      vram: snap.gpu?.available ? snap.gpu.vram_percent : undefined,
      gpu: snap.gpu?.available ? snap.gpu.utilization_percent : undefined,
      temp: snap.gpu?.available ? snap.gpu.temperature_c : undefined,
    });
  }, [active, query.data, query.dataUpdatedAt]);

  return null;
}

export function sparklinePoints(values: Array<number | undefined>, width = 240, height = 52, maxValue = 100): string {
  const coords: string[] = [];
  const n = values.length;
  values.forEach((v, index) => {
    if (typeof v !== "number" || !Number.isFinite(v)) return;
    const x = n > 1 ? (index / (n - 1)) * width : width / 2;
    const ratio = maxValue > 0 ? Math.max(0, Math.min(1, v / maxValue)) : 0;
    const y = height - 3 - ratio * (height - 8);
    coords.push(`${x.toFixed(1)},${y.toFixed(1)}`);
  });
  return coords.join(" ");
}

export function Sparkline({ values, color, maxValue = 100 }: { values: Array<number | undefined>; color: string; maxValue?: number }) {
  const pts = sparklinePoints(values, 240, 52, maxValue);
  return (
    <svg className="vw-sparkline" viewBox="0 0 240 52" preserveAspectRatio="none" aria-hidden="true">
      <rect x={0} y={0} width={240} height={52} fill="rgba(255,255,255,0.02)" rx={6} />
      <line x1={0} y1={52 * 0.5} x2={240} y2={52 * 0.5} stroke="rgba(255,255,255,0.06)" strokeDasharray="3 3" />
      {pts ? <polyline points={pts} fill="none" stroke={color} strokeWidth={2} strokeLinejoin="round" /> : null}
    </svg>
  );
}
