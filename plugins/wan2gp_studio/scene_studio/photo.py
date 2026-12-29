"""Optional local DWPose inference using the host's shared model manager."""
import io
import threading
from PIL import Image, ImageOps

from .library import inspect_entry, require

_INFERENCE = threading.Lock()


def photo_points(rt, filename, data):
    require(filename.lower().endswith((".png", ".jpg", ".jpeg", ".webp")))
    inspect_entry(filename, data)
    if not _INFERENCE.acquire(blocking=False):
        raise RuntimeError("Busy")
    try:
        with rt.jobs_lock:
            if any(j.snapshot()["status"] not in {"completed", "failed", "cancelled"}
                   for j in rt.jobs.values()):
                raise RuntimeError("Busy")
        session = None
        try:
            getter = getattr(getattr(rt, "plugin", None), "_get_session", None)
            if callable(getter):
                session = getter()
        except Exception:
            session = None
        list_queue = getattr(session, "list_queue", None)
        if callable(list_queue):
            try:
                queue = list_queue()
            except Exception:
                queue = None
            if isinstance(queue, dict) and int(queue.get("total_count", 0) or 0) > 0:
                raise RuntimeError("Busy")
        from shared.utils import files_locator
        from preprocessing.dwpose.assets import DETECTOR_FILE, ESTIMATOR_FILE
        for name in (DETECTOR_FILE, ESTIMATOR_FILE):
            if not files_locator.locate_file("pose/" + name, error_if_none=False):
                raise FileNotFoundError(name)
        import numpy as np
        import torch
        from preprocessing.dwpose.wholebody import Wholebody, resize_image
        with Image.open(io.BytesIO(data)) as original:
            image = ImageOps.exif_transpose(original).convert("RGB")
            require(max(image.size) <= min(image.size) * 4)
            frame = resize_image(np.asarray(image)[:, :, ::-1].copy(), 512)
        with torch.inference_mode():
            points, scores, _ = Wholebody()(frame)
        actors = []
        for body, confidence in zip(points[:8], scores[:8]):
            keypoints = np.column_stack((body[:18], confidence[:18].clip(0, 1)))
            if np.isfinite(keypoints).all() and len(keypoints) == 18:
                actors.append(keypoints.tolist())
        return {"people": actors}
    finally:
        _INFERENCE.release()
