import { useEffect, useMemo, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { apiUrl } from "../../api/client";
import { cancelTask, getTaskGraph, listTasks, repeatTask } from "../../api/jobs";
import type { TaskItem } from "../../api/types";
import { isDocumentVisible } from "../../app/visiblePolling";
import { isActiveStatus, jobSubscriptions, jobsStore, selectActiveCount, useJobsStore } from "./jobsManager";
import { statusLabel } from "./JobMonitor";
import { useMediaUiStore } from "../media/mediaUiStore";
import { useWorkflowUiStore } from "../workflow/workflowUiStore";
import "./queue.css";

const TASKS_KEY = ["queue", "tasks"] as const;
type FilterId = "all" | "active" | "completed" | "failed";

export function QueueTasksPoller({ activeOnScreen }: { activeOnScreen: boolean }) {
  const queryClient = useQueryClient();
  const activeCount = useJobsStore(selectActiveCount);

  const query = useQuery({
    queryKey: TASKS_KEY,
    queryFn: () => listTasks(true),
    staleTime: 1000,
    gcTime: 60_000,
    refetchInterval: () => {
      if (!isDocumentVisible()) return false;
      return activeOnScreen || selectActiveCount(jobsStore.getState()) > 0 ? 5000 : false;
    },
    refetchIntervalInBackground: false,
  });

  // Keep serverActiveCount in the shared jobs store synced with /api/tasks.
  useEffect(() => {
    if (!query.data) return;
    const active = query.data.filter((t) => isActiveStatus(t.status)).length;
    jobsStore.getState().setServerActiveCount(active);
  }, [query.data]);

  // Immediate refresh whenever the Queue screen becomes active.
  useEffect(() => {
    if (activeOnScreen) void query.refetch();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [activeOnScreen]);

  // Immediate refetch on visibilitychange -> visible when polling should run.
  useEffect(() => {
    const onVisibility = () => {
      if (isDocumentVisible() && (activeOnScreen || selectActiveCount(jobsStore.getState()) > 0)) {
        void queryClient.invalidateQueries({ queryKey: TASKS_KEY });
      }
    };
    document.addEventListener("visibilitychange", onVisibility);
    return () => document.removeEventListener("visibilitychange", onVisibility);
  }, [activeOnScreen, queryClient, activeCount]);

  return null;
}

export function QueueView() {
  const queryClient = useQueryClient();
  const [filter, setFilter] = useState<FilterId>("all");
  const [busyIds, setBusyIds] = useState<Set<string>>(new Set());
  const openLightbox = useMediaUiStore((s) => s.openLightbox);

  // Data is owned and refreshed by QueueTasksPoller; this observer only reads cache.
  const query = useQuery({
    queryKey: TASKS_KEY,
    queryFn: () => listTasks(true),
    enabled: false,
  });

  const tasks = useMemo(() => (Array.isArray(query.data) ? query.data : []), [query.data]);
  const filtered = useMemo(() => {
    switch (filter) {
      case "active":
        return tasks.filter((t) => isActiveStatus(t.status));
      case "completed":
        return tasks.filter((t) => t.status === "completed");
      case "failed":
        return tasks.filter((t) => t.status === "failed");
      default:
        return tasks;
    }
  }, [tasks, filter]);

  const setBusy = (id: string, value: boolean) => {
    setBusyIds((prev) => {
      const next = new Set(prev);
      if (value) next.add(id);
      else next.delete(id);
      return next;
    });
  };

  const handleCancel = async (task: TaskItem) => {
    if (busyIds.has(task.id)) return;
    setBusy(task.id, true);
    try {
      await cancelTask(task);
      await queryClient.invalidateQueries({ queryKey: TASKS_KEY });
    } catch (err) {
      jobsStore.getState().pushToast("error", `Cancel failed: ${err instanceof Error ? err.message : String(err)}`);
    } finally {
      setBusy(task.id, false);
    }
  };

  const handleRepeat = async (task: TaskItem) => {
    if (busyIds.has(task.id)) return;
    setBusy(task.id, true);
    try {
      const res = await repeatTask(task);
      const newId = res?.job_id;
      if (newId && task.kind === "generation") jobSubscriptions.startTracked(newId, task.name);
      await queryClient.invalidateQueries({ queryKey: TASKS_KEY });
      jobsStore.getState().pushToast("info", `Repeat submitted (${newId || task.id})`);
    } catch (err) {
      jobsStore.getState().pushToast("error", `Repeat failed: ${err instanceof Error ? err.message : String(err)}`);
    } finally {
      setBusy(task.id, false);
    }
  };

  const handleShowGraph = async (task: TaskItem) => {
    try {
      const graph = await getTaskGraph(task.id);
      useWorkflowUiStore.getState().requestOpenGraph(graph, task.id);
      window.location.hash = "#/workflow";
    } catch (err) {
      jobsStore.getState().pushToast("error", `Could not load graph: ${err instanceof Error ? err.message : String(err)}`);
    }
  };

  const activeTotal = tasks.filter((t) => isActiveStatus(t.status)).length;

  return (
    <div className="queue-page" data-testid="queue-view">
      <div className="gen-page-head">
        <div>
          <h2>Queue</h2>
          <p className="muted">Generation jobs and workflow runs · {activeTotal} active · refreshes every 5 s while visible and active.</p>
        </div>
      </div>

      <div className="queue-filters" role="tablist" aria-label="Task filter">
        {(["all", "active", "completed", "failed"] as const).map((f) => (
          <button
            key={f}
            type="button"
            role="tab"
            aria-selected={filter === f}
            className={`btn btn-sm ${filter === f ? "btn-primary" : "btn-quiet"}`}
            data-filter={f}
            onClick={() => setFilter(f)}
          >
            {f === "all" ? "All" : f === "active" ? "Active" : f === "completed" ? "Completed" : "Failed"}
          </button>
        ))}
      </div>

      {query.error ? <p className="error-text">Could not load tasks: {String(query.error)}</p> : null}
      <div className="queue-task-list">
        {filtered.map((task) => {
          const firstMedia = task.media?.[0];
          const isActive = isActiveStatus(task.status);
          const busy = busyIds.has(task.id);
          const canCancel = isActive && (task.kind === "generation" || task.engine === "studio-native");
          return (
            <article key={task.id} className={`card queue-task-card status-${task.status}`} data-task-id={task.id} data-status={task.status} data-testid="queue-task-card">
              <div className="queue-task-thumb">
                {firstMedia?.id ? (
                  <button type="button" className="queue-open" aria-label={`Open ${firstMedia.name || task.name}`} onClick={() => openLightbox(firstMedia.id)}>
                    <img
                      src={apiUrl(`media/${encodeURIComponent(firstMedia.id)}/thumbnail`)}
                      alt=""
                      loading="lazy"
                    />
                  </button>
                ) : (
                  <span>{task.kind === "workflow" ? "◇" : "▣"}</span>
                )}
              </div>
              <div className="queue-task-main">
                <div className="queue-task-top">
                  <strong>{task.name}</strong>
                  <span className="chip chip-muted">{task.kind}</span>
                  {task.engine ? <span className="chip chip-muted">{task.engine}</span> : null}
                  <span className={`job-status-badge status-${task.status}`}>{statusLabel(task.status)}</span>
                </div>
                <div className="job-progress-track" role="progressbar" aria-label={`Progress: ${task.name}`} aria-valuenow={Math.round(task.progress)} aria-valuemin={0} aria-valuemax={100}>
                  <div className="job-progress-fill" style={{ width: `${Math.max(0, Math.min(100, task.progress))}%` }} />
                </div>
                <div className="queue-task-meta">
                  <span>{task.phase ? `${task.phase}${task.message && task.message !== task.phase ? ` · ${task.message}` : ""}` : (task.message || "—")}</span>
                  <span>{Math.round(task.progress)}%</span>
                  <span className="muted">{new Date((task.created_at || 0) * 1000).toLocaleTimeString()}</span>
                </div>
                {task.errors?.length ? <p className="error-text queue-task-error">{task.errors[0]}</p> : null}
              </div>
              <div className="queue-task-actions">
                {canCancel ? (
                  <button type="button" className="btn btn-xs btn-quiet" disabled={busy} onClick={() => { void handleCancel(task); }} data-action="task-cancel">
                    {busy ? "…" : "Cancel"}
                  </button>
                ) : null}
                <button type="button" className="btn btn-xs btn-quiet" disabled={busy || isActive} onClick={() => { void handleRepeat(task); }} data-action="task-repeat">
                  Repeat
                </button>
                {task.has_graph ? (
                  <button type="button" className="btn btn-xs btn-quiet" onClick={() => { void handleShowGraph(task); }} data-action="task-show-graph">
                    Show graph in Workflow
                  </button>
                ) : null}
              </div>
            </article>
          );
        })}
        {!filtered.length ? (
          <section className="card placeholder-card">
            {filter === "all" ? (
              <>
                <p className="muted">No tasks yet.</p>
                <a className="link" href="#/generate">Generate</a> · <a className="link" href="#/workflow">Workflow</a>
              </>
            ) : <p className="muted">No tasks in this filter yet.</p>}
          </section>
        ) : null}
      </div>
    </div>
  );
}
