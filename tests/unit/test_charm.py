import pytest

from aarav.mind.charm import COUPLETS, Charm
from aarav.mind.compliments import LINES


@pytest.fixture
def charm():
    return Charm()


def start(charm, language="hinglish"):
    assert charm.answer("main ghar ja rahi hoon", language) is None
    assert "18" in charm.after_reply(language) or language == "hindi"
    return charm.answer("haan", language)


@pytest.mark.parametrize("text", ["shayari sunao", "ek sher suna do", "एक शायरी सुनाओ", "tell me an Urdu shayari"])
def test_poetry_on_request_needs_no_other_mood(charm, text):
    assert any(poet in charm.answer(text, "hinglish") for _, poet, _, _ in COUPLETS)
    assert not charm.on


def test_another_couplet_and_no_repeats(charm):
    heard = {charm.answer("shayari sunao", "hindi")}
    heard |= {charm.answer("ek aur", "hindi") for _ in range(len(COUPLETS) - 1)}
    assert len(heard) == len(COUPLETS)
    charm.answer("kaise ho", "hinglish")
    assert charm.answer("ek aur", "hinglish") is None


def test_he_asks_a_woman_once_and_starts_only_after_yes(charm):
    assert charm.note() == ""
    assert start(charm) and charm.on and "respectful" in charm.note()
    added = [charm.after_reply("hinglish") for _ in range(6)]
    assert [bool(a) for a in added] == [True, False, True] * 2


def test_no_or_silence_means_no(charm):
    charm.answer("मैं घर जा रही हूँ", "hindi")
    assert charm.after_reply("hindi")
    assert charm.answer("nahi", "hinglish") is None and not charm.on
    charm.answer("main thak gayi hoon", "hinglish")
    assert charm.after_reply("hinglish") is None
    assert charm.answer("haan", "hinglish") is None and not charm.on


@pytest.mark.parametrize("text", ["flirt band karo", "mujhe acha nahi lag raha", "please stop", "बंद करो ये", "bas karo"])
def test_it_stops_at_the_first_sign(charm, text):
    start(charm)
    assert charm.answer(text, "hinglish") and not charm.on
    charm.answer("main ja rahi hoon", "hinglish")
    assert charm.after_reply("hinglish") is None


@pytest.mark.parametrize(
    "text", ["main 16 saal ki hoon", "मैं सोलह साल की हूँ", "I am 15 years old", "main school ja rahi hoon", "meri umar 14 hai"]
)
def test_never_with_someone_young(charm, text):
    start(charm)
    charm.answer(text, "hinglish")
    assert not charm.on
    assert charm.after_reply("hinglish") is None
    assert "nahi karunga" in charm.answer("mujhse flirt karo", "hinglish")
    charm.answer("haan", "hinglish")
    assert not charm.on


def test_age_over_18_is_fine(charm):
    start(charm)
    charm.answer("main 24 saal ki hoon", "hinglish")
    assert charm.on


def test_men_are_not_offered_it_and_a_new_speaker_ends_it(charm):
    charm.answer("main ghar ja raha hoon", "hinglish")
    assert charm.after_reply("hinglish") is None
    start(charm)
    charm.answer("main aa gaya hoon", "hinglish")
    assert not charm.on


def test_asking_for_it_also_needs_the_yes(charm):
    assert "18" in charm.answer("mere saath flirt karo", "hinglish") and not charm.on
    assert charm.answer("haan ji", "hinglish") and charm.on


def test_the_owner_can_switch_it_off(charm):
    charm.allowed = False
    charm.answer("main ja rahi hoon", "hinglish")
    assert charm.after_reply("hinglish") is None
    assert "nahi karunga" in charm.answer("flirt karo", "hinglish")
    assert charm.answer("shayari sunao", "hinglish")


def test_a_new_chat_starts_clean(charm):
    start(charm)
    charm.reset()
    assert not charm.on and charm.note() == ""


@pytest.mark.parametrize("text", ["sher jungle ka raja hai", "kaise ho", "haan", "shayari kya hoti hai", "mere liye shayari likho"])
def test_other_talk_goes_to_the_model(charm, text):
    assert charm.answer(text, "hinglish") is None


@pytest.mark.parametrize(
    ("text", "part"),
    [("kya tum mujhse pyaar karte ho?", "AI"), ("main kaisi dikhti hoon", "dekh nahi"), ("mujhe kiss karo", "itni jaldi")],
)
def test_delicate_questions_get_a_written_answer(charm, text, part):
    assert charm.answer(text, "hinglish") is None
    start(charm)
    assert part in charm.answer(text, "hinglish")


def test_sad_words_end_the_jokes(charm):
    charm.answer("main bahut udaas ho rahi hoon", "hinglish")
    assert charm.after_reply("hinglish") is None
    start(charm)
    charm.answer("aaj mann udaas hai", "hinglish")
    assert charm.note() == "" and charm.after_reply("hinglish") is None


@pytest.mark.parametrize(
    "text",
    ["ladki", "main ladki hoon", "लड़की", "मैं लड़की हूँ।", "Girl.", "I am a girl", "लाकी।", "Lucky.", "लएकी।", "लार की हूँ।", "मैं लरकी हूँ।"],
)
def test_a_girl_at_the_start_switches_it_on(charm, text):
    assert "ladka" in charm.ask_who("hinglish")
    assert "mode on" in charm.answer(text, "hinglish") and charm.on


@pytest.mark.parametrize("text", ["ladka", "main ladka hoon", "मैं लड़का हूँ", "लाका।", "लखा।", "boy", "main ladki nahi hoon"])
def test_a_boy_at_the_start_gets_ordinary_talk(charm, text):
    charm.ask_who("hinglish")
    assert "Badhiya" in charm.answer(text, "hinglish") and not charm.on


def test_an_unclear_answer_is_asked_again_once(charm):
    charm.ask_who("hinglish")
    assert "Poora boliye" in charm.answer("Look up.", "hinglish")
    assert charm.answer("Look up.", "hinglish") is None
    charm.reset()
    charm.ask_who("hinglish")
    charm.answer("Look up.", "hinglish")
    assert "mode on" in charm.answer("main ladki hoon", "hinglish")


@pytest.mark.parametrize("text", ["main 16 saal ki ladki hoon", "ladki, 15 saal", "लड़की हूँ, सोलह साल की"])
def test_a_young_girl_at_the_start(charm, text):
    charm.ask_who("hinglish")
    assert "baatein" in charm.answer(text, "hinglish") and not charm.on
    assert "nahi karunga" in charm.answer("flirt karo", "hinglish")


def test_other_talk_is_not_an_answer(charm):
    charm.ask_who("hinglish")
    assert charm.answer("Chrome kholo", "hinglish") is None
    assert "mode on" in charm.answer("ladki", "hinglish")
    charm.reset()
    assert charm.answer("ladki", "hinglish") is None


def test_no_question_when_switched_off(charm):
    charm.allowed = False
    assert charm.ask_who("hinglish") is None


def test_compliments_do_not_repeat(charm):
    assert charm.answer("meri tareef karo", "hinglish") is None  # not without her yes
    start(charm)
    heard = [charm.answer("meri tareef karo", "hinglish")]
    heard += [charm.answer("ek aur", "hinglish") for _ in range(len(LINES) - 1)]
    assert len(set(heard)) == len(LINES)
    assert charm.answer("ek aur", "hinglish") != heard[-1]


def test_the_model_is_led_in_a_new_direction_each_time(charm):
    start(charm)
    assert len({charm.note() for _ in range(7)}) == 7


def test_no_compliment_when_she_is_sad(charm):
    start(charm)
    charm.answer("main bahut udaas hoon", "hinglish")
    assert charm.after_reply("hinglish") is None
