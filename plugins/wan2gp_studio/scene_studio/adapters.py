"""Read-only format adapters. No third-party runtime or external asset resolution."""
import math


def check(ok):
    if not ok:
        raise ValueError("Unsupported pose format or version")


def vector(v):
    check(isinstance(v, list) and len(v) == 3 and
          all(type(n) in (float, int) and abs(n) <= 100000 for n in v))
    return v


def rig(format_id, poses):
    check(0 < len(poses) <= 8 and all(poses))
    return {"kind": "rig", "format": format_id, "joints": poses[0],
            "actors": poses, "approximate": True}


def rotations(pose):
    check(isinstance(pose, dict) and isinstance(pose.get("bones"), dict))
    names = {"pelvis": "hips", "spine_03": "chest", "neck_01": "neck", "head": "head"}
    for side in "LR":
        for src, dst in (("upperarm", "shoulder"), ("lowerarm", "elbow"), ("thigh", "hip"),
                         ("calf", "knee"), ("hand", "wrist"), ("foot", "ankle")):
            names[src + "_" + side.lower()] = dst + side
    out = {}
    for key, values in pose["bones"].items():
        vector(values)
        check(all(abs(n) <= 360 for n in values))
        if key in names or key in names.values():
            out[names.get(key, key)] = dict(zip("xyz", values))
    return out


def paint_actor(person):
    check(isinstance(person, dict))
    vector(person.get("pelvis"))
    out = {}
    for side in "lr":
        for key, target in (("upper", "shoulder"), ("fore", "elbow"), ("thigh", "hip"), ("shin", "knee")):
            v = person.get(side + "_" + key)
            if v is not None:
                x, y, z = vector(v)
                out[target + side.upper()] = dict(x=math.degrees(math.atan2(y, -z)),
                                                  y=0, z=math.degrees(math.atan2(x, -z)))
    return out


def foreign(data):
    kind = data.get("kind")
    version = data.get("version")
    if kind == "fisher-saved-pose":
        doc = data.get("doc")
        check(version == 1 and isinstance(doc, dict))
        people = doc.get("people", [doc])
        check(isinstance(people, list) and all(isinstance(p, dict) for p in people))
        return rig("fisher-v1", [rotations(p.get("pose")) for p in people])
    if kind == "anyangle-pose":
        check(version == 1)
        return rig("anyangle-v1", [rotations(data.get("pose"))])
    if "schema_version" in data:
        actors = data.get("characters")
        tab = data.get("activeTab", 0)
        check(data["schema_version"] in (2, 3) and isinstance(actors, list) and type(tab) is int)
        poses = []
        for actor in actors:
            check(isinstance(actor, dict) and isinstance(actor.get("poses"), list) and 0 <= tab < len(actor["poses"]))
            poses.append(rotations(actor["poses"][tab]))
        return rig("vnccs-v" + str(data["schema_version"]), poses)
    people = data.get("people")
    check(kind is None and isinstance(people, list) and 0 < len(people) <= 8)
    if "camera" in data and "width" in data and "height" in data:
        check(version is None and isinstance(data["camera"], dict))
        return rig("paintdeck-pose3d", [paint_actor(person) for person in people])
    check(version in (None, 1, 1.0, 1.1, 1.2, 1.3))
    actors = []
    for person in people:
        check(isinstance(person, dict))
        flat = person.get("pose_keypoints_2d")
        check(isinstance(flat, list) and len(flat) in (54, 75))
        points = [vector(flat[i:i+3]) for i in range(0, len(flat), 3)]
        check(all(0 <= p[2] <= 1 for p in points))
        if len(points) == 25:
            points = points[:8] + points[9:19]
        actors.append(points)
    return {"kind": "keypoints", "format": "openpose", "people": actors}
