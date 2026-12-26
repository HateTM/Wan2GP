import { lazy, type ComponentProps } from "react";
import { useQuery } from "@tanstack/react-query";
import { getModelDetail } from "../../api/models";
import { jobsStore } from "../queue/jobsManager";

export const PoseCameraModal = lazy(() =>
  import("../pose-camera/PoseCameraModal").then((module) => ({ default: module.PoseCameraModal })),
);

export function PoseForNode({
  modelType,
  knownDetail,
  nodeParams,
  fallbackResolution,
  onApplyNodeParams,
  onClose,
}: {
  modelType: string;
  knownDetail?: ComponentProps<typeof PoseCameraModal>["detail"];
  nodeParams: Record<string, unknown>;
  fallbackResolution: string;
  onApplyNodeParams: NonNullable<React.ComponentProps<typeof PoseCameraModal>["onApplyNodeParams"]>;
  onClose: () => void;
}) {
  const query = useQuery({
    queryKey: ["models", "detail", modelType],
    queryFn: () => getModelDetail(modelType),
    initialData: knownDetail,
    staleTime: 60_000,
  });
  if (!query.data) {
    return <div className="pose-modal-backdrop"><div className="card pose-loading">Loading model…</div></div>;
  }
  return (
    <PoseCameraModal
      modelType={modelType}
      detail={query.data}
      settings={nodeParams}
      resolution={String(nodeParams.resolution || fallbackResolution)}
      mode="nodeParams"
      onApplyNodeParams={onApplyNodeParams}
      onClose={onClose}
      onToast={(message, isError) => jobsStore.getState().pushToast(isError ? "error" : "info", message)}
    />
  );
}
