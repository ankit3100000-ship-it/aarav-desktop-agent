import math
import random

import pytest

from aarav.ui import motion
from aarav.ui.motion import Action, Life


def live(life, seconds, attentive=False, speaking=False):
    seen = []
    for _ in range(int(seconds * 30)):
        life.update(1 / 30, attentive, speaking)
        seen.append((life.x, life.action))
    return seen


def test_he_walks_and_sits_but_never_leaves_the_screen():
    life = Life(0, 7, random.Random(3))
    seen = live(life, 600)
    assert {action for _, action in seen} == set(Action)
    assert all(0 <= x <= 7 for x, _ in seen)
    assert max(x for x, _ in seen) - min(x for x, _ in seen) > 3


def test_he_never_jumps():
    seen = live(Life(0, 7, random.Random(1)), 300)
    steps = [abs(b[0] - a[0]) for a, b in zip(seen, seen[1:], strict=False)]
    assert max(steps) <= motion.WALKING_SPEED / 30 + 1e-9


def test_he_stops_and_faces_the_owner_while_talking_and_a_little_after():
    life = Life(0, 7, random.Random(1))
    while life.action is not Action.WALK:
        live(life, 0.1)
    live(life, 1)
    assert abs(life.facing) > 50
    live(life, 2, attentive=True, speaking=True)
    place = life.x
    assert life.action is Action.STAND and abs(life.facing) < 2
    live(life, motion.STAY_AFTER_TALK - 1)
    assert life.x == place


def test_he_does_not_slide_while_getting_up():
    life = Life(0, 7, random.Random(1))
    life.action, life._until = Action.SIT, 1
    live(life, 0.9)
    life._target, life.action, place = 0, Action.WALK, life.x
    live(life, 0.3)
    assert life._sit > 0 and life.x == place


def test_he_stays_where_he_is_when_walking_is_off():
    life = Life(0, 7, random.Random(1))
    life.roaming = False
    assert {x for x, _ in live(life, 120)} == {7}


def test_a_smaller_screen_brings_him_back():
    life = Life(0, 7)
    life.set_room(0, 3)
    assert life.x == 3
    life.move_to(-5)
    assert life.x == 0


@pytest.mark.parametrize("phase", [i * math.pi / 8 for i in range(16)])
def test_the_lower_foot_stays_on_the_floor(phase):
    life = Life(0, 7)
    life._walk, life._phase = 1.0, phase
    pose = life.pose(0)
    drop = life.hips_drop(pose, 0.4, 0.48)
    assert drop + motion.leg_reach(pose, 0.4, 0.48) == pytest.approx(0.88)
    assert 0 <= drop < 0.1
