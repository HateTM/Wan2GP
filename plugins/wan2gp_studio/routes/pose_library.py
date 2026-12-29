from fastapi import APIRouter, HTTPException, UploadFile
from fastapi.responses import FileResponse

from ..scene_studio.library import Library, TOTAL, digest


def register_pose_library(app, rt):
    router = APIRouter(prefix="/api/scene-studio")

    def library():
        return Library(rt.history.state_dir())

    def checked(fn, *args):
        try:
            return fn(*args)
        except Exception as exc:
            reason = str(exc)
            if reason not in {"Unsupported pose format or version", "Unsupported rig version",
                              "Archive entry limit", "Unsupported file type", "Pending import limit",
                              "Expired import or changed revision", "Changed revision", "Unknown import"}:
                reason = "Invalid pose library data"
            raise HTTPException(400, reason) from exc

    @router.get("/pose-libs")
    @router.post("/pose-libs/reload")
    def listing():
        return checked(library().read)

    @router.post("/pose-libs/import/inspect")
    def inspect(file: UploadFile):
        if file.size and file.size > TOTAL:
            raise HTTPException(413, "Archive size limit")
        return checked(library().inspect, file.filename or "", file.file.read(TOTAL + 1))

    @router.post("/pose-libs/import")
    def commit(data: dict):
        return checked(library().commit, data.get("token"))

    @router.patch("/pose-libs/items/{key}")
    def patch(key: str, data: dict):
        return checked(library().patch, key, data)

    @router.get("/assets/{key}")
    def asset(key: str):
        lib = library()
        row = next((p for p in lib.read()["poses"] if p["assetId"] == key), None)
        if not row or len(key) != 64 or not all(c in "0123456789abcdef" for c in key):
            raise HTTPException(404)
        path = lib.blobs / key
        if not path.is_file() or digest(path.read_bytes()) != key:
            raise HTTPException(409, "Asset integrity error")
        return FileResponse(path, media_type=row["mime"], headers={"X-Content-Type-Options": "nosniff"})

    @router.get("/pose-libs/{lib_id}/poses/{pose_id}/preview")
    @router.get("/pose-libs/{lib_id}/poses/{pose_id}/map/{kind}")
    def preview(lib_id: str, pose_id: str, kind: str = ""):
        row = next((p for p in library().read()["poses"] if p["id"] == pose_id), None)
        if lib_id != "user" or not row:
            raise HTTPException(404)
        key = row.get("maps", {}).get(kind) if kind else row.get("preview")
        if not key:
            raise HTTPException(404)
        return asset(key)

    @router.post("/photo-to-pose")
    def photo(file: UploadFile):
        from ..scene_studio.library import FILE
        from ..scene_studio.photo import photo_points
        try:
            return photo_points(rt, file.filename or "", file.file.read(FILE + 1))
        except FileNotFoundError as exc:
            raise HTTPException(503, "Install DWPose weights locally in WanGP") from exc
        except RuntimeError as exc:
            raise HTTPException(409, "DWPose busy or CUDA unavailable") from exc
        except Exception as exc:
            raise HTTPException(400, "Unable to process photo") from exc

    app.include_router(router)
