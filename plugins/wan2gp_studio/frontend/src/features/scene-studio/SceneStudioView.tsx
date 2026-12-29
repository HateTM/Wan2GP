import { SceneTimeline } from "./SceneTimeline";
import { SceneActionStages } from "./SceneActionStages";
import { SCENE_STAGES, STAGE_ORDER, STAGE_USE, stageBySection } from "./sceneStages";
import { PoseLibraryPanel } from "./PoseLibraryPanel";
import { chooseControlMap, isReferenceOnlyPose, type QuickPose } from "./poseQuick";
import { uploadMediaFile } from "../../api/media";
import { apiUrl } from "../../api/client";
import { buildStudioPoseCameraRecord } from "../pose-camera/poseTargets";
import { DEFAULT_CAMERA } from "../pose-camera/presets";
import { DEFAULT_JOINTS } from "../pose-camera/rig";
import { projectScene, readMeta, type StudioSceneMetaV2 } from "./sceneMeta";
import {
  Fragment,
  Suspense,
  lazy,
  useCallback,
  useEffect,
  useId,
  useMemo,
  useRef,
  useState,
  type CSSProperties,
  type ReactNode,
} from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { apiFetch, deleteJson, postJson } from "../../api/client";
import { getModelDetail, listModels } from "../../api/models";
import type { ModelMetadataRecord } from "../../api/types";
import { jobsStore } from "../queue/jobsManager";
import { generateUiStore, useGenerateUiStore } from "../generate/generateUiStore";
import { ConfirmDialog } from "../../components/ModalDialog";
import { isH3Ref2vaModel, normalizeScenePrompt, pickH3Ref2vaModel } from "./handoff";
import { SceneReferences } from "./SceneReferences";
import { ScenePoseCard } from "./ScenePoseCard";
import { SceneGenerateCard } from "./SceneGenerateCard";
import { SceneResultVersions } from "./SceneResultVersions";
import { SCENE_TEMPLATES, applySceneTemplate } from "./sceneTemplates";
import {
  clearSceneHistory,
  deleteSceneHistoryEntry,
  loadSceneHistory,
  mergeSceneHistory,
  normalizeSceneHistory,
  pushSceneHistory,
  replaceSceneHistory,
  sceneResultVersions,
  serializeSceneHistoryEntry,
  type SceneHistoryEntry,
  type SceneSnapshot,
} from "./sceneHistory";
import { isSceneImagePath, modelAcceptsStartImage, poseEnhanceContext } from "./sceneGeneration";
import { removePromptVariant, pushPromptVariant, type PromptVariant } from "./sceneVariants";
import { MAX_EXTRA_POSES, normalizeScenePosePair, parseScenePose, parseScenePoseList, preferredPoseTargetKey, scenePoseFromSettings, sceneSubjectOptions, withPoseSubject } from "./pose";
import { getPoseTargets } from "../pose-camera/availableTargets";
import {
  SCENE_DRAFT_STORAGE_KEY,
  readSceneLang,
  sceneText,
  writeSceneLang,
  type SceneLang,
  type SceneTextKey,
} from "./sceneI18n";
import type {
  ChecksBlock,
  ControlItem,
  ControlsBlock,
  FormState,
  FormValue,
  SchemaField,
  SceneEnhanceStatus,
  SceneGenerationResult,
  ScenePoseState,
  SceneReference,
  SceneStudioActionResponse,
  SceneStudioMeta,
  SceneStudioSave,
  SceneStudioSavesResponse,
  SceneStudioSchema,
  SceneStudioSection,
  ToolbarButton,
} from "./types";
import "./scene-studio.css";

const PoseCameraModal = lazy(() =>
  import("../pose-camera/PoseCameraModal").then((module) => ({ default: module.PoseCameraModal })),
);


const SCENE_VARIATION_CONTEXT =
  "Create a fresh variation of this scene: keep the same characters, setting and style, but change the camera angle, posing and action beats so it reads as an alternative take. Return a complete storyboard prompt.";

const BYPASS_TEXT_IDS = new Set([
  "inBypassText",
  "teBypassText",
  "hjBypassText",
  "bjBypassText",
  "brBypassText",
  "sxBypassText",
  "cuBypassText",
]);

const BYPASS_BOOL_IDS = new Set([
  "useInBypass",
  "useTeBypass",
  "useHjBypass",
  "useBjBypass",
  "useBrBypass",
  "useSxBypass",
  "useCuBypass",
]);

const EMPTY_META: SceneStudioMeta = {
  head: "",
  lines: [],
  lock: false,
  chips: [],
  hasRecap: false,
};

function errorMessage(error: unknown, fallback: string): string {
  if (error instanceof Error && error.message) return error.message;
  return fallback;
}

function stringValue(value: FormValue | undefined): string {
  return typeof value === "string" ? value : "";
}

function referenceName(path: string): string {
  const parts = path.split(/[\\/]/).filter(Boolean);
  return parts[parts.length - 1] || path;
}

function supportsReferenceImages(model: ModelMetadataRecord | null): boolean {
  if (!model) return false;
  const media = model.media_inputs;
  if (media && typeof media === "object") {
    const image = (media as Record<string, unknown>).image;
    if (image && typeof image === "object" && "reference" in (image as Record<string, unknown>)) {
      return Boolean((image as Record<string, unknown>).reference);
    }
  }
  return isH3Ref2vaModel(model);
}

function supportsStartImage(model: ModelMetadataRecord | null): boolean {
  if (!model) return false;
  return modelAcceptsStartImage(model) || isH3Ref2vaModel(model);
}

const PRONOUN_KEYS: Record<string, SceneTextKey> = {
  she: "pronounShe",
  he: "pronounHe",
  they: "pronounThey",
};

const MEME_POS_KEYS: Record<string, SceneTextKey> = {
  top: "posTop",
  upper: "posUpper",
  middle: "posMiddle",
  center: "posCenter",
  lower: "posLower",
  bottom: "posBottom",
};

interface SceneDraft {
  form: FormState;
  prompt: string;
  sceneMeta?: StudioSceneMetaV2;
  refs: SceneReference[];
  startImage: string;
  pose: ScenePoseState | null;
  extraPoses: ScenePoseState[];
  result: SceneGenerationResult | null;
}

type ScenePoseOpenTarget =
  | { kind: "primary" }
  | { kind: "add" }
  | { kind: "extra"; index: number };

function readSceneDraft(): Partial<SceneDraft> | null {
  if (typeof sessionStorage === "undefined") return null;
  try {
    const raw = sessionStorage.getItem(SCENE_DRAFT_STORAGE_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw) as Record<string, unknown> | null;
    if (!parsed || typeof parsed !== "object" || Array.isArray(parsed)) return null;
    const form = parsed.form && typeof parsed.form === "object" && !Array.isArray(parsed.form)
      ? parsed.form as FormState
      : undefined;
    const prompt = typeof parsed.prompt === "string" ? parsed.prompt : undefined;
    const refs = Array.isArray(parsed.refs)
      ? (parsed.refs as SceneReference[]).filter((item) => item && typeof item.path === "string")
      : undefined;
    const startImage = typeof parsed.startImage === "string"
      ? parsed.startImage.trim()
      : parsed.startImage && typeof parsed.startImage === "object" && !Array.isArray(parsed.startImage)
        && typeof (parsed.startImage as Record<string, unknown>).path === "string"
        ? String((parsed.startImage as Record<string, unknown>).path).trim()
        : undefined;
    const posePair = normalizeScenePosePair(parseScenePose(parsed.pose), parseScenePoseList(parsed.extraPoses));
    const rawResult = parsed.result;
    const result = rawResult && typeof rawResult === "object" && !Array.isArray(rawResult)
      && typeof (rawResult as Record<string, unknown>).path === "string"
      ? rawResult as SceneGenerationResult
      : null;
    return { sceneMeta: parsed.sceneMeta as StudioSceneMetaV2, form, prompt, refs, startImage, pose: posePair.pose, extraPoses: posePair.extraPoses, result };
  } catch {
    return null;
  }
}

function writeSceneDraft(draft: SceneDraft): void {
  try {
    sessionStorage.setItem(SCENE_DRAFT_STORAGE_KEY, JSON.stringify(draft));
  } catch {
    // storage may be unavailable; keep the draft in memory
  }
}

const TONE_BUTTON_CLASS: Record<string, string> = {
  primary: "btn btn-primary btn-sm",
  green: "btn btn-secondary btn-sm",
  danger: "btn btn-danger btn-sm",
  yellow: "btn btn-secondary btn-sm",
  lock: "btn btn-secondary btn-sm",
  ghost: "btn btn-quiet btn-sm",
};

function formatStamp(seconds: number): string {
  const msTotal = Math.max(0, Math.round(seconds * 1000));
  const minutes = Math.floor(msTotal / 60000);
  const secs = Math.floor((msTotal % 60000) / 1000);
  const ms = msTotal % 1000;
  return `${String(minutes).padStart(2, "0")}:${String(secs).padStart(2, "0")}.${String(ms).padStart(3, "0")}`;
}

function liveStages(form: FormState): string[] {
  const names = STAGE_ORDER.filter((stage) => Boolean(form[STAGE_USE[stage]]));
  if (names.length === 0) names.push("intro");
  if (stringValue(form.mode) === "single") return names.slice(0, 1);
  return names;
}

function initialCollapsed(schema: SceneStudioSchema): Record<string, boolean> {
  const collapsed: Record<string, boolean> = {};
  for (const section of schema.sections) {
    if (section.id === "secPeople" || section.id === "secTime") {
      collapsed[section.id] = false;
      continue;
    }
    const useId = section.use?.id;
    collapsed[section.id] = !(useId ? Boolean(schema.defaults[useId]) : false);
  }
  return collapsed;
}

function FieldInput({
  field,
  value,
  onChange,
  ariaLabel,
}: {
  field: SchemaField;
  value: string;
  onChange: (value: string) => void;
  ariaLabel?: string;
}) {
  const testId = `scene-studio-field-${field.id}`;
  const descId = useId();
  if (field.kind === "select") {
    const allOptions = [
      ...(field.options || []),
      ...(field.groups || []).flatMap((group) => group.options),
    ];
    const selected = allOptions.find((option) => option.value === value);
    const description = selected?.desc || "";
    return (
      <div className="scene-field-select">
        <select
          id={field.id}
          data-testid={testId}
          aria-label={ariaLabel}
          value={value}
          title={description || undefined}
          aria-describedby={description ? descId : undefined}
          onChange={(event) => onChange(event.target.value)}
        >
          {(field.options || []).map((option) => (
            <option key={option.value} value={option.value}>{option.label}</option>
          ))}
          {(field.groups || []).map((group) => (
            <optgroup key={group.label} label={group.label}>
              {group.options.map((option) => (
                <option key={option.value} value={option.value}>{option.label}</option>
              ))}
            </optgroup>
          ))}
        </select>
        {description && (
          <div className="scene-option-desc" id={descId} data-testid={`scene-studio-desc-${field.id}`}>
            {description}
          </div>
        )}
      </div>
    );
  }
  if (field.kind === "textarea") {
    return (
      <textarea
        id={field.id}
        data-testid={testId}
        aria-label={ariaLabel}
        rows={field.rows}
        placeholder={field.placeholder}
        value={value}
        onChange={(event) => onChange(event.target.value)}
      />
    );
  }
  if (field.kind === "color") {
    return (
      <input
        id={field.id}
        data-testid={testId}
        aria-label={ariaLabel}
        type="color"
        value={value}
        onChange={(event) => onChange(event.target.value)}
      />
    );
  }
  if (field.kind === "number") {
    return (
      <input
        id={field.id}
        data-testid={testId}
        aria-label={ariaLabel}
        type="number"
        min={field.min}
        max={field.max}
        step={field.step}
        value={value}
        onChange={(event) => onChange(event.target.value)}
      />
    );
  }
  return (
    <input
      id={field.id}
      data-testid={testId}
      aria-label={ariaLabel}
      type="text"
      maxLength={field.maxlength}
      placeholder={field.placeholder}
      value={value}
      onChange={(event) => onChange(event.target.value)}
    />
  );
}

function SceneStudioEditor({
  schema,
  lang,
  models,
  promptValue,
  onPromptChange,
  refs,
  onRefsChange,
  startImage,
  onStartImageChange,
  pose,
  extraPoses,
  onPoseChange,
  sceneMeta, onMetaChange,
  onExtraPosesChange,
  poseModelType,
  poseCanOpen,
  poseNeedsModel,
  posePending,
  applyQuick,
  onOpenPose,
  targetModel,
  enhanceStatus,
  stagePick,
  onStagePickChange,
}: {
  schema: SceneStudioSchema;
  lang: SceneLang;
  models: ModelMetadataRecord[];
  promptValue: string;
  onPromptChange: (prompt: string) => void;
  refs: SceneReference[];
  onRefsChange: (refs: SceneReference[]) => void;
  startImage: string;
  onStartImageChange: (path: string) => void;
  pose: ScenePoseState | null;
  extraPoses: ScenePoseState[];
  onPoseChange: (pose: ScenePoseState | null) => void;
  sceneMeta: StudioSceneMetaV2;
  onMetaChange: (meta?: StudioSceneMetaV2) => void;
  onExtraPosesChange: (poses: ScenePoseState[]) => void;
  poseModelType: string | null;
  poseCanOpen: boolean;
  poseNeedsModel: boolean;
  posePending: boolean;
  applyQuick: (p: QuickPose, extra: boolean, stageId?: string) => Promise<void>;
  onOpenPose: (target: ScenePoseOpenTarget) => void;
  targetModel: ModelMetadataRecord | null;
  enhanceStatus: SceneEnhanceStatus;
  stagePick: string;
  onStagePickChange: (stageId: string) => void;
}) {
  const queryClient = useQueryClient();
  const t = useCallback(
    (key: SceneTextKey, vars?: Record<string, string | number>) => sceneText(lang, key, vars),
    [lang],
  );
  const restoredDraftRef = useRef<Partial<SceneDraft> | null>(readSceneDraft());
  const [form, setForm] = useState<FormState>(() => ({ ...schema.defaults, ...(restoredDraftRef.current?.form ?? {}) }));
  const formRef = useRef(form);
  const stateRef = useRef<unknown>(null);
  const [prompt, setPrompt] = useState(() => restoredDraftRef.current?.prompt ?? schema.texts.defaultOut);
  const [result, setResult] = useState<SceneGenerationResult | null>(() => restoredDraftRef.current?.result ?? null);
  const [draftRestored] = useState(() => Boolean(restoredDraftRef.current));
  const [meta, setMeta] = useState<SceneStudioMeta>(EMPTY_META);
  const [stages, setStages] = useState<string[]>([]);
  const hasSceneRef = useRef(false);
  const [busy, setBusy] = useState(false);
  const inFlightRef = useRef(false);
  const [saves, setSaves] = useState<SceneStudioSave[]>([]);
  const [saving, setSaving] = useState(false);
  const [clearing, setClearing] = useState(false);
  const [confirmClear, setConfirmClear] = useState(false);
  const [confirmDelete, setConfirmDelete] = useState<SceneStudioSave | null>(null);
  const [collapsed, setCollapsed] = useState<Record<string, boolean>>(() => initialCollapsed(schema));
  const [allStageParams, setAllStageParams] = useState(false);
  const [expandedStages, setExpandedStages] = useState<Record<string, boolean>>({});
  const [showGuide, setShowGuide] = useState(true);
  const [compact, setCompact] = useState(false);
  const [copyState, setCopyState] = useState<"idle" | "copied" | "manual">("idle");
  const [previousPrompt, setPreviousPrompt] = useState<string | null>(null);
  const [promptVariants, setPromptVariants] = useState<PromptVariant[]>([]);
  const [enhancing, setEnhancing] = useState(false);
  const [enhanceMode, setEnhanceMode] = useState<"enhance" | "variation">("enhance");
  const [enhanceError, setEnhanceError] = useState("");
  const [history, setHistory] = useState<SceneHistoryEntry[]>(() => loadSceneHistory());
  const historyRef = useRef<SceneHistoryEntry[]>(history);
  const updateHistory = useCallback((next: SceneHistoryEntry[]) => {
    historyRef.current = next;
    setHistory(next);
  }, []);
  const recordHistory = useCallback((label: string, overrides?: Partial<SceneSnapshot>) => {
    const snapshot: SceneSnapshot = {
      form: formRef.current,
      prompt,
      refs,
      startImage,
      pose,
      extraPoses,
      result,
      sceneMeta,
      ...overrides,
    };
    const next = pushSceneHistory(historyRef.current, snapshot, label);
    if (next === historyRef.current) return;
    updateHistory(next);
    void postJson("scene-studio/history", serializeSceneHistoryEntry(next[0])).catch(() => undefined);
  }, [prompt, refs, startImage, pose, extraPoses, result, updateHistory, sceneMeta]);
  const handleGenerationResult = useCallback((next: SceneGenerationResult) => {
    setResult(next);
    recordHistory(t("historyGenerated"), { result: next });
  }, [recordHistory, t]);
  const resultVersions = useMemo(() => sceneResultVersions(history), [history]);
  const refsCompatible = supportsReferenceImages(targetModel);
  const outRef = useRef<HTMLTextAreaElement>(null);
  const copyTimerRef = useRef<number | null>(null);
  const refreshTimerRef = useRef<number | null>(null);

  const savesQuery = useQuery<SceneStudioSavesResponse>({
    queryKey: ["scene-studio", "saves"],
    queryFn: () => apiFetch<SceneStudioSavesResponse>("scene-studio/saves"),
    staleTime: 10_000,
    gcTime: 60_000,
  });

  useEffect(() => {
    if (savesQuery.data) setSaves(savesQuery.data.saves);
  }, [savesQuery.data]);

  useEffect(() => {
    let cancelled = false;
    apiFetch<{ history?: unknown }>("scene-studio/history")
      .then((response) => {
        if (cancelled) return;
        const remote = normalizeSceneHistory(response?.history);
        const merged = mergeSceneHistory(remote, historyRef.current);
        updateHistory(replaceSceneHistory(merged.entries));
        for (const entry of [...merged.missingLocal].sort((left, right) => left.at - right.at)) {
          void postJson("scene-studio/history", serializeSceneHistoryEntry(entry)).catch(() => undefined);
        }
      })
      .catch(() => undefined);
    return () => {
      cancelled = true;
    };
  }, [updateHistory]);

  useEffect(() => {
    writeSceneDraft({ sceneMeta, form, prompt, refs, startImage, pose, extraPoses, result });
  }, [form, prompt, refs, startImage, pose, extraPoses, result, sceneMeta]);

  const isDirty = useMemo(() => {
    if (prompt !== schema.texts.defaultOut) return true;
    if (refs.length > 0 || startImage || pose || extraPoses.length > 0) return true;
    for (const key of Object.keys(form)) {
      if (!Object.is(form[key], schema.defaults[key])) return true;
    }
    return false;
  }, [form, prompt, refs, startImage, pose, extraPoses, schema]);

  useEffect(() => {
    if (!isDirty) return;
    const handler = (event: BeforeUnloadEvent) => {
      event.preventDefault();
    };
    window.addEventListener("beforeunload", handler);
    return () => window.removeEventListener("beforeunload", handler);
  }, [isDirty]);

  useEffect(() => () => {
    if (copyTimerRef.current !== null) window.clearTimeout(copyTimerRef.current);
    if (refreshTimerRef.current !== null) window.clearTimeout(refreshTimerRef.current);
  }, []);

  const applySaves = useCallback((next: SceneStudioSave[]) => {
    setSaves(next);
    queryClient.setQueryData<SceneStudioSavesResponse>(["scene-studio", "saves"], { saves: next });
  }, [queryClient]);

  const runAction = useCallback(async (
    action: string,
    params?: Record<string, unknown>,
    expandSectionId?: string,
    historyLabel?: string,
  ) => {
    if (inFlightRef.current) return false;
    inFlightRef.current = true;
    setBusy(true);
    if (expandSectionId) {
      setCollapsed((prev) => (prev[expandSectionId] ? { ...prev, [expandSectionId]: false } : prev));
      setExpandedStages((prev) => (prev[expandSectionId] ? prev : { ...prev, [expandSectionId]: true }));
    }
    try {
      const response = await postJson<SceneStudioActionResponse>("scene-studio/action", {
        action,
        form: formRef.current,
        state: stateRef.current,
        params: params || {},
      }, 30_000);
      stateRef.current = response.state;
      hasSceneRef.current = response.hasScene;
      if (action !== "refresh") {
        formRef.current = response.form;
        setForm(response.form);
      }
      setPrompt(response.prompt);
      onPromptChange(response.prompt);
      setMeta(response.meta);
      setStages(response.stages);
      if (response.error) {
        jobsStore.getState().pushToast("error", response.error);
      } else if (action !== "refresh") {
        recordHistory(historyLabel || t("historyScene"), { form: response.form, prompt: response.prompt });
      }
      return true;
    } catch (error) {
      jobsStore.getState().pushToast("error", errorMessage(error, t("actionFailed")));
      return false;
    } finally {
      inFlightRef.current = false;
      setBusy(false);
    }
  }, [onPromptChange, recordHistory, t]);

  const scheduleRefresh = useCallback((immediate: boolean) => {
    if (!hasSceneRef.current) return;
    if (refreshTimerRef.current !== null) window.clearTimeout(refreshTimerRef.current);
    const fire = () => {
      refreshTimerRef.current = null;
      if (inFlightRef.current) {
        refreshTimerRef.current = window.setTimeout(fire, 180);
        return;
      }
      void runAction("refresh");
    };
    refreshTimerRef.current = window.setTimeout(fire, immediate ? 0 : 180);
  }, [runAction]);

  const updateField = useCallback((id: string, value: FormValue) => {
    const next = { ...formRef.current, [id]: value };
    formRef.current = next;
    setForm(next);
    if (BYPASS_BOOL_IDS.has(id)) scheduleRefresh(true);
    else if (BYPASS_TEXT_IDS.has(id)) scheduleRefresh(false);
  }, [scheduleRefresh]);

  const toggleSection = (sectionId: string) => {
    setCollapsed((prev) => ({ ...prev, [sectionId]: !prev[sectionId] }));
  };

  const collapseIdle = () => {
    const current = formRef.current;
    setCollapsed(() => {
      const next: Record<string, boolean> = {};
      for (const section of schema.sections) {
        if (section.id === "secPeople" || section.id === "secTime") next[section.id] = false;
        else next[section.id] = !(section.use ? Boolean(current[section.use.id]) : false);
      }
      return next;
    });
  };

  const randomizeSection = (section: SceneStudioSection) => {
    const current = formRef.current;
    const next: FormState = { ...current };
    if (section.use) next[section.use.id] = true;
    setCollapsed((prev) => ({ ...prev, [section.id]: false }));

    const selects: SchemaField[] = [];
    for (const block of section.blocks || []) {
      if (block.type !== "controls") continue;
      for (const item of block.items) {
        for (const field of item.fields) {
          if (field.kind === "select") selects.push(field);
        }
      }
    }
    for (const field of selects) {
      const options = [
        ...(field.options || []),
        ...(field.groups || []).flatMap((group) => group.options),
      ].filter((option) => option.value);
      if (options.length === 0) continue;
      next[field.id] = options[Math.floor(Math.random() * options.length)].value;
    }
    if (section.id === "secPeople" && current.cast === "custom") {
      const count = Math.max(1, Math.min(4, Number(current.customN) || 2));
      const pronouns = schema.custom.pronouns.length ? schema.custom.pronouns : ["she", "he", "they"];
      for (let index = 0; index < count; index += 1) {
        next[`pr${index}`] = pronouns[Math.floor(Math.random() * pronouns.length)];
      }
    }
    formRef.current = next;
    setForm(next);
  };

  const copyPrompt = useCallback(async () => {
    let ok = false;
    try {
      await navigator.clipboard.writeText(prompt);
      ok = true;
    } catch {
      ok = false;
    }
    if (!ok && outRef.current) {
      outRef.current.focus();
      outRef.current.select();
    }
    setCopyState(ok ? "copied" : "manual");
    if (copyTimerRef.current !== null) window.clearTimeout(copyTimerRef.current);
    copyTimerRef.current = window.setTimeout(() => {
      copyTimerRef.current = null;
      setCopyState("idle");
    }, 1200);
  }, [prompt]);

  const savePrompt = async () => {
    if (!normalizeScenePrompt(prompt)) {
      jobsStore.getState().pushToast("error", t("generateFirst"));
      return;
    }
    if (saving) return;
    setSaving(true);
    try {
      const response = await postJson<{ item: SceneStudioSave; saves: SceneStudioSave[] }>(
        "scene-studio/saves",
        {
          sceneMeta,
          text: prompt,
          stages,
          refs: refs.map((item) => item.path),
          startImage: startImage || undefined,
          pose,
          extraPoses,
        },
      );
      applySaves(response.saves);
      recordHistory(t("historySaved"));
      jobsStore.getState().pushToast("success", t("saved"));
    } catch (error) {
      jobsStore.getState().pushToast("error", errorMessage(error, t("saveFailed")));
    } finally {
      setSaving(false);
    }
  };

  const loadSave = (item: SceneStudioSave) => {
    setPrompt(item.text);
    onPromptChange(item.text);
    const loadedRefs: SceneReference[] = [];
    for (const path of item.refs || []) {
      const clean = String(path || "").trim();
      if (!clean || loadedRefs.some((existing) => existing.path === clean)) continue;
      const known = refs.find((existing) => existing.path === clean);
      loadedRefs.push(known ?? { path: clean, name: referenceName(clean) });
    }
    onMetaChange(item.sceneMeta);
    onRefsChange(loadedRefs);
    const loadedStartImage = typeof item.startImage === "string" ? item.startImage.trim() : "";
    onStartImageChange(loadedStartImage);
    const posePair = normalizeScenePosePair(parseScenePose(item.pose), parseScenePoseList(item.extraPoses));
    onPoseChange(posePair.pose);
    onExtraPosesChange(posePair.extraPoses);
    recordHistory(t("historyLoaded"), {
      prompt: item.text,
      sceneMeta: item.sceneMeta,
      refs: loadedRefs,
      startImage: loadedStartImage,
      pose: posePair.pose,
      extraPoses: posePair.extraPoses,
    });
  };

  const deleteSave = async (saveId: string) => {
    try {
      const response = await deleteJson<SceneStudioSavesResponse>(
        `scene-studio/saves/${encodeURIComponent(saveId)}`,
      );
      applySaves(response.saves);
    } catch (error) {
      jobsStore.getState().pushToast("error", errorMessage(error, t("deleteFailed")));
    }
  };

  const clearSaves = async () => {
    if (clearing) return;
    setClearing(true);
    try {
      const response = await deleteJson<SceneStudioSavesResponse>("scene-studio/saves");
      applySaves(response.saves);
      setConfirmClear(false);
      jobsStore.getState().pushToast("success", t("cleared"));
    } catch (error) {
      jobsStore.getState().pushToast("error", errorMessage(error, t("clearFailed")));
    } finally {
      setClearing(false);
    }
  };

  const addResultAsReference = (path: string) => {
    const clean = path.trim();
    if (!clean) return;
    if (refs.some((item) => item.path === clean)) {
      jobsStore.getState().pushToast("info", t("resultAlreadyReference"));
      return;
    }
    if (refs.length >= 9) {
      jobsStore.getState().pushToast("error", t("refLimitHit", { max: 9 }));
      return;
    }
    onRefsChange([...refs, { path: clean, name: referenceName(clean) }]);
    jobsStore.getState().pushToast("success", t("resultAddedReference"));
  };

  const addResultAsStartFrame = (path: string) => {
    const clean = path.trim();
    if (!clean) return;
    if (!isSceneImagePath(clean)) {
      jobsStore.getState().pushToast("error", t("startFrameImageOnly"));
      return;
    }
    if (startImage === clean) {
      jobsStore.getState().pushToast("info", t("resultAlreadyStartFrame"));
      return;
    }
    onStartImageChange(clean);
    jobsStore.getState().pushToast("success", t("resultAddedStartFrame"));
  };

  const clearStartImage = () => {
    if (!startImage) return;
    onStartImageChange("");
    jobsStore.getState().pushToast("info", t("startFrameCleared"));
  };

  const canEnhance = Boolean(
    normalizeScenePrompt(prompt)
    && targetModel
    && String(targetModel.model_type || "")
    && enhanceStatus.enabled
    && !enhancing
    && !busy,
  );

  const runPromptEnhance = async (mode: "enhance" | "variation") => {
    const source = normalizeScenePrompt(prompt);
    if (!source) {
      jobsStore.getState().pushToast("error", t("enhanceGenerateFirst"));
      return;
    }
    const modelType = targetModel ? String(targetModel.model_type || "") : "";
    if (!modelType) {
      jobsStore.getState().pushToast("error", t("enhanceNoModel"));
      return;
    }
    if (!enhanceStatus.enabled) {
      setEnhanceError(enhanceStatus.reason || t("enhanceUnavailable"));
      return;
    }
    if (enhancing || busy) return;
    setEnhanceMode(mode);
    setEnhancing(true);
    setEnhanceError("");
    try {
      const projected = projectScene(sceneMeta, refs, pose, extraPoses);
      const allPoses = projected.pose ? [projected.pose, ...projected.extraPoses] : projected.extraPoses;
      const poseContext = poseEnhanceContext(allPoses);
      const context = mode === "variation"
        ? [poseContext, SCENE_VARIATION_CONTEXT].filter(Boolean).join("\n")
        : poseContext;
      const response = await postJson<{ prompt: string }>(
        "scene-studio/enhance",
        { prompt: source, model_type: modelType, ...(context ? { context } : {}) },
        240_000,
      );
      if (!response.prompt) throw new Error(t("enhanceEmpty"));
      setPreviousPrompt(prompt);
      setPrompt(response.prompt);
      onPromptChange(response.prompt);
      setPromptVariants((current) => pushPromptVariant(current, mode, response.prompt));
      recordHistory(t(mode === "variation" ? "historyVariation" : "historyEnhanced"), { prompt: response.prompt });
      jobsStore.getState().pushToast("success", t(mode === "variation" ? "variationReady" : "enhanced"));
    } catch (error) {
      const message = errorMessage(error, t("enhanceFailed"));
      setEnhanceError(message);
      jobsStore.getState().pushToast("error", message);
    } finally {
      setEnhancing(false);
    }
  };

  const enhanceCurrentPrompt = () => runPromptEnhance("enhance");
  const createPromptVariation = () => runPromptEnhance("variation");

  const usePromptVariant = (variant: PromptVariant) => {
    if (enhancing || busy) return;
    if (normalizeScenePrompt(prompt) === normalizeScenePrompt(variant.prompt)) return;
    setPreviousPrompt(prompt);
    recordHistory(t("historyVariantUsed"), { prompt: variant.prompt });
    setPrompt(variant.prompt);
    onPromptChange(variant.prompt);
    setEnhanceError("");
    jobsStore.getState().pushToast("info", t("variantApplied"));
  };

  const restorePreviousPrompt = () => {
    if (previousPrompt === null) return;
    recordHistory(t("historyPromptRestored"), { prompt: previousPrompt });
    setPrompt(previousPrompt);
    onPromptChange(previousPrompt);
    setPreviousPrompt(null);
    setEnhanceError("");
    jobsStore.getState().pushToast("info", t("promptRestored"));
  };

  const formatHistoryTime = (at: number) => new Date(at).toLocaleString(
    lang === "ru" ? "ru-RU" : "en-US",
    { dateStyle: "short", timeStyle: "short" },
  );

  const removeHistoryEntry = (id: string) => {
    updateHistory(deleteSceneHistoryEntry(historyRef.current, id));
    void deleteJson(`scene-studio/history/${encodeURIComponent(id)}`).catch(() => undefined);
  };

  const clearHistory = () => {
    updateHistory(clearSceneHistory());
    void deleteJson("scene-studio/history").catch(() => undefined);
    jobsStore.getState().pushToast("success", t("historyCleared"));
  };

  const restoreHistory = (item: SceneHistoryEntry) => {
    const nextForm = { ...item.form };
    formRef.current = nextForm;
    setForm(nextForm);
    setPrompt(item.prompt);
    onPromptChange(item.prompt);
    onMetaChange(item.sceneMeta);
    onRefsChange(item.refs.map((entry) => ({ ...entry })));
    onStartImageChange(item.startImage || "");
    onPoseChange(item.pose);
    onExtraPosesChange(item.extraPoses.map((entry) => ({ ...entry })));
    setResult(item.result);
    stateRef.current = null;
    hasSceneRef.current = false;
    setPreviousPrompt(null);
    setEnhanceError("");
    jobsStore.getState().pushToast("success", t("historyRestored"));
  };

  const onToolbarClick = (button: ToolbarButton) => {
    if (button.action === "copy") {
      void copyPrompt();
      return;
    }
    const params = button.kind !== undefined ? { kind: button.kind } : undefined;
    void runAction(button.action, params);
  };

  const applyTemplate = (templateId: string) => {
    const template = SCENE_TEMPLATES.find((item) => item.id === templateId);
    if (!template || busy) return;
    const nextForm = applySceneTemplate(formRef.current, template);
    formRef.current = nextForm;
    setForm(nextForm);
    void runAction("new_scene", undefined, undefined, t(template.labelKey)).then((ok) => {
      if (ok) jobsStore.getState().pushToast("success", t("templateApplied"));
    });
  };

  const insertPictureTag = (index: number) => {
    const tag = `<Picture ${index + 1}>`;
    const next = prompt.trim() ? `${prompt.trimEnd()} ${tag}` : tag;
    setPrompt(next);
    onPromptChange(next);
    recordHistory(t("historyPictureTag"), { prompt: next });
  };

  const renderField = (field: SchemaField, options?: { checkboxTop?: boolean; ariaLabel?: string }) => {
    if (field.kind === "checkbox") {
      const style: CSSProperties | undefined = field.id === "noCam" || !options?.checkboxTop
        ? undefined
        : { marginTop: 8 };
      return (
        <label key={field.id} className={field.id === "noCam" ? "flag bigcam" : "flag"} style={style}>
          <input
            id={field.id}
            data-testid={`scene-studio-field-${field.id}`}
            type="checkbox"
            checked={Boolean(form[field.id])}
            onChange={(event) => updateField(field.id, event.target.checked)}
          />
          {" "}{field.label || field.id}
        </label>
      );
    }
    return (
      <FieldInput
        key={field.id}
        field={field}
        ariaLabel={options?.ariaLabel}
        value={stringValue(form[field.id])}
        onChange={(value) => updateField(field.id, value)}
      />
    );
  };

  const renderControlItem = (item: ControlItem, key: string) => {
    if (item.special === "shotTimes") {
      const activeStages = liveStages(form);
      const duration = Number(stringValue(form.dur) || "10");
      const count = Math.max(1, activeStages.length);
      return (
        <div key={key} style={{ gridColumn: "1 / -1" }}>
          <span className="cap">{item.cap || t("shotTimesCap")}</span>
          <div id="shotTimes" className="controls" style={{ marginTop: 6 }}>
            {activeStages.map((stage, index) => {
              const even = formatStamp(count <= 1 ? 0 : (duration * index) / count);
              const stored = stringValue(form[`shotT${index}`]).trim();
              return (
                <div key={stage}>
                  <label className="cap" htmlFor={`shotT${index}`}>{t("shotFrame", { n: index + 1, stage })}</label>
                  <input
                    type="text"
                    id={`shotT${index}`}
                    data-testid={`scene-studio-field-shotT${index}`}
                    value={stored || even}
                    placeholder="00:00.000"
                    onChange={(event) => updateField(`shotT${index}`, event.target.value)}
                  />
                  <div className="star">{t("shotTimesNote", { even })}</div>
                </div>
              );
            })}
          </div>
        </div>
      );
    }
    return (
      <div key={key} style={item.wide ? { gridColumn: "1 / -1" } : undefined}>
        {item.cap && <label className="cap" htmlFor={item.fields[0]?.id}>{item.cap}</label>}
        {item.fields.map((field) => (
          <Fragment key={field.id}>
            {renderField(field, { checkboxTop: true, ariaLabel: field.label || item.cap || field.id })}
            {field.hint && <div className="star">{field.hint}</div>}
          </Fragment>
        ))}
      </div>
    );
  };

  const renderChecks = (block: ChecksBlock, key: string) => (
    <div className="checks" key={key}>
      {block.fields.map((field) => (
        <div className="check-item" key={field.id}>
          <label>
            <input
              id={field.id}
              data-testid={`scene-studio-field-${field.id}`}
              type="checkbox"
              checked={Boolean(form[field.id])}
              onChange={(event) => updateField(field.id, event.target.checked)}
            />
            {" "}{field.label || field.id}
          </label>
          {field.hint && <div className="star">{field.hint}</div>}
        </div>
      ))}
    </div>
  );

  const renderMemePreview = (): ReactNode => {
    const previewStyle = (index: number): CSSProperties => {
      const on = Boolean(form[`memeOn${index}`]);
      const fill = stringValue(form[`memeFill${index}`]) || "#ffffff";
      const stroke = stringValue(form[`memeStroke${index}`]) || "#000000";
      return {
        opacity: on ? 1 : 0.35,
        color: fill,
        WebkitTextStroke: `2px ${stroke}`,
        textShadow: `-2px -2px 0 ${stroke},2px -2px 0 ${stroke},-2px 2px 0 ${stroke},2px 2px 0 ${stroke}`,
      };
    };
    return [0, 1, 2, 3].map((index) => {
      const text = (stringValue(form[`memeText${index}`]) || t("memeCaption", { n: index + 1 })).slice(0, 24);
      const pos = stringValue(form[`memePos${index}`]) || "top";
      return (
        <span key={index} style={previewStyle(index)}>
          {text}
          <small style={{
            display: "block",
            font: "10px/1.2 sans-serif",
            color: "#c48aa3",
            WebkitTextStroke: 0,
            textShadow: "none",
          }}>
            {MEME_POS_KEYS[pos] ? t(MEME_POS_KEYS[pos]) : pos}
          </small>
        </span>
      );
    });
  };

  const renderMainStageFields = (section: SceneStudioSection, mainFields: string[]) => {
    const wanted = new Set(mainFields);
    const blocks = (section.blocks || []).flatMap((block) => {
      if (block.type === "checks") return block.fields;
      return block.items.flatMap((item) => item.fields);
    }).filter((field) => wanted.has(field.id));
    return (
      <div className="controls scene-stage-main" data-testid={`scene-stage-main-${section.id}`}>
        {blocks.map((field) => (
          <div key={field.id}>
            {field.cap && <label className="cap" htmlFor={field.id}>{field.cap}</label>}
            {renderField(field, { ariaLabel: field.label || field.cap || field.id })}
            {field.hint && <div className="star">{field.hint}</div>}
          </div>
        ))}
      </div>
    );
  };

  const renderSection = (section: SceneStudioSection, stageCompact = false) => {
    const useChecked = section.use ? Boolean(form[section.use.id]) : false;
    const isCollapsed = Boolean(collapsed[section.id]);
    const stage = stageBySection(section.id);
    const stageLimited = Boolean(stage && stageCompact && !allStageParams && !expandedStages[section.id]);
    const classes = ["sec", stage ? "scene-stage-card" : "", useChecked ? "on" : "", isCollapsed ? "collapsed" : "", stageLimited ? "stage-limited" : ""].filter(Boolean).join(" ");
    const forceChecked = section.force ? Boolean(form[section.force.checkbox.id]) : false;
    const customCount = Math.max(1, Math.min(4, Number(form.customN) || 2));

    return (
      <section className={classes} id={section.id} key={section.id} data-testid={`scene-studio-section-${section.id}`}>
        <h2
          onClick={(event) => {
            const target = event.target as HTMLElement;
            if (target.closest("button, label, input, .modeswitch")) return;
            toggleSection(section.id);
          }}
        >
          <button
            type="button"
            className="sec-toggle"
            aria-expanded={!isCollapsed}
            aria-controls={`${section.id}-body`}
            data-testid={`scene-studio-toggle-${section.id}`}
            onClick={(event) => {
              event.stopPropagation();
              toggleSection(section.id);
            }}
          >
            <span className="sec-caret" aria-hidden="true">{isCollapsed ? "▸" : "▾"}</span>
            {section.title}
          </button>
          <span className="h2r">
            {section.modeButtons && (
              <span className="modeswitch preview-tabs">
                {section.modeButtons.map((modeButton) => (
                  <button
                    key={modeButton.id}
                    id={modeButton.id}
                    type="button"
                    className={`modebtn preview-tab btn btn-xs${stringValue(form.mode) === modeButton.mode ? " btn-primary selected on" : " btn-quiet"}`}
                    data-testid={`scene-studio-mode-${modeButton.mode}`}
                    disabled={busy}
                    onClick={(event) => {
                      event.preventDefault();
                      event.stopPropagation();
                      updateField("mode", modeButton.mode);
                    }}
                  >
                    {modeButton.label}
                  </button>
                ))}
              </span>
            )}
            {section.random && (
              <button
                type="button"
                className="pinkmini btn btn-xs btn-secondary"
                data-testid={`scene-studio-random-${section.id}`}
                disabled={busy}
                onClick={(event) => {
                  event.preventDefault();
                  event.stopPropagation();
                  setExpandedStages((prev) => ({ ...prev, [section.id]: true }));
                  randomizeSection(section);
                }}
              >
                {section.random.label}
              </button>
            )}
            {section.force && (
              <button
                type="button"
                className={`force btn btn-xs ${forceChecked ? "btn-secondary on" : "btn-quiet"}`}
                data-force={section.force.button.forceId}
                data-use={section.force.button.useId}
                data-testid={`scene-studio-force-${section.force.button.forceId}`}
                disabled={busy}
                onClick={(event) => {
                  event.preventDefault();
                  event.stopPropagation();
                  setExpandedStages((prev) => ({ ...prev, [section.id]: true }));
                  void runAction(
                    "toggle_force",
                    { forceId: section.force?.button.forceId, useId: section.force?.button.useId },
                    section.id,
                  );
                }}
              >
                {section.force.button.label}
              </button>
            )}
            {section.use && (
              <label className="flag">
                <input
                  type="checkbox"
                  id={section.use.id}
                  data-testid={`scene-studio-field-${section.use.id}`}
                  checked={useChecked}
                  onChange={(event) => {
                    const checked = event.target.checked;
                    updateField(section.use!.id, checked);
                    if (checked) setCollapsed((prev) => ({ ...prev, [section.id]: false }));
                  }}
                />
                {" "}{section.use.label}
              </label>
            )}
          </span>
        </h2>
        <div className="sec-body" id={`${section.id}-body`}>
        {section.note && <p className="note">{section.note}</p>}
        {stageLimited && stage ? renderMainStageFields(section, stage.mainFields) : null}
        {stage && stageCompact && !allStageParams && (
          <button
            type="button"
            className="btn btn-xs btn-quiet scene-stage-more"
            data-testid={`scene-studio-stage-more-${section.id}`}
            aria-expanded={Boolean(expandedStages[section.id])}
            onClick={() => setExpandedStages((prev) => ({ ...prev, [section.id]: !prev[section.id] }))}
          >
            {expandedStages[section.id] ? t("stageLess") : t("stageMore")}
          </button>
        )}
        {!stageLimited && (section.blocks || []).map((block, blockIndex) => {
          if (block.type === "checks") return renderChecks(block, `${section.id}-checks-${blockIndex}`);
          const controls = block as ControlsBlock;
          return (
            <div className="controls" key={`${section.id}-controls-${blockIndex}`}>
              {controls.items.map((item, itemIndex) => renderControlItem(item, `${section.id}-${blockIndex}-${itemIndex}`))}
            </div>
          );
        })}
        {section.customBox && stringValue(form.cast) === "custom" && (
          <div className="castbox" id="customBox">
            <div className="hint">{section.customBox.hint}</div>
            <div className="subs" id="subs">
              {Array.from({ length: customCount }, (_, index) => (
                <div className="subcard" key={index}>
                  <h3>{t("castImage", { n: index + 1 })}</h3>
                  <label className="cap" htmlFor={`lab${index}`}>{t("caption")}</label>
                  <input
                    type="text"
                    id={`lab${index}`}
                    data-testid={`scene-studio-field-lab${index}`}
                    value={stringValue(form[`lab${index}`])}
                    onChange={(event) => updateField(`lab${index}`, event.target.value)}
                  />
                  <div className="row2" style={{ marginTop: 8 }}>
                    <div>
                      <label className="cap" htmlFor={`pr${index}`}>{t("pronouns")}</label>
                      <select
                        id={`pr${index}`}
                        data-testid={`scene-studio-field-pr${index}`}
                        value={stringValue(form[`pr${index}`]) || "she"}
                        onChange={(event) => updateField(`pr${index}`, event.target.value)}
                      >
                        {schema.custom.pronouns.map((pronoun) => (
                          <option key={pronoun} value={pronoun}>{PRONOUN_KEYS[pronoun] ? t(PRONOUN_KEYS[pronoun]) : pronoun}</option>
                        ))}
                      </select>
                    </div>
                  </div>
                  <div className="checks">
                    <label>
                      <input
                        type="checkbox"
                        id={`p${index}`}
                        data-testid={`scene-studio-field-p${index}`}
                        checked={Boolean(form[`p${index}`])}
                        onChange={(event) => updateField(`p${index}`, event.target.checked)}
                      /> {t("penis")}
                    </label>
                    <label>
                      <input
                        type="checkbox"
                        id={`v${index}`}
                        data-testid={`scene-studio-field-v${index}`}
                        checked={Boolean(form[`v${index}`])}
                        onChange={(event) => updateField(`v${index}`, event.target.checked)}
                      /> {t("vulva")}
                    </label>
                    <label>
                      <input
                        type="checkbox"
                        id={`b${index}`}
                        data-testid={`scene-studio-field-b${index}`}
                        checked={Boolean(form[`b${index}`])}
                        onChange={(event) => updateField(`b${index}`, event.target.checked)}
                      /> {t("breast")}
                    </label>
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}
        {section.meme && (
          <>
            {section.meme.slots.map((slot) => (
              <div className="subcard" style={{ marginBottom: 8 }} key={slot.index}>
                <h3>
                  <label className="flag">
                    <input
                      type="checkbox"
                      id={slot.on.id}
                      data-testid={`scene-studio-field-${slot.on.id}`}
                      checked={Boolean(form[slot.on.id])}
                      onChange={(event) => updateField(slot.on.id, event.target.checked)}
                    />
                    {" "}{slot.title}
                  </label>
                </h3>
                <div className="controls">
                  {slot.fields.map((field) => (
                    <div key={field.id}>
                      {field.cap && <label className="cap" htmlFor={field.id}>{field.cap}</label>}
                      {renderField(field, { ariaLabel: field.cap || field.label || field.id })}
                      {field.hint && <div className="star">{field.hint}</div>}
                    </div>
                  ))}
                </div>
              </div>
            ))}
            <div
              className="meme-prev"
              id="memePrevBox"
              style={{ display: "flex", flexWrap: "wrap", gap: 8, justifyContent: "center" }}
            >
              {renderMemePreview()}
            </div>
          </>
        )}
        </div>
      </section>
    );
  };

  const renderTopAction = (action: { id: string; label: string; tone: string }) => {
    let label = action.label;
    if (action.id === "toggleHow") label = showGuide ? t("hideGuides") : t("showGuides");
    if (action.id === "toggleCompact") label = compact ? t("fullUi") : t("compactUi");
    return (
      <button
        key={action.id}
        id={action.id}
        type="button"
        className={TONE_BUTTON_CLASS[action.tone] || "btn btn-quiet btn-sm"}
        data-testid={`scene-studio-top-${action.id}`}
        onClick={() => {
          if (action.id === "toggleHow") setShowGuide((value) => !value);
          else if (action.id === "toggleCompact") setCompact((value) => !value);
          else if (action.id === "collapseIdle") collapseIdle();
        }}
      >
        {label}
      </button>
    );
  };

  return (
    <div className={`scene-studio-shell${compact ? " compact" : ""}`} data-testid="scene-studio-shell">
      <header className="top">
        <div className="topbar">
          <div>
            <span className="badge">{schema.badge}</span>
            <h1>{schema.title}</h1>
          </div>
          <div className="top-actions">
            {schema.topActions.map(renderTopAction)}
          </div>
        </div>
        <p className="sub">{schema.subtitle}</p>
        {showGuide && (
          <ol className="how" id="howBox">
            {schema.guide.map((item, index) => (
              <li key={index} dangerouslySetInnerHTML={{ __html: item }} />
            ))}
          </ol>
        )}
        <nav className="jump preview-tabs">
          {schema.jump.map((item) => (
            <a
              key={item.id}
              className="preview-tab"
              href={`#${item.id}`}
              onClick={(event) => {
                event.preventDefault();
                document.getElementById(item.id)?.scrollIntoView({ behavior: "smooth", block: "start" });
              }}
            >
              {item.label}
            </a>
          ))}
        </nav>
      </header>
      <div className="studio">
        <div className="col-edit">
          {(() => {
            const actionSections = new Set(SCENE_STAGES.map((stage) => stage.sectionId));
            const stageSections = schema.sections.filter((section) => actionSections.has(section.id));
            let stagesInserted = false;
            return schema.sections.map((section) => {
              if (!actionSections.has(section.id)) return renderSection(section);
              if (stagesInserted) return null;
              stagesInserted = true;
              return (
                <SceneActionStages
                  key="scene-action-stages"
                  sections={stageSections}
                  compact={!allStageParams}
                  onToggleAll={() => setAllStageParams((value) => !value)}
                  renderSection={renderSection}
                  title={t("stagesTitle")}
                  moreLabel={t("stageMore")}
                  allLabel={t("stageAll")}
                  compactLabel={t("stageCompact")}
                />
              );
            });
          })()}
        </div>
        <div className="col-out">
          <p className="dock-label">{schema.texts.generate}</p>
          <div className="toolbar">
            {schema.toolbar.map((group) => (
              <Fragment key={group.label}>
                <p className="dock-label">{group.label}</p>
                <div className="row">
                  {group.buttons.map((button) => (
                    <button
                      key={button.id}
                      id={button.id}
                      type="button"
                      className={TONE_BUTTON_CLASS[button.tone] || "btn btn-quiet btn-sm"}
                      data-testid={`scene-studio-action-${button.id}`}
                      disabled={busy && button.action !== "copy"}
                      onClick={() => onToolbarClick(button)}
                    >
                      {button.action === "copy"
                        ? copyState === "copied" ? t("copied") : copyState === "manual" ? t("copyManual") : t("copyAll")
                        : button.label}
                    </button>
                  ))}
                </div>
              </Fragment>
            ))}
          </div>
          <div className="meta" id="meta" data-testid="scene-studio-meta">
            {meta.hasRecap && (
              <div className="recap">
                {meta.head && <div>{meta.head}</div>}
                {meta.lines.map((line, index) => (
                  <div className="shotline" key={index}>
                    <b>{line.time}</b> {line.text}
                  </div>
                ))}
              </div>
            )}
            {meta.chips.map((chip, index) => (
              <span className="chip" key={index}>{chip}</span>
            ))}
          </div>
          <section className="card scene-templates-card" data-testid="scene-studio-templates">
            <div className="scene-refs-head">
              <h3>{t("templatesTitle")}</h3>
            </div>
            <div className="scene-templates-grid">
              {SCENE_TEMPLATES.map((template) => (
                <button
                  key={template.id}
                  type="button"
                  className="btn btn-quiet btn-sm"
                  data-testid={`scene-studio-template-${template.id}`}
                  title={t(template.hintKey)}
                  aria-label={`${t(template.labelKey)} — ${t(template.hintKey)}`}
                  disabled={busy}
                  onClick={() => applyTemplate(template.id)}
                >
                  {t(template.labelKey)}
                </button>
              ))}
            </div>
          </section>
          <SceneTimeline
            key={[...sceneMeta.poses,...sceneMeta.references].map(b=>b.id).sort().join()}
            schema={schema}
            meta={sceneMeta}
            change={onMetaChange}
            form={form}
            update={updateField}
            poseCount={pose ? 1 + extraPoses.length : extraPoses.length}
            onPickStagePose={(stageId) => onStagePickChange(stageId)}
          />
          <PoseLibraryPanel
            apply={applyQuick}
            disabled={!poseCanOpen}
            stagePick={stagePick}
            onStagePickDone={() => onStagePickChange("")}
          />
          <ScenePoseCard
            lang={lang}
            pose={pose}
            extraPoses={extraPoses}
            modelType={poseModelType}
            canOpen={poseCanOpen}
            needsModel={poseNeedsModel}
            pending={posePending}
            disabled={busy}
            onOpen={() => onOpenPose({ kind: "primary" })}
            onAdd={() => onOpenPose({ kind: "add" })}
            onClear={() => {
              if (extraPoses.length > 0) {
                onPoseChange(extraPoses[0]);
                onExtraPosesChange(extraPoses.slice(1));
              } else {
                onPoseChange(null);
              }
            }}
            onEditExtra={(index) => onOpenPose({ kind: "extra", index })}
            onRemoveExtra={(index) => onExtraPosesChange(extraPoses.filter((_, itemIndex) => itemIndex !== index))}
            subjectOptions={sceneSubjectOptions(form, refs)}
            onSubjectChange={(subject) => {
              if (pose) onPoseChange(withPoseSubject(pose, subject));
            }}
            onExtraSubjectChange={(index, subject) => {
              onExtraPosesChange(extraPoses.map((entry, itemIndex) => (
                itemIndex === index ? withPoseSubject(entry, subject) : entry
              )));
            }}
          />
          <SceneReferences
            refs={refs}
            lang={lang}
            onChange={onRefsChange}
            compatible={refsCompatible}
            disabled={busy}
            meta={sceneMeta}
            onMetaChange={onMetaChange}
            subjects={sceneSubjectOptions(form, refs).map((s) => s.value)}
            onInsertPicture={insertPictureTag}
          />
          <textarea
            ref={outRef}
            className="out"
            id="out"
            data-testid="scene-studio-prompt"
            aria-label={schema.texts.generate}
            readOnly
            value={prompt}
          />
          {draftRestored && (
            <p className="muted" data-testid="scene-studio-draft-restored">{t("draftRestored")}</p>
          )}
          <div className="scene-enhance-bar">
            <div className="btn-row">
              <button
                type="button"
                className="btn btn-primary btn-sm"
                data-testid="scene-studio-enhance"
                disabled={!canEnhance}
                onClick={() => void enhanceCurrentPrompt()}
              >
                {enhancing ? t("enhancingBtn") : t("enhanceBtn")}
              </button>
              <button
                type="button"
                className="btn btn-secondary btn-sm"
                data-testid="scene-studio-variation"
                disabled={!canEnhance}
                onClick={() => void createPromptVariation()}
              >
                {t("variationBtn")}
              </button>
              {previousPrompt !== null && (
                <button
                  type="button"
                  className="btn btn-quiet btn-sm"
                  data-testid="scene-studio-enhance-undo"
                  disabled={enhancing || busy}
                  onClick={restorePreviousPrompt}
                >
                  {t("restorePrompt")}
                </button>
              )}
            </div>
            {!enhanceStatus.enabled && enhanceStatus.reason && (
              <p className="muted scene-enhance-hint" data-testid="scene-studio-enhance-status">
                {enhanceStatus.reason}
              </p>
            )}
            {enhanceStatus.enabled && !targetModel && (
              <p className="muted scene-enhance-hint" data-testid="scene-studio-enhance-status">
                {t("pickModelForEnhance")}
              </p>
            )}
            {enhancing && (
              <p className="muted scene-enhance-hint" data-testid="scene-studio-enhance-busy">
                {enhanceMode === "variation" ? t("variationBusy") : t("enhancingBusy")}
              </p>
            )}
            {enhanceError && (
              <p className="error-text" role="alert" data-testid="scene-studio-enhance-error">
                {enhanceError}
              </p>
            )}
          </div>
          {promptVariants.length > 0 && (
            <section className="scene-variants" data-testid="scene-studio-variants">
              <div className="scene-variants-head">
                <span className="cap">{t("variantsTitle")} · {promptVariants.length}</span>
                <button
                  type="button"
                  className="btn btn-xs btn-quiet"
                  data-testid="scene-studio-variants-clear"
                  disabled={enhancing || busy}
                  onClick={() => setPromptVariants([])}
                >
                  {t("variantsClear")}
                </button>
              </div>
              <div className="scene-variants-grid">
                {promptVariants.map((variant) => {
                  const active = normalizeScenePrompt(variant.prompt) === normalizeScenePrompt(prompt);
                  return (
                    <article
                      key={variant.id}
                      className={`scene-variant-card${active ? " is-active" : ""}`}
                      data-testid="scene-studio-variant-card"
                      data-variant-mode={variant.mode}
                    >
                      <div className="scene-variant-head">
                        <span className="cap">
                          {variant.mode === "variation" ? t("variantsVariation") : t("variantsEnhanced")}
                        </span>
                        <button
                          type="button"
                          className="btn btn-xs btn-quiet"
                          aria-label={t("deleteBtn")}
                          title={t("deleteBtn")}
                          data-testid="scene-studio-variant-remove"
                          disabled={enhancing || busy}
                          onClick={() => setPromptVariants((current) => removePromptVariant(current, variant.id))}
                        >
                          ×
                        </button>
                      </div>
                      <p className="scene-variant-prompt" title={variant.prompt}>{variant.prompt}</p>
                      <button
                        type="button"
                        className="btn btn-xs btn-secondary"
                        data-testid="scene-studio-variant-use"
                        disabled={enhancing || busy || active}
                        onClick={() => usePromptVariant(variant)}
                      >
                        {active ? t("variantsCurrent") : t("variantsUse")}
                      </button>
                    </article>
                  );
                })}
              </div>
            </section>
          )}
          <SceneGenerateCard
            lang={lang}
            models={models}
            prompt={promptValue}
            {...projectScene(sceneMeta, refs, pose, extraPoses)}
            startImage={startImage}
            defaultModelType={targetModel ? String(targetModel.model_type || "") : undefined}
            disabled={busy}
            result={result}
            onResultChange={handleGenerationResult}
            onUseAsReference={addResultAsReference}
            onUseAsStartFrame={addResultAsStartFrame}
            onClearStartImage={clearStartImage}
          />
          <SceneResultVersions
            lang={lang}
            versions={resultVersions}
            activePath={result?.path}
            disabled={busy}
            onRestore={restoreHistory}
            onUseAsReference={addResultAsReference}
            onUseAsStartFrame={addResultAsStartFrame}
          />
          <p className="dock-label" style={{ marginTop: 12 }}>{schema.texts.savedPrompts}</p>
          <div className="row">
            <button
              type="button"
              className="btn btn-secondary btn-sm"
              id="savePrompt"
              data-testid="scene-studio-save-prompt"
              disabled={saving || busy}
              onClick={() => void savePrompt()}
            >
              {t("savePrompt")}
            </button>
            <button
              type="button"
              className="btn btn-quiet btn-sm"
              id="clearSaves"
              data-testid="scene-studio-clear-saves"
              disabled={busy || clearing || saves.length === 0}
              onClick={() => setConfirmClear(true)}
            >
              {t("clearSavesBtn")}
            </button>
          </div>
          <div className="recap" style={{ marginTop: 8 }} id="saveList" data-testid="scene-studio-save-list">
            {saves.length === 0 ? (
              <div className="shotline">{t("savesEmpty")}</div>
            ) : (
              saves.map((item) => (
                <div className="shotline" key={item.id} data-testid="scene-studio-save-row">
                  <b>{item.at}</b> {item.label}{" "}
                  <button
                    type="button"
                    className="btn btn-xs btn-secondary"
                    data-testid="scene-studio-save-load"
                    onClick={() => loadSave(item)}
                  >
                    {t("loadBtn")}
                  </button>{" "}
                  <button
                    type="button"
                    className="btn btn-xs btn-quiet"
                    data-testid="scene-studio-save-delete"
                    onClick={() => setConfirmDelete(item)}
                  >
                    {t("deleteBtn")}
                  </button>
                </div>
              ))
            )}
          </div>
          <p className="dock-label" style={{ marginTop: 12 }}>{t("historyTitle")}</p>
          <div className="row">
            <button
              type="button"
              className="btn btn-quiet btn-sm"
              data-testid="scene-studio-history-clear"
              disabled={busy || history.length === 0}
              onClick={clearHistory}
            >
              {t("clearHistoryBtn")}
            </button>
          </div>
          <div className="recap" style={{ marginTop: 8 }} data-testid="scene-studio-history-list">
            {history.length === 0 ? (
              <div className="shotline">{t("historyEmpty")}</div>
            ) : (
              history.map((item) => (
                <div className="shotline" key={item.id} data-testid="scene-studio-history-row">
                  <b>{formatHistoryTime(item.at)}</b> {item.label}{" "}
                  <button
                    type="button"
                    className="btn btn-xs btn-secondary"
                    data-testid="scene-studio-history-restore"
                    onClick={() => restoreHistory(item)}
                  >
                    {t("loadBtn")}
                  </button>{" "}
                  <button
                    type="button"
                    className="btn btn-xs btn-quiet"
                    data-testid="scene-studio-history-delete"
                    onClick={() => removeHistoryEntry(item.id)}
                  >
                    {t("deleteBtn")}
                  </button>
                </div>
              ))
            )}
          </div>
          <footer>{schema.texts.footer}</footer>
        </div>
      </div>
      {confirmClear && (
        <ConfirmDialog
          title={t("confirmClearTitle")}
          description={t("confirmClearDesc")}
          confirmLabel={t("confirmClearCta")}
          cancelLabel={t("cancel")}
          danger
          busy={clearing}
          onConfirm={() => void clearSaves()}
          onCancel={() => {
            if (!clearing) setConfirmClear(false);
          }}
        />
      )}
      {confirmDelete && (
        <ConfirmDialog
          title={t("confirmDeleteTitle")}
          description={t("confirmDeleteDesc")}
          confirmLabel={t("confirmDeleteCta")}
          cancelLabel={t("cancel")}
          danger
          onConfirm={() => {
            const target = confirmDelete;
            setConfirmDelete(null);
            void deleteSave(target.id);
          }}
          onCancel={() => setConfirmDelete(null)}
        />
      )}
    </div>
  );
}

export function SceneStudioView() {
  const modelsQuery = useQuery({
    queryKey: ["models", "list", "availability"],
    queryFn: () => listModels({ limit: 500, availability: true }),
    staleTime: 30_000,
    gcTime: 60_000,
  });
  const models: ModelMetadataRecord[] = Array.isArray(modelsQuery.data) ? modelsQuery.data : [];
  const selectedModel = useGenerateUiStore((s) => s.selectedModel);
  const targetModel = pickH3Ref2vaModel(models, selectedModel);
  const [prompt, setPrompt] = useState(() => readSceneDraft()?.prompt ?? "");
  const [lang, setLang] = useState<SceneLang>(readSceneLang);
  const t = useCallback(
    (key: SceneTextKey, vars?: Record<string, string | number>) => sceneText(lang, key, vars),
    [lang],
  );
  const [refs, setRefs] = useState<SceneReference[]>(() => readSceneDraft()?.refs ?? []);
  const [startImage, setStartImage] = useState(() => readSceneDraft()?.startImage ?? "");
  const [pose, setPose] = useState<ScenePoseState | null>(() => readSceneDraft()?.pose ?? null);
  const [extraPoses, setExtraPoses] = useState<ScenePoseState[]>(() => readSceneDraft()?.extraPoses ?? []);
  const [savedMeta, setSavedMeta] = useState(() => readSceneDraft()?.sceneMeta);
  const sceneMeta = useMemo(() => readMeta(savedMeta, refs, pose, extraPoses), [savedMeta, refs, pose, extraPoses]);
  useEffect(() => {
    if (JSON.stringify(savedMeta) !== JSON.stringify(sceneMeta)) setSavedMeta(sceneMeta);
  }, [savedMeta, sceneMeta]);
  const [poseEditTarget, setPoseEditTarget] = useState<ScenePoseOpenTarget | null>(null);
  const [stagePick, setStagePick] = useState("");
  const [quickStageId, setQuickStageId] = useState("");
  const poseModalOpen = poseEditTarget !== null;
  const poseModel = targetModel ?? models.find((model) => String(model.model_type || "") === selectedModel) ?? null;
  const poseModelType = poseModel ? String(poseModel.model_type || "") : "";
  const poseDetailQuery = useQuery({
    queryKey: ["models", "detail", poseModelType],
    queryFn: () => getModelDetail(poseModelType),
    enabled: Boolean(poseModelType),
    staleTime: 30_000,
    gcTime: 60_000,
  });
  const poseDetail = poseDetailQuery.data;
  const poseTargets = poseDetail ? getPoseTargets(poseDetail) : [];
  const poseCanOpen = Boolean(poseDetail && poseTargets.length > 0);
  const poseNeedsModel = !poseModelType;

  const schemaQuery = useQuery<SceneStudioSchema>({
    queryKey: ["scene-studio", "schema", lang],
    queryFn: () => apiFetch<SceneStudioSchema>(`scene-studio/schema?lang=${lang}`),
    staleTime: 5 * 60_000,
    gcTime: 30 * 60_000,
  });
  const enhanceStatusQuery = useQuery<SceneEnhanceStatus>({
    queryKey: ["scene-studio", "enhance-status"],
    queryFn: () => apiFetch<SceneEnhanceStatus>("scene-studio/enhance/status"),
    staleTime: 15_000,
    gcTime: 60_000,
  });
  const enhanceStatus: SceneEnhanceStatus = enhanceStatusQuery.data ?? {
    enabled: false,
    reason: enhanceStatusQuery.isError ? t("enhanceStatusError") : null,
  };

  const handlePromptChange = useCallback((value: string) => {
    setPrompt(value);
  }, []);

  const handleRefsChange = useCallback((next: SceneReference[]) => {
    setRefs(next);
  }, []);

  const [quickRig,setQuickRig] = useState<QuickPose>();
  const assignPoseStage = (
    path: string,
    stageId?: string,
    nextPose: ScenePoseState | null = pose,
    nextExtras: ScenePoseState[] = extraPoses,
  ) => {
    if (!stageId) return;
    setSavedMeta((current) => {
      const nextMeta = readMeta(current, refs, nextPose, nextExtras);
      return { ...nextMeta, poses: nextMeta.poses.map((binding) => (
        binding.path === path ? { ...binding, stageId } : binding
      )) };
    });
  };

  const applyQuick = async (quick: QuickPose, extra: boolean, stageId?: string) => {
    if (extra && extraPoses.length >= MAX_EXTRA_POSES) throw new Error(t("poseExtraLimit",{max:MAX_EXTRA_POSES}));
    if (quick.joints) {
      setQuickRig(quick);
      if (stageId) setQuickStageId(stageId);
      setPoseEditTarget({kind:extra?"add":"primary"});
      return;
    }
    if (isReferenceOnlyPose(quick)) throw new Error(t("poseReferenceOnly"));
    const choice = chooseControlMap(poseTargets, quick, extra && !!pose);
    if (!choice) throw new Error(t("poseNoCompatibleMap"));
    const {mapKind, target} = choice;
    const response = await fetch(apiUrl("scene-studio/assets/"+choice.asset));
    if (!response.ok) throw new Error(t("poseLoadFailed"));
    const blob = await response.blob();
    const extension = (blob.type.split("/")[1] || "png").replace("jpeg", "jpg");
    const {item} = await uploadMediaFile(new File([blob],quick.id+"."+extension,{type:blob.type || "image/png"}),()=>{});
    if (!item.path) throw new Error("No pose path");
    const path = String(item.path);
    const record = buildStudioPoseCameraRecord({mapKind,applyMode:target.applyMode,targetKey:target.target_key,
      videoPromptTypePatch:target.video_prompt_type_patch,resolution:String(poseDetail?.defaults?.resolution || "1024x1024"),
      camera:DEFAULT_CAMERA,joints:DEFAULT_JOINTS,path,mediaId:item.id?String(item.id):null});
    const next = {modelType:poseModelType, name:quick.name, targetKey:target.target_key, applyMode:target.applyMode,mapKind,path,record,
      ...(quick.promptHint ? { promptHint: quick.promptHint } : {}),
      ...(quick.camera ? { camera: quick.camera } : {})};
    const nextPose = extra && pose ? pose : next;
    const nextExtras = extra && pose ? [...extraPoses,next] : extraPoses;
    if (extra && pose) setExtraPoses(nextExtras); else setPose(nextPose);
    assignPoseStage(path, stageId, nextPose, nextExtras);
  };

  const activeModalPose = poseEditTarget?.kind === "primary"
    ? pose
    : poseEditTarget?.kind === "extra"
      ? extraPoses[poseEditTarget.index] ?? null
      : null;

  const sendToGenerate = useCallback(() => {
    const cleanPrompt = normalizeScenePrompt(prompt);
    if (!cleanPrompt) {
      jobsStore.getState().pushToast("error", t("generateFirst"));
      return;
    }
    const store = generateUiStore.getState();
    const targetType = targetModel ? String(targetModel.model_type || "") : "";
    if (targetType && targetType !== selectedModel) store.setSelectedModel(targetType);
    const projected = projectScene(sceneMeta, refs, pose, extraPoses);
    const refsAllowed = supportsReferenceImages(targetModel);
    const imageRefs = refsAllowed
      ? projected.refs.map((item) => item.path.trim()).filter(Boolean).slice(0, 9)
      : [];
    const droppedRefs = refs.length > 0 && imageRefs.length === 0;
    const allPoses = projected;
    const handoffPoses = allPoses.pose ? [allPoses.pose, ...allPoses.extraPoses] : [];
    const handoffPose = handoffPoses[0];
    const cleanStartImage = startImage.trim();
    const startAllowed = supportsStartImage(targetModel);
    const startImageHandoff = cleanStartImage && startAllowed ? cleanStartImage : null;
    const droppedStartImage = Boolean(cleanStartImage) && !startAllowed;
    store.queueSceneHandoff({
      prompt: cleanPrompt,
      imageRefs,
      startImage: startImageHandoff,
      droppedRefs: droppedRefs || undefined,
      droppedStartImage: droppedStartImage || undefined,
      pose: handoffPose,
      poses: handoffPoses.length > 1 ? handoffPoses : undefined,
    });
    window.location.hash = "#/generate";
  }, [sceneMeta, pose, extraPoses, prompt, refs, selectedModel, startImage, targetModel, t]);

  return (
    <div className="scene-studio-view" data-testid="scene-studio-view" lang={lang}>
      <div className="gen-page-head">
        <div>
          <h2>{t("viewTitle")}</h2>
          <p className="muted">{t("viewSubtitle")}</p>
        </div>
        <div className="scene-studio-actions">
          <button
            type="button"
            className="btn btn-quiet btn-sm"
            data-testid="scene-studio-lang"
            aria-label={t("langToggle")}
            onClick={() => {
              const next: SceneLang = lang === "ru" ? "en" : "ru";
              setLang(next);
              writeSceneLang(next);
            }}
          >
            {lang === "ru" ? "EN" : "RU"}
          </button>
          <span className="muted scene-studio-target" data-testid="scene-studio-target">
            {targetModel
              ? t("targetModel", { name: String(targetModel.name || targetModel.model_type || "H3 Ref2VA") })
              : t("noTargetModel")}
          </span>
          <button type="button" className="btn btn-primary" data-testid="scene-studio-send" onClick={sendToGenerate}>
            {t("sendToGenerate")}
          </button>
        </div>
      </div>
      {schemaQuery.isLoading && (
        <section className="card"><p className="muted">{t("loadingScene")}</p></section>
      )}
      {schemaQuery.isError && (
        <section className="card">
          <p className="muted">
            {t("schemaError", { msg: errorMessage(schemaQuery.error, t("actionFailed")) })}
          </p>
          <button type="button" className="btn btn-secondary" onClick={() => void schemaQuery.refetch()}>{t("retry")}</button>
        </section>
      )}
      {schemaQuery.data && (
        <SceneStudioEditor
          schema={schemaQuery.data}
          lang={lang}
          models={models}
          promptValue={prompt}
          onPromptChange={handlePromptChange}
          refs={refs}
          onRefsChange={handleRefsChange}
          startImage={startImage}
          onStartImageChange={setStartImage}
          pose={pose}
          extraPoses={extraPoses}
          onPoseChange={setPose}
          sceneMeta={sceneMeta} onMetaChange={setSavedMeta}
          onExtraPosesChange={setExtraPoses}
          poseModelType={poseModelType || null}
          poseCanOpen={poseCanOpen}
          poseNeedsModel={poseNeedsModel}
          posePending={poseDetailQuery.isLoading}
          applyQuick={applyQuick}
          onOpenPose={target=>{setQuickRig(undefined);setQuickStageId("");setPoseEditTarget(target);}}
          targetModel={targetModel}
          enhanceStatus={enhanceStatus}
          stagePick={stagePick}
          onStagePickChange={setStagePick}
        />
      )}
      {poseModalOpen && poseDetail && poseModelType ? (
        <Suspense fallback={<div className="pose-modal-backdrop"><div className="card pose-loading">{t("poseModalLoading")}</div></div>}>
          <PoseCameraModal
            modelType={poseModelType}
            detail={poseDetail}
            settings={quickRig ? {studio_pose_camera:{version:1,joints:quickRig.joints}} : activeModalPose ? { studio_pose_camera: activeModalPose.record } : {}}
            resolution={activeModalPose?.record.resolution || String(poseDetail.defaults?.resolution || "1024x1024")}
            initialTargetKey={activeModalPose?.targetKey || preferredPoseTargetKey(poseTargets)}
            mode="settings"
            onApplySettings={(nextSettings, meta) => {
              if (!poseEditTarget) return;
              const previousPose = poseEditTarget.kind === "primary"
                ? pose
                : poseEditTarget.kind === "extra"
                  ? extraPoses[poseEditTarget.index] ?? null
                  : null;
              const freshPose = scenePoseFromSettings(poseModelType, nextSettings, meta);
              if (!freshPose) return;
              const promptHint = previousPose?.promptHint ?? quickRig?.promptHint;
              const camera = previousPose?.camera ?? quickRig?.camera;
              const nextPose = {
                ...freshPose,
                ...(previousPose?.subject ? { subject: previousPose.subject } : {}),
                ...(promptHint ? { promptHint } : {}),
                ...(camera ? { camera } : {}),
              };
              const finishStage = (path: string, nextPrimary: ScenePoseState | null, nextExtras: ScenePoseState[]) => {
                if (!quickStageId) return;
                assignPoseStage(path, quickStageId, nextPrimary, nextExtras);
                setQuickStageId("");
                setStagePick("");
              };
              if (poseEditTarget.kind === "add") {
                if (!pose) {
                  setPose(nextPose);
                  finishStage(nextPose.path, nextPose, extraPoses);
                  jobsStore.getState().pushToast("success", t("poseApplied"));
                  return;
                }
                const candidateExtras = extraPoses.filter((item) => item.path !== nextPose.path);
                if (candidateExtras.length >= MAX_EXTRA_POSES) {
                  jobsStore.getState().pushToast("error", t("poseExtraLimit", { max: MAX_EXTRA_POSES }));
                  return;
                }
                const nextExtras = [...candidateExtras, nextPose];
                setExtraPoses(nextExtras);
                finishStage(nextPose.path, pose, nextExtras);
                jobsStore.getState().pushToast("success", t("poseExtraApplied"));
                return;
              }
              if (poseEditTarget.kind === "extra") {
                const updated = extraPoses.slice();
                updated[poseEditTarget.index] = nextPose;
                const pair = normalizeScenePosePair(pose, updated);
                setPose(pair.pose);
                setExtraPoses(pair.extraPoses);
                finishStage(nextPose.path, pair.pose, pair.extraPoses);
              } else {
                const pair = normalizeScenePosePair(nextPose, extraPoses);
                setPose(pair.pose);
                setExtraPoses(pair.extraPoses);
                finishStage(nextPose.path, pair.pose, pair.extraPoses);
              }
              jobsStore.getState().pushToast("success", t("poseApplied"));
            }}
            onClose={() => {setQuickRig(undefined);setQuickStageId("");setStagePick("");setPoseEditTarget(null);}}
            onToast={(message, isError) => jobsStore.getState().pushToast(isError ? "error" : "info", message)}
          />
        </Suspense>
      ) : null}
    </div>
  );
}
