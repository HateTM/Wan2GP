import io
import json
import zipfile

import pytest
from PIL import Image
from test_scene_studio import _client
from wan2gp_studio.scene_studio.library import Library


def image(fmt="PNG"):
    stream = io.BytesIO()
    Image.new("RGB", (20, 20)).save(stream, fmt)
    return stream.getvalue()


def bundle(items):
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w") as archive:
        for name, payload in items:
            archive.writestr(name, payload)
    return stream.getvalue()


def test_import_api(tmp_path):
    client = _client(tmp_path)
    root = "/cockpit/api/scene-studio/"
    url = root + "pose-libs"
    data = image()
    for _ in range(2):
        inspected = client.post(url + "/import/inspect", files={"file": ("file.png", data)})
        token = inspected.json()["token"]
        result = client.post(url + "/import", json={"token": token}).json()
        assert len(result["poses"]) == result["revision"] == 1
        assert client.post(url + "/import", json={"token": token}).status_code == 400
    key = result["poses"][0]["id"]
    assert client.get(root + "assets/" + key).content == data
    assert client.get(url + "/user/poses/" + key + "/preview").content == data
    assert client.patch(url + "/items/" + key, json={"revision": 1, "favorite": True}).json()["revision"] == 2
    assert client.patch(url + "/items/" + key, json={"revision": 1, "favorite": False}).status_code == 400


@pytest.mark.parametrize("name", ["../a.png", "C:/file.png", "/file.png", "x.exe", "x.svg", "x.zip", "x.json"])
def test_failed_inspect(tmp_path, name):
    lib = Library(tmp_path)
    with pytest.raises(ValueError):
        lib.inspect("bad.zip", bundle([("a.png", image()), (name, image())]))
    assert lib.read()["revision"] == 0
    assert not list(lib.pending.iterdir())


def test_formats_and_integrity(tmp_path):
    lib = Library(tmp_path)
    rig = json.dumps({"version": 1, "joints": {"neck": dict(x=0, y=0, z=0)}})
    batch = lib.inspect("set.zip", bundle([("rig.json", rig), ("b.webp", image("WEBP")), ("depth.jpg", image("JPEG"))]))
    assert len(batch["poses"]) == 3
    rig_row = next(row for row in batch["poses"] if row["format"] == "rig-v1")
    assert rig_row["kind"] == "rig" and rig_row["joints"] == {"neck": {"x": 0, "y": 0, "z": 0}}
    (lib.pending / batch["token"] / batch["poses"][-1]["assetId"]).write_bytes(b"corrupt")
    with pytest.raises(ValueError):
        lib.commit(batch["token"])
    assert not lib.manifest.exists()


def test_gallery_thumbnails_are_not_poses(tmp_path):
    result = Library(tmp_path).inspect("poses.zip", bundle([
        ("img/01.png", image()), ("thumbs/01.jpg", image("JPEG")), ("preview/01.webp", image("WEBP"))
    ]))
    assert [row["format"] for row in result["poses"]] == ["pose-gallery-img"]


def test_photo_guard_and_missing_weights(tmp_path, monkeypatch):
    from shared.utils import files_locator
    monkeypatch.setattr(files_locator, "locate_file", lambda *args, **kwargs: None)
    client = _client(tmp_path)
    url = "/cockpit/api/scene-studio/photo-to-pose"
    assert client.post(url, files={"file": ("bad.png", b"bad")}).status_code == 400
    assert client.post(url, files={"file": ("photo.png", image())}).status_code == 503


def test_photo_rejects_busy_wangp_queue(tmp_path):
    class Session:
        def list_queue(self):
            return {"total_count": 1}

    client = _client(tmp_path, configure=lambda plugin: setattr(plugin, "_get_session", lambda: Session()))
    url = "/cockpit/api/scene-studio/photo-to-pose"
    response = client.post(url, files={"file": ("photo.png", image())})
    assert response.status_code == 409 and "busy" in response.json()["detail"].lower()


def test_photo_rejects_concurrent_inference(tmp_path):
    from wan2gp_studio.scene_studio import photo
    assert photo._INFERENCE.acquire(blocking=False)
    try:
        client = _client(tmp_path)
        response = client.post("/cockpit/api/scene-studio/photo-to-pose",
                               files={"file": ("photo.png", image())})
        assert response.status_code == 409
    finally:
        photo._INFERENCE.release()


def _pack(items, extra_entries=()):
    entries = [("resources/poses/poses.json", json.dumps({"version": 1, "poses": items}).encode())]
    entries.extend(extra_entries)
    return bundle(entries)


def _pack_item():
    return {
        "id": "kneel-01",
        "name": "Kneeling",
        "zh": "跪",
        "aliases": ["on knees"],
        "triggers": ["kneel"],
        "category": "floor",
        "people": ["female"],
        "acts": ["oral", "pose"],
        "stages": ["tease", "bj"],
        "variants": ["kneel-front"],
        "pitfalls": ["avoid twisted legs"],
        "danbooru": ["kneeling"],
        "camera_en": "low angle",
        "orientation": "front",
        "geometry_en": "Both knees on the floor",
        "brief_en": "Hands on thighs",
        "control": {"pose": "control/kneel-pose.png", "depth": "control/kneel-depth.jpg"},
    }


def test_paintdeck_pack_import_metadata_and_assets(tmp_path):
    item = _pack_item()
    raw = _pack([item], [
        ("resources/poses/control/kneel-pose.png", image()),
        ("resources/poses/control/kneel-depth.jpg", image("JPEG")),
    ])
    lib = Library(tmp_path)
    inspected = lib.inspect("pack.zip", raw)
    assert len(inspected["poses"]) == 1
    row = inspected["poses"][0]
    assert row["format"] == "paintdeck-pack"
    assert row["name"] == "Kneeling"
    assert set(row["maps"]) == {"pose", "depth"}
    assert row["preview"] == row["maps"]["pose"]
    assert row["aliases"] == ["on knees", "kneel"]
    assert row["category"] == "floor"
    assert row["people"] == ["female"]
    assert row["acts"] == ["oral", "pose"]
    assert row["stages"] == ["tease", "bj"]
    assert row["variants"] == ["kneel-front"]
    assert row["pitfalls"] == ["avoid twisted legs"]
    assert row["danbooru"] == ["kneeling"]
    assert "low angle" in row["camera"] and "front" in row["camera"]
    assert row["promptHint"] == "Both knees on the floor Hands on thighs"
    assert row["provenance"]["licenseDeclared"] == "GPL-3.0"
    assert row["provenance"]["userProvided"] is True
    assert row["provenance"]["redistribution"] == "unknown"
    assert row["provenance"]["format"] == "paintdeck-pack"
    committed = lib.commit(inspected["token"])
    assert committed["revision"] == 1
    assert len(committed["poses"]) == 1
    pose_key = row["maps"]["pose"]
    depth_key = row["maps"]["depth"]
    assert (lib.blobs / pose_key).is_file() and (lib.blobs / depth_key).is_file()
    assert lib.export()
    again = lib.inspect("pack.zip", raw)
    assert len(again["poses"]) == 1
    assert lib.commit(again["token"])["revision"] == 1


def test_paintdeck_pack_routes_serve_all_maps(tmp_path):
    item = _pack_item()
    raw = _pack([item], [
        ("resources/poses/control/kneel-pose.png", image()),
        ("resources/poses/control/kneel-depth.jpg", image("JPEG")),
    ])
    client = _client(tmp_path)
    root = "/cockpit/api/scene-studio/"
    inspected = client.post(root + "pose-libs/import/inspect", files={"file": ("pack.zip", raw)})
    assert inspected.status_code == 200, inspected.text
    token = inspected.json()["token"]
    row = client.post(root + "pose-libs/import", json={"token": token}).json()["poses"][0]
    for kind in ("pose", "depth"):
        response = client.get(root + "pose-libs/user/poses/" + row["id"] + "/map/" + kind)
        assert response.status_code == 200
        assert response.headers["x-content-type-options"] == "nosniff"
    preview = client.get(root + "pose-libs/user/poses/" + row["id"] + "/preview")
    assert preview.status_code == 200
    asset = client.get(root + "assets/" + row["maps"]["depth"])
    assert asset.status_code == 200


def test_paintdeck_pack_rejects_unknown_version_and_format(tmp_path):
    lib = Library(tmp_path)
    control = [("resources/poses/control/p.png", image())]
    with pytest.raises(ValueError) as exc:
        lib.inspect("pack.zip", bundle([("resources/poses/poses.json",
            json.dumps({"version": 3, "poses": [_pack_item()]}).encode()), *control]))
    assert "Unsupported pose pack version" in str(exc.value)
    with pytest.raises(ValueError) as exc:
        lib.inspect("pack.zip", bundle([("resources/poses/poses.json",
            json.dumps({"version": 1, "poses": "bad"}).encode()), *control]))
    assert "Unsupported pose pack format" in str(exc.value)
    with pytest.raises(ValueError) as exc:
        lib.inspect("pack.zip", bundle([("resources/poses/poses.json",
            json.dumps({"version": 1, "poses": [{"name": "x", "control": {"pose": "../x.png"}}]}).encode()), *control]))
    assert "Unsupported pose pack format" in str(exc.value)


def test_paintdeck_pack_entry_limits(tmp_path):
    lib = Library(tmp_path)
    item = _pack_item()
    control = [("resources/poses/control/kneel-pose.png", image()),
               ("resources/poses/control/kneel-depth.jpg", image("JPEG"))]
    extra = [("resources/poses/extra/%03d.png" % i, image()) for i in range(130)]
    raw = _pack([item], control + extra)
    assert len(Library(tmp_path).inspect("pack.zip", raw)["poses"]) == 1
    too_many = [("resources/poses/extra/%03d.png" % i, image()) for i in range(512)]
    with pytest.raises(ValueError) as exc:
        lib.inspect("pack.zip", _pack([item], control + too_many))
    assert "Archive entry limit" in str(exc.value)
    generic = bundle([("f/%03d.png" % i, image()) for i in range(129)])
    with pytest.raises(ValueError) as exc:
        lib.inspect("generic.zip", generic)
    assert "Archive entry limit" in str(exc.value)


def test_metadata_patch_limits_and_export_integrity(tmp_path):
    lib = Library(tmp_path / "workspaces" / "studio")
    batch = lib.inspect("pack.zip", _pack([_pack_item()], [
        ("resources/poses/control/kneel-pose.png", image()),
        ("resources/poses/control/kneel-depth.jpg", image("JPEG")),
    ]))
    row = lib.commit(batch["token"])["poses"][0]
    revision = 1
    with pytest.raises(ValueError):
        lib.patch(row["id"], {"revision": revision, "aliases": ["x"] * 33})
    with pytest.raises(ValueError):
        lib.patch(row["id"], {"revision": revision, "promptHint": "x" * 1001})
    with pytest.raises(ValueError) as exc:
        lib.patch(row["id"], {"revision": revision, "unknownField": "x"})
    assert "Invalid pose library data" in str(exc.value)
    patched = lib.patch(row["id"], {
        "revision": revision,
        "aliases": ["knees", "floor"],
        "category": "studio",
        "camera": "eye level",
        "promptHint": "Short hint",
        "acts": ["pose"],
        "stages": ["bj"],
    })
    assert patched["revision"] == 2
    updated = patched["poses"][0]
    assert updated["aliases"] == ["knees", "floor"]
    assert updated["category"] == "studio"
    assert "promptHint" in updated and updated["promptHint"] == "Short hint"
    data = lib.export()
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        names = set(archive.namelist())
        assert "manifest.json" in names
        assert json.loads(archive.read("manifest.json"))["revision"] == 2
        for key in (row["maps"]["pose"], row["maps"]["depth"]):
            assert "blobs/sha256/" + key in names
            assert archive.read("blobs/sha256/" + key) == (lib.blobs / key).read_bytes()
    (lib.blobs / row["maps"]["pose"]).write_bytes(b"corrupt")
    with pytest.raises(ValueError) as exc:
        lib.export()
    assert "Asset integrity error" in str(exc.value)
    client = _client(tmp_path)
    response = client.get("/cockpit/api/scene-studio/pose-libs/export")
    assert response.status_code == 400
