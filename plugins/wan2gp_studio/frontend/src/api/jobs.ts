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

export function cancelTask(task: Pick<TaskItem, "id" | "kind" | "engine">): Promise<{ job_id?: string; status?: string }> {
  if (task.kind === "generation") return cancelJob(task.id);
  if (task.engine === "studio-native") {
    return postJson(`graph/runs/${encodeURIComponent(task.id)}/cancel`, {}, 15000);
  }
  return Promise.reject(new Error("Legacy workflow runs do not expose a cancel endpoint in WanGP."));
}

export function repeatTask(task: Pick<TaskItem, "id" | "kind" | "engine">): Promise<{ job_id: string; status?: string }> {
  if (task.kind === "generation") return repeatJob(task.id);
  if (task.engine === "studio-native") {
    return postJson<{ job_id: string }>(`graph/runs/${encodeURIComponent(task.id)}/repeat`, {}, 60000);
  }
  return postJson<{ job_id: string }>(`tasks/${encodeURIComponent(task.id)}/repeat`, {}, 60000);
}

export function getTaskGraph(taskId: string): Promise<Record<string, unknown>> {
  return apiFetch<Record<string, unknown>>(`tasks/${encodeURIComponent(taskId)}/graph`, { timeoutMs: 15000 });
}
