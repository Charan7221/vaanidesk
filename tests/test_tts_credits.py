"""Sarvam out of credits must mean "no audio", never "no reply"."""
import asyncio
import json

from app.providers.base import SilentTTS
from app.providers.tts_sarvam import SarvamStreamTTS, SarvamTTS


class _ClosingWS:
    """Sends one 'credits exhausted' error, then the connection is closed."""

    def __init__(self):
        self.sent = []
        self._msgs = [json.dumps({"type": "error", "data": {"message": "Credits exhausted. Add credits in the API Dashboard."}})]
        self.closed = False

    async def send(self, msg):
        if self.closed:
            raise ConnectionError("received 1000 (OK); then sent 1000 (OK)")
        self.sent.append(msg)

    def __aiter__(self):
        return self

    async def __anext__(self):
        if self._msgs:
            return self._msgs.pop(0)
        self.closed = True
        raise StopAsyncIteration

    async def close(self):
        self.closed = True


async def test_out_of_credits_pauses_voice_instead_of_crashing():
    provider = SarvamTTS(api_key="x")
    ws = _ClosingWS()
    stream = SarvamStreamTTS(ws, 16000, on_billing_error=provider._billing_error)
    assert [c async for c in stream.audio()] == []      # ends cleanly, no audio
    await stream.send_text("Hello there.")              # used to raise ConnectionClosedOK
    await stream.finish()
    await stream.close()
    # the next replies skip Sarvam entirely for a while (no wasted connection per reply)
    assert isinstance(await provider.open("en-IN", 16000), SilentTTS)
    await asyncio.sleep(0)
