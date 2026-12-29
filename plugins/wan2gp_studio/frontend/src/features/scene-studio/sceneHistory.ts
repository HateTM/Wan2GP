import { normalizeScenePosePair, parseScenePose, parseScenePoseList } from "./pose";
import type { FormState, SceneGenerationResult, ScenePoseState, SceneReference } from "./types";

export interface SceneSnapshot {
  sceneMeta?: import("./sceneMeta").StudioSceneMetaV2;
  form: FormState;
  prompt: string;
  refs: SceneReference[];
  startImage: string;
  pose: ScenePoseState | null;
  extraPoses: ScenePoseState[];
  result: SceneGenerationResult | null;
}

export interface SceneHistoryEntry extends SceneSnapshot {
  id: string;
  at: number;
  label: string;
}

export interface SceneResultVersion {
  entry: SceneHistoryEntry;
  result: SceneGenerationResult;
}

export const SCENE_HISTORY_STORAGE_KEY = "studio.sceneStudio.history.v1";
export const MAX_SCENE_HISTORY = 20;

function storage(): Storage | null {
  try {
    return typeof localStorage === "undefined" ? null : localStorage;
  } catch {
    return null;
  }
}

function parseForm(value: unknown): FormState {
  if (!value || typeof value !== "object" || Array.isArray(value)) return {};
  const result: FormState = {};
  for (const [key, entry] of Object.entries(value as Record<string, unknown>)) {
    if (typeof entry === "string" || typeof entry === "boolean") result[key] = entry;
  }
  return result;
}

function parseRefs(value: unknown): SceneReference[] {
  if (!Array.isArray(value)) return [];
  const result: SceneReference[] = [];
  const seen = new Set<string>();
  for (const entry of value) {
    if (typeof entry === "string") {
      const path = entry.trim();
      if (!path || seen.has(path)) continue;
      seen.add(path);
      result.push({ path, name: path.split(/[\\/]/).filter(Boolean).pop() || path });
      continue;
    }
    const raw = entry && typeof entry === "object" && !Array.isArray(entry)
      ? entry as Record<string, unknown>
      : null;
    const path = raw && typeof raw.path === "string" ? raw.path.trim() : "";
    if (!path || seen.has(path)) continue;
    seen.add(path);
    const name = raw && typeof raw.name === "string" && raw.name.trim()
      ? raw.name.trim()
      : path.split(/[\\/]/).filter(Boolean).pop() || path;
    result.push({ path, name });
  }
  return result;
}

function parseStartImage(value: unknown): string {
  if (typeof value === "string") return value.trim();
  const raw = value && typeof value === "object" && !Array.isArray(value)
    ? value as Record<string, unknown>
    : null;
  return raw && typeof raw.path === "string" ? raw.path.trim() : "";
}

function parseResult(value: unknown): SceneGenerationResult | null {
  if (!value || typeof value !== "object" || Array.isArray(value)) return null;
  const raw = value as Record<string, unknown>;
  if (typeof raw.jobId !== "string" || typeof raw.path !== "string") return null;
  if (!raw.jobId.trim() || !raw.path.trim()) return null;
  return {
    jobId: raw.jobId,
    modelType: typeof raw.modelType === "string" ? raw.modelType : "",
    modelName: typeof raw.modelName === "string" ? raw.modelName : "",
    kind: raw.kind === "image" ? "image" : "video",
    path: raw.path,
    at: typeof raw.at === "number" && Number.isFinite(raw.at) ? raw.at : Date.now(),
  };
}

function parseEntry(value: unknown): SceneHistoryEntry | null {
  if (!value || typeof value !== "object" || Array.isArray(value)) return null;
  const raw = value as Record<string, unknown>;
  const id = typeof raw.id === "string" ? raw.id.trim() : "";
  const label = typeof raw.label === "string" ? raw.label.trim() : "";
  const prompt = typeof raw.prompt === "string"
    ? raw.prompt
    : typeof raw.text === "string"
      ? raw.text
      : null;
  if (!id || !label || prompt === null) return null;
  const posePair = normalizeScenePosePair(parseScenePose(raw.pose), parseScenePoseList(raw.extraPoses));
  return {
    id,
    at: typeof raw.at === "number" && Number.isFinite(raw.at) ? raw.at : Date.now(),
    label,
    form: parseForm(raw.form),
    prompt,
    refs: parseRefs(raw.refs),
    startImage: parseStartImage(raw.startImage),
    pose: posePair.pose,
    extraPoses: posePair.extraPoses,
    sceneMeta: raw.sceneMeta as SceneSnapshot["sceneMeta"],
    result: parseResult(raw.result),
  };
}

function snapshotKey(snapshot: SceneSnapshot): string {
  return JSON.stringify([
    snapshot.form,
    snapshot.prompt,
    snapshot.sceneMeta,
    snapshot.refs.map((item) => item.path),
    snapshot.startImage,
    normalizeScenePosePair(snapshot.pose, snapshot.extraPoses),
    snapshot.result ? [snapshot.result.jobId, snapshot.result.path] : null,
  ]);
}

function writeHistory(entries: SceneHistoryEntry[]): void {
  const store = storage();
  if (!store) return;
  try {
    store.setItem(SCENE_HISTORY_STORAGE_KEY, JSON.stringify(entries.slice(0, MAX_SCENE_HISTORY)));
  } catch {
    // storage may be full or unavailable; keep the in-memory list
  }
}

export function normalizeSceneHistory(value: unknown): SceneHistoryEntry[] {
  if (!Array.isArray(value)) return [];
  const result: SceneHistoryEntry[] = [];
  const seenIds = new Set<string>();
  for (const entry of value) {
    const item = parseEntry(entry);
    if (!item || seenIds.has(item.id)) continue;
    seenIds.add(item.id);
    result.push(item);
    if (result.length >= MAX_SCENE_HISTORY) break;
  }
  return result;
}

export function serializeSceneHistoryEntry(entry: SceneHistoryEntry): Record<string, unknown> {
  return {
    id: entry.id,
    at: entry.at,
    label: entry.label,
    form: entry.form,
    text: entry.prompt,
    refs: entry.refs.map((item) => item.path),
    startImage: entry.startImage || undefined,
    pose: entry.pose,
    extraPoses: entry.extraPoses,
    sceneMeta: entry.sceneMeta,
    result: entry.result,
  };
}

export function mergeSceneHistory(
  remote: SceneHistoryEntry[],
  local: SceneHistoryEntry[],
): { entries: SceneHistoryEntry[]; missingLocal: SceneHistoryEntry[] } {
  const remoteIds = new Set(remote.map((entry) => entry.id));
  const byId = new Map<string, SceneHistoryEntry>();
  for (const entry of remote) byId.set(entry.id, entry);
  for (const entry of local) {
    if (!byId.has(entry.id)) byId.set(entry.id, entry);
  }
  const entries = Array.from(byId.values())
    .sort((left, right) => right.at - left.at)
    .slice(0, MAX_SCENE_HISTORY);
  const missingLocal = local.filter((entry) => !remoteIds.has(entry.id));
  return { entries, missingLocal };
}

export function loadSceneHistory(): SceneHistoryEntry[] {
  const store = storage();
  if (!store) return [];
  try {
    const parsed = JSON.parse(store.getItem(SCENE_HISTORY_STORAGE_KEY) || "[]");
    return normalizeSceneHistory(parsed);
  } catch {
    return [];
  }
}

export function pushSceneHistory(
  entries: SceneHistoryEntry[],
  snapshot: SceneSnapshot,
  label: string,
): SceneHistoryEntry[] {
  const cleanLabel = label.trim();
  if (!cleanLabel) return entries;
  const key = snapshotKey(snapshot);
  if (entries.length > 0 && snapshotKey(entries[0]) === key) return entries;
  const entry: SceneHistoryEntry = {
    id: `hist-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 7)}`,
    at: Date.now(),
    label: cleanLabel,
    form: { ...snapshot.form },
    prompt: snapshot.prompt,
    refs: snapshot.refs.map((item) => ({ ...item })),
    startImage: snapshot.startImage,
    pose: snapshot.pose,
    extraPoses: [...snapshot.extraPoses],
    sceneMeta: snapshot.sceneMeta,
    result: snapshot.result,
  };
  const next = [entry, ...entries].slice(0, MAX_SCENE_HISTORY);
  writeHistory(next);
  return next;
}

export function deleteSceneHistoryEntry(entries: SceneHistoryEntry[], id: string): SceneHistoryEntry[] {
  const next = entries.filter((entry) => entry.id !== id);
  writeHistory(next);
  return next;
}

export function clearSceneHistory(): SceneHistoryEntry[] {
  writeHistory([]);
  return [];
}

export function replaceSceneHistory(entries: SceneHistoryEntry[]): SceneHistoryEntry[] {
  const next = entries.slice(0, MAX_SCENE_HISTORY);
  writeHistory(next);
  return next;
}

export function sceneResultVersions(entries: SceneHistoryEntry[]): SceneResultVersion[] {
  const byPath = new Map<string, SceneResultVersion>();
  for (const entry of entries) {
    const result = entry.result;
    if (!result) continue;
    const key = result.path || result.jobId;
    const existing = byPath.get(key);
    if (!existing || entry.at < existing.entry.at) byPath.set(key, { entry, result });
  }
  return Array.from(byPath.values()).sort((left, right) => right.result.at - left.result.at);
}
