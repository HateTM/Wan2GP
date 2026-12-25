// Offscreen WebGL map rendering (MSAA WebGLRenderTarget + single reused pixel buffer).
import {
  BasicDepthPacking,
  Color,
  LinearSRGBColorSpace,
  MeshBasicMaterial,
  MeshDepthMaterial,
  type Object3D,
  PerspectiveCamera,
  Scene,
  SRGBColorSpace,
  Vector3,
  WebGLRenderTarget,
  type Texture,
  type WebGLRenderer,
} from "three";
import type { MapKind } from "./poseTargets";

export interface RenderSize {
  width: number;
  height: number;
}

export function normalizeRenderSize(resolution: unknown, maxSide = 2048): RenderSize {
  const cap = Math.max(16, Math.floor(maxSide / 2) * 2);
  let width = 1024;
  let height = 1024;
  if (typeof resolution === "string") {
    const match = resolution.match(/(\d+)\s*[x×]\s*(\d+)/i);
    if (match) {
      const parsedW = Number(match[1]);
      const parsedH = Number(match[2]);
      if (Number.isFinite(parsedW) && parsedW > 0 && Number.isFinite(parsedH) && parsedH > 0) {
        width = parsedW;
        height = parsedH;
      }
    }
  }
  const scale = Math.min(1, cap / Math.max(width, height));
  const even = (value: number) => Math.max(16, Math.min(cap, Math.round((value * scale) / 2) * 2));
  const outW = even(width);
  const outH = even(height);
  // Guarantee the longest side never exceeds cap after rounding.
  if (outW > cap || outH > cap) {
    return { width: Math.min(cap, outW), height: Math.min(cap, outH) };
  }
  return { width: outW, height: outH };
}

// WebGL readPixels returns bottom-up rows; flips into top-down RGBA order without extra allocations.
export function flipRowsBottomUpToTopDown(
  source: Uint8Array,
  width: number,
  height: number,
  target: Uint8ClampedArray,
): Uint8ClampedArray {
  const rowStride = width * 4;
  for (let row = 0; row < height; row++) {
    const srcStart = (height - 1 - row) * rowStride;
    const dstStart = row * rowStride;
    target.set(source.subarray(srcStart, srcStart + rowStride), dstStart);
  }
  return target;
}

export function setStudioPartVisibility(scene: Scene, kind: MapKind): void {
  scene.traverse((obj) => {
    const part = obj.userData?.studioPart;
    if (part === "body") obj.visible = kind !== "pose";
    else if (part === "pose") obj.visible = kind === "pose";
    else if (part === "floor") obj.visible = false;
  });
}

export interface MapExportBridge {
  renderer: WebGLRenderer;
  scene: Scene;
  camera: PerspectiveCamera;
}

export interface MapExporter {
  exportMap: (bridge: MapExportBridge, kind: MapKind, size: RenderSize) => Promise<Blob>;
  dispose: () => void;
}

function dataUrlToBlob(dataUrl: string): Blob {
  const [header, data] = dataUrl.split(",");
  const mime = header.match(/:(.*?);/)?.[1] || "image/png";
  const binary = atob(data);
  const bytes = new Uint8Array(binary.length);
  for (let i = 0; i < binary.length; i++) bytes[i] = binary.charCodeAt(i);
  return new Blob([bytes], { type: mime });
}

export function createMapExporter(): MapExporter {
  let target: WebGLRenderTarget | null = null;
  let targetW = 0;
  let targetH = 0;
  let pixelBuffer: Uint8Array<ArrayBuffer> | null = null;
  let rowTarget: Uint8ClampedArray<ArrayBuffer> | null = null;
  let canvas: HTMLCanvasElement | null = null;
  let ctx: CanvasRenderingContext2D | null = null;
  let imageData: ImageData | null = null;

  const depthMaterial = new MeshDepthMaterial({ depthPacking: BasicDepthPacking });
  const silhouetteMaterial = new MeshBasicMaterial({ color: new Color(1, 1, 1) });

  const ensureTarget = (width: number, height: number): WebGLRenderTarget => {
    if (!target || targetW !== width || targetH !== height) {
      if (target) target.dispose();
      target = new WebGLRenderTarget(width, height, {
        samples: 4,
        depthBuffer: true,
        stencilBuffer: false,
      });
      target.texture.colorSpace = LinearSRGBColorSpace;
      targetW = width;
      targetH = height;
      pixelBuffer = new Uint8Array(new ArrayBuffer(width * height * 4));
      rowTarget = new Uint8ClampedArray(new ArrayBuffer(width * height * 4));
      imageData = null;
    }
    return target;
  };

  const ensureCanvas = (width: number, height: number): CanvasRenderingContext2D => {
    if (!canvas) canvas = document.createElement("canvas");
    if (canvas.width !== width || canvas.height !== height) {
      canvas.width = width;
      canvas.height = height;
      ctx = null;
      imageData = null;
    }
    if (!ctx) {
      const nextCtx = canvas.getContext("2d");
      if (!nextCtx) throw new Error("2D canvas context unavailable for map export");
      ctx = nextCtx;
    }
    if (!imageData) imageData = ctx.createImageData(width, height);
    return ctx;
  };

  const exportMap = async (bridge: MapExportBridge, kind: MapKind, size: RenderSize): Promise<Blob> => {
    const { renderer, scene, camera } = bridge;
    const rt = ensureTarget(size.width, size.height);
    const ctx2d = ensureCanvas(size.width, size.height);
    const prevTarget = renderer.getRenderTarget();
    const prevBackground = scene.background;
    const prevOverride = scene.overrideMaterial;
    const prevNear = camera.near;
    const prevFar = camera.far;
    const prevAspect = camera.aspect;
    const prevColorSpace = renderer.outputColorSpace;
    const prevAutoClear = renderer.autoClear;
    const prevVisibility = new Map<Object3D, boolean>();
    scene.traverse((obj) => {
      if (obj.userData?.studioPart) prevVisibility.set(obj, obj.visible);
    });

    try {
      setStudioPartVisibility(scene, kind);
      scene.background = new Color(kind === "shaded" ? 0xe6ebf2 : 0x000000);
      scene.overrideMaterial = null;
      if (kind === "silhouette") {
        scene.overrideMaterial = silhouetteMaterial;
      } else if (kind === "depth") {
        // MeshDepthMaterial (BasicDepthPacking) maps 1-fragCoordZ: white = closer, black = farther.
        // Narrow near/far around the view distance to the rig so the mannequin spans the gradient.
        const rigCenter = new Vector3(0, 1.0, 0);
        const forward = new Vector3();
        camera.getWorldDirection(forward);
        const dist = Math.max(0.5, new Vector3().subVectors(rigCenter, camera.position).dot(forward));
        const span = 0.85;
        camera.near = Math.max(0.05, dist - span);
        camera.far = dist + span;
        camera.updateProjectionMatrix();
        scene.overrideMaterial = depthMaterial;
      }
      camera.aspect = size.width / size.height;
      camera.updateProjectionMatrix();
      renderer.outputColorSpace = SRGBColorSpace;
      renderer.autoClear = true;

      renderer.setRenderTarget(rt);
      renderer.clear();
      renderer.render(scene, camera);
      // Switching back triggers MSAA resolve into the target's readable framebuffer.
      renderer.setRenderTarget(prevTarget);

      if (!pixelBuffer || !rowTarget) throw new Error("Pixel buffer unavailable");
      renderer.readRenderTargetPixels(rt, 0, 0, size.width, size.height, pixelBuffer);
      flipRowsBottomUpToTopDown(pixelBuffer, size.width, size.height, rowTarget);
      if (!imageData) imageData = ctx2d.createImageData(size.width, size.height);
      imageData.data.set(rowTarget);
      ctx2d.putImageData(imageData, 0, 0);
      renderer.resetState();

      const blob = await new Promise<Blob>((resolve, reject) => {
        canvas!.toBlob((result) => {
          if (result) resolve(result);
          else {
            try {
              resolve(dataUrlToBlob(canvas!.toDataURL("image/png")));
            } catch (err) {
              reject(err instanceof Error ? err : new Error(String(err)));
            }
          }
        }, "image/png");
      });
      return blob;
    } finally {
      for (const [obj, visible] of prevVisibility) obj.visible = visible;
      scene.background = prevBackground as Color | Texture | null;
      scene.overrideMaterial = prevOverride;
      camera.near = prevNear;
      camera.far = prevFar;
      camera.aspect = prevAspect;
      camera.updateProjectionMatrix();
      renderer.outputColorSpace = prevColorSpace;
      renderer.autoClear = prevAutoClear;
      renderer.setRenderTarget(prevTarget);
    }
  };

  const dispose = () => {
    if (target) {
      target.dispose();
      target = null;
    }
    depthMaterial.dispose();
    silhouetteMaterial.dispose();
    pixelBuffer = null;
    rowTarget = null;
    imageData = null;
    ctx = null;
    if (canvas) {
      canvas.width = 1;
      canvas.height = 1;
    }
    canvas = null;
    targetW = 0;
    targetH = 0;
  };

  return { exportMap, dispose };
}
