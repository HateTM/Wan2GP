import { useEffect, useMemo } from "react";
import { useThree } from "@react-three/fiber";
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
import {
  JOINT_DEF_BY_KEY,
  JOINT_DEFS,
  JOINT_KEYS,
  OPENPOSE_POSE_BONES,
  ROOT_POSITION,
  computeJointWorldPositions,
  type JointMap,
  type Vec3,
} from "./rig";
import type { CameraState } from "./presets";
import type { MapExportBridge, MapExporter } from "./renderMaps";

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

export interface BridgeRefs {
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
        <mesh
          geometry={assets.jointSphere}
          material={def.key === "head" ? assets.skinMat : assets.bodyMat}
          scale={[def.jointRadius, def.jointRadius, def.jointRadius]}
        />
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
        {def.key === "hips" ? (
          <mesh geometry={assets.unitCapsule} material={assets.accentMat} position={[0, 0.02, 0]} rotation={[0, 0, Math.PI / 2]} scale={[0.085, 0.19, 0.085]} />
        ) : null}
        {def.key === "head" ? (
          <>
            <mesh geometry={assets.unitSphere} material={assets.skinMat} position={[0, 0.085, 0]} scale={[0.105, 0.125, 0.112]} />
            <mesh geometry={assets.unitCapsule} material={assets.skinMat} position={[0, 0.07, 0.112]} rotation={[Math.PI / 2, 0, 0]} scale={[0.016, 0.035, 0.016]} />
          </>
        ) : null}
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

export function PoseSceneContent({ joints, cameraState, refs, bridgeRef, exporterRef }: {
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
