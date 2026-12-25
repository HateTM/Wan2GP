import { apiFetch, postJson } from "./client";
import type { EnvironmentResponse, HealthResponse, TelemetrySnapshot } from "./types";

export function getHealth(): Promise<HealthResponse> {
  return apiFetch<HealthResponse>("health", { timeoutMs: 10000 });
}

export function getEnvironment(): Promise<EnvironmentResponse> {
  return apiFetch<EnvironmentResponse>("environment", { timeoutMs: 15000 });
}

export function getTelemetry(): Promise<TelemetrySnapshot> {
  return apiFetch<TelemetrySnapshot>("telemetry", { timeoutMs: 10000 });
}

export function refreshPluginHealth(): Promise<unknown> {
  return postJson("plugins/health/refresh", {}, 15000);
}

export interface PluginHealthEntry {
  id: string;
  name?: string;
  version?: string | null;
  wan2gp_version?: string | null;
  upstream_version?: string | null;
  state: string;
  ahead?: number;
  behind?: number;
  date?: string | null;
  upstream_date?: string | null;
  local_commits?: string[];
  error?: string | null;
  wangp_compatible?: boolean | null;
}

export interface PluginHealthSnapshot {
  status: {
    state: "idle" | "running" | "done" | "error" | string;
    started_at?: number | null;
    finished_at?: number | null;
    fetched?: boolean;
    error?: string | null;
  };
  plugins: PluginHealthEntry[];
}

export interface LicenseTextEntry {
  id: string;
  title: string;
  filename: string;
  text: string;
}

export function getPluginHealth(): Promise<PluginHealthSnapshot> {
  return apiFetch("plugins/health", { timeoutMs: 15000 });
}

export function getLicenses(): Promise<{ licenses: LicenseTextEntry[] }> {
  return apiFetch("licenses", { timeoutMs: 15000 });
}
