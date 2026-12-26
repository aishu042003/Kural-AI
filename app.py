
"""Kural AI: Tamil and English hospital voice support agent."""

import base64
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
from pydantic import BaseModel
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
    get_escalation_message,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
)
logger = logging.getLogger("kural_ai")


# ----------------------------------------------------------------
# SETTINGS
# ----------------------------------------------------------------

APP_NAME = "Kural AI"
APP_VERSION = "2.4.0"

STT_MODEL = "saaras:v4"
STT_MODE = "transcribe"
STT_LANGUAGE = "unknown"

TTS_MODEL = "bulbul:v3"
TTS_SPEAKER = "priya"

MAX_AUDIO_BYTES = 10 * 1024 * 1024

AUDIO_CONTENT_TYPES = {
    ".wav": "audio/wav",
    ".mp3": "audio/mpeg",
    ".m4a": "audio/mp4",
}

RELEVANCE_THRESHOLD = 0.45
CONFIDENCE_THRESHOLD = 0.50
MAX_UNRESOLVED_TURNS = 2

# Temporary session storage.
# This is reset whenever the backend restarts.
SESSION_STATES: dict[str, dict[str, Any]] = {}


# ----------------------------------------------------------------
# REPLIES
# ----------------------------------------------------------------

EMERGENCY_REPLIES = {
    "ta": (
        "இது அவசரநிலையாக இருந்தால், உடனடியாக இந்தியாவில் 108 ஆம்புலன்ஸ் "
        "சேவையை அழைக்கவும் அல்லது அருகிலுள்ள மருத்துவமனையின் அவசர சிகிச்சைப் "
        "பிரிவுக்குச் செல்லவும். AI பதிலுக்காகக் காத்திருக்க வேண்டாம்."
    ),
    "en": (
        "If this is an emergency, call 108 immediately in India or visit the "
        "nearest hospital emergency department. Do not wait for an AI response."
    ),
}

FALLBACK_REPLIES = {
    "ta": (
        "மன்னிக்கவும். உங்கள் கேள்விக்கான தகவல் எங்கள் மருத்துவமனை தகவல் "
        "தொகுப்பில் இல்லை. தயவுசெய்து மருத்துவமனை வரவேற்பு மையத்தைத் "
        "தொடர்புகொள்ளவும்."
    ),
    "en": (
        "Sorry, that information is not available in our hospital records. "
        "Please contact the hospital reception desk."
    ),
}

NO_SPEECH_REPLY = (
    "உங்கள் குரல் தெளிவாகக் கேட்கவில்லை. மீண்டும் பேசவும். "
    "அவசரநிலை என்றால் உடனே 108 ஐ அழைக்கவும்.\n\n"
    "We could not hear you clearly. Please speak again. "
    "In an emergency, call 108 immediately."
)


# ----------------------------------------------------------------
# LANGUAGE DETECTION
# ----------------------------------------------------------------

TAMIL_SCRIPT = re.compile(r"[\u0B80-\u0BFF]")

ENGLISH_REQUEST = re.compile(
    r"\b(in english(?![- ]speaking)|english please)\b"
    r"|ஆங்கிலத்தில்|இங்கிலீஷ்ல|இங்கிலிஷ்ல|இங்கிலீஷில்",
    re.IGNORECASE,
)

EMERGENCY_WORDS = re.compile(
    r"\b(emergency|ambulance|chest pain|heart attack|stroke|unconscious|"
    r"not breathing|can(?:no|')t breathe|difficulty breathing|"
    r"(?:heavy|severe) bleeding|bleeding heavily|accident|poison\w*|"
    r"seizure|suicid\w*)\b"
    r"|அவசர|ஆம்புலன்ஸ்|நெஞ்சு ?வலி|மூச்சு ?விட ?முடிய|மூச்சுத் ?திணற|"
    r"மயக்கம்|இரத்தப்போக்கு|ரத்தப்போக்கு|மாரடைப்பு|விபத்து|விஷம்|வலிப்பு|தற்கொலை",
    re.IGNORECASE,
)


def reply_language(transcript: str, detected: str | None) -> str:
    """Choose Tamil or English for the response."""

    if ENGLISH_REQUEST.search(transcript):
        return "en"

    if TAMIL_SCRIPT.search(transcript):
        return "ta"

    return "ta" if (detected or "").startswith("ta") else "en"


def safe_float(value: Any, default: float = 0.0) -> float:
    """Convert a value to float safely."""

    try:
        return float(value)
    except (TypeError, ValueError):
        return default


# ----------------------------------------------------------------
# RESPONSE SCHEMAS
# ----------------------------------------------------------------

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
    escalation_reasons: list[str] = []
    staff_handoff: dict[str, Any] | None = None


# ----------------------------------------------------------------
# APPLICATION
# ----------------------------------------------------------------

app = FastAPI(
    title=f"{APP_NAME} - Tamil Hospital Voice Support Agent",
    description="AI-powered Tamil and English Hospital Support Assistant",
    version=APP_VERSION,
)

client = AsyncSarvamAI(
    api_subscription_key=SARVAM_API_KEY,
    timeout=30.0,
)


# ----------------------------------------------------------------
# AUDIO SERVICES
# ----------------------------------------------------------------

async def read_audio(file: UploadFile) -> tuple[str, bytes, str]:
    """Validate audio and return filename, data and content type."""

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
    """Transcribe Tamil or English speech using Sarvam AI."""

    try:
        result = await client.speech_to_text.transcribe(
            file=audio,
            model=STT_MODEL,
            mode=STT_MODE,
            language_code=STT_LANGUAGE,
        )

    except ApiError as error:
        logger.error(
            "Sarvam API error (status=%s)",
            error.status_code,
        )

        if error.status_code == 429:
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

        raise HTTPException(
            502,
            "Speech service is unavailable.",
        ) from error

    return (
        (result.transcript or "").strip(),
        result.language_code,
    )


# ----------------------------------------------------------------
# CONVERSATION ESCALATION
# ----------------------------------------------------------------

def process_escalation(
    transcript: str,
    session_id: str,
    intent_name: str,
    confidence: float,
    relevance_score: float,
    matched_category: str | None,
    language: str,
) -> dict[str, Any]:
    """Evaluate escalation and prepare a staff handoff."""

    state = SESSION_STATES.setdefault(
        session_id,
        {
            "unresolved_turns": 0,
            "conversation_history": [],
        },
    )

    # Keep a short conversation history for the staff handoff.
    state["conversation_history"].append(
        {
            "patient_message": transcript,
            "intent": intent_name,
        }
    )

    # Count unanswered or explicitly unresolved questions.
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

    # Explicitly requesting a person is always an escalation.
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

        logger.info(
            "Human escalation created for session %s",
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


# ----------------------------------------------------------------
# MAIN RESPONSE BUILDER
# ----------------------------------------------------------------

def build_response(
    transcript: str,
    language: str | None,
    session_id: str | None = None,
) -> TranscriptionResponse:
    """Process speech with emergency priority, FAQ and escalation."""

    current_session = session_id or str(uuid.uuid4())

    base = {
        "transcript": transcript,
        "language": language,
        "session_id": current_session,
    }

    # No speech
    if not transcript:
        return TranscriptionResponse(
            **base,
            response_source=ResponseSource.NO_SPEECH,
            reply=NO_SPEECH_REPLY,
        )

    lang = reply_language(transcript, language)
    base["reply_language"] = lang

    # ------------------------------------------------------------
    # EMERGENCY PRIORITY: ALWAYS FIRST
    # ------------------------------------------------------------

    if EMERGENCY_WORDS.search(transcript):
        return TranscriptionResponse(
            **base,
            intent="emergency",
            response_source=ResponseSource.EMERGENCY,
            reply=EMERGENCY_REPLIES[lang],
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

    if intent_name == "emergency":
        return TranscriptionResponse(
            **base,
            response_source=ResponseSource.EMERGENCY,
            reply=EMERGENCY_REPLIES[lang],
        )

    # ------------------------------------------------------------
    # HUMAN REQUEST: BEFORE FAQ SEARCH
    # ------------------------------------------------------------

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

    # ------------------------------------------------------------
    # KNOWLEDGE BASE SEARCH
    # ------------------------------------------------------------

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

    # ------------------------------------------------------------
    # ESCALATION EVALUATION
    # ------------------------------------------------------------

    escalation = process_escalation(
        transcript=transcript,
        session_id=current_session,
        intent_name=intent_name,
        confidence=confidence,
        relevance_score=relevance_score,
        matched_category=matched_category,
        language=lang,
    )

    # If a human handoff is needed, return the escalation message.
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

    # ------------------------------------------------------------
    # FAQ ANSWER
    # ------------------------------------------------------------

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


# ----------------------------------------------------------------
# GENERAL ROUTES
# ----------------------------------------------------------------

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


# ----------------------------------------------------------------
# TRANSCRIPTION ROUTE
# ----------------------------------------------------------------

@app.post(
    "/transcribe",
    response_model=TranscriptionResponse,
    tags=["Voice"],
)
async def transcribe_audio(
    file: UploadFile = File(...),
    session_id: str | None = Form(default=None),
) -> TranscriptionResponse:
    """Transcribe audio and return a grounded hospital response."""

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


# ----------------------------------------------------------------
# TEXT TO SPEECH
# ----------------------------------------------------------------

class SpeakRequest(BaseModel):
    text: str
    language: str = "ta"


@app.post("/speak", tags=["Voice"])
async def speak(request: SpeakRequest) -> Response:
    """Convert a Tamil or English answer into speech."""

    try:
        result = await client.text_to_speech.convert(
            text=request.text[:2500],
            target_language_code=(
                "en-IN" if request.language == "en" else "ta-IN"
            ),
            model=TTS_MODEL,
            speaker=TTS_SPEAKER,
        )

        audio = base64.b64decode(result.audios[0])

    except Exception as error:
        logger.exception("Text to speech failed")

        raise HTTPException(
            502,
            "Voice reply is unavailable.",
        ) from error

    return Response(
        content=audio,
        media_type="audio/wav",
    )
