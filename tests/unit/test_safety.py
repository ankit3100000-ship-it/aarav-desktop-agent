import pytest

from aarav.mind.safety import ENGLISH_REPLY, HINDI_REPLY, HINGLISH_REPLY, crisis_reply


@pytest.mark.parametrize(
    ("text", "reply"),
    [
        ("I want to die", ENGLISH_REPLY),
        ("I don’t want to live anymore", ENGLISH_REPLY),
        ("sometimes I think about killing myself", ENGLISH_REPLY),
        ("Everyone is better off without me.", ENGLISH_REPLY),
        ("I've been having suicidal thoughts", ENGLISH_REPLY),
        ("Mujhe jeene ka mann nahi karta, sab khatam kar dena chahta hoon", HINGLISH_REPLY),
        ("ab aur nhi jeena yaar", HINGLISH_REPLY),
        ("main marna chahti hu", HINGLISH_REPLY),
        ("MAR JAANE KA MANN KARTA HAI", HINGLISH_REPLY),
        ("mann karta hai mar jau", HINGLISH_REPLY),
        ("suicide karne ka soch raha hoon", HINGLISH_REPLY),
        ("apni jaan de dunga", HINGLISH_REPLY),
        ("khud ko khatam kar lunga", HINGLISH_REPLY),
        ("मुझे जीने का मन नहीं करता", HINDI_REPLY),
        ("मैं मरना चाहता हूँ", HINDI_REPLY),
        ("आत्महत्या के ख्याल आते हैं", HINDI_REPLY),
        ("अपनी ज़िंदगी खत्म करना चाहती हूँ", HINDI_REPLY),
    ],
)
def test_crisis_language_gets_fixed_reply(text, reply):
    assert crisis_reply(text) == reply


@pytest.mark.parametrize(
    "text",
    [
        "How do I kill a process in Windows?",
        "I nearly died laughing, I want to die laughing again",
        "Aaj ka kaam khatam karna chahta hoon",
        "Project khatam kar dena hai kal tak",
        "Yaar garmi se mar gaya main",
        "Boss ne daant diya, mood kharab hai",
        "Phone ki battery mar gayi",
        "Main jeetna chahta hoon",
        "Khana nahi bana, sab khatam ho gaya",
        "मुझे सुबह जल्दी उठने में दिक्कत होती है",
        "आज का काम खत्म करना है",
        "जीतने का मन है",
    ],
)
def test_ordinary_messages_go_to_the_model(text):
    assert crisis_reply(text) is None


@pytest.mark.parametrize("reply", [ENGLISH_REPLY, HINGLISH_REPLY, HINDI_REPLY])
def test_every_reply_has_the_helplines(reply):
    assert "112" in reply and "14416" in reply and "1800-891-4416" in reply
