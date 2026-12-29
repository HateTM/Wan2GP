"""Local Pose Library. Only generated identifiers ever become filenames."""
import hashlib
import io
import json
import math
import os
from pathlib import Path, PurePosixPath
import re
import secrets
import shutil
import stat
import threading
import time
import zipfile

from PIL import Image

LOCK = threading.RLock()
FILE = 16 << 20
TOTAL = 64 << 20
TTL = 1800


def require(ok, message="Invalid pose data"):
    if not ok:
        raise ValueError(message)


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix("." + secrets.token_hex(12))
    try:
        with temp.open("xb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temp, path)
    finally:
        temp.unlink(missing_ok=True)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def unpack(name, raw):
    require(raw and len(raw) <= TOTAL, "Upload size limit")
    if not name.lower().endswith(".zip"):
        yield name, raw
        return
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        require(0 < len(archive.filelist) <= 128, "Archive entry limit")
        total = 0
        seen = set()
        for info in archive.infolist():
            name = info.orig_filename
            require(not stat.S_ISLNK(info.external_attr >> 16) and not info.flag_bits & 1)
            require(not name.startswith("/") and not re.search(r"[:\\\x00]", name)
                    and ".." not in name.split("/") and name.count("/") <= 8)
            require(name.casefold() not in seen, "Duplicate filename")
            seen.add(name.casefold())
            if info.is_dir():
                continue
            total += info.file_size
            require(total <= TOTAL and info.file_size <= FILE and
                    info.compress_type in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED))
            with archive.open(info) as stream:
                data = stream.read(FILE + 1)
            require(len(data) == info.file_size)
            yield name, data


def parse_json(raw):
    require(len(raw) <= 1 << 20)
    value = json.loads(raw.decode("utf-8-sig"))
    def check(obj, depth):
        require(depth <= 12, "JSON nesting limit")
        if isinstance(obj, (dict, list)):
            require(len(obj) <= 512)
            for child in obj.values() if isinstance(obj, dict) else obj:
                check(child, depth + 1)
        elif isinstance(obj, float):
            require(math.isfinite(obj))
    check(value, 0)
    if isinstance(value, list) and len(value) == 1:
        value = value[0]
    require(isinstance(value, dict))
    return value


def parse_pose(obj):
    if "joints" not in obj:
        from .adapters import foreign
        return foreign(obj)
    require(obj.get("version") == 1 and isinstance(obj.get("joints"), dict), "Unsupported rig version")
    joints = obj["joints"]
    require(0 < len(joints) <= 128)
    for name, vec in joints.items():
        require(re.fullmatch(r"[a-zA-Z][a-zA-Z0-9_]{0,63}", name) and isinstance(vec, dict))
        require(set(vec) == set("xyz") and all(type(v) in (float, int) and abs(v) <= 360 for v in vec.values()))
    return {"kind": "rig", "joints": joints}


def inspect_entry(name, data):
    require(0 < len(data) <= FILE and len(name) <= 256)
    path = PurePosixPath(name)
    ext = path.suffix.lower()
    if ext == ".json":
        return parse_pose(parse_json(data)), "application/json"
    fmt = {".png": "PNG", ".jpg": "JPEG", ".jpeg": "JPEG", ".webp": "WEBP"}.get(ext)
    require(fmt, "Unsupported file type")
    with Image.open(io.BytesIO(data), formats=[fmt]) as im:
        require(im.format == fmt and im.width * im.height <= 16777216 and not getattr(im, "is_animated", False))
        im.load()
    return {"kind": "control-map"}, Image.MIME[fmt]


class Library:
    def __init__(self, state):
        self.home = Path(state) / "pose_libs"
        self.manifest = self.home / "user/manifests/library.json"
        self.blobs = self.home / "user/blobs/sha256"
        self.pending = self.home / "quarantine"

    def read(self):
        if not self.manifest.exists():
            return {"version": 1, "id": "user", "name": "User Library", "revision": 0, "poses": []}
        data = json.loads(self.manifest.read_bytes())
        require(data["version"] == 1 and isinstance(data["poses"], list))
        return data

    def save(self, data):
        data["revision"] += 1
        write(self.manifest, json.dumps(data, ensure_ascii=False).encode())
        return data

    def inspect(self, name, raw):
        token = secrets.token_hex(24)
        folder = self.pending / token
        now = int(time.time())
        with LOCK:
            pending = list(self.pending.glob("*"))
            for old in pending:
                if re.fullmatch("[a-f0-9]{48}", old.name) and old.stat().st_mtime < now - TTL:
                    shutil.rmtree(old)
            require(len(list(self.pending.glob("*"))) < 8, "Pending import limit")
            folder.mkdir(parents=True)
        try:
            rows = {}
            entries = list(unpack(name, raw))
            gallery = {PurePosixPath(n).stem for n, _ in entries if "img" in PurePosixPath(n).parts[:-1]}
            for filename, payload in entries:
                info, mime = inspect_entry(filename, payload)
                source = PurePosixPath(filename)
                if source.stem in gallery and mime.startswith("image/"):
                    if {"thumbs", "preview"}.intersection(source.parts[:-1]):
                        continue
                    if "img" in source.parts[:-1]:
                        info["format"] = "pose-gallery-img"
                key = digest(payload)
                title = PurePosixPath(filename).stem[:100]
                row = dict(info, id=key, name=title, assetId=key, mime=mime, tags=[], favorite=False,
                           provenance=dict(source="user-import", sha256=key, importedAt=now,
                                           licenseDeclared="NOASSERTION", licenseConcluded="NOASSERTION",
                                           assetLicense="NOASSERTION", redistribution="unknown", userProvided=True))
                if mime.startswith("image/"):
                    kind = "depth" if "depth" in title.lower() else "pose"
                    row.update(preview=key, maps={kind: key})
                row["provenance"]["format"] = info.get("format", "image" if mime.startswith("image/") else "rig-v1")
                rows[key] = row
                write(folder / key, payload)
            require(rows, "Empty library")
            batch = {"token": token, "revision": self.read()["revision"], "poses": list(rows.values()), "expires": now + TTL}
            write(folder / "batch.json", json.dumps(batch).encode())
            return batch
        except Exception:
            shutil.rmtree(folder, ignore_errors=True)
            raise

    def commit(self, token):
        require(isinstance(token, str) and re.fullmatch("[a-f0-9]{48}", token))
        with LOCK:
            folder = self.pending / token
            require((folder / "batch.json").is_file(), "Unknown import")
            batch = json.loads((folder / "batch.json").read_bytes())
            current = self.read()
            require(batch["expires"] > time.time() and batch["revision"] == current["revision"],
                    "Expired import or changed revision")
            existing = {p["id"] for p in current["poses"]}
            for row in batch["poses"]:
                key = row["assetId"]
                require(re.fullmatch("[a-f0-9]{64}", key))
                payload = (folder / key).read_bytes()
                require(digest(payload) == key)
                dest = self.blobs / key
                if not dest.exists() or digest(dest.read_bytes()) != key:
                    write(dest, payload)
                if key not in existing:
                    current["poses"].append(row)
            require(len(current["poses"]) <= 4096)
            if len(current["poses"]) != len(existing):
                self.save(current)
            shutil.rmtree(folder, ignore_errors=True)
            return current

    def patch(self, key, data):
        with LOCK:
            current = self.read()
            require(data.get("revision") == current["revision"], "Changed revision")
            row = next((p for p in current["poses"] if p["id"] == key), None)
            require(row, "Unknown item")
            for field in ("name", "favorite", "tags", "hidden"):
                if field in data:
                    value = data[field]
                    if field == "name":
                        require(isinstance(value, str) and 0 < len(value) <= 100)
                    elif field == "tags":
                        require(isinstance(value, list) and len(value) <= 32 and
                                all(isinstance(t, str) and len(t) <= 64 for t in value))
                    else:
                        require(isinstance(value, bool))
                    row[field] = value
            return self.save(current)
