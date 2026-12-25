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
