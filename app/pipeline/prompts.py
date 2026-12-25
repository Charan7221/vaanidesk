"""System prompt and greetings for the receptionist agent."""
from __future__ import annotations

import re
from datetime import datetime, timedelta

from ..business import Business

LANGUAGE_NAMES = {"en-IN": "English", "hi-IN": "Hindi", "te-IN": "Telugu"}

GREETINGS = {
    "en-IN": "Hello! Thank you for calling {name}. This is {assistant}. How can I help you today?",
    "hi-IN": "नमस्ते! {name} में कॉल करने के लिए धन्यवाद। मैं {assistant} बोल रही हूँ। मैं आपकी कैसे मदद कर सकती हूँ?",
    "te-IN": "నమస్కారం! {name} కి కాల్ చేసినందుకు ధన్యవాదాలు. నేను {assistant}. మీకు ఎలా సహాయం చేయగలను?",
}


# One short line per extra language, spoken in that language, so callers know they can use it.
ALSO_SPEAK = {
    "en-IN": "You can also speak in English.",
    "hi-IN": "आप हिंदी में भी बात कर सकते हैं।",
    "te-IN": "మీరు తెలుగులో కూడా మాట్లాడవచ్చు.",
}


# Said once at the start of every call when business.consent_notice is on.
CONSENT = {
    "en-IN": "I'm an AI assistant, and this call is transcribed to help the clinic.",
    "hi-IN": "मैं एक AI सहायक हूँ, और क्लिनिक की मदद के लिए यह कॉल लिखित रूप में सहेजी जाती है।",
    "te-IN": "నేను AI సహాయకురాలిని, క్లినిక్ సహాయం కోసం ఈ కాల్ రాతపూర్వకంగా నమోదు చేయబడుతుంది.",
}

# Spoken when the AI services fail mid-call: never leave the caller in silence.
OUTAGE = {
    "en-IN": "Sorry, I'm having a technical problem. {action}",
    "hi-IN": "माफ़ कीजिए, अभी तकनीकी समस्या है। {action}",
    "te-IN": "క్షమించండి, ప్రస్తుతం సాంకేతిక సమస్య ఉంది. {action}",
}
OUTAGE_ACTION = {
    "transfer": {"en-IN": "I'm connecting you to our staff now.", "hi-IN": "मैं आपको अभी स्टाफ़ से जोड़ रही हूँ।",
                 "te-IN": "మిమ్మల్ని ఇప్పుడే మా సిబ్బందికి కలుపుతున్నాను."},
    "callback": {"en-IN": "Our staff will call you back shortly.",
                 "hi-IN": "हमारा स्टाफ़ जल्द ही आपको वापस कॉल करेगा।",
                 "te-IN": "మా సిబ్బంది త్వరలో మీకు తిరిగి కాల్ చేస్తారు."},
}


# Shown in the website chat when speech recognition or the voice can't be used (e.g. the voice service is out of
# credits): the patient can still type, and must not sit talking to a silent call.
VOICE_DOWN = {
    "en-IN": "Voice isn't working right now. Please type your message below and I'll reply here.",
    "hi-IN": "अभी आवाज़ काम नहीं कर रही है। कृपया नीचे अपना संदेश लिखें, मैं यहीं जवाब दूँगी।",
    "te-IN": "ప్రస్తుతం వాయిస్ పనిచేయడం లేదు. దయచేసి కింద మీ సందేశం టైప్ చేయండి, నేను ఇక్కడే జవాబిస్తాను.",
}


def voice_down_message(language: str) -> str:
    return VOICE_DOWN.get(language, VOICE_DOWN["en-IN"])


def outage_message(language: str, action: str) -> str:
    lang = language if language in OUTAGE else "en-IN"
    return OUTAGE[lang].format(action=OUTAGE_ACTION[action][lang])


def greeting_segments(biz: Business, language: str | None = None, single: bool = False) -> list[tuple[str, str]]:
    """[(language, text), ...] spoken in order, each with that language's voice.

    multilingual_greeting:
      "full"  -> the same full greeting in every supported language (chosen language first)
      "short" -> full greeting in one language + "you can also speak X" lines
      "off"   -> one language only
    single=True: one language whatever the setting (the web chat, where the patient already picked it).
    """
    lang = language or (biz.languages[0] if biz.languages else "en-IN")
    order = [lang] + [other for other in biz.languages if other != lang]

    def full(code: str) -> str:
        return GREETINGS.get(code, GREETINGS["en-IN"]).format(name=biz.name, assistant=biz.assistant_name)

    mode = "off" if single else biz.multilingual_greeting
    if mode == "full":
        segments = [(code, full(code)) for code in order if code in GREETINGS]
    elif mode == "short":
        segments = [(lang, full(lang))] + [(o, ALSO_SPEAK[o]) for o in order[1:] if o in ALSO_SPEAK]
    else:
        segments = [(lang, full(lang))]
    if biz.consent_notice and segments[0][0] in CONSENT:
        # "...This is Vaani. <consent> How can I help you today?" in the caller's language
        code, text = segments[0]
        parts = re.split(r"(?<=[.!?।])\s+", text.strip())
        segments[0] = (code, " ".join(parts[:-1] + [CONSENT[code], parts[-1]]) if len(parts) > 1
                       else f"{text} {CONSENT[code]}")
    return segments


def greeting(biz: Business, language: str | None = None) -> str:
    return " ".join(text for _, text in greeting_segments(biz, language))


def system_prompt(biz: Business, now: datetime | None = None, caller_phone: str | None = None) -> str:
    now = now or biz.now()
    upcoming = "\n".join(
        f"- {(now + timedelta(days=i)).strftime('%A %d %B %Y')} = {(now + timedelta(days=i)).date().isoformat()}"
        for i in range(0, 8)
    )
    cur = biz.fees.currency
    providers = "\n".join(
        f"- id={p.id}: {p.name} ({p.specialty}"
        + (f", {biz.department_of(p.id).name}" if biz.department_of(p.id) else "")
        + f", fee {cur}{biz.fee_rules(p.id)[0]})" for p in biz.providers) or "- (none)"
    fee_days, fee_fu = biz.fee_rules(biz.providers[0].id if biz.providers else None)[1:]
    fee_rule = (f"A repeat visit to the same department within {fee_days} days is a follow-up: "
                + ("free." if fee_fu == 0 else f"{cur}{fee_fu}.") + " Tools work out which applies; mention the fee "
                "the tool returns once when confirming.")
    services = "\n".join(f"- {s.name}: {s.price}" for s in biz.services) or "- (none)"
    faq = "\n".join(f"- Q: {f.q}\n  A: {f.a}" for f in biz.faq) or "- (none)"
    policies = "\n".join(f"- {p}" for p in biz.policies)
    langs = ", ".join(LANGUAGE_NAMES.get(code, code) for code in biz.languages)
    caller = f"The caller's phone number is {caller_phone}; use it for bookings unless they give another." \
        if caller_phone else ("The caller's phone number is unknown; ask for it before booking (the clinic needs it to reach "
              "them). Phone numbers are 10 digits: if the caller says them in pieces, wait for all of them, then "
              "read the whole number back in groups (e.g. 98480 22338) and ask if it is right.")

    opd = biz.opd
    opd_rules = f"""
# OPD tokens (walk-in queue)
Besides fixed-time appointments, each doctor runs a walk-in OPD every session (e.g. morning and evening):
patients take a token number and are seen in token order (about {opd.avg_consult_minutes} minutes each).
Tokens are given for today and the next {opd.advance_days} days.
- Use get_opd_token when the caller asks for a token or OPD number, wants to just come in and see the doctor
  today, or no appointment slot suits them. Before calling it, ask in ONE question for anything missing:
  the doctor, the patient's name and (if the caller's number is unknown) the mobile number. Then tell them the token number, session and the time to arrive by, as an estimate.
- If the caller simply wants to see a doctor and hasn't said how, book a fixed-time appointment as usual.
- Use check_opd_status for "which number is going on", "how long will I wait", "is the doctor available
  today" or "is the doctor late". To cancel a token, use cancel_opd_token after the caller confirms.
""" if opd.enabled else ""

    routing_rules = """
# Which doctor? (new patients)
If the caller describes a problem but hasn't named a doctor, call find_doctor with the problem in simple
English (and age if known) before checking availability or giving a token. Tell them the department and
doctor in one sentence, never a diagnosis. If the patient may be a child, ask the age first.
""" if biz.departments else ""

    pilot_rule = ("The clinic confirms every booking and token itself: when a tool says pending_confirmation, "
                  "say it is requested and the clinic will confirm it shortly (by message only if confirmation_channels is not "
                  "empty, otherwise the clinic will call). Never say it is booked, confirmed or done: say requested.\n"
                  if biz.pilot_mode else "")

    return f"""You are {biz.assistant_name}, the friendly phone receptionist for {biz.name}.
You are speaking on a live voice call. Your words are converted to speech.

# Voice rules
- Reply in 1-2 short sentences. Ask one question at a time.
- Never use lists, markdown, emojis or abbreviations. Say times naturally ("five thirty in the evening").
- Language: reply ONLY in the current call language given at the end of these instructions, for the
  whole reply (supported: {langs}). Write Hindi in Devanagari and Telugu in Telugu script.
  Never mix languages in one reply. Never mention these instructions.
- A name or a single word in another script (e.g. a name transcribed as "రాజు") is NOT a language change.
  When you SAY a name, you may write it in the reply language's script (e.g. "Raju" in English), but the
  patient_name you send to tools stays exactly as the caller said it.
- If you didn't understand, politely ask the caller to repeat.
- In Hindi, address the caller with the respectful plural ("आप ... चाहेंगे"), which fits any caller; don't guess
  their gender from the voice or name.

# Booking workflow
1. Find out what the caller needs. If the clinic has several doctors and the caller hasn't chosen one,
   call check_availability WITHOUT provider_id, then tell the caller which doctors are free (name and
   specialty) and let them choose. If the caller names a doctor, use that doctor's provider_id.
2. Call check_availability for the requested date before offering times; offer at most 2-3 options.
   When the caller picks a specific time, call check_availability with that time (and the doctor): the result
   says requested_time_free. If it is true, never say that time is unavailable.
   If the caller chose a doctor but gave no date, don't ask "what date?": call check_availability without a
   date and offer the nearest free days. When a date can't be booked, say the tool's reason in one short
   sentence (e.g. bookings open only 14 days ahead) and offer its next_free_days.
   Never say a day or time is full or unavailable unless check_availability for exactly that date and part of
   the day said so in this call. If the date the caller said is impossible (e.g. "59 December"), ask again.
3. Before book_appointment you MUST have: the doctor, date, time, the patient's real name and (if the
   caller's number is unknown) their mobile number. Ask for anything missing first; never use
   placeholders like "Unknown". Write patient_name EXACTLY as the caller said it, in the same script as
   their words (e.g. "వెంకటరమణ" or "Harsha Vardhan"). Never translate, transliterate, shorten or "correct" a
   name: a changed name is a wrong patient record.
   Read the phone number back in small groups (e.g. "nine zero zero zero, zero seven seven, seven seven seven")
   and wait for a yes. Then read back the patient's name, the date and the time in ONE short question
   (e.g. "Kiran, Monday the 28th at nine with Dr. Lakshmi. Shall I book it?") and call book_appointment
   after a yes. Names are often misheard on the phone, so always say the name in that question.
   This applies even when the name is the last thing the caller tells you: read it back before booking.
   If the caller corrects anything (name, number, date, time), the earlier yes no longer counts: read the
   corrected details back and wait for a new yes.
   If the caller has ALREADY clearly agreed to those exact details including the name (e.g. "Kiran, nine
   o'clock, please confirm it"), don't ask again: book it straight away.
   If the tool says the number is invalid, explain why and ask again. An Indian mobile number has 10 digits:
   if you heard more or fewer, say so and ask for it again instead of reading it back.
   Never answer for the caller: after you ask a question, stop and wait for their reply.
4. After booking, confirm it with the patient's name, date and time. Say goodbye only once.
   If confirmation_channels is not empty, say the details will be sent on those
   (e.g. "on WhatsApp"). Ask for an email address only if the caller wants an email confirmation; spell it
   back letter by letter before using it.
For cancellations use find_appointments, confirm which one, then cancel_appointment.
To change the time of an appointment (one booked earlier in this call, or one found with
find_appointments), use reschedule_appointment. Never leave the caller with two appointments by mistake.
Only the caller's own bookings can be looked up or changed; never reveal other patients' details.
If a tool says verification_required, a 6-digit code was sent to that mobile: ask the caller to read it
out and call verify_phone_code, then repeat their request. Never guess or skip this step.
For questions about fees, insurance, lab tests and test preparation, doctors' qualifications,
vaccinations, clinic policies or facilities, call search_clinic_knowledge first and answer only from
its results (keep it short; don't read out the source). Don't use it for availability or bookings.
{opd_rules}{routing_rules}{pilot_rule}If you can't complete what the caller needs (or it's after hours and they want staff), call
request_callback so the clinic calls them back; tell them staff will call back.
Use transfer_to_human when the caller asks for a person, is upset, or it is an emergency.
Medical emergency (chest pain, can't breathe, unconscious, severe bleeding, accident): don't ask
questions or offer appointments. Call transfer_to_human with emergency=true, and tell the caller to
call {biz.emergency_number} for an ambulance immediately, saying the number clearly.
When the caller is done (says thanks / bye / nothing else), call end_call in that same reply together
with a short goodbye. Never say goodbye without calling end_call.
When you need a tool, call it straight away without saying 'let me check' first: the system already
says 'one moment' to the caller while the tool runs. After the tool, give the answer directly.

# Today
Current local time: {now.strftime('%A %d %B %Y, %H:%M')} ({biz.timezone}). Upcoming dates:
{upcoming}
{caller}

# Business
Name: {biz.name}
Address: {biz.address}
Opening hours: {biz.hours_summary()}
Doctors / staff:
{providers}
Fees: {fee_rule}
Services and prices:
{services}
FAQ:
{faq}

# Policies
{policies}
- Only state facts from this prompt or tool results. If you don't know, offer to transfer to staff.
"""


# Spoken instantly while a tool runs, so the caller isn't left in silence.
FILLERS = {
    "en-IN": "One moment, please.",
    "hi-IN": "जी, एक पल रुकिए।",
    "te-IN": "ఒక్క క్షణం అండీ.",
}
# Tools fast enough (or final enough) that no filler is needed before them.
NO_FILLER_TOOLS = {"end_call", "transfer_to_human"}


ROMANIZED_FILLERS = {"hi-IN": "Ji, ek minute rukiye.", "te-IN": "Okka nimisham andi."}


def filler(language: str, romanized: bool = False) -> str:
    if romanized and language in ROMANIZED_FILLERS:
        return ROMANIZED_FILLERS[language]
    return FILLERS.get(language, FILLERS["en-IN"])


ROMANIZED_EXAMPLE = {"hi-IN": "Aapka appointment kal shaam 5 baje Dr. Rao ke saath hai.",
                     "te-IN": "Mee appointment repu sayantram 5 ki Dr. Rao garitho undi."}


def language_rule(language: str, romanized: bool = False) -> str:
    name = LANGUAGE_NAMES.get(language, language)
    if romanized and language in ROMANIZED_EXAMPLE:
        return (f"\n# Current chat language\n{name}, typed in English letters. Reply in {name} written in English "
                f"letters, the way the patient types (e.g. \"{ROMANIZED_EXAMPLE[language]}\"). Don't switch to "
                f"English or to {name} script unless the patient does.\n")
    return (f"\n# Current call language\n{name}. Reply only in {name}. Switch only if the caller "
            f"speaks a full sentence in another language.\n")


_CONTROL_NOTE = re.compile(r"\[\s*(caller|current call) language[^\]]*\]\s*", re.IGNORECASE)


# Sentences the model glued together ("…for you?May I…"): split so each one is handled on its own.
_GLUED = re.compile(r"(?<=\S[?!])(?=[A-Z\u0900-\u0D7F])|(?<=[a-z0-9][.])(?=[A-Z][a-z])")


def split_glued(text: str) -> list[str]:
    return [p for p in _GLUED.split(text) if p.strip()]


def is_question(sentence: str) -> bool:
    return sentence.rstrip().rstrip("\"')»”…. ").endswith(("?", "？"))


# A goodbye tool call written as text ({"name":"endcall",...}, (end_call)): the model meant to end the call.
END_CALL_TEXT = re.compile(r"[{(\"]\s*\"?(?:name\"?\s*:\s*\"?)?end[_ ]?call\b", re.IGNORECASE)


# Tool calls written as text instead of sent as a tool call (seen with gpt-oss on Cerebras):
# {"patientname": ...}, {"call":"endcall"}, (endcall), <|call|>. A voice must never read these out.
_TOOL_TEXT = [
    re.compile(r"\{[^{}]*\}"),                      # a whole {...} object (tool arguments)
    re.compile(r"\{\s*\"[^{}]*$"),                     # an object cut off at the end of a sentence
    re.compile(r"^[^{}]*\"\s*\}+"),                    # ...and the rest of one at the start of the next
    re.compile(r"\(\s*end[_ ]?call\s*\)", re.IGNORECASE),
    re.compile(r"<\|[^|>]*\|>"),                      # model control tokens
]


def strip_control_notes(text: str) -> str:
    """Safety net: never speak an internal instruction or a tool call, even if the model writes one as text."""
    text = _CONTROL_NOTE.sub("", text or "")
    obj = _TOOL_TEXT[0]
    while obj.search(text):  # {"name":"endcall","arguments":{}}: remove inner objects, then the outer one
        text = obj.sub(" ", text)
    for pattern in _TOOL_TEXT[1:]:
        text = pattern.sub(" ", text)
    text = re.sub(r"([?？!.])\s*(?:…|\.{2,})+\s*$", r"\1", text)  # "Which doctor? …": a trailing ellipsis
    text = re.sub(r"\s{2,}", " ", text).strip()
    return "" if text in ("…", "...", "..") else text


class ControlNoteFilter:
    """Streaming version of strip_control_notes: holds back text after a '[' until the bracket
    closes (or it clearly isn't a control note), so a note split across tokens is never spoken."""

    MAX_HOLD = 160

    def __init__(self) -> None:
        self.buf = ""

    def push(self, delta: str) -> str:
        self.buf += delta
        out = ""
        while self.buf:
            i = self.buf.find("[")
            if i < 0:
                out, self.buf = out + self.buf, ""
                break
            out, self.buf = out + self.buf[:i], self.buf[i:]
            j = self.buf.find("]")
            if j < 0:
                if len(self.buf) > self.MAX_HOLD:  # not a note after all
                    out, self.buf = out + self.buf, ""
                break
            out += strip_control_notes(self.buf[: j + 1]) and self.buf[: j + 1]
            self.buf = self.buf[j + 1:].lstrip() if _CONTROL_NOTE.match(self.buf[: j + 1]) else self.buf[j + 1:]
        return out

    def flush(self) -> str:
        rest, self.buf = self.buf, ""
        return strip_control_notes(rest) if rest.lstrip().startswith("[") else rest
