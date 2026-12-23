import pytest

from aarav.tools.controls import Controls, understand


class FakeWindows:
    def __init__(self):
        self.level, self.muted, self.light, self.pressed = 50, False, 50, []

    def volume(self):
        return self.level, self.muted

    def set_volume(self, percent):
        self.level = percent

    def set_muted(self, muted):
        self.muted = muted

    def brightness(self):
        return self.light

    def set_brightness(self, percent):
        self.light = percent

    def press(self, key):
        self.pressed.append(key)


@pytest.mark.parametrize(
    ("text", "level"),
    [("awaaz kam karo", 35), ("आवाज़ बढ़ाओ", 65), ("volume 30 kar do", 30), ("awaaz full kar do", 100),
     ("awaaz 20 percent kam karo", 30), ("आवाज़ पचास करो", 50), ("turn up the volume", 65)],
)  # fmt: skip
def test_volume(text, level):
    windows = FakeWindows()
    assert str(level) in Controls(windows).answer(text, "hinglish")
    assert windows.level == level


def test_mute_and_back():
    windows = FakeWindows()
    controls = Controls(windows)
    controls.answer("awaaz band karo", "hinglish")
    assert windows.muted
    controls.answer("awaaz chalu karo", "hinglish")
    assert not windows.muted and windows.level == 50


def test_the_screen_never_goes_black():
    windows = FakeWindows()
    Controls(windows).answer("brightness 0 karo", "hinglish")
    assert windows.light == 10


@pytest.mark.parametrize(
    ("text", "key"),
    [("gaana roko", "play_pause"), ("agla gaana lagao", "next"), ("पिछला गाना चलाओ", "previous")],
)
def test_media_keys(text, key):
    windows = FakeWindows()
    Controls(windows).answer(text, "hinglish")
    assert windows.pressed == [key]


@pytest.mark.parametrize(
    "text",
    ["teri awaaz achhi hai", "awaaz kam aa rahi hai", "gaana sunao", "band karo", "music folder kholo",
     "youtube par gaana chalao", "awaaz mat badhana", "mujhe gaana pasand hai"],
)  # fmt: skip
def test_other_talk_changes_nothing(text):
    assert understand(text) is None


def test_a_refusal_by_windows_is_said():
    windows = FakeWindows()
    windows.set_brightness = lambda _: (_ for _ in ()).throw(OSError())
    assert "nahi" in Controls(windows).answer("brightness kam karo", "hinglish")


def test_an_alarm_is_made_audible():
    windows = FakeWindows()
    windows.level, windows.muted = 5, True
    Controls(windows).make_audible()
    assert windows.level == 40 and not windows.muted


@pytest.mark.parametrize(
    ("heard", "request_"),
    [("आबास कम करो।", ("volume", "down")), ("अवास बरहाओ।", ("volume", "up")),
     ("आवास बन्दिकरा।", ("volume", "off")), ("ब्राइतनेस बरहतो।", ("brightness", "up")),
     ("बुल्यूम पचास करो।", ("volume", 50)), ("अगला गान चला।", ("media", "next")),
     ("वलियूं बढ़ादो", ("volume", "up")), ("वालियूम पचास करो।", ("volume", 50)),
     ("आवाज तीज़ करो।", ("volume", "up")), ("मेरा आवास दिल्ली में है।", None), ("बंद करो।", None)],
)  # fmt: skip
def test_what_speech_recognition_really_wrote(heard, request_):
    assert understand(heard) == request_
