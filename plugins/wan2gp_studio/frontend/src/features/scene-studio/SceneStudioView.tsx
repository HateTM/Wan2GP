import { useCallback, useRef } from "react";
import { useQuery } from "@tanstack/react-query";
import { listModels } from "../../api/models";
import type { ModelMetadataRecord } from "../../api/types";
import { jobsStore } from "../queue/jobsManager";
import { generateUiStore, useGenerateUiStore } from "../generate/generateUiStore";
import { normalizeScenePrompt, pickH3Ref2vaModel } from "./handoff";
import "./scene-studio.css";

function readFramePrompt(frame: HTMLIFrameElement | null): string {
  const field = frame?.contentDocument?.getElementById("out") as HTMLTextAreaElement | null;
  return normalizeScenePrompt(field?.value ?? "");
}

export function SceneStudioView() {
  const iframeRef = useRef<HTMLIFrameElement>(null);
  const modelsQuery = useQuery({
    queryKey: ["models", "list", "availability"],
    queryFn: () => listModels({ limit: 500, availability: true }),
    staleTime: 30_000,
    gcTime: 60_000,
  });
  const models: ModelMetadataRecord[] = Array.isArray(modelsQuery.data) ? modelsQuery.data : [];
  const selectedModel = useGenerateUiStore((s) => s.selectedModel);
  const targetModel = pickH3Ref2vaModel(models, selectedModel);

  const sendToGenerate = useCallback(() => {
    const prompt = readFramePrompt(iframeRef.current);
    if (!prompt) {
      jobsStore.getState().pushToast("error", "Generate a scene in Scene Studio first.");
      return;
    }
    const store = generateUiStore.getState();
    const targetType = targetModel ? String(targetModel.model_type || "") : "";
    if (targetType && targetType !== selectedModel) store.setSelectedModel(targetType);
    store.queuePrompt(prompt);
    window.location.hash = "#/generate";
    jobsStore.getState().pushToast(
      "success",
      targetModel
        ? `Scene sent to Generate · ${targetModel.name || targetType}`
        : "Scene prompt sent to Generate",
    );
  }, [selectedModel, targetModel]);

  return (
    <div className="scene-studio-view" data-testid="scene-studio-view">
      <div className="gen-page-head">
        <div>
          <h2>Scene Studio</h2>
          <p className="muted">
            H3 Ref2Vid storyboard and prompt builder (18+) · runs locally, saved prompts stay in this browser.
          </p>
        </div>
        <div className="scene-studio-actions">
          <span className="muted scene-studio-target" data-testid="scene-studio-target">
            {targetModel
              ? `Target: ${String(targetModel.name || targetModel.model_type || "H3 Ref2VA")}`
              : "No local H3 Ref2VA model found · prompt will go to the selected model"}
          </span>
          <button type="button" className="btn btn-primary" data-testid="scene-studio-send" onClick={sendToGenerate}>
            Send to Generate
          </button>
        </div>
      </div>
      <div className="scene-studio-frame-wrap">
        <iframe
          ref={iframeRef}
          className="scene-studio-frame"
          data-testid="scene-studio-frame"
          src="./scene-studio.html"
          title="H3 Scene Studio"
        />
      </div>
    </div>
  );
}
