"""Typed Hindi/Telugu in English letters (Hinglish / Tenglish) is answered in the same style, not in English."""
import pytest

from app.pipeline.prompts import filler, language_rule
from app.pipeline.text import detect_romanized

from .test_session import FakeLLM, make_session, text, wait_for


@pytest.mark.parametrize("typed,lang", [
    ("mujhe kal appointment chahiye", "hi-IN"),
    ("kal 5 baje", "hi-IN"),
    ("haan ji", "hi-IN"),
    ("naaku repu appointment kavali", "te-IN"),
    ("meeku ela undi", "te-IN"),
    ("sare", "te-IN"),
])
def test_romanized_is_recognised(typed, lang):
    assert detect_romanized(typed) == lang


@pytest.mark.parametrize("typed", [
    "Is Dr Rao available today?", "I need an appointment tomorrow evening", "Book an appointment with Dr. Lakshmi Devi",
    "no i need in jan", "ok", "yes please book it", "मुझे कल अपॉइंटमेंट चाहिए", "I am beta testing the app", "ki",
    "Dr. Rao at 5:20 please. I am Sai Charan, 90000 12345. Fever and body pain.",
])
def test_english_and_native_script_are_not(typed):
    assert detect_romanized(typed) is None


def test_reply_style_rule():
    assert "English letters" in language_rule("te-IN", romanized=True)
    assert "English letters" not in language_rule("te-IN")
    assert filler("hi-IN", romanized=True).isascii() and not filler("hi-IN").isascii()


async def test_typed_tenglish_switches_language_and_style(db, business, executor):
    llm = FakeLLM([text("Sare andi, edi doctor kavali?"), text("Okay.")])
    session, transport, _ = await make_session(db, business, executor, llm)
    await wait_for(lambda: session._response.done())
    await session.feed_text("naaku repu appointment kavali")
    await wait_for(lambda: len(llm.calls) >= 1 and session._response.done())
    assert session.ctx.language == "te-IN" and session.romanized
    assert "Telugu written in English letters" in llm.calls[-1][0]["content"]
    # a plain English sentence switches back to English
    await session.feed_text("Actually can we please continue this chat in English")
    await wait_for(lambda: len(llm.calls) >= 2 and session._response.done())
    assert session.ctx.language == "en-IN" and not session.romanized
    await session.close()
