import json
import struct

import pytest

from aarav.ui import avatar_file
from aarav.ui.avatar_file import AvatarError, from_degrees, times

PLACES = {
    "hips": (None, (0, 1, 0)), "spine": ("hips", (0, 0.1, 0)), "head": ("spine", (0, 0.5, 0)),
    "leftUpperArm": ("spine", (0.2, 0.4, 0)), "leftLowerArm": ("leftUpperArm", (0.25, 0, 0)),
    "rightUpperArm": ("spine", (-0.2, 0.4, 0)), "rightLowerArm": ("rightUpperArm", (-0.25, 0, 0)),
    "leftUpperLeg": ("hips", (0.1, 0, 0)), "leftLowerLeg": ("leftUpperLeg", (0, -0.4, 0)),
    "leftFoot": ("leftLowerLeg", (0, -0.5, 0)), "rightUpperLeg": ("hips", (-0.1, 0, 0)),
    "rightLowerLeg": ("rightUpperLeg", (0, -0.4, 0)), "rightFoot": ("rightLowerLeg", (0, -0.5, 0)),
}  # fmt: skip


def write_vrm(path, version=1, without=(), change=None):
    names = [name for name in PLACES if name not in without]
    nodes = [{"name": f"J_{n}", "translation": PLACES[n][1], "children": []} for n in names]
    for i, name in enumerate(names):
        if PLACES[name][0] in names:
            nodes[names.index(PLACES[name][0])]["children"].append(i)
    nodes.append({"name": "Face", "mesh": 0})
    mesh = {"primitives": [{"extras": {"targetNames": ["Sad", "Open", "Shut"]}}]}
    data = {"nodes": nodes, "meshes": [mesh]}
    if version == 1:
        face = {"aa": {"morphTargetBinds": [{"node": len(names), "index": 1, "weight": 1}]}}
        bones = {name: {"node": i} for i, name in enumerate(names)}
        body = {"humanoid": {"humanBones": bones}, "expressions": {"preset": face}}
        data["extensions"] = {"VRMC_vrm": body}
    elif version == 0:
        groups = [{"presetName": "a", "binds": [{"mesh": 0, "index": 1, "weight": 100}]}]
        bones = [{"bone": name, "node": i} for i, name in enumerate(names)]
        body = {"humanoid": {"humanBones": bones}, "blendShapeMaster": {"blendShapeGroups": groups}}
        data["extensions"] = {"VRM": body}
    if change:
        change(data)
    text = json.dumps(data).encode()
    path.write_bytes(struct.pack("<4sIIII", b"glTF", 2, 20 + len(text), len(text), 0x4E4F534A) + text)
    return path


@pytest.mark.parametrize("version", [0, 1])
def test_both_vrm_versions_give_bones_and_mouth(tmp_path, version):
    avatar = avatar_file.load(write_vrm(tmp_path / "a.vrm", version))
    assert avatar.bones["head"].node == "J_head"
    assert avatar.faces["aa"] == [("Open", 1.0)]
    assert avatar.looks_backwards == (version == 0)
    assert avatar.head_height == pytest.approx(1.6)
    assert (avatar.thigh, avatar.shin) == (pytest.approx(0.4), pytest.approx(0.5))


def test_turns_follow_the_body_even_if_the_bones_are_turned_in_the_file(tmp_path):
    lean, own = from_degrees(30, 0, 0), from_degrees(0, 20, 0)

    def change(data):
        data["nodes"][1]["rotation"] = lean  # spine
        data["nodes"][3]["rotation"] = own  # left upper arm

    avatar = avatar_file.load(write_vrm(tmp_path / "a.vrm", change=change))
    assert avatar.turn("leftUpperArm", 0, 0, 0) == pytest.approx(own)
    in_the_world = times(lean, avatar.turn("leftUpperArm", 0, 0, -70))
    assert in_the_world == pytest.approx(times(from_degrees(0, 0, -70), times(lean, own)))


def test_unusable_files_are_refused_with_a_reason(tmp_path):
    (tmp_path / "x.vrm").write_bytes(b"hello, this is not a 3D file at all")
    (tmp_path / "empty.vrm").write_bytes(b"")
    cases = {
        tmp_path / "x.vrm": "not a VRM",
        tmp_path / "empty.vrm": "damaged",
        write_vrm(tmp_path / "plain.vrm", version=None): "no human body",
        write_vrm(tmp_path / "legless.vrm", without=("leftFoot",)): "leftFoot",
        tmp_path / "missing.vrm": "could not be read",
    }
    for path, reason in cases.items():
        with pytest.raises(AvatarError, match=reason):
            avatar_file.load(path)


def test_a_bad_file_never_replaces_the_good_character(tmp_path):
    good = write_vrm(tmp_path / "good.vrm")
    installed = avatar_file.install(good, tmp_path / "data")
    (tmp_path / "bad.vrm").write_bytes(b"nonsense" * 5)
    with pytest.raises(AvatarError):
        avatar_file.install(tmp_path / "bad.vrm", tmp_path / "data")
    assert installed.read_bytes() == good.read_bytes()
