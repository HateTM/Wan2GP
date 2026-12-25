import { apiFetch, postJson } from "./client";
import type { JobSnapshot, TaskItem } from "./types";

export function listTasks(summary = true): Promise<TaskItem[]> {
  return apiFetch<TaskItem[]>(`tasks${summary ? "?summary=true" : ""}`, { timeoutMs: 15000 });
}

export function submitJob(settings: Record<string, unknown>): Promise<{ job_id: string; status: string }> {
  return postJson<{ job_id: string; status: string }>("jobs", { settings }, 60000);
}

export function cancelJob(jobId: string): Promise<{ job_id: string; status: string }> {
  return postJson(`jobs/${encodeURIComponent(jobId)}/cancel`, {}, 15000);
}

export function repeatJob(jobId: string): Promise<{ job_id: string; status: string }> {
  return postJson(`jobs/${encodeURIComponent(jobId)}/repeat`, {}, 60000);
}

export function jobEventsPath(jobId: string): string {
  return `jobs/${encodeURIComponent(jobId)}/events`;
}

export function getJob(jobId: string): Promise<JobSnapshot> {
  return apiFetch<JobSnapshot>(`jobs/${encodeURIComponent(jobId)}`, { timeoutMs: 15000 });
}
