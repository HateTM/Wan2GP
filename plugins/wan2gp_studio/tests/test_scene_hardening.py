import socket
import zipfile
from concurrent.futures import ThreadPoolExecutor

import pytest
from test_scene_library import Library, bundle, image
from test_scene_studio import _client


def test_concurrent_revision_and_no_network(tmp_path, monkeypatch):
    def offline(*args, **kwargs):
        pytest.fail("Unexpected network access")
    monkeypatch.setattr(socket.socket, "connect", offline)
    lib = Library(tmp_path)
    batches = [lib.inspect("a.png", image()), lib.inspect("b.jpg", image("JPEG"))]
    def run(batch):
        try:
            return lib.commit(batch["token"])["revision"]
        except ValueError:
            return 0
    with ThreadPoolExecutor(2) as pool:
        assert sorted(pool.map(run, batches)) == [0, 1]
    assert len(lib.read()["poses"]) == 1


def test_asset_membership(tmp_path):
    client = _client(tmp_path)
    base = "/cockpit/api/scene-studio/"
    data = client.post(base + "pose-libs/import/inspect", files={"file": ("sample.png", image())}).json()
    key = data["poses"][0]["assetId"]
    assert client.get(base + "assets/" + key).status_code == 404
    assert client.get(base + "assets/" + "a" * 64).status_code == 404


@pytest.mark.parametrize("filename", ["C:evil.png", "//server/share/a.png", "a\\b.png", "../a.png", "a/../b.png"])
def test_windows_names(tmp_path, filename):
    raw = bundle([(filename, image())])
    # Windows ZipInfo normalizes backslashes on write. Preserve the malformed bytes on disk.
    if "\\" in filename:
        raw = raw.replace(b"a/b.png", b"a\\b.png")
    with pytest.raises(ValueError):
        Library(tmp_path).inspect("a.zip", raw)


def test_archive_limits_and_headers(tmp_path):
    lib = Library(tmp_path)
    for name, raw in [("bad.json", b"["*48+b"0"+b"]"*48), ("bad.png", b"\x89PNG\r\n\x1a\n"),
                      ("bad.zip", b"PK\x03\x04"), ("bad.jpg", image()),
                      ("many.zip", bundle([(str(i)+".png", b"x") for i in range(129)]))]:
        with pytest.raises((ValueError, OSError, zipfile.BadZipFile)):
            lib.inspect(name, raw)
    assert not lib.manifest.exists()


def test_malformed_corpus(tmp_path):
    hypothesis = pytest.importorskip("hypothesis")
    from hypothesis import strategies as st

    @hypothesis.settings(max_examples=80, deadline=None, database=None)
    @hypothesis.given(st.sampled_from([".png", ".jpg", ".zip", ".json", ".webp"]), st.binary(max_size=200))
    def probe(ext, raw):
        lib = Library(tmp_path)
        with pytest.raises((ValueError, OSError, zipfile.BadZipFile)):
            lib.inspect("input" + ext, raw)
        assert not lib.manifest.exists()
    probe()
