import { Suspense, useEffect, useMemo, useRef, useState, type KeyboardEvent } from "react";
import { Canvas } from "@react-three/fiber";
import { PerspectiveCamera } from "three";
import type { ModelDetailResponse, PoseTarget } from "../../api/types";
import { ModalDialog } from "../../components/ModalDialog";
import { formatApiError } from "../../utils/format";
import {
  DEFAULT_JOINTS,
  JOINT_DEF_BY_KEY,
  JOINT_DEFS,
  POSE_PRESETS,
  applyPosePreset,
  clampJointRotation,
  jointsEqual,
  normalizeJoints,
  type JointMap,
  type Vec3,
} from "./rig";
import {
  CAMERA_PRESETS,
  DEFAULT_CAMERA,
  cameraPresetState,
  cameraStatesEqual,
  fitCameraToRig,
  type CameraState,
} from "./presets";
import {
  MAP_KIND_LABELS,
  POSE_PALETTE_BY_KIND,
  getPoseTargets,
  mapKindsForTarget,
  poseStateFromNodeParams,
  restorePoseFromSettings,
  type MapKind,
  type StudioPoseCameraRecord,
} from "./poseTargets";
import { createMapExporter, normalizeRenderSize, type MapExportBridge, type MapExporter } from "./renderMaps";
import {
  cachePoseMap,
  getCachedPoseMap,
  patchPoseIntoNodeParams,
  patchPoseIntoSettings,
  poseMapCacheKey,
  renderBlobToUploadedPose,
} from "./usePoseApply";
import { PoseSceneContent, type BridgeRefs, type PoseDiagnostics } from "./PoseScene3D";
import { deleteUserPosePreset, loadUserPosePresets, saveUserPosePreset, type UserPosePreset } from "./userPresets";
import "./pose-camera.css";

export type { PoseDiagnostics };

export interface PoseCameraModalProps {
  modelType: string;
  detail: ModelDetailResponse;
  settings: Record<string, unknown>;
  resolution: string;
  initialTargetKey?: string;
  mode?: "settings" | "nodeParams";
  onApplySettings?: (nextSettings: Record<string, unknown>, meta: { id: string | null; name: string; path: string }) => void;
  onApplyNodeParams?: (
    patch: { params: Record<string, unknown>; poseCamera: StudioPoseCameraRecord },
    meta: { id: string | null; name: string; path: string },
  ) => void;
  onClose: () => void;
  onToast?: (message: string, isError?: boolean) => void;
}

export function PoseCameraModal({
  modelType,
  detail,
  settings,
  resolution,
  initialTargetKey,
  mode = "settings",
  onApplySettings,
  onApplyNodeParams,
  onClose,
  onToast,
}: PoseCameraModalProps) {
  const targets = useMemo(() => getPoseTargets(detail), [detail]);
  const restored = useMemo(
    () => (mode === "nodeParams" ? poseStateFromNodeParams(settings) : restorePoseFromSettings(settings)),
    // Initial snapshot only; modal remounts on each open.
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [],
  );

  const initialTarget = useMemo(() => {
    if (initialTargetKey) {
      const exact = targets.find((t) => t.target_key === initialTargetKey || t.applyMode === initialTargetKey);
      if (exact) return exact;
    }
    if (restored.applyMode) {
      const saved = targets.find((t) => t.applyMode === restored.applyMode);
      if (saved) return saved;
    }
    return targets[0] ?? null;
  }, [targets, initialTargetKey, restored.applyMode]);

  const [selectedTargetKey, setSelectedTargetKey] = useState<string>(initialTarget?.target_key || "");
  const selectedTarget: PoseTarget | null = useMemo(
    () => targets.find((t) => t.target_key === selectedTargetKey) || targets[0] || null,
    [targets, selectedTargetKey],
  );

  const initialMapKind: MapKind = useMemo(() => {
    const kinds = mapKindsForTarget(initialTarget);
    if (restored.mapKind && kinds.includes(restored.mapKind)) return restored.mapKind;
    return kinds[0] || "shaded";
  }, [initialTarget, restored.mapKind]);

  const [mapKind, setMapKind] = useState<MapKind>(initialMapKind);
  const [joints, setJoints] = useState<JointMap>(() => normalizeJoints(restored.joints));
  const [cameraState, setCameraState] = useState<CameraState>(() => restored.camera);
  const [selectedJoint, setSelectedJoint] = useState<string>("shoulderL");
  const [controlTab, setControlTab] = useState<"pose" | "camera">("pose");
  const [busy, setBusy] = useState(false);
  const [progress, setProgress] = useState<number | null>(null);
  const [error, setError] = useState("");
  const [userPresets, setUserPresets] = useState<UserPosePreset[]>(() => loadUserPosePresets());
  const [presetName, setPresetName] = useState("");

  const settingsRef = useRef(settings);
  settingsRef.current = settings;

  const refs = useRef<BridgeRefs>({ bridge: null, controls: null });
  const bridgeRef = useRef<MapExportBridge | null>(null);
  const exporterRef = useRef<MapExporter | null>(null);
  if (!exporterRef.current) exporterRef.current = createMapExporter();

  const allowedMapKinds = useMemo(() => mapKindsForTarget(selectedTarget), [selectedTarget]);
  useEffect(() => {
    if (!allowedMapKinds.includes(mapKind)) setMapKind(allowedMapKinds[0]);
  }, [allowedMapKinds, mapKind]);

  useEffect(() => {
    const previousOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    return () => {
      document.body.style.overflow = previousOverflow;
    };
  }, []);

  const renderSize = useMemo(() => normalizeRenderSize(resolution), [resolution]);
  const selectedDef = JOINT_DEF_BY_KEY[selectedJoint] || JOINT_DEFS[0];
  const activeRotation = joints[selectedDef.key] || DEFAULT_JOINTS[selectedDef.key];

  const updateJointAxis = (axis: "x" | "y" | "z", rawValue: string) => {
    const value = Number(rawValue);
    setJoints((prev) => ({
      ...prev,
      [selectedDef.key]: clampJointRotation(selectedDef.key, { ...prev[selectedDef.key], [axis]: value }),
    }));
  };

  const effectiveCameraSnapshot = (): CameraState => {
    const bridge = bridgeRef.current;
    const controls = refs.current.controls;
    if (!bridge || !(bridge.camera instanceof PerspectiveCamera)) return cameraState;
    const cam = bridge.camera;
    const target: Vec3 = controls
      ? [controls.target.x, controls.target.y, controls.target.z]
      : [...cameraState.target];
    return {
      position: [cam.position.x, cam.position.y, cam.position.z],
      target,
      fov: cam.fov,
    };
  };

  const handleApply = async () => {
    if (busy || !selectedTarget) return;
    setError("");
    if (!bridgeRef.current || !exporterRef.current) {
      setError("3D renderer is not ready yet. Try again in a moment.");
      return;
    }
    setBusy(true);
    setProgress(null);
    try {
      const camSnapshot = effectiveCameraSnapshot();
      setCameraState(camSnapshot);
      const cacheKey = poseMapCacheKey({
        mapKind,
        target: selectedTarget,
        resolution,
        camera: camSnapshot,
        joints,
      });
      let applied = getCachedPoseMap(cacheKey);
      if (!applied) {
        const blob = await exporterRef.current.exportMap(bridgeRef.current, mapKind, renderSize);
        applied = await renderBlobToUploadedPose({
          blob,
          mapKind,
          target: selectedTarget,
          resolution,
          camera: camSnapshot,
          joints,
          onProgress: (pct) => setProgress(pct),
        });
        cachePoseMap(cacheKey, applied);
      }
      if (mode === "nodeParams") {
        if (!onApplyNodeParams) throw new Error("Missing node apply handler");
        onApplyNodeParams(
          { params: patchPoseIntoNodeParams(settingsRef.current, applied, selectedTarget), poseCamera: applied.record },
          { id: applied.mediaId, name: applied.name, path: applied.path },
        );
      } else {
        if (!onApplySettings) throw new Error("Missing settings apply handler");
        onApplySettings(patchPoseIntoSettings(settingsRef.current, applied, selectedTarget), {
          id: applied.mediaId,
          name: applied.name,
          path: applied.path,
        });
      }
      onToast?.(`Pose & Camera map attached via ${selectedTarget.target_key}`);
      onClose();
    } catch (err) {
      setError(formatApiError(err, "Could not render the pose map."));
    } finally {
      setBusy(false);
      setProgress(null);
    }
  };

  const handleCancel = () => {
    if (!busy) onClose();
  };

  const applyUserPreset = (preset: UserPosePreset) => {
    setJoints(normalizeJoints(preset.joints));
    if (preset.camera) setCameraState({ ...preset.camera, position: [...preset.camera.position], target: [...preset.camera.target] });
  };

  const saveCurrentPreset = () => {
    const name = presetName.trim();
    if (!name) return;
    const next = saveUserPosePreset(name, joints, effectiveCameraSnapshot());
    setUserPresets(next);
    setPresetName("");
    onToast?.(`Pose preset "${name}" saved.`);
  };

  const removeUserPreset = (preset: UserPosePreset) => {
    setUserPresets(deleteUserPosePreset(preset.id));
    onToast?.(`Pose preset "${preset.name}" deleted.`);
  };

  const onTabKeyDown = (event: KeyboardEvent<HTMLButtonElement>, current: "pose" | "camera") => {
    let next = current;
    if (event.key === "ArrowRight" || event.key === "ArrowLeft") next = current === "pose" ? "camera" : "pose";
    else if (event.key === "Home") next = "pose";
    else if (event.key === "End") next = "camera";
    else return;
    event.preventDefault();
    setControlTab(next);
    document.getElementById(`pose-tab-${next}`)?.focus();
  };

  return (
    <ModalDialog
      className="pose-modal-backdrop"
      ariaLabel="3D Pose and Camera"
      testId="pose-modal"
      onClose={handleCancel}
      onCancel={handleCancel}
      closeOnBackdrop={false}
    >
      <div className="pose-modal card">
        <header className="pose-modal-head">
          <div>
            <h3>3D Pose &amp; Camera</h3>
            <p className="muted pose-subtitle">{modelType} · the 3D view runs only while this window is open</p>
          </div>
          <div className="pose-head-actions">
            <span className="chip chip-muted" data-testid="pose-export-size">{renderSize.width}×{renderSize.height}</span>
            <button type="button" className="btn btn-xs btn-quiet" onClick={onClose} disabled={busy} aria-label="Close Pose & Camera" data-testid="pose-close" data-autofocus>✕</button>
          </div>
        </header>

        <div className="pose-modal-body">
          <div className="pose-viewport" data-testid="pose-viewport">
            <Suspense fallback={<div className="pose-loading muted">Starting 3D view…</div>}>
              <Canvas
                frameloop="demand"
                camera={{ position: cameraState.position, fov: cameraState.fov, near: 0.05, far: 50 }}
                gl={{ antialias: true, preserveDrawingBuffer: false, alpha: false }}
                dpr={[1, 1.5]}
              >
                <PoseSceneContent
                  joints={joints}
                  cameraState={cameraState}
                  refs={refs}
                  bridgeRef={bridgeRef}
                  exporterRef={exporterRef}
                />
              </Canvas>
            </Suspense>
            <div className="pose-viewport-hint muted">Drag to orbit · wheel to zoom · right-drag to pan</div>
          </div>

          <aside className="pose-controls" aria-label="Pose and camera controls">
            <section className="pose-section" aria-labelledby="pose-sec-apply">
              <h4 id="pose-sec-apply">Apply as</h4>
              {targets.length ? (
                <>
                  <select
                    className="pf-select"
                    value={selectedTarget?.target_key || ""}
                    onChange={(event) => setSelectedTargetKey(event.target.value)}
                    data-testid="pose-apply-mode"
                    aria-label="Apply pose map as"
                  >
                    {targets.map((target) => (
                      <option key={`${target.target_key}-${target.applyMode}`} value={target.target_key}>{target.label}</option>
                    ))}
                  </select>
                  {selectedTarget ? <p className="muted pose-note" data-testid="pose-target-note">{selectedTarget.note}</p> : null}
                  {detail.pose_control_note && selectedTarget?.applyMode !== "image_guide" ? (
                    <p className="muted pose-note pose-control-explain" data-testid="pose-control-note">{detail.pose_control_note}</p>
                  ) : null}
                </>
              ) : (
                <p className="error-text" data-testid="pose-no-targets">This model has no image input that can take a pose map.</p>
              )}
            </section>

            <div className="pose-tabs" role="tablist" aria-label="Pose and camera panels">
              <button
                id="pose-tab-pose"
                type="button"
                role="tab"
                aria-selected={controlTab === "pose"}
                aria-controls="pose-panel-pose"
                tabIndex={controlTab === "pose" ? 0 : -1}
                className={`pose-tab${controlTab === "pose" ? " is-active" : ""}`}
                data-testid="pose-tab-pose"
                onClick={() => setControlTab("pose")}
                onKeyDown={(event) => onTabKeyDown(event, "pose")}
              >
                Pose
              </button>
              <button
                id="pose-tab-camera"
                type="button"
                role="tab"
                aria-selected={controlTab === "camera"}
                aria-controls="pose-panel-camera"
                tabIndex={controlTab === "camera" ? 0 : -1}
                className={`pose-tab${controlTab === "camera" ? " is-active" : ""}`}
                data-testid="pose-tab-camera"
                onClick={() => setControlTab("camera")}
                onKeyDown={(event) => onTabKeyDown(event, "camera")}
              >
                Camera
              </button>
            </div>

            {controlTab === "pose" ? (
              <div id="pose-panel-pose" role="tabpanel" aria-labelledby="pose-tab-pose" className="pose-tab-panel">
                <section className="pose-section" aria-labelledby="pose-sec-kind">
                  <h4 id="pose-sec-kind">Map type</h4>
                  <div className="pose-kind-grid" role="group" aria-label="Map kind">
                    {(Object.keys(MAP_KIND_LABELS) as MapKind[]).map((kind) => (
                      <button
                        key={kind}
                        type="button"
                        className={`btn btn-xs ${mapKind === kind ? "btn-primary" : "btn-quiet"}`}
                        aria-pressed={mapKind === kind}
                        disabled={!allowedMapKinds.includes(kind)}
                        data-map-kind={kind}
                        onClick={() => setMapKind(kind)}
                      >
                        {kind === "shaded" ? "Shaded" : kind === "pose" ? "Pose" : kind === "depth" ? "Depth" : "Silhouette"}
                      </button>
                    ))}
                  </div>
                  <p className="muted pose-note" data-testid="pose-kind-convention">
                    {kindConventionText(mapKind)}
                  </p>
                </section>

                <section className="pose-section" aria-labelledby="pose-sec-presets">
                  <div className="pose-row-between">
                    <h4 id="pose-sec-presets">Presets</h4>
                    <button type="button" className="btn btn-xs btn-quiet" onClick={() => setJoints(normalizeJoints(DEFAULT_JOINTS))} data-testid="pose-reset-all">Reset pose</button>
                  </div>
                  <div className="pose-preset-grid">
                    {POSE_PRESETS.map((preset) => (
                      <button
                        key={preset.id}
                        type="button"
                        className="btn btn-xs btn-quiet"
                        data-pose-preset={preset.id}
                        onClick={() => {
                          setJoints(applyPosePreset(preset.id));
                          if (preset.cameraId) {
                            const presetCam = cameraPresetState(preset.cameraId);
                            if (presetCam) setCameraState(presetCam);
                          }
                        }}
                      >
                        {preset.label}
                      </button>
                    ))}
                  </div>
                  <div className="pose-user-preset-row">
                    <input
                      type="text"
                      value={presetName}
                      maxLength={60}
                      placeholder="Save current pose as…"
                      aria-label="Custom pose preset name"
                      data-testid="pose-preset-name"
                      onChange={(event) => setPresetName(event.target.value)}
                      onKeyDown={(event) => {
                        if (event.key === "Enter") {
                          event.preventDefault();
                          saveCurrentPreset();
                        }
                      }}
                    />
                    <button
                      type="button"
                      className="btn btn-xs btn-secondary"
                      data-testid="pose-preset-save"
                      disabled={!presetName.trim() || busy}
                      onClick={saveCurrentPreset}
                    >
                      Save pose
                    </button>
                  </div>
                  {userPresets.length > 0 ? (
                    <div className="pose-user-preset-list">
                      {userPresets.map((preset) => (
                        <span className="pose-user-preset-chip" key={preset.id}>
                          <button
                            type="button"
                            className="btn btn-xs btn-quiet"
                            data-pose-user-preset={preset.id}
                            title={preset.name}
                            onClick={() => applyUserPreset(preset)}
                          >
                            {preset.name}
                          </button>
                          <button
                            type="button"
                            className="btn btn-xs btn-quiet pose-user-preset-delete"
                            aria-label={`Delete preset ${preset.name}`}
                            title={`Delete ${preset.name}`}
                            data-testid={`pose-preset-delete-${preset.id}`}
                            onClick={() => removeUserPreset(preset)}
                          >
                            ✕
                          </button>
                        </span>
                      ))}
                    </div>
                  ) : null}
                </section>

                <section className="pose-section" aria-labelledby="pose-sec-joint">
                  <div className="pose-row-between">
                    <h4 id="pose-sec-joint">Joint</h4>
                    <button
                      type="button"
                      className="btn btn-xs btn-quiet"
                      onClick={() => setJoints((prev) => ({ ...prev, [selectedDef.key]: clampJointRotation(selectedDef.key, { x: 0, y: 0, z: 0 }) }))}
                    >
                      Reset joint
                    </button>
                  </div>
                  <select
                    className="pf-select"
                    value={selectedDef.key}
                    onChange={(event) => setSelectedJoint(event.target.value)}
                    data-testid="pose-joint-select"
                    aria-label="Active joint"
                  >
                    {JOINT_DEFS.map((def) => <option key={def.key} value={def.key}>{def.label}</option>)}
                  </select>
                  {(["x", "y", "z"] as const).map((axis) => {
                    const [min, max] = selectedDef.limits[axis];
                    return (
                      <div className="pose-slider-row" key={axis}>
                        <label htmlFor={`pose-axis-${axis}`}>{axis.toUpperCase()}: {activeRotation[axis]}°</label>
                        <input
                          id={`pose-axis-${axis}`}
                          type="range"
                          min={min}
                          max={max}
                          step={1}
                          value={activeRotation[axis]}
                          onChange={(event) => updateJointAxis(axis, event.target.value)}
                          data-testid={`pose-joint-${axis}`}
                        />
                        <span className="muted pose-limit muted">{min}…{max}</span>
                      </div>
                    );
                  })}
                </section>
              </div>
            ) : (
              <div id="pose-panel-camera" role="tabpanel" aria-labelledby="pose-tab-camera" className="pose-tab-panel">
                <section className="pose-section" aria-labelledby="pose-sec-camera">
                  <h4 id="pose-sec-camera">Presets</h4>
                  <div className="pose-preset-grid">
                    {CAMERA_PRESETS.map((preset) => (
                      <button
                        key={preset.id}
                        type="button"
                        className="btn btn-xs btn-quiet"
                        data-camera-preset={preset.id}
                        onClick={() => setCameraState(preset.state)}
                      >
                        {preset.label}
                      </button>
                    ))}
                  </div>
                  <div className="pose-slider-row">
                    <label htmlFor="pose-fov">Field of view {cameraState.fov}°</label>
                    <input
                      id="pose-fov"
                      type="range"
                      min={10}
                      max={100}
                      step={1}
                      value={cameraState.fov}
                      onChange={(event) => {
                        const fov = Number(event.target.value);
                        setCameraState((prev) => ({ ...prev, fov }));
                      }}
                      data-testid="pose-fov"
                    />
                  </div>
                  <div className="pose-fit-row">
                    <button
                      type="button"
                      className="btn btn-xs btn-quiet"
                      data-testid="pose-fit-camera"
                      onClick={() => {
                        const canvasEl = document.querySelector<HTMLCanvasElement>(".pose-viewport canvas");
                        const aspect = canvasEl && canvasEl.clientHeight > 0 ? canvasEl.clientWidth / canvasEl.clientHeight : 1;
                        setCameraState(fitCameraToRig(joints, aspect, effectiveCameraSnapshot()));
                      }}
                    >
                      Fit mannequin in frame
                    </button>
                  </div>
                </section>
              </div>
            )}
          </aside>
        </div>

        {error ? <div className="pose-error error-text" role="alert" data-testid="pose-error">{error}</div> : null}

        <footer className="pose-modal-footer">
          <span className="muted">
            {busy ? `Rendering${progress !== null ? ` · ${progress}%` : "…"}` : `Map palette: ${POSE_PALETTE_BY_KIND[mapKind]}`}
          </span>
          <div className="pose-footer-buttons">
            <button type="button" className="btn btn-quiet" onClick={onClose} disabled={busy} data-testid="pose-cancel">Cancel</button>
            <button
              type="button"
              className="btn btn-primary"
              disabled={busy || !selectedTarget}
              onClick={() => { void handleApply(); }}
              data-testid="pose-apply"
            >
              {busy ? "Applying…" : "Apply pose map"}
            </button>
          </div>
        </footer>
      </div>
    </ModalDialog>
  );
}

function kindConventionText(kind: MapKind): string {
  switch (kind) {
    case "pose":
      return "Colored skeleton on a black background, OpenPose COCO palette.";
    case "depth":
      return "Depth map: white is closer to the camera, black is farther away.";
    case "silhouette":
      return "White mannequin silhouette on a black background with no internal detail.";
    default:
      return "Shaded mannequin in studio light — useful as a starting frame for image_start.";
  }
}

export function poseStateSummary(joints: JointMap, camera: CameraState): string {
  const elbow = joints.elbowL?.x ?? 0;
  const shoulder = joints.shoulderL?.z ?? 0;
  return `elbowL.x=${elbow} shoulderL.z=${shoulder} fov=${camera.fov} pos=${camera.position.map((v) => Math.round(v * 100) / 100).join(",")}`;
}

export function isPoseModifiedFromDefault(joints: JointMap, camera: CameraState): boolean {
  return !jointsEqual(joints, DEFAULT_JOINTS) || !cameraStatesEqual(camera, DEFAULT_CAMERA);
}
