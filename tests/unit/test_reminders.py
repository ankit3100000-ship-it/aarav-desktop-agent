import json
from datetime import datetime, timedelta

import pytest

from aarav.tools.reminders import Reminders

NOW = datetime(2026, 12, 23, 15, 0)  # a Wednesday


class Clock:
    now = NOW

    def __call__(self):
        return self.now


@pytest.fixture
def clock():
    return Clock()


@pytest.fixture
def reminders(tmp_path, clock):
    return Reminders(tmp_path / "r.json", clock)


@pytest.mark.parametrize(
    ("text", "when"),
    [
        ("kal subah 6 baje jaga dena", (24, 6, 0)),
        ("कल सुबह छह बजे जगा देना", (24, 6, 0)),
        ("सुबह 6 बजे का अलार्म लगा दो", (24, 6, 0)),
        ("Remind me to call the bank tomorrow at 5:30 pm", (24, 17, 30)),
        ("10 minute baad yaad dilana", (23, 15, 10)),
        ("डेढ़ घंटे बाद मुझे उठा देना", (23, 16, 30)),
        ("raat 12 baje alarm laga do", (24, 0, 0)),
        ("aaj raat 9 baje dawai yaad dila dena", (23, 21, 0)),
        ("paune saat baje alarm laga do", (24, 6, 45)),
        ("Sunday ko 8 baje alarm laga do", (27, 8, 0)),
        ("timer 5 minute ka laga do", (23, 15, 5)),
    ],
)
def test_times_are_understood(reminders, text, when):
    assert "set" in reminders.answer(text, "hinglish")
    assert reminders._items[0].when == datetime(2026, 12, *when)


@pytest.mark.parametrize(
    "text",
    ["alarm mat lagana", "main 6 baje utha tha", "alarm kaise lagate hain", "kal 6 baje milte hain",
     "10 minute baad baat karte hain", "tumne bachpan yaad dila diya", "kaise ho"],
)  # fmt: skip
def test_other_talk_sets_nothing(reminders, text):
    assert reminders.answer(text, "hinglish") is None and not reminders._items


@pytest.mark.parametrize(
    "text", ["alarm laga do", "aaj subah 6 baje jaga dena", "6 baje se 10 minute pehle jaga dena", "25 baje alarm laga do"]
)
def test_a_missing_or_impossible_time_is_asked_for(reminders, text):
    assert "Kitne baje" in reminders.answer(text, "hinglish") and not reminders._items


def test_the_time_may_come_in_the_next_message(reminders):
    reminders.answer("mujhe dawai lene ki yaad dilana", "hinglish")
    assert "dawai" in reminders.answer("raat 9 baje", "hinglish")
    assert reminders._items[0].when == datetime(2026, 12, 23, 21, 0)
    assert reminders.answer("raat 9 baje", "hinglish") is None


def test_the_answer_repeats_the_time_and_the_condition(reminders):
    answer = reminders.answer("raat 12 baje bank ka kaam yaad dilana", "hinglish")
    assert "aaj raat 12 baje" in answer and "bank ka kaam" in answer and "laptop on" in answer


def test_they_survive_a_restart_and_ring_once(reminders, tmp_path, clock):
    reminders.answer("10 minute baad paani yaad dilana", "hinglish")
    again = Reminders(tmp_path / "r.json", clock)
    assert again.due() is None
    clock.now += timedelta(minutes=10)
    item, missed = again.due()
    assert not missed and "paani" in again.announcement(item, "hinglish") and again.ringing is item
    again.ringing = None
    assert again.due() is None and Reminders(tmp_path / "r.json", clock)._items == []


def test_a_late_one_is_reported_and_does_not_ring(reminders, clock):
    reminders.answer("10 minute baad paani yaad dilana", "hinglish")
    clock.now += timedelta(hours=3)
    item, missed = reminders.due()
    assert missed and reminders.ringing is None
    assert "chhoot gaya" in reminders.missed(item, "hinglish")


def test_a_daily_alarm_comes_again(reminders, clock):
    assert "roz" in reminders.answer("roz subah 6 baje alarm laga do", "hinglish")
    clock.now = datetime(2026, 12, 24, 6, 0)
    reminders.due()
    assert [i.when for i in reminders._items] == [datetime(2026, 12, 25, 6, 0)]


@pytest.mark.parametrize("text", ["band karo", "बंद करो", "theek hai", "uth gaya"])
def test_words_that_stop_the_ringing(reminders, clock, text):
    reminders.answer("5 minute baad jaga dena", "hinglish")
    clock.now += timedelta(minutes=5)
    reminders.due()
    assert "band kar diya" in reminders.answer(text, "hinglish") and reminders.ringing is None


def test_snooze(reminders, clock):
    reminders.answer("5 minute baad jaga dena", "hinglish")
    clock.now += timedelta(minutes=5)
    reminders.due()
    reminders.answer("10 minute baad", "hinglish")
    assert reminders.ringing is None and reminders._items[0].when == clock.now + timedelta(minutes=10)


def test_list_and_remove(reminders):
    for hour in (6, 7, 8):
        reminders.answer(f"kal subah {hour} baje alarm laga do", "hinglish")
    assert reminders.answer("mere alarm dikhao", "hinglish").count("subah") == 3
    assert "Kaunsa" in reminders.answer("alarm hata do", "hinglish") and len(reminders._items) == 3
    reminders.answer("7 baje wala alarm hata do", "hinglish")
    reminders.answer("pehla alarm hatao", "hinglish")
    assert [i.when.hour for i in reminders._items] == [8]
    reminders.answer("sab alarm band karo", "hinglish")
    assert reminders._items == []


def test_a_damaged_file_does_not_stop_the_app(tmp_path):
    (tmp_path / "r.json").write_text(json.dumps([{"when": "nonsense"}]))
    assert Reminders(tmp_path / "r.json")._items == []


@pytest.mark.parametrize(
    ("heard", "when"),
    [
        ("सुबह साथ बजेई का लार्म लगा दो।", (24, 7, 0)),
        ("कल सुबहत चैबजी जगादीना।", (24, 6, 0)),
        ("शाम पाछ बजे दवाई लेने की याद दिलाना।", (23, 17, 0)),
        ("रात नोबजी का लार्म लगा।", (23, 21, 0)),
        ("आद ही गन्ते बाद मुझे उठा देना।", (23, 15, 30)),
        ("सुबह साढ़ी छह बजे का अलार्म लगा।", (24, 6, 30)),
        ("साढ़े आट बजे का लार्म लगा दो।", (24, 8, 30)),
        ("तल शाम चार बजे पुन करने की याद दिलाना।", (24, 16, 0)),
        ("10 मिनद बाद गया दिलाना।", (23, 15, 10)),
    ],
)
def test_what_speech_recognition_really_wrote(reminders, heard, when):
    reminders.answer(heard, "hindi")
    assert reminders._items and reminders._items[0].when == datetime(2026, 12, *when)


def test_vaje_is_baje():
    from datetime import datetime

    from aarav.tools.spoken_time import find_time, repair

    found = find_time(repair("कल शाम चार वजे फोन करने की याद दिलाना"), datetime(2026, 12, 23, 15))
    assert found and found.when == datetime(2026, 12, 24, 16)
