
"""KURAL AI - Hospital escalation and case logging engine."""

import json
import logging
import re
import uuid

from datetime import datetime, timezone
from pathlib import Path
from typing import Any


# ---------------------------------------------------------------
# SETTINGS
# ---------------------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent

ESCALATION_LOG = BASE_DIR / "data" / "escalations.jsonl"

logger = logging.getLogger("kural_ai.escalation")


# ---------------------------------------------------------------
# DETECTION PATTERNS
# ---------------------------------------------------------------

HUMAN_REQUEST_PATTERNS = [
    r"\bspeak to (a )?(human|person|staff|receptionist|agent)\b",
    r"\btalk to (a )?(human|person|staff|receptionist|agent)\b",
    r"\bconnect me to (a )?(human|person|staff)\b",
    r"\bi want (a )?(human|person|staff)\b",
    r"\breal person\b",
    r"\boperator\b",
    r"\bcustomer support\b",
    r"\bcall me back\b",
    r"மனிதரிடம் பேச",
    r"மனிதர் வேண்டும்",
    r"மனித உதவி",
    r"ஊழியரிடம் பேச",
    r"வரவேற்பாளரிடம் பேச",
    r"நேரடியாக பேச",
    r"ஆள் வேண்டும்",
]

UNRESOLVED_PATTERNS = [
    r"\bi don't understand\b",
    r"\bi do not understand\b",
    r"\bnot helpful\b",
    r"\bthat is not what i asked\b",
    r"\bwrong answer\b",
    r"\bplease explain again\b",
    r"\bi need more help\b",
    r"\bnot clear\b",
    r"புரியவில்லை",
    r"புரியல",
    r"மீண்டும் சொல்லுங்கள்",
    r"உதவியாக இல்லை",
    r"தெளிவாக இல்லை",
    r"பதில் புரியவில்லை",
]


# ---------------------------------------------------------------
# TEXT ENCODING PROTECTION
# ---------------------------------------------------------------

def repair_mojibake(text: str) -> str:
    """
    Repair common UTF-8 text that was incorrectly decoded
    as Latin-1 or Windows-1252 before being passed to logging.

    Correct Tamil text is returned unchanged.
    """

    if not isinstance(text, str):
        return str(text)

    if not any(marker in text for marker in ("à®", "à¯", "à¤")):
        return text

    try:
        repaired = text.encode("latin-1").decode("utf-8")

        if repaired != text:
            logger.warning("Repaired incorrectly decoded UTF-8 text.")

        return repaired

    except (UnicodeEncodeError, UnicodeDecodeError):
        return text


# ---------------------------------------------------------------
# PATTERN MATCHING
# ---------------------------------------------------------------

def _matches_any(text: str, patterns: list[str]) -> bool:

    if not text:
        return False

    normalized = repair_mojibake(text.strip())

    for pattern in patterns:
        if re.search(pattern, normalized, re.IGNORECASE):
            return True

    return False


def detect_human_request(text: str) -> bool:

    return _matches_any(
        text,
        HUMAN_REQUEST_PATTERNS,
    )


def detect_unresolved_message(text: str) -> bool:

    return _matches_any(
        text,
        UNRESOLVED_PATTERNS,
    )


# ---------------------------------------------------------------
# ESCALATION DECISION
# ---------------------------------------------------------------

def should_escalate(
    transcript: str,
    confidence: float,
    relevance_score: float,
    unresolved_turns: int,
    confidence_threshold: float = 0.50,
    relevance_threshold: float = 0.45,
    max_unresolved_turns: int = 2,
) -> dict[str, Any]:

    reasons: list[str] = []

    if detect_human_request(transcript):
        reasons.append("patient_requested_human")

    if confidence < confidence_threshold:
        reasons.append("low_confidence")

    if relevance_score < relevance_threshold:
        reasons.append("low_knowledge_relevance")

    if unresolved_turns >= max_unresolved_turns:
        reasons.append("repeated_unresolved_questions")

    if detect_unresolved_message(transcript):
        reasons.append("patient_unresolved")

    return {
        "should_escalate": bool(reasons),
        "reasons": reasons,
    }


# ---------------------------------------------------------------
# STAFF HANDOFF SUMMARY
# ---------------------------------------------------------------

def create_staff_summary(
    transcript: str,
    intent: str,
    matched_category: str | None = None,
    conversation_history: list[dict[str, Any]] | None = None,
    escalation_reasons: list[str] | None = None,
) -> dict[str, Any]:

    reasons = escalation_reasons or []

    is_emergency = (
        intent == "emergency"
        or "emergency_detected" in reasons
    )

    if is_emergency:
        summary = "EMERGENCY: Immediate human review required."
        priority = "emergency"

    else:
        summary = (
            "Patient requires assistance from hospital support staff. "
            "Please review the conversation through the approved "
            "hospital support process."
        )
        priority = "high"

    return {
        "summary": summary,
        "latest_patient_message": repair_mojibake(transcript),
        "detected_intent": intent,
        "matched_category": matched_category,
        "conversation_history": conversation_history or [],
        "escalation_reasons": reasons,
        "status": "pending",
        "priority": priority,
    }


# ---------------------------------------------------------------
# SAVE ESCALATION CASE
# ---------------------------------------------------------------

def save_escalation_case(
    transcript: str,
    intent: str,
    matched_category: str | None = None,
    conversation_history: list[dict[str, Any]] | None = None,
    escalation_reasons: list[str] | None = None,
) -> dict[str, Any]:

    case_id = f"KURAL-{uuid.uuid4().hex[:10].upper()}"

    reasons = escalation_reasons or []

    try:
        # Repair text before saving.
        clean_transcript = repair_mojibake(transcript)

        clean_history = []

        for item in conversation_history or []:
            clean_item = dict(item)

            if "patient_message" in clean_item:
                clean_item["patient_message"] = repair_mojibake(
                    clean_item["patient_message"]
                )

            clean_history.append(clean_item)

        staff_summary = create_staff_summary(
            transcript=clean_transcript,
            intent=intent,
            matched_category=matched_category,
            conversation_history=clean_history,
            escalation_reasons=reasons,
        )

        record = {
            "case_id": case_id,
            "created_at": datetime.now(
                timezone.utc
            ).isoformat(),
            "hospital": "Demo Hospital",
            "summary": staff_summary["summary"],
            "latest_patient_message": clean_transcript,
            "detected_intent": intent,
            "matched_category": matched_category,
            "conversation_history": clean_history,
            "escalation_reasons": reasons,
            "status": "pending",
            "priority": staff_summary["priority"],
        }

        # Create data folder if it does not exist.
        ESCALATION_LOG.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        # Append one UTF-8 JSON record per line.
        with ESCALATION_LOG.open(
            "a",
            encoding="utf-8",
            newline="\n",
        ) as log_file:

            log_file.write(
                json.dumps(
                    record,
                    ensure_ascii=False,
                ) + "\n"
            )

        logger.info(
            "Escalation case saved: %s (%s)",
            case_id,
            staff_summary["priority"],
        )

        return {
            "saved": True,
            "case_id": case_id,
            "status": "pending",
            "priority": staff_summary["priority"],
            "staff_summary": staff_summary,
        }

    except (OSError, TypeError, ValueError):
        logger.exception(
            "Failed to save escalation case %s",
            case_id,
        )

        return {
            "saved": False,
            "case_id": case_id,
            "status": "pending",
            "priority": (
                "emergency"
                if intent == "emergency"
                else "high"
            ),
            "error": "Could not save escalation record.",
        }


# ---------------------------------------------------------------
# ESCALATION MESSAGES
# ---------------------------------------------------------------

def get_escalation_message(language: str = "en") -> str:

    if language == "ta":
        return (
            "உங்கள் கோரிக்கை பதிவு செய்யப்பட்டுள்ளது. "
            "மருத்துவமனை பணியாளர்களின் உதவி தேவைப்படுகிறது. "
            "தயவுசெய்து மருத்துவமனை வரவேற்பு மையத்தைத் தொடர்புகொள்ளவும்."
        )

    return (
        "Your request has been recorded. "
        "Hospital staff assistance is required. "
        "Please contact the hospital reception desk."
    )


# ---------------------------------------------------------------
# RESET ESCALATION STATE
# ---------------------------------------------------------------

def reset_escalation_state() -> dict[str, Any]:

    return {
        "unresolved_turns": 0,
        "escalation_requested": False,
        "escalation_status": "not_required",
        "escalation_reasons": [],
        "case_id": None,
        "escalation_log_saved": False,
    }


# ---------------------------------------------------------------
# UPDATE ESCALATION STATE
# ---------------------------------------------------------------

def update_escalation_state(
    state: dict[str, Any],
    transcript: str,
    confidence: float = 1.0,
    relevance_score: float = 1.0,
    intent: str = "general_query",
    matched_category: str | None = None,
    conversation_history: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:

    if detect_unresolved_message(transcript):
        state["unresolved_turns"] = (
            state.get("unresolved_turns", 0) + 1
        )

    else:
        state["unresolved_turns"] = 0

    decision = should_escalate(
        transcript=transcript,
        confidence=confidence,
        relevance_score=relevance_score,
        unresolved_turns=state["unresolved_turns"],
    )

    if intent == "emergency":
        decision["should_escalate"] = True

        if "emergency_detected" not in decision["reasons"]:
            decision["reasons"].append("emergency_detected")

    if decision["should_escalate"]:

        state["escalation_requested"] = True
        state["escalation_status"] = "pending"
        state["escalation_reasons"] = decision["reasons"]

        if not state.get("case_id"):

            saved_case = save_escalation_case(
                transcript=transcript,
                intent=intent,
                matched_category=matched_category,
                conversation_history=conversation_history,
                escalation_reasons=decision["reasons"],
            )

            state["case_id"] = saved_case["case_id"]
            state["escalation_log_saved"] = saved_case["saved"]

    else:

        state["escalation_requested"] = False
        state["escalation_status"] = "not_required"
        state["escalation_reasons"] = []

    return state
