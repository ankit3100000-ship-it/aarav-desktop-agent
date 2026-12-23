"""How the 3D character stands, walks and sits, and when he does each. No graphics here.

A pose is a turn in degrees for each bone, as (x, y, z) around the body's own axes:
x bends forwards and backwards, y turns, z lifts an arm sideways.
"""

import math
import random
from enum import Enum

Pose = dict[str, tuple[float, float, float]]
WALKING_SPEED = 0.7  # metres a second
STEP_ANGLE = 19  # how far a thigh swings, in degrees
SIDEWAYS = 72  # how far he turns to walk; 90 would hide his face
SEAT = 0.2  # metres from the ankles up to the hips when he sits
STAY_AFTER_TALK = 12  # seconds he keeps facing the owner


class Action(Enum):
    STAND = "stand"
    WALK = "walk"
    SIT = "sit"


RELAXED_HANDS: Pose = {
    f"{side}{finger}{joint}": (0, 0, curl)
    for side, curl in (("left", -20), ("right", 20))
    for finger in ("Index", "Middle", "Ring", "Little")
    for joint in ("Proximal", "Intermediate", "Distal")
}


def standing(now: float) -> Pose:
    breath = math.sin(now * 1.7)
    sway = math.sin(now * 0.6)
    return {
        "spine": (0.8 * breath, 0, 0.6 * sway),
        "head": (1.0 * sway, 3 * math.sin(now * 0.43), 1.2 * sway),
        "leftUpperArm": (2, 0, -73 + breath),
        "rightUpperArm": (2, 0, 73 - breath),
        "leftLowerArm": (0, -14, 0),
        "rightLowerArm": (0, 14, 0),
    }


def talking(now: float) -> Pose:
    """The small hand and head movements of someone who is speaking."""
    left, right = math.sin(now * 2.3), math.sin(now * 1.9 + 1)
    return {
        **standing(now),
        "head": (2.5 * math.sin(now * 2.9), 4 * math.sin(now * 1.1), 2 * math.sin(now * 1.6)),
        "leftUpperArm": (-14 - 6 * left, 0, -70),
        "rightUpperArm": (-18 - 8 * right, 0, 68),
        "leftLowerArm": (0, -62 - 16 * left, 0),
        "rightLowerArm": (0, 74 + 18 * right, 0),
    }


def walking(phase: float) -> Pose:
    """One full cycle, a step with each leg, is 2 * pi."""
    swing = math.sin(phase)
    pose = {
        "spine": (3, 4 * swing, 0),
        "head": (-2, -4 * swing, 0),
        "leftUpperArm": (22 * swing, 0, -74),
        "rightUpperArm": (-22 * swing, 0, 74),
        "leftLowerArm": (0, -26, 0),
        "rightLowerArm": (0, 26, 0),
    }
    for side, offset in (("left", 0), ("right", math.pi)):
        thigh = -STEP_ANGLE * math.sin(phase + offset)  # minus is forwards
        knee = 4 + 42 * max(0.0, math.cos(phase + offset)) ** 1.5  # bent while it swings ahead
        pose[f"{side}UpperLeg"] = (thigh, 0, 0)
        pose[f"{side}LowerLeg"] = (knee, 0, 0)
        pose[f"{side}Foot"] = (-(thigh + knee) * 0.7, 0, 0)
    return pose


def sitting(now: float) -> Pose:
    """On the floor with the knees up and the arms resting on them."""
    breath = math.sin(now * 1.5)
    pose = {
        "spine": (12 + breath, 0, 0),
        "head": (-8 + breath, 6 * math.sin(now * 0.4), 0),
        "leftUpperArm": (-48, 0, -66),
        "rightUpperArm": (-48, 0, 66),
        "leftLowerArm": (0, -30, 0),
        "rightLowerArm": (0, 30, 0),
    }
    for side, out in (("left", 1), ("right", -1)):
        pose[f"{side}UpperLeg"] = (-134, 9 * out, 0)
        pose[f"{side}LowerLeg"] = (92, 0, 0)
        pose[f"{side}Foot"] = (30, 0, 0)
    return pose


def mix(first: Pose, second: Pose, share: float) -> Pose:
    """share 0 gives the first pose and 1 gives the second."""
    nothing = (0.0, 0.0, 0.0)
    return {
        bone: tuple(
            a + (b - a) * share
            for a, b in zip(first.get(bone, nothing), second.get(bone, nothing), strict=True)
        )
        for bone in sorted(first.keys() | second.keys())
    }


def leg_reach(pose: Pose, thigh: float, shin: float) -> float:
    """How far below the hips the lower foot is, in metres."""
    reaches = []
    for side in ("left", "right"):
        upper = pose.get(f"{side}UpperLeg", (0, 0, 0))[0]
        lower = upper + pose.get(f"{side}LowerLeg", (0, 0, 0))[0]
        reaches.append(
            thigh * math.cos(math.radians(upper)) + shin * math.cos(math.radians(lower))
        )
    return max(reaches)


class Life:
    """Decides what he does next. Positions are in metres along the bottom of the screen."""

    def __init__(self, left: float, right: float, chance: random.Random | None = None) -> None:
        self._chance = chance or random.Random()
        self.left, self.right = left, right
        self.x = right
        self.action = Action.STAND
        self.roaming = True
        self.facing = 0.0  # degrees; 0 looks at the owner
        self._target = self.x
        self._until = 4.0  # seconds left in this action
        self._walk = self._sit = self._talk = 0.0  # how much of each pose is visible
        self._phase = 0.0
        self._dance_time: float | None = None  # seconds since the dance began
        self._dance = 0.0
        self._dance_pose: Pose = {}
        self._first_way = 1

    def dance(self) -> None:
        self._dance_time = 0.0
        self._first_way = -1 if self.x - self.left > self.right - self.x else 1

    def stop_dance(self) -> None:
        if self._dance_time is not None:
            self._dance_time = None
            self.facing = (self.facing + 180) % 360 - 180  # a stop in the middle of a spin
            self._begin(Action.STAND)
            self._until = STAY_AFTER_TALK

    @property
    def is_dancing(self) -> bool:
        return self._dance_time is not None

    def _dance_on(self, seconds: float) -> None:
        from aarav.ui.dance import SECONDS, dancing  # it uses this module

        self._dance_time += seconds
        if self._dance_time >= SECONDS:
            self.stop_dance()
            return
        step = dancing(self._dance_time, self._first_way)
        self._dance_pose = mix(self._dance_pose or step.pose, step.pose, min(1, seconds * 16))
        self.facing = step.facing
        self.x = min(self.right, max(self.left, self.x + step.speed * seconds))
        self._target = self.x

    def update(self, seconds: float, attentive: bool, speaking: bool) -> None:
        """attentive: he is thinking, speaking or being dragged, so he faces the owner."""
        self._dance = _towards(self._dance, self.is_dancing, seconds * 4)
        if self.is_dancing:
            self._walk = _towards(self._walk, False, seconds * 3)
            self._sit = _towards(self._sit, False, seconds * 3)
            self._talk = _towards(self._talk, False, seconds * 3)
            self._dance_on(seconds)
            return
        if attentive:
            if self.action is Action.WALK:
                self.action = Action.STAND
            self._until = STAY_AFTER_TALK
        elif not self.roaming:
            if self.action is Action.WALK:
                self.action = Action.STAND
        else:
            self._until -= seconds
            if self.action is Action.WALK:
                if abs(self._target - self.x) < 0.03:
                    self._begin(Action.STAND)
            elif self._until <= 0:
                self._choose()

        walking_now = self.action is Action.WALK
        direction = math.copysign(1, self._target - self.x) if walking_now else 0
        self.facing += (direction * SIDEWAYS - self.facing) * min(1, seconds * 5)
        self._walk = _towards(self._walk, walking_now, seconds * 3)
        self._sit = _towards(self._sit, self.action is Action.SIT, seconds * 1.4)
        self._talk = _towards(self._talk, speaking, seconds * 3)
        if walking_now and self._sit == 0:
            step = WALKING_SPEED * self._walk * seconds
            self.x += direction * min(step, abs(self._target - self.x))
        self._phase += seconds * self._walk * WALKING_SPEED * self._steps_per_metre()

    def _steps_per_metre(self) -> float:
        """Matches the legs to the ground, for legs of about 0.88 m."""
        return math.pi / (2 * 0.88 * math.sin(math.radians(STEP_ANGLE)))

    def _choose(self) -> None:
        self._begin(self._chance.choices([Action.WALK, Action.SIT, Action.STAND], [6, 2, 2])[0])

    def _begin(self, action: Action) -> None:
        self.action = action
        if action is Action.WALK:
            room = self.right - self.left
            self._target = self._chance.uniform(self.left, self.right)
            if abs(self._target - self.x) < room * 0.15:  # too close to be worth a walk
                self._target = self.left if self.x > (self.left + self.right) / 2 else self.right
        self._until = self._chance.uniform(*((20, 45) if action is Action.SIT else (5, 14)))

    def move_to(self, x: float) -> None:
        self.x = min(self.right, max(self.left, x))
        self._target = self.x

    def set_room(self, left: float, right: float) -> None:
        self.left, self.right = left, max(left, right)
        self.x = min(self.right, max(self.left, self.x))
        self._target = min(self.right, max(self.left, self._target))

    def pose(self, now: float) -> Pose:
        pose = mix(standing(now), walking(self._phase), _smooth(self._walk))
        pose = mix(pose, sitting(now), _smooth(self._sit))
        if self._talk:
            talk = {b: t for b, t in talking(now).items() if self._sit == 0 or b == "head"}
            pose = mix(pose, {**pose, **talk}, _smooth(self._talk))
        if self._dance:
            pose = mix(pose, self._dance_pose, _smooth(self._dance))
        return pose

    def hips_drop(self, pose: Pose, thigh: float, shin: float) -> float:
        """How far to lower the hips so that the feet, or the seat, touch the floor."""
        feet = thigh + shin - leg_reach(pose, thigh, shin)
        seat = thigh + shin - SEAT
        return feet + (seat - feet) * _smooth(self._sit)


def _towards(value: float, on: bool, step: float) -> float:
    return min(1.0, value + step) if on else max(0.0, value - step)


def _smooth(share: float) -> float:
    return share * share * (3 - 2 * share)
