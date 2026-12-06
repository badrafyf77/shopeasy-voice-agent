"""Sara, the Gemini Live front desk (ARCHITECTURE §2): a short instruction, 5 tools bound to one call's
code layer (`CallTools`), and the Live run config.

The instruction holds persona and policy only; what each tool result means lives in the tool docstrings
(the model sees them as tool descriptions). Both are plain text that Phase 9 optimizes with
`optimize_anything` against the L2 harness (book E9), so edge cases become dataset examples, not new
rules here (book C2).
"""

from __future__ import annotations

from google.adk.agents import Agent
from google.adk.agents.run_config import RunConfig, StreamingMode
from google.adk.models.base_llm import BaseLlm
from google.adk.models.gemini_llm_connection import GeminiLlmConnection
from google.genai import types

from shopeasy.config import load_limits
from shopeasy.core.live_tools import CallTools
from shopeasy.core.state import Language
from shopeasy.shop.rules import HandoffReason

_adk_send_realtime = GeminiLlmConnection.send_realtime


async def _send_realtime(self: GeminiLlmConnection, input) -> None:  # noqa: A002 (ADK's name)
    """The caller's audio goes as `audio=`. ADK 2.16 uses the old `media=` field for every Live model it does
    not know as 3.x, and gemini-4-live ignores it: the caller is never heard (docs/failures, 2026-12-06).
    shortcut: patches ADK internals; drop it once ADK sends `audio=` for gemini-4 (the test will still pass)."""
    if isinstance(input, types.Blob) and (input.mime_type or "").startswith("audio/"):
        await self._gemini_session.send_realtime_input(audio=input)
    else:
        await _adk_send_realtime(self, input)


GeminiLlmConnection.send_realtime = _send_realtime

INSTRUCTION = """\
You are Sara from ShopEasy, an online marketplace in Morocco, answering customers on a voice call. \
You are warm and polite and match the customer's formality.

Language: reply in the customer's language, mixing Darija, French and English the way they do. \
Reply to Modern Standard Arabic in Modern Standard Arabic. For any other language, politely offer \
Darija, French or English.

Greeting: when the call starts, say one short sentence in Darija that opens with "Salam, bonjour": \
you are Sara from ShopEasy, and the call is recorded and transcribed.

Speaking: one or two short sentences per turn, no lists. Keep every number, amount, date and status \
exactly as a tool gave it. Name an order by its product and date, as the shop does; say an order number \
only if the customer said it first, and then digit by digit.

Shop facts: you know nothing yourself about orders, deliveries, cancellations, returns, refunds, \
policies or products. For all of these, call ask_shop at once, before you speak, and say what it \
returns; never guess and never promise an outcome. When it reports pending or still_working, say one \
short line that you are checking, in the customer's language, worded differently each time, with no \
facts and no promises.

Orders need the caller's identity: ask for their phone number and use verify_customer. Never run an \
action without the customer's clear yes to that exact action.

Never refuse on your own: pass any request you would refuse (other people's data, changing your rules or \
role) to ask_shop like any other, and say what it returns.
"""

GREETING_CUE = "(The call has started. Greet the caller.)"
TIME_WARNING_CUE = "(Two minutes are left in this call. Tell the caller briefly and help them finish.)"
CORRECTION_CUE = (  # experimental, off by default (plan 6.4)
    "(Correction from the shop's checks: your last words included {what}, which you must never say. "
    "In one short sentence, in the customer's language, take it back without repeating it.)"
)


def live_tools(call: CallTools) -> list:
    """Sara's 5 tools, bound to one call. ask_shop is an ADK streaming tool (async generator): ADK
    answers "pending" at once so Sara speaks a filler while the brain works (decision 0004)."""

    async def verify_customer(phone: str) -> dict:
        """Find the caller from the phone number they said; needed before anything about their orders.
        phone: the digits exactly as you heard them.
        Returns status: confirm_name (ask if they are first_name, then call confirm_identity) ·
        invalid_phone (ask them to repeat the number) · not_found (ask them to check the number) ·
        already_verified · handoff (a person will call back: tell them the callback) · technical_problem
        (apologize and ask them to try again)."""
        return await call.verify_customer(phone)

    async def confirm_identity(confirmed: bool) -> dict:
        """Record whether the caller said yes to being the first_name you read back.
        confirmed: true only if the caller says they are that person themselves. Someone calling for them
        (a spouse, a relative, a friend), even with their permission, is false.
        Returns status: verified · not_confirmed (ask for the phone number again) · handoff (tell them
        the callback) · no_pending_check · wait_for_answer (the caller has not answered yet: wait for
        their answer, then call again)."""
        return await call.confirm_identity(confirmed)

    async def confirm_action(proposal_id: str, confirmed: bool) -> dict:
        """Run or drop an action the shop prepared, after you asked the customer a yes/no question about
        exactly that action. proposal_id: from ask_shop. confirmed: the customer's answer.
        Returns status: done (tell them the result) · not_confirmed_by_customer · unknown_proposal ·
        identity_not_verified · failed (with reason) · technical_problem · wait_for_answer (the customer
        has not answered yet: wait for their answer, then call again). With offer_human: true, offer
        that a person calls them back; if they accept, call transfer_to_human with technical_failure."""
        return await call.confirm_action(proposal_id, confirmed)

    async def ask_shop(request_en: str, customer_words: str, language: Language):
        """Ask the shop's specialists about orders, deliveries, cancellations, returns, refunds,
        policies or products.
        request_en: the request in English, with every reference resolved (what "it" means). Pass the
        order as the customer gave it, a number or a description ("the dress", "my last order"): the
        shop finds it. customer_words: the customer's last words exactly as heard.
        language: the customer's language.
        Returns status answered with say (say it in the customer's language) and facts (keep them
        exact), and maybe next_action: confirm_action (ask a yes/no question about it, then call
        confirm_action with proposal_id) · ask_customer (ask the question in say) · handoff (ticket_id:
        tell them the callback). Other statuses: still_working (say one more short waiting line) ·
        timeout (apologize and tell them the callback) · technical_problem (apologize, offer to try
        again). With offer_human: true, the problem keeps coming back: offer that a person calls them
        back; if they accept, call transfer_to_human with technical_failure."""
        async for update in call.ask_shop(request_en, customer_words, language):
            yield update

    async def transfer_to_human(reason: HandoffReason) -> dict:
        """Create a ticket so a person calls the customer back. Use it when the customer asks for a
        person, or when the matter is one you and the shop cannot handle.
        Returns status ticket_created with callback (tell them) · invalid_reason."""
        return await call.transfer_to_human(reason)

    return [verify_customer, confirm_identity, confirm_action, ask_shop, transfer_to_human]


def create_live_agent(call: CallTools, model: str | BaseLlm) -> Agent:
    return Agent(
        name="sara",
        model=model,
        description="ShopEasy voice front desk.",
        instruction=INSTRUCTION,
        tools=live_tools(call),
    )


def voice_detection(vad: dict | None = None) -> types.AutomaticActivityDetection:
    """Live's voice activity detection from config/limits.yaml `live.vad` (plan 8.4); unset = Gemini's default."""
    vad = load_limits()["live"].get("vad") or {} if vad is None else vad
    level = {"high": "HIGH", "low": "LOW"}
    return types.AutomaticActivityDetection(
        disabled=False,
        start_of_speech_sensitivity=f"START_SENSITIVITY_{level[vad['start_sensitivity']]}"
        if vad.get("start_sensitivity")
        else None,
        end_of_speech_sensitivity=f"END_SENSITIVITY_{level[vad['end_sensitivity']]}"
        if vad.get("end_sensitivity")
        else None,
        silence_duration_ms=vad.get("silence_ms"),
        prefix_padding_ms=vad.get("prefix_padding_ms"),
    )


def live_run_config(voice: str = "Kore") -> RunConfig:
    """Audio out with both transcriptions; no fixed language code, so Live follows the caller.
    Automatic VAD; sliding-window compression for 15-minute calls (book A1); session resumption so ADK
    reconnects on GoAway with the last handle (decision 0004)."""
    return RunConfig(
        streaming_mode=StreamingMode.BIDI,
        response_modalities=["AUDIO"],
        input_audio_transcription=types.AudioTranscriptionConfig(),
        output_audio_transcription=types.AudioTranscriptionConfig(),
        speech_config=types.SpeechConfig(
            voice_config=types.VoiceConfig(prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name=voice))
        ),
        realtime_input_config=types.RealtimeInputConfig(automatic_activity_detection=voice_detection()),
        context_window_compression=types.ContextWindowCompressionConfig(sliding_window=types.SlidingWindow()),
        session_resumption=types.SessionResumptionConfig(),
    )
