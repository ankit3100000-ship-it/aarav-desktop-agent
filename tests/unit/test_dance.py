import numpy as np
import pytest

from aarav.ui.dance import BEAT, BEATS, SECONDS, dancing
from aarav.ui.motion import Action, Life
from aarav.voice.beat import RATE, drum_loop


def test_every_moment_has_a_possible_pose():
    for number in range(int(SECONDS * 30)):
        for turn in dancing(number / 30, 1).pose.values():
            assert all(abs(angle) <= 180 for angle in turn)


@pytest.mark.parametrize("way", [-1, 1])
def test_the_moonwalk_goes_backwards(way):
    step = dancing(15 * BEAT, way)
    assert step.speed * way > 0 and step.facing * way < 0


def test_he_dances_to_the_end_stays_on_the_screen_and_stands_again():
    life = Life(0, 3)
    life.dance()
    places = []
    for _ in range(int(SECONDS * 30) + 60):
        life.update(1 / 30, False, False)
        places.append(life.x)
        life.pose(0)
    assert not life.is_dancing and life.action is Action.STAND and life.facing == pytest.approx(0, abs=1)
    assert min(places) >= 0 and max(places) <= 3 and max(places) - min(places) > 1


def test_he_can_be_stopped_in_the_middle_of_a_spin():
    life = Life(0, 3)
    life.dance()
    while life.facing < 300:
        life.update(1 / 30, False, False)
    life.stop_dance()
    assert not life.is_dancing and abs(life.facing) <= 180


def test_the_music_is_as_long_as_the_dance_and_not_too_loud():
    music = drum_loop(BEATS, 60 / BEAT)
    assert SECONDS <= len(music) / RATE < SECONDS + 1
    assert 0.3 < np.abs(music).max() <= 0.61
