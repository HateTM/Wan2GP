import pytest
from test_scene_studio import _client  # sets plugin import path
from wan2gp_studio.scene_studio.adapters import foreign

POSE = {"bones": {"upperarm_l": [1, 2, 3]}}


@pytest.mark.parametrize("record, expected", [
    ({"kind": "fisher-saved-pose", "version": 1, "doc": {"pose": POSE}}, "fisher-v1"),
    ({"kind": "anyangle-pose", "version": 1, "pose": POSE}, "anyangle-v1"),
    ({"schema_version": 2, "characters": [{"poses": [POSE]}]}, "vnccs-v2"),
    ({"schema_version": 3, "characters": [{"poses": [POSE]}]}, "vnccs-v3"),
])
def test_bones(record, expected):
    result = foreign(record)
    assert result["format"] == expected
    assert result["joints"] == {"shoulderL": dict(x=1, y=2, z=3)}
    with pytest.raises(ValueError):
        foreign({**record, "schema_version" if "characters" in record else "version": 99})


def test_vectors():
    record = {"width": 512, "height": 512, "camera": {},
              "people": [{"pelvis": [0, 0, 1], "l_upper": [1, 0, 0]}]}
    assert foreign(record)["joints"]["shoulderL"]["z"] == 90
    with pytest.raises(ValueError):
        foreign({**record, "version": 4})


@pytest.mark.parametrize("count", [18, 25])
def test_openpose(count):
    record = {"version": 1.3, "people": [{"pose_keypoints_2d": [1, 2, .8] * count}]}
    assert foreign(record)["people"] == [[[1, 2, .8]] * 18]
    with pytest.raises(ValueError):
        foreign({**record, "version": 22})
