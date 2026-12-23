"""A 24 second dance in the style of 1980s pop: snaps, moonwalk, spins and kicks. No graphics here.

Time is counted in beats. Angles as in motion.py.
"""

import math
from dataclasses import dataclass

from aarav.ui.motion import Pose

BEATS_A_MINUTE = 118
BEAT = 60 / BEATS_A_MINUTE  # seconds
BEATS = 48
SECONDS = BEATS * BEAT
GLIDE = 0.62  # metres a second in the moonwalk: as fast as the standing foot moves under him
PROFILE = 78  # how far he turns to show the moonwalk


@dataclass(frozen=True)
class Step:
    pose: Pose
    facing: float = 0.0
    speed: float = 0.0  # metres a second along the screen


def dancing(seconds: float, towards: int) -> Step:
    """towards: -1 when the first moonwalk goes left, 1 when it goes right."""
    beat = seconds / BEAT
    parts = [  # until which beat, and what
        (4, _hat), (12, _groove), (20, _glide(towards)), (22, _snap), (24, _spin), (32, _kicks),
        (40, _glide(-towards)), (42, _spin), (BEATS + 1, _finish),
    ]  # fmt: skip
    start = 0
    for end, part in parts:
        if beat < end:
            return part(beat - start)
        start = end
    return _finish(BEATS)


def _arms(left, right, left_elbow=14.0, right_elbow=14.0) -> Pose:
    """left and right: (forwards, out to the side), 0 and 0 when the arm hangs."""
    return {
        "leftUpperArm": (-left[0], 0, -76 + left[1]),
        "rightUpperArm": (-right[0], 0, 76 - right[1]),
        "leftLowerArm": (0, -left_elbow, 0),
        "rightLowerArm": (0, right_elbow, 0),
    }


def _leg(side: str, forwards: float, knee: float, out: float = 0.0, toe: float = 0.0) -> Pose:
    outside = out if side == "left" else -out
    return {
        f"{side}UpperLeg": (-forwards, 0, outside),
        f"{side}LowerLeg": (knee, 0, 0),
        f"{side}Foot": (forwards - knee + toe, 0, -outside),
    }


def _pulse(beat: float) -> float:
    """1 on the beat, fading quickly: gives the sharp accents."""
    return math.exp(-5 * (beat % 1))


def _hat(beat: float) -> Step:
    """Still, one hand at the brim of a hat, only the knee marks the beat."""
    knee = 26 * _pulse(beat)
    return Step({
        "spine": (4, 0, -4), "head": (20, 0, 0),
        **_arms((10, 6), (60, 42), 10, 128),
        **_leg("right", 2, 4, 5), **_leg("left", 12 + knee / 2, 24 + knee, 8, 26),
    })  # fmt: skip


def _groove(beat: float) -> Step:
    side = math.sin(math.pi * beat / 2)
    dip = 0.5 - 0.5 * math.cos(2 * math.pi * beat)
    left, right = max(0.0, side), max(0.0, -side)
    return Step({
        "hips": (0, 0, 7 * side), "spine": (4, 10 * side, -10 * side),
        "head": (6 * dip, -14 * side, 5 * side),
        **_arms((20 + 25 * left, 20 + 60 * left), (20 + 25 * right, 20 + 60 * right), 50, 50),
        **_leg("left", 10 + 10 * dip + 8 * right, 20 + 20 * dip + 16 * right, 9, 22 * right),
        **_leg("right", 10 + 10 * dip + 8 * left, 20 + 20 * dip + 16 * left, 9, 22 * left),
    })  # fmt: skip


def _glide(towards: int):
    def step(beat: float) -> Step:
        """One foot slides back flat while he stands on the toes of the other; then they change."""
        share = beat % 1
        smooth = share * share * (3 - 2 * share)
        planted, sliding = ("left", "right") if int(beat) % 2 == 0 else ("right", "left")
        lift = math.sin(math.pi * min(1.0, share * 1.15 + 0.2)) if share < 0.7 else 1 - smooth
        lift = max(0.0, lift)
        swing = 1 if planted == "left" else -1
        pose = {
            "spine": (9, 0, 0), "head": (6 + 5 * _pulse(beat), 0, 0),
            **_arms((22 * swing * (2 * smooth - 1), 4), (-22 * swing * (2 * smooth - 1), 4), 34, 34),
            **_leg(planted, -13 + 28 * smooth + 14 * lift, 2 + 40 * lift, 0, 34 * lift),
            **_leg(sliding, 15 - 28 * smooth, 2),
        }  # fmt: skip
        edge = min(1.0, beat * 2, (8 - beat) * 2)  # turn in and out
        return Step(pose, -towards * PROFILE * edge, towards * GLIDE * (edge == 1.0))

    return step


def _snap(beat: float) -> Step:
    hit = min(1.0, beat * 4)
    return Step({
        "spine": (0, 0, 8 * hit), "head": (0, -30 * hit, 0),
        **_arms((10, 8), (0, 88 * hit), 24, 70),
        **_leg("left", 4, 6, 12 * hit), **_leg("right", 12, 24, 12 * hit, 24),
    })  # fmt: skip


def _spin(beat: float) -> Step:
    """Two full turns in two beats, arms close to the body."""
    share = min(1.0, beat / 1.8)
    smooth = share * share * (3 - 2 * share)
    return Step({
        "spine": (0, 0, 0), "head": (0, 0, 0),
        **_arms((38, 4), (38, 4), 100, 100),
        **_leg("left", 2, 2, 0, 14), **_leg("right", 16, 32, 0, 30),
    }, 720 * smooth)  # fmt: skip


def _kicks(beat: float) -> Step:
    """A kick with each leg in turn, and the other arm punches."""
    side, other = ("right", "left") if int(beat / 2) % 2 == 0 else ("left", "right")
    share = (beat % 2) / 2
    kick = math.sin(math.pi * min(1.0, share / 0.6)) ** 2
    fold = math.sin(math.pi * min(1.0, share / 0.35)) ** 2
    punch, rest = (18 + 62 * kick, 10), (14, 26)
    arms = _arms(punch, rest, 80 - 70 * kick, 70) if other == "left" else _arms(rest, punch, 70, 80 - 70 * kick)
    turn = 1 if side == "right" else -1
    return Step({
        "spine": (-6 * kick, 10 * turn * kick, 0), "head": (4, -12 * turn * kick, 0), **arms,
        **_leg(side, 62 * kick, 8 + 70 * fold * (1 - kick), 4, 20 * kick),
        **_leg(other, 8, 16, 5),
    })  # fmt: skip


def _finish(beat: float) -> Step:
    """Arm to the sky, head turned away, the knee still marking the beat."""
    hit = min(1.0, beat * 3)
    knee = 12 * _pulse(beat)
    return Step({
        "hips": (0, 0, -5 * hit), "spine": (-4 * hit, 0, 7 * hit), "head": (-14 * hit, 32 * hit, 0),
        **_arms((8, 30), (0, 160 * hit), 88, 4),
        **_leg("left", 2, 4, 9), **_leg("right", 12 + knee / 2, 26 + knee, 14, 28),
    })  # fmt: skip
