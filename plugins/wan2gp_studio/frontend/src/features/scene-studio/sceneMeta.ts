import type { ScenePoseState, SceneReference } from "./types";
import { normalizeScenePosePair } from "./pose";

export interface Binding {
  id: string;
  path: string;
  enabled: boolean;
  stageId?: string;
  subject?: string;
  roles?: string[];
  source?: string;
}

export interface StudioSceneMetaV2 {
  version: 2;
  names?: Record<string,string>;
  poses: Binding[];
  references: Binding[];
}

function bindings(raw: unknown, paths: string[]): Binding[] {
  const prior = Array.isArray(raw) ? raw : [];
  const used = new Set<string>();
  return paths.map(path => {
    const item = prior.find(b => b?.path === path && typeof b.id === "string" && b.id && !used.has(b.id));
    const id = item?.id ?? globalThis.crypto?.randomUUID?.() ?? `scene-${Date.now()}-${Math.random()}`;
    used.add(id);
    return {
      id, path, enabled: item?.enabled !== false,
      stageId: typeof item?.stageId === "string" ? item.stageId : undefined,
      subject: typeof item?.subject === "string" ? item.subject : undefined,
      source: typeof item?.source === "string" ? item.source : undefined,
      roles: Array.isArray(item?.roles) ? item.roles.filter((r: unknown) => typeof r === "string") : undefined,
    };
  });
}

export function readMeta(raw: unknown, refs: SceneReference[], pose: ScenePoseState | null, extras: ScenePoseState[]): StudioSceneMetaV2 {
  const data = raw as Partial<StudioSceneMetaV2> | undefined;
  const previous = data?.version === 2 ? data : {};
  return {
    version: 2,
    names: previous.names && Object.fromEntries(Object.entries(previous.names).filter(([k,v])=>/^sec[A-Za-z]+$/.test(k) && typeof v==="string")),
    references: bindings(previous.references, refs.map(r => r.path)),
    poses: bindings(previous.poses, (pose ? [pose, ...extras] : extras).map(p => p.path)),
  };
}

export function projectScene(meta: StudioSceneMetaV2, refs: SceneReference[], pose: ScenePoseState | null, extras: ScenePoseState[]) {
  const active = (items: Binding[], path: string) => !items.some(b => b.path === path && !b.enabled);
  const poses = (pose ? [pose, ...extras] : extras).filter(p => active(meta.poses, p.path));
  return {
    refs: refs.filter(r => active(meta.references, r.path)),
    ...normalizeScenePosePair(poses[0] ?? null, poses.slice(1)),
  };
}
