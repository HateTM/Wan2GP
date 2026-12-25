import { Suspense, useEffect, useMemo, useRef, useState } from "react";
import { Canvas, useThree } from "@react-three/fiber";
import { OrbitControls } from "three/examples/jsm/controls/OrbitControls.js";
import {
  CapsuleGeometry,
  Color,
  CylinderGeometry,
  Material,
  Mesh,
  MeshBasicMaterial,
  MeshStandardMaterial,
  Object3D,
  PerspectiveCamera,
  Quaternion,
  SphereGeometry,
  Vector3,
} from "three";
import type { ModelDetailResponse, PoseTarget } from "../../api/types";
import {
  DEFAULT_JOINTS,
  JOINT_DEF_BY_KEY,
  JOINT_DEFS,
  JOINT_KEYS,
  OPENPOSE_POSE_BONES,
  POSE_PRESETS,
  ROOT_POSITION,
  applyPosePreset,
  clampJointRotation,
  computeJointWorldPositions,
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
import { patchPoseIntoNodeParams, patchPoseIntoSettings, renderBlobToUploadedPose } from "./usePoseApply";
import "./pose-camera.css";

export interface PoseDiagnostics {
  mounts: number;
  unmounts: number;
  activeCanvases: number;
  geometries: number;
  textures: number;
  lastContextLost: boolean;
}

declare global {
  interface Window {
    __studioPoseDiagnostics?: PoseDiagnostics;
  }
}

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

const degToRad = (d: number) => (d * Math.PI) / 180;

function disposeMaterial(mat: Material) {
  const record = mat as Material & Record<string, unknown>;
  for (const value of Object.values(record)) {
    if (value && typeof value === "object" && (value as { isTexture?: boolean }).isTexture) {
      (value as { dispose: () => void }).dispose();
    }
  }
  mat.dispose();
}

function disposeObjectTree(root: Object3D) {
  const seenGeo = new Set<unknown>();
  const seenMat = new Set<Material>();
  root.traverse((obj) => {
    const mesh = obj as Mesh;
    if (mesh.geometry && !seenGeo.has(mesh.geometry)) {
      seenGeo.add(mesh.geometry);
      mesh.geometry.dispose();
    }
    const mat = mesh.material;
    if (Array.isArray(mat)) {
      for (const m of mat) if (m && !seenMat.has(m)) { seenMat.add(m); disposeMaterial(m); }
    } else if (mat && !seenMat.has(mat)) {
      seenMat.add(mat);
      disposeMaterial(mat);
    }
  });
}

function updateDiagnostics(mutator: (diag: PoseDiagnostics) => void) {
  if (typeof window === "undefined") return;
  if (!window.__studioPoseDiagnostics) {
    window.__studioPoseDiagnostics = { mounts: 0, unmounts: 0, activeCanvases: 0, geometries: 0, textures: 0, lastContextLost: false };
  }
  mutator(window.__studioPoseDiagnostics);
}

interface BridgeRefs {
  bridge: MapExportBridge | null;
  controls: OrbitControls | null;
}

// Lives inside <Canvas>: owns OrbitControls and releases WebGL resources on unmount.
function SceneBridge({
  cameraState,
  refs,
  bridgeRef,
  exporterRef,
}: {
  cameraState: CameraState;
  refs: React.MutableRefObject<BridgeRefs>;
  bridgeRef: React.MutableRefObject<MapExportBridge | null>;
  exporterRef: React.MutableRefObject<MapExporter | null>;
}) {
  const { camera, gl, scene, invalidate } = useThree();
  const cameraRef = camera as PerspectiveCamera;

  // Create OrbitControls once for this Canvas mount.
  useEffect(() => {
    const controls = new OrbitControls(cameraRef, gl.domElement);
    controls.enableDamping = false;
    controls.minDistance = 0.35;
    controls.maxDistance = 20;
    controls.target.set(...cameraState.target);
    controls.update();
    const onChange = () => invalidate();
    controls.addEventListener("change", onChange);
    refs.current.controls = controls;
    return () => {
      controls.removeEventListener("change", onChange);
      controls.dispose();
      if (refs.current.controls === controls) refs.current.controls = null;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [cameraRef, gl]);

  // React to programmatic camera changes (presets, sliders, fit) without clobbering OrbitControls drags.
  useEffect(() => {
    refs.current.bridge = { renderer: gl, scene, camera: cameraRef };
    bridgeRef.current = { renderer: gl, scene, camera: cameraRef };
    cameraRef.position.set(...cameraState.position);
    cameraRef.fov = cameraState.fov;
    cameraRef.updateProjectionMatrix();
    if (refs.current.controls) {
      refs.current.controls.target.set(...cameraState.target);
      refs.current.controls.update();
    } else {
      cameraRef.lookAt(...cameraState.target);
    }
    invalidate();
  }, [cameraState, gl, scene, cameraRef, invalidate, refs, bridgeRef]);

  // Track geometries/textures once first frame settles + dispose everything on unmount.
  useEffect(() => {
    updateDiagnostics((diag) => {
      diag.mounts += 1;
      diag.activeCanvases += 1;
    });
    const timer = window.setTimeout(() => {
      updateDiagnostics((diag) => {
        diag.geometries = gl.info.memory.geometries;
        diag.textures = gl.info.memory.textures;
      });
    }, 80);
    return () => {
      window.clearTimeout(timer);
      try {
        exporterRef.current?.dispose();
      } catch {
        // non-fatal
      }
      disposeObjectTree(scene);
      updateDiagnostics((diag) => {
        diag.unmounts += 1;
        diag.activeCanvases = Math.max(0, diag.activeCanvases - 1);
      });
      try {
        gl.dispose();
        gl.forceContextLoss();
      } catch {
        // Context may already be lost by the browser; still report cleanup below.
      }
      const ctxLost = gl.getContext().isContextLost();
      // Sample after R3F finishes disposing declarative geometries.
      window.setTimeout(() => {
        updateDiagnostics((diag) => {
          if (diag.activeCanvases === 0) {
            diag.geometries = gl.info.memory.geometries;
            diag.textures = gl.info.memory.textures;
          }
          diag.lastContextLost = ctxLost;
        });
      }, 50);
    };
  }, [gl, scene, exporterRef]);

  return null;
}

interface PartGeometry {
  position: Vector3;
  quaternion: Quaternion;
  scale: Vector3;
}

function segmentTransform(from: Vec3, to: Vec3): PartGeometry {
  const a = new Vector3(from[0], from[1], from[2]);
  const b = new Vector3(to[0], to[1], to[2]);
  const delta = b.clone().sub(a);
  const length = Math.max(0.02, delta.length());
  const position = a.clone().add(b).multiplyScalar(0.5);
  const dir = length > 0 ? delta.clone().divideScalar(length) : new Vector3(0, 1, 0);
  const quaternion = new Quaternion().setFromUnitVectors(new Vector3(0, 1, 0), dir);
  return { position, quaternion, scale: new Vector3(1, length, 1) };
}

// Shared geometries/materials for body capsules and pose skeleton.
function useSharedAssets() {
  return useMemo(() => {
    const unitCapsule = new CapsuleGeometry(1, 1, 6, 12);
    const unitSphere = new SphereGeometry(1, 18, 14);
    const jointSphere = new SphereGeometry(1, 14, 10);
    const bodyMat = new MeshStandardMaterial({ color: new Color("#cfd6e0"), roughness: 0.55, metalness: 0.08 });
    const accentMat = new MeshStandardMaterial({ color: new Color("#7c9ff5"), roughness: 0.5, metalness: 0.12 });
    const skinMat = new MeshStandardMaterial({ color: new Color("#e5c9b3"), roughness: 0.6, metalness: 0.04 });
    const poseJointMat = new MeshBasicMaterial({ color: new Color("#ffffff") });
    return { unitCapsule, unitSphere, jointSphere, bodyMat, accentMat, skinMat, poseJointMat };
  }, []);
}

function JointBranch({
  defKey,
  joints,
  assets,
}: {
  defKey: string;
  joints: JointMap;
  assets: ReturnType<typeof useSharedAssets>;
}) {
  const def = JOINT_DEF_BY_KEY[defKey];
  const rot = joints[defKey] || { x: 0, y: 0, z: 0 };
  const children = useMemo(() => JOINT_DEFS.filter((d) => d.parent === defKey), [defKey]);
  const boneParts = useMemo(() => {
    return children.map((child) => ({
      key: child.key,
      transform: segmentTransform([0, 0, 0], child.offset),
      radius: child.key.startsWith("hip") ? 0.068 : child.key.startsWith("shoulder") ? 0.062 : 0.048,
    }));
  }, [children]);

  const localPos: Vec3 = def.key === "hips" ? ROOT_POSITION : def.offset;

  return (
    <group position={localPos} rotation={[degToRad(rot.x), degToRad(rot.y), degToRad(rot.z)]}>
      <group userData={{ studioPart: "body" }}>
        {/* Joint sphere */}
        <mesh
          geometry={assets.jointSphere}
          material={def.key === "head" ? assets.skinMat : assets.bodyMat}
          scale={[def.jointRadius, def.jointRadius, def.jointRadius]}
        />
        {/* Outgoing body bones to direct children */}
        {boneParts.map((part) => (
          <mesh
            key={part.key}
            geometry={assets.unitCapsule}
            material={part.key.startsWith("shoulder") ? assets.accentMat : assets.bodyMat}
            position={part.transform.position}
            quaternion={part.transform.quaternion}
            scale={[part.radius, part.transform.scale.y, part.radius]}
          />
        ))}
        {/* Torso pelvis block */}
        {def.key === "hips" ? (
          <mesh geometry={assets.unitCapsule} material={assets.accentMat} position={[0, 0.02, 0]} rotation={[0, 0, Math.PI / 2]} scale={[0.085, 0.19, 0.085]} />
        ) : null}
        {/* Head cranium + nose marker */}
        {def.key === "head" ? (
          <>
            <mesh geometry={assets.unitSphere} material={assets.skinMat} position={[0, 0.085, 0]} scale={[0.105, 0.125, 0.112]} />
            <mesh geometry={assets.unitCapsule} material={assets.skinMat} position={[0, 0.07, 0.112]} rotation={[Math.PI / 2, 0, 0]} scale={[0.016, 0.035, 0.016]} />
          </>
        ) : null}
        {/* Feet */}
        {(def.key === "ankleL" || def.key === "ankleR") ? (
          <mesh geometry={assets.unitCapsule} material={assets.accentMat} position={[0, -0.035, 0.06]} rotation={[Math.PI / 2, 0, 0]} scale={[0.045, 0.15, 0.035]} />
        ) : null}
      </group>
      {children.map((child) => (
        <JointBranch key={child.key} defKey={child.key} joints={joints} assets={assets} />
      ))}
    </group>
  );
}

function PoseOverlay({ joints, assets }: { joints: JointMap; assets: ReturnType<typeof useSharedAssets> }) {
  const boneGeometries = useMemo(() => new CylinderGeometry(1, 1, 1, 8), []);
  const materialCache = useMemo(() => new Map<string, MeshBasicMaterial>(), []);

  useEffect(() => {
    return () => {
      boneGeometries.dispose();
      for (const mat of materialCache.values()) mat.dispose();
      materialCache.clear();
    };
  }, [boneGeometries, materialCache]);

  const world = useMemo(() => computeJointWorldPositions(joints), [joints]);
  const segments = useMemo(() => {
    return OPENPOSE_POSE_BONES.map((bone) => {
      const colorKey = bone.color.join(",");
      let mat = materialCache.get(colorKey);
      if (!mat) {
        mat = new MeshBasicMaterial({ color: new Color(bone.color[0] / 255, bone.color[1] / 255, bone.color[2] / 255) });
        materialCache.set(colorKey, mat);
      }
      return { bone, transform: segmentTransform(world[bone.from], world[bone.to]), mat };
    });
  }, [world, materialCache]);

  return (
    <group userData={{ studioPart: "pose" }} visible={false}>
      {segments.map(({ bone, transform, mat }) => (
        <mesh
          key={`${bone.from}-${bone.to}`}
          geometry={boneGeometries}
          material={mat}
          position={transform.position}
          quaternion={transform.quaternion}
          scale={[0.018, transform.scale.y, 0.018]}
        />
      ))}
      {JOINT_KEYS.map((key, index) => {
        const colorKey = `${key}-joint`;
        let mat = materialCache.get(colorKey);
        if (!mat) {
          mat = new MeshBasicMaterial({ color: new Color(index % 2 === 0 ? 1 : 0.95, index % 2 === 0 ? 0.95 : 0.2, 0.15) });
          materialCache.set(colorKey, mat);
        }
        return (
          <mesh key={key} geometry={assets.unitSphere} material={mat} position={world[key]} scale={[0.026, 0.026, 0.026]} />
        );
      })}
    </group>
  );
}

function SceneContent({ joints, cameraState, refs, bridgeRef, exporterRef }: {
  joints: JointMap;
  cameraState: CameraState;
  refs: React.MutableRefObject<BridgeRefs>;
  bridgeRef: React.MutableRefObject<MapExportBridge | null>;
  exporterRef: React.MutableRefObject<MapExporter | null>;
}) {
  const assets = useSharedAssets();
  useEffect(() => {
    return () => {
      assets.unitCapsule.dispose();
      assets.unitSphere.dispose();
      assets.jointSphere.dispose();
      assets.bodyMat.dispose();
      assets.accentMat.dispose();
      assets.skinMat.dispose();
      assets.poseJointMat.dispose();
    };
  }, [assets]);

  return (
    <>
      <ambientLight intensity={1.1} />
      <directionalLight position={[3, 5, 4]} intensity={2.1} />
      <directionalLight position={[-3, 2, -2]} intensity={0.8} color="#b9ccff" />
      <gridHelper args={[4, 16, "#8b98ad", "#d0d6e0"]} position={[0, 0.02, 0]} userData={{ studioPart: "floor" }} />
      <SceneBridge cameraState={cameraState} refs={refs} bridgeRef={bridgeRef} exporterRef={exporterRef} />
      <JointBranch defKey="hips" joints={joints} assets={assets} />
      <PoseOverlay joints={joints} assets={assets} />
    </>
  );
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
  const [busy, setBusy] = useState(false);
  const [progress, setProgress] = useState<number | null>(null);
  const [error, setError] = useState("");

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

  // Also handle keyboard Escape + body scroll lock.
  useEffect(() => {
    const previousOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape" && !busy) onClose();
    };
    window.addEventListener("keydown", onKey);
    return () => {
      document.body.style.overflow = previousOverflow;
      window.removeEventListener("keydown", onKey);
    };
  }, [busy, onClose]);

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
      const blob = await exporterRef.current.exportMap(bridgeRef.current, mapKind, renderSize);
      const applied = await renderBlobToUploadedPose({
        blob,
        mapKind,
        target: selectedTarget,
        resolution,
        camera: camSnapshot,
        joints,
        onProgress: (pct) => setProgress(pct),
      });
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
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(false);
      setProgress(null);
    }
  };

  return (
    <div className="pose-modal-backdrop" data-testid="pose-modal" role="dialog" aria-modal="true" aria-label="3D Pose and Camera">
      <div className="pose-modal card">
        <header className="pose-modal-head">
          <div>
            <h3>3D Pose &amp; Camera</h3>
            <p className="muted pose-subtitle">{modelType} · WebGL mounts only while this window is open</p>
          </div>
          <div className="pose-head-actions">
            <span className="chip chip-muted" data-testid="pose-export-size">{renderSize.width}×{renderSize.height}</span>
            <button type="button" className="btn btn-xs btn-quiet" onClick={onClose} disabled={busy} aria-label="Close Pose & Camera" data-testid="pose-close">✕</button>
          </div>
        </header>

        <div className="pose-modal-body">
          <div className="pose-viewport" data-testid="pose-viewport">
            <Suspense fallback={<div className="pose-loading muted">Initializing WebGL…</div>}>
              <Canvas
                frameloop="demand"
                camera={{ position: cameraState.position, fov: cameraState.fov, near: 0.05, far: 50 }}
                gl={{ antialias: true, preserveDrawingBuffer: false, alpha: false }}
                dpr={[1, 1.5]}
              >
                <SceneContent
                  joints={joints}
                  cameraState={cameraState}
                  refs={refs}
                  bridgeRef={bridgeRef}
                  exporterRef={exporterRef}
                />
              </Canvas>
            </Suspense>
            <div className="pose-viewport-hint muted">ЛКМ — поворот камеры · колесо — зум · ПКМ — панорама</div>
          </div>

          <aside className="pose-controls">
            <section className="pose-section">
              <h4>Тип карты</h4>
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

            <section className="pose-section">
              <h4>Применить как</h4>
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
                <p className="error-text" data-testid="pose-no-targets">Эта модель не объявляет входов изображения, куда можно подать карту позы.</p>
              )}
            </section>

            <section className="pose-section">
              <div className="pose-row-between">
                <h4>Пресеты позы</h4>
                <button type="button" className="btn btn-xs btn-quiet" onClick={() => setJoints(normalizeJoints(DEFAULT_JOINTS))} data-testid="pose-reset-all">Сбросить позу</button>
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
            </section>

            <section className="pose-section">
              <h4>Камера</h4>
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
                <label htmlFor="pose-fov">FOV {cameraState.fov}°</label>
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
                  Вписать манекен в кадр
                </button>
              </div>
            </section>

            <section className="pose-section">
              <div className="pose-row-between">
                <h4>Сустав</h4>
                <button
                  type="button"
                  className="btn btn-xs btn-quiet"
                  onClick={() => setJoints((prev) => ({ ...prev, [selectedDef.key]: clampJointRotation(selectedDef.key, { x: 0, y: 0, z: 0 }) }))}
                >
                  Обнулить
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
          </aside>
        </div>

        {error ? <div className="pose-error error-text" role="alert" data-testid="pose-error">{error}</div> : null}

        <footer className="pose-modal-footer">
          <span className="muted">
            {busy ? `Rendering / uploading${progress !== null ? ` · ${progress}%` : "…"}` : `Palette: ${POSE_PALETTE_BY_KIND[mapKind]}`}
          </span>
          <div className="pose-footer-buttons">
            <button type="button" className="btn btn-quiet" onClick={onClose} disabled={busy} data-testid="pose-cancel">Отмена</button>
            <button
              type="button"
              className="btn btn-primary"
              disabled={busy || !selectedTarget}
              onClick={() => { void handleApply(); }}
              data-testid="pose-apply"
            >
              {busy ? "Применение…" : "Применить"}
            </button>
          </div>
        </footer>
      </div>
    </div>
  );
}

function kindConventionText(kind: MapKind): string {
  switch (kind) {
    case "pose":
      return "Цветной скелет на чёрном фоне, палитра OpenPose COCO (palette: openpose-coco).";
    case "depth":
      return "Карта глубины: белое = ближе к камере, чёрное = дальше (фон чёрный).";
    case "silhouette":
      return "Бинарный белый силуэт манекена на чёрном фоне без внутренних деталей.";
    default:
      return "Цветной манекен в студийном свете (shaded preview) — удобно как стартовый кадр image_start.";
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
