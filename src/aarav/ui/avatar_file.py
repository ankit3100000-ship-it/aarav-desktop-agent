"""Reads the owner's VRM character: which node is which bone, and which face shapes exist.

A VRM file is an ordinary GLB (3D) file with extra information about the human body.
"""

import json
import math
import struct
from dataclasses import dataclass
from pathlib import Path

Quaternion = tuple[float, float, float, float]  # x, y, z, w
FILE_NAME = "character.glb"  # Qt reads the same data only under this ending
MAX_BYTES = 200_000_000
NEEDED = {
    "hips", "spine", "head", "leftUpperArm", "leftLowerArm", "rightUpperArm", "rightLowerArm",
    "leftUpperLeg", "leftLowerLeg", "leftFoot", "rightUpperLeg", "rightLowerLeg", "rightFoot",
}  # fmt: skip
FACES = {"aa": "a", "blink": "blink", "happy": "joy"}  # name in VRM 1.0 -> name in VRM 0


class AvatarError(Exception):
    """The file cannot be used. The message is safe to show."""


@dataclass
class Bone:
    node: str
    rest: Quaternion  # its own turn in the file
    parent_world: Quaternion  # how its parent is turned in the file


@dataclass
class Avatar:
    bones: dict[str, Bone]
    faces: dict[str, list[tuple[str, float]]]  # "aa" -> face shapes and how strong
    looks_backwards: bool  # VRM 0 characters look the other way
    hips: tuple[float, float, float]  # position of the hips inside their parent
    hips_height: float
    head_height: float
    thigh: float
    shin: float

    def turn(self, bone: str, x: float, y: float, z: float) -> Quaternion:
        """The turn to give a node, from degrees around the body's own right, up and front."""
        if self.looks_backwards:
            x, z = -x, -z
        wanted = from_degrees(x, y, z)
        parent = self.bones[bone].parent_world
        return times(times(times(_opposite(parent), wanted), parent), self.bones[bone].rest)


def from_degrees(x: float, y: float, z: float) -> Quaternion:
    """Turn around z first, then x, then y."""
    a, b, c = (math.radians(v) / 2 for v in (x, y, z))
    around_x = (math.sin(a), 0.0, 0.0, math.cos(a))
    around_y = (0.0, math.sin(b), 0.0, math.cos(b))
    around_z = (0.0, 0.0, math.sin(c), math.cos(c))
    return times(around_y, times(around_x, around_z))


def times(p: Quaternion, q: Quaternion) -> Quaternion:
    px, py, pz, pw = p
    qx, qy, qz, qw = q
    return (
        pw * qx + px * qw + py * qz - pz * qy,
        pw * qy - px * qz + py * qw + pz * qx,
        pw * qz + px * qy - py * qx + pz * qw,
        pw * qw - px * qx - py * qy - pz * qz,
    )


def _opposite(q: Quaternion) -> Quaternion:
    return (-q[0], -q[1], -q[2], q[3])


def _rotate(q: Quaternion, point: tuple) -> tuple[float, float, float]:
    x, y, z, _ = times(times(q, (*point, 0.0)), _opposite(q))
    return x, y, z


def install(source: Path, folder: Path) -> Path:
    """Check the owner's file and keep a copy in AARAV's data folder."""
    load(source)
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / FILE_NAME
    new = target.with_suffix(".new")
    new.write_bytes(source.read_bytes())
    new.replace(target)
    return target


def load(path: Path) -> Avatar:
    try:
        return _read(_header(path))
    except AvatarError:
        raise
    except OSError as exc:
        raise AvatarError(f"The character file could not be read: {exc}") from exc
    except (KeyError, IndexError, TypeError, ValueError, AttributeError, struct.error) as exc:
        raise AvatarError("This character file is damaged or not a VRM file.") from exc


def _header(path: Path) -> dict:
    if path.stat().st_size > MAX_BYTES:
        raise AvatarError("This character file is too big.")
    with path.open("rb") as file:
        magic, _, _, length, _ = struct.unpack("<4sIIII", file.read(20))
        if magic != b"glTF" or length > MAX_BYTES:
            raise AvatarError("This is not a VRM file. In VRoid Studio choose Export VRM.")
        return json.loads(file.read(length))


def _read(data: dict) -> Avatar:
    extensions = data.get("extensions", {})
    new, old = extensions.get("VRMC_vrm"), extensions.get("VRM")
    if new:
        numbers = {name: bone["node"] for name, bone in new["humanoid"]["humanBones"].items()}
    elif old:
        numbers = {bone["bone"]: bone["node"] for bone in old["humanoid"]["humanBones"]}
    else:
        raise AvatarError("This 3D file has no human body. In VRoid Studio choose Export VRM.")
    if missing := NEEDED - numbers.keys():
        raise AvatarError(f"The character has no {', '.join(sorted(missing))}.")

    nodes = data["nodes"]
    parents = {child: i for i, node in enumerate(nodes) for child in node.get("children", [])}

    def world(number: int | None) -> tuple[Quaternion, tuple[float, float, float]]:
        if number is None:
            return (0.0, 0.0, 0.0, 1.0), (0.0, 0.0, 0.0)
        turn, place = world(parents.get(number))
        step = _rotate(turn, tuple(nodes[number].get("translation", (0, 0, 0))))
        own = tuple(nodes[number].get("rotation", (0, 0, 0, 1)))
        return times(turn, own), tuple(a + b for a, b in zip(place, step, strict=True))

    bones = {
        name: Bone(
            nodes[number]["name"],
            tuple(nodes[number].get("rotation", (0, 0, 0, 1))),
            world(parents.get(number))[0],
        )
        for name, number in numbers.items()
    }
    places = {name: world(numbers[name])[1] for name in NEEDED}
    return Avatar(
        bones=bones,
        faces=_faces(data, new, old),
        looks_backwards=not new,
        hips=tuple(nodes[numbers["hips"]].get("translation", (0, 0, 0))),
        hips_height=places["hips"][1],
        head_height=places["head"][1],
        thigh=math.dist(places["leftUpperLeg"], places["leftLowerLeg"]),
        shin=math.dist(places["leftLowerLeg"], places["leftFoot"]),
    )


def _faces(data: dict, new: dict | None, old: dict | None) -> dict[str, list[tuple[str, float]]]:
    def shape(mesh: int, index: int) -> str:
        mesh_data = data["meshes"][mesh]
        names = mesh_data.get("extras", {}).get("targetNames")
        names = names or mesh_data["primitives"][0]["extras"]["targetNames"]
        return names[index]

    result: dict[str, list[tuple[str, float]]] = {}
    if new:
        for name, face in new.get("expressions", {}).get("preset", {}).items():
            if name in FACES:
                result[name] = [
                    (shape(data["nodes"][bind["node"]]["mesh"], bind["index"]), bind["weight"])
                    for bind in face.get("morphTargetBinds", [])
                ]
    else:
        for group in old.get("blendShapeMaster", {}).get("blendShapeGroups", []):
            for name, old_name in FACES.items():
                if group.get("presetName") == old_name:
                    result[name] = [
                        (shape(bind["mesh"], bind["index"]), bind["weight"] / 100)
                        for bind in group.get("binds", [])
                    ]
    return result
