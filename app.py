
"""Kural AI: Tamil and English hospital voice support agent."""

import base64
import binascii
import logging
import re
import uuid

from enum import Enum
from pathlib import Path
from typing import Any

from fastapi import (
    FastAPI,
    File,
    Form,
    HTTPException,
    Response,
    UploadFile,
    status,
)
from pydantic import BaseModel, Field
from sarvamai import AsyncSarvamAI
from sarvamai.core.api_error import ApiError

from config import SARVAM_API_KEY
from intent_engine import detect_intent
from knowledge_base import search_knowledge_base

from escalation_engine import (
    detect_human_request,
    detect_unresolved_message,
    should_escalate,
    create_staff_summary,
    save_escalation_case,
    get_escalation_message,
)


# ---------------------------------------------------------------
# LOGGING
# ---------------------------------------------------------------

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
    force=True,
)

logger = logging.getLogger("kural_ai")


# ---------------------------------------------------------------
# SETTINGS
# ---------------------------------------------------------------

APP_NAME = "Kural AI"
APP_VERSION = "2.5.4"

STT_MODEL = "saaras:v4"
STT_MODE = "codemix"
STT_LANGUAGE = "unknown"

TTS_MODEL = "bulbul:v3"
TTS_TAMIL_SPEAKER = "gokul"
TTS_ENGLISH_SPEAKER = "shubh"
TTS_CODEC = "wav"

MAX_AUDIO_BYTES = 10 * 1024 * 1024
MAX_TTS_TEXT_LENGTH = 2500

AUDIO_CONTENT_TYPES = {
    ".wav": "audio/wav",
    ".mp3": "audio/mpeg",
    ".m4a": "audio/mp4",
}

RELEVANCE_THRESHOLD = 0.45
CONFIDENCE_THRESHOLD = 0.50
MAX_UNRESOLVED_TURNS = 2

SESSION_STATES: dict[str, dict[str, Any]] = {}


# ---------------------------------------------------------------
# REPLIES
# ---------------------------------------------------------------

EMERGENCY_REPLIES = {
    "ta": (
        "இது அவசரநிலையாக இருந்தால், இந்தியாவில் உடனடியாக "
        "108 ஆம்புலன்ஸ் சேவையை அழைக்கவும் அல்லது அருகிலுள்ள "
        "மருத்துவமனையின் அவசர சிகிச்சைப் பிரிவுக்குச் செல்லவும். "
        "AI பதிலுக்காகக் காத்திருக்க வேண்டாம்."
    ),
    "en": (
        "If this is an emergency, call 108 immediately in India or visit the "
        "nearest hospital emergency department. Do not wait for an AI response."
    ),
}

FALLBACK_REPLIES = {
    "ta": (
        "மன்னிக்கவும். உங்கள் கேள்விக்கான தகவல் எங்கள் மருத்துவமனை "
        "தகவல் தொகுப்பில் இல்லை. தயவுசெய்து மருத்துவமனை வரவேற்பு "
        "மையத்தைத் தொடர்புகொள்ளவும்."
    ),
    "en": (
        "Sorry, that information is not available in our hospital records. "
        "Please contact the hospital reception desk."
    ),
}

NO_SPEECH_REPLY = (
    "உங்கள் குரலைத் தெளிவாகக் கேட்கவில்லை. மீண்டும் பேசவும். "
    "அவசரநிலை என்றால் உடனடியாக 108 ஐ அழைக்கவும்.\n\n"
    "We could not hear you clearly. Please speak again. "
    "In an emergency, call 108 immediately."
)


# ---------------------------------------------------------------
# LANGUAGE AND EMERGENCY DETECTION
# ---------------------------------------------------------------

TAMIL_SCRIPT = re.compile(r"[\u0B80-\u0BFF]")

ENGLISH_REQUEST = re.compile(
    r"\b(in english(?![- ]speaking)|english please)\b"
    r"|ஆங்கிலத்தில்|இங்கிலீஷ்ல|இங்கிலிஷ்ல",
    re.IGNORECASE,
)

EMERGENCY_WORDS = re.compile(
    r"\b(emergency|ambulance|chest pain|heart attack|stroke|unconscious|"
    r"not breathing|can(?:no|')t breathe|difficulty breathing|"
    r"(?:heavy|severe) bleeding|bleeding heavily|accident|poison\w*|"
    r"seizure|suicid\w*)\b"
    r"|அவசர|ஆம்புலன்ஸ்|நெஞ்சு வலி|மூச்சு விட முடிய|மூச்சுத்திணறல்|"
    r"மயக்கம்|இரத்தப்போக்கு|ரத்தப்போக்கு|மாரடைப்பு|விபத்து|விஷம்|"
    r"வலிப்பு|தற்கொலை",
    re.IGNORECASE,
)


def reply_language(transcript: str, detected: str | None) -> str:

    if ENGLISH_REQUEST.search(transcript):
        return "en"

    if TAMIL_SCRIPT.search(transcript):
        return "ta"

    return "ta" if (detected or "").startswith("ta") else "en"


def safe_float(value: Any, default: float = 0.0) -> float:

    try:
        return float(value)
    except (TypeError, ValueError):
        return default


# ---------------------------------------------------------------
# RESPONSE SCHEMAS
# ---------------------------------------------------------------

class ResponseSource(str, Enum):
    EMERGENCY = "emergency_priority"
    KNOWLEDGE_BASE = "hospital_knowledge_base"
    FALLBACK = "fallback"
    NO_SPEECH = "no_speech"
    ESCALATION = "human_escalation"


class TranscriptionResponse(BaseModel):
    status: str = "success"
    session_id: str | None = None
    language: str | None = None
    reply_language: str | None = None
    transcript: str
    intent: str | None = None
    confidence: Any = None
    matched_category: str | None = None
    matched_question: str | None = None
    relevance_score: float = 0
    response_source: ResponseSource
    reply: str
    escalation_required: bool = False
    escalation_status: str = "not_required"
    escalation_reasons: list[str] = Field(default_factory=list)
    staff_handoff: dict[str, Any] | None = None


class SpeakRequest(BaseModel):
    text: str
    language: str = "ta"


# ---------------------------------------------------------------
# APPLICATION
# ---------------------------------------------------------------

app = FastAPI(
    title=f"{APP_NAME} - Tamil Hospital Voice Support Agent",
    description="AI-powered Tamil and English Hospital Support Assistant",
    version=APP_VERSION,
)

client = AsyncSarvamAI(
    api_subscription_key=SARVAM_API_KEY,
    timeout=30.0,
)


# ---------------------------------------------------------------
# AUDIO SERVICES
# ---------------------------------------------------------------

async def read_audio(file: UploadFile) -> tuple[str, bytes, str]:

    filename = file.filename or ""

    content_type = AUDIO_CONTENT_TYPES.get(
        Path(filename).suffix.lower()
    )

    if content_type is None:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            "Please upload a WAV, MP3 or M4A audio file.",
        )

    data = await file.read(MAX_AUDIO_BYTES + 1)

    if not data:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            "Uploaded audio file is empty.",
        )

    if len(data) > MAX_AUDIO_BYTES:
        raise HTTPException(
            413,
            "Audio file exceeds the 10 MB limit.",
        )

    return filename, data, content_type


async def transcribe(
    audio: tuple[str, bytes, str],
) -> tuple[str, str | None]:

    try:
        result = await client.speech_to_text.transcribe(
            file=audio,
            model=STT_MODEL,
            mode=STT_MODE,
            language_code=STT_LANGUAGE,
        )

    except ApiError as error:
        logger.exception(
            "Sarvam STT API error: status=%s",
            getattr(error, "status_code", "unknown"),
        )

        if getattr(error, "status_code", None) == 429:
            raise HTTPException(
                503,
                "Speech service is busy. Please try again shortly.",
            ) from error

        raise HTTPException(
            502,
            "Speech service request failed.",
        ) from error

    except Exception as error:
        logger.exception("Could not reach speech service")
        print("SARVAM STT ERROR:", repr(error), flush=True)

        raise HTTPException(
            502,
            "Speech service is unavailable.",
        ) from error

    return (
        (result.transcript or "").strip(),
        result.language_code,
    )


# ---------------------------------------------------------------
# CONVERSATION ESCALATION
# ---------------------------------------------------------------

def process_escalation(
    transcript: str,
    session_id: str,
    intent_name: str,
    confidence: float,
    relevance_score: float,
    matched_category: str | None,
    language: str,
) -> dict[str, Any]:

    state = SESSION_STATES.setdefault(
        session_id,
        {
            "unresolved_turns": 0,
            "conversation_history": [],
        },
    )

    state["conversation_history"].append({
        "patient_message": transcript,
        "intent": intent_name,
    })

    if (
        detect_unresolved_message(transcript)
        or relevance_score < RELEVANCE_THRESHOLD
    ):
        state["unresolved_turns"] += 1
    else:
        state["unresolved_turns"] = 0

    decision = should_escalate(
        transcript=transcript,
        confidence=confidence,
        relevance_score=relevance_score,
        unresolved_turns=state["unresolved_turns"],
        confidence_threshold=CONFIDENCE_THRESHOLD,
        relevance_threshold=RELEVANCE_THRESHOLD,
        max_unresolved_turns=MAX_UNRESOLVED_TURNS,
    )

    if detect_human_request(transcript):
        decision["should_escalate"] = True

        if "patient_requested_human" not in decision["reasons"]:
            decision["reasons"].append("patient_requested_human")

    handoff = None

    if decision["should_escalate"]:

        state["escalation_status"] = "pending"

        handoff = create_staff_summary(
            transcript=transcript,
            intent=intent_name,
            matched_category=matched_category,
            conversation_history=state["conversation_history"],
            escalation_reasons=decision["reasons"],
        )

        if not state.get("case_id"):

            saved_case = save_escalation_case(
                transcript=transcript,
                intent=intent_name,
                matched_category=matched_category,
                conversation_history=state["conversation_history"],
                escalation_reasons=decision["reasons"],
            )

            state["case_id"] = saved_case["case_id"]
            state["escalation_log_saved"] = saved_case["saved"]

        handoff["case_id"] = state.get("case_id")
        handoff["log_saved"] = state.get(
            "escalation_log_saved",
            False,
        )

        logger.warning(
            "Human escalation case %s created for session %s",
            state.get("case_id"),
            session_id,
        )

    else:
        state["escalation_status"] = "not_required"

    return {
        "escalation_required": decision["should_escalate"],
        "escalation_status": state["escalation_status"],
        "escalation_reasons": decision["reasons"],
        "staff_handoff": handoff,
    }


# ---------------------------------------------------------------
# EMERGENCY ESCALATION
# ---------------------------------------------------------------

def process_emergency_escalation(
    transcript: str,
    session_id: str,
    language: str,
) -> dict[str, Any]:

    state = SESSION_STATES.setdefault(
        session_id,
        {
            "unresolved_turns": 0,
            "conversation_history": [],
        },
    )

    state["escalation_status"] = "pending"

    if not state.get("emergency_case_id"):

        saved_case = save_escalation_case(
            transcript=transcript,
            intent="emergency",
            escalation_reasons=["emergency_detected"],
        )

        state["emergency_case_id"] = saved_case["case_id"]
        state["emergency_log_saved"] = saved_case["saved"]

    handoff = create_staff_summary(
        transcript=transcript,
        intent="emergency",
        escalation_reasons=["emergency_detected"],
    )

    handoff["case_id"] = state["emergency_case_id"]
    handoff["log_saved"] = state["emergency_log_saved"]

    logger.critical(
        "EMERGENCY CASE %s - session %s",
        state["emergency_case_id"],
        session_id,
    )

    return {
        "escalation_required": True,
        "escalation_status": "pending",
        "escalation_reasons": ["emergency_detected"],
        "staff_handoff": handoff,
    }


# ---------------------------------------------------------------
# MAIN RESPONSE BUILDER
# ---------------------------------------------------------------

def build_response(
    transcript: str,
    language: str | None,
    session_id: str | None = None,
) -> TranscriptionResponse:

    current_session = session_id or str(uuid.uuid4())

    base = {
        "transcript": transcript,
        "language": language,
        "session_id": current_session,
    }

    if not transcript:
        return TranscriptionResponse(
            **base,
            response_source=ResponseSource.NO_SPEECH,
            reply=NO_SPEECH_REPLY,
        )

    lang = reply_language(transcript, language)
    base["reply_language"] = lang

    # Emergency keyword priority
    if EMERGENCY_WORDS.search(transcript):

        logger.warning(
            "Emergency keyword detected in session %s",
            current_session,
        )

        emergency = process_emergency_escalation(
            transcript=transcript,
            session_id=current_session,
            language=lang,
        )

        return TranscriptionResponse(
            **base,
            intent="emergency",
            confidence=1.0,
            response_source=ResponseSource.EMERGENCY,
            reply=EMERGENCY_REPLIES[lang],
            **emergency,
        )

    intent_result = detect_intent(transcript)

    intent_name = intent_result.get("intent", "unknown")

    confidence = safe_float(
        intent_result.get("confidence"),
        default=1.0,
    )

    base.update(
        intent=intent_name,
        confidence=confidence,
    )

    # Emergency intent priority
    if intent_name == "emergency":

        logger.warning(
            "Emergency intent detected in session %s",
            current_session,
        )

        emergency = process_emergency_escalation(
            transcript=transcript,
            session_id=current_session,
            language=lang,
        )

        return TranscriptionResponse(
            **base,
            response_source=ResponseSource.EMERGENCY,
            reply=EMERGENCY_REPLIES[lang],
            **emergency,
        )

    # Patient requests human assistance
    if detect_human_request(transcript):

        escalation = process_escalation(
            transcript=transcript,
            session_id=current_session,
            intent_name=intent_name,
            confidence=confidence,
            relevance_score=1.0,
            matched_category=None,
            language=lang,
        )

        return TranscriptionResponse(
            **base,
            response_source=ResponseSource.ESCALATION,
            reply=get_escalation_message(lang),
            **escalation,
        )

    # Knowledge base lookup
    faq = search_knowledge_base(transcript)

    relevance_score = safe_float(
        faq.get("relevance_score") if faq else None,
        default=0.0,
    )

    matched_category = faq.get("category") if faq else None
    matched_question = faq.get("question") if faq else None

    answer = None

    if faq:
        answer = faq.get(
            "answer" if lang == "ta" else "answer_en"
        )

    escalation = process_escalation(
        transcript=transcript,
        session_id=current_session,
        intent_name=intent_name,
        confidence=confidence,
        relevance_score=relevance_score,
        matched_category=matched_category,
        language=lang,
    )

    if escalation["escalation_required"]:

        return TranscriptionResponse(
            **base,
            matched_category=matched_category,
            matched_question=matched_question,
            relevance_score=relevance_score,
            response_source=ResponseSource.ESCALATION,
            reply=get_escalation_message(lang),
            **escalation,
        )

    if not answer:

        return TranscriptionResponse(
            **base,
            matched_category=matched_category,
            matched_question=matched_question,
            relevance_score=relevance_score,
            response_source=ResponseSource.FALLBACK,
            reply=FALLBACK_REPLIES[lang],
        )

    return TranscriptionResponse(
        **base,
        matched_category=matched_category,
        matched_question=matched_question,
        relevance_score=relevance_score,
        response_source=ResponseSource.KNOWLEDGE_BASE,
        reply=answer,
        **escalation,
    )


# ---------------------------------------------------------------
# GENERAL ROUTES
# ---------------------------------------------------------------

@app.get("/", tags=["General"])
def home() -> dict[str, str]:

    return {
        "message": f"Welcome to {APP_NAME}!",
        "status": "Tamil Hospital Voice Support Agent is running",
    }


@app.get("/health", tags=["General"])
def health() -> dict[str, str]:

    return {
        "status": "healthy",
        "application": APP_NAME,
        "version": APP_VERSION,
    }


# ---------------------------------------------------------------
# TRANSCRIPTION ROUTE
# ---------------------------------------------------------------

@app.post(
    "/transcribe",
    response_model=TranscriptionResponse,
    tags=["Voice"],
)
async def transcribe_audio(
    file: UploadFile = File(...),
    session_id: str | None = Form(default=None),
) -> TranscriptionResponse:

    try:
        audio = await read_audio(file)

        transcript, language = await transcribe(audio)

        return build_response(
            transcript=transcript,
            language=language,
            session_id=session_id,
        )

    except HTTPException:
        raise

    except Exception as error:
        logger.exception("Request processing failed")

        raise HTTPException(
            500,
            "Kural AI processing failed.",
        ) from error

    finally:
        await file.close()


# ---------------------------------------------------------------
# TEXT TO SPEECH
# ---------------------------------------------------------------

@app.post("/speak", tags=["Voice"])
async def speak(request: SpeakRequest) -> Response:

    text = request.text.strip()
    language = request.language.lower().strip()

    if not text:
        raise HTTPException(
            status_code=400,
            detail="Text cannot be empty.",
        )

    if language not in {"ta", "en"}:
        raise HTTPException(
            status_code=400,
            detail="Language must be 'ta' or 'en'.",
        )

    speaker = (
        TTS_ENGLISH_SPEAKER
        if language == "en"
        else TTS_TAMIL_SPEAKER
    )

    language_code = "en-IN" if language == "en" else "ta-IN"

    try:
        logger.info(
            "TTS request: language=%s speaker=%s characters=%s",
            language,
            speaker,
            len(text),
        )

        result = await client.text_to_speech.convert(
            text=text[:MAX_TTS_TEXT_LENGTH],
            language_code=language_code,
            model=TTS_MODEL,
            speaker=speaker,
            output_audio_codec=TTS_CODEC,
        )

        if not result.audios:
            raise ValueError(
                "Sarvam returned an empty audio list."
            )

        audio = base64.b64decode(
            result.audios[0],
            validate=True,
        )

        if not audio:
            raise ValueError(
                "Decoded audio is empty."
            )

        logger.info(
            "TTS successful: generated %s audio bytes",
            len(audio),
        )

        return Response(
            content=audio,
            media_type="audio/wav",
            headers={
                "Content-Disposition":
                    'inline; filename="kural_reply.wav"'
            },
        )

    except ApiError as error:

        print(
            "SARVAM TTS API ERROR:",
            repr(error),
            flush=True,
        )

        logger.exception(
            "Sarvam TTS API error: status=%s",
            getattr(error, "status_code", "unknown"),
        )

        if getattr(error, "status_code", None) == 429:
            raise HTTPException(
                503,
                "Voice service is busy. Please try again shortly.",
            ) from error

        raise HTTPException(
            502,
            "Sarvam voice generation request failed.",
        ) from error

    except (ValueError, IndexError, binascii.Error) as error:

        print(
            "SARVAM TTS AUDIO ERROR:",
            repr(error),
            flush=True,
        )

        logger.exception("Invalid TTS response")

        raise HTTPException(
            502,
            "Voice service returned invalid audio.",
        ) from error

    except Exception as error:

        print(
            "SARVAM TTS ERROR:",
            repr(error),
            flush=True,
        )

        logger.exception("Text to speech failed")

        raise HTTPException(
            502,
            "Voice reply is unavailable.",
        ) from error
