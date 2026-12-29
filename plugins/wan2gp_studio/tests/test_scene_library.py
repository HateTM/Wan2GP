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
