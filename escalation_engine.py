
"""
Kural AI - Human Support Escalation Engine

Handles:
- Patient requests for human assistance
- Repeated unresolved questions
- Low-confidence knowledge-base results
- Conversation summaries for hospital staff

Emergency requests must always be handled separately
by the emergency-priority logic in app.py.
"""

import re
from typing import Any


# Patient phrases indicating a request for human support.
HUMAN_REQUEST_PATTERNS = [
    r"\bspeak to (a )?(human|person|staff|agent|operator)\b",
    r"\btalk to (a )?(human|person|staff|agent|operator)\b",
    r"\breal person\b",
    r"\bhuman support\b",
    r"\bcustomer support\b",
    r"\bcontact (the )?(hospital )?(staff|team|reception)\b",
    r"\bconnect me\b",
    r"\btransfer me\b",
    r"மனிதரிடம் பேச",
    r"ஒருவரிடம் பேச",
    r"ஊழியரிடம் பேச",
    r"நேரடி உதவி",
    r"மனித உதவி",
    r"பணியாளரிடம் பேச",
    r"பேச வேண்டும்",
]

# Phrases indicating dissatisfaction or unresolved issues.
UNRESOLVED_PATTERNS = [
    r"\bnot helpful\b",
    r"\bnot working\b",
    r"\bnot understood\b",
    r"\bwrong answer\b",
    r"\bnot resolved\b",
    r"\bstill confused\b",
    r"\bno answer\b",
    r"புரியவில்லை",
    r"பயனில்லை",
    r"தீர்வு கிடைக்கவில்லை",
    r"தவறான பதில்",
    r"இன்னும் புரியவில்லை",
]


def _matches_any(text: str, patterns: list[str]) -> bool:
    """Check whether text matches any supplied regular expression."""
    normalized = (text or "").strip().lower()

    if not normalized:
        return False

    return any(
        re.search(pattern, normalized, flags=re.IGNORECASE)
        for pattern in patterns
    )


def detect_human_request(text: str) -> bool:
    """Return True when the patient explicitly requests human support."""
    return _matches_any(text, HUMAN_REQUEST_PATTERNS)


def detect_unresolved_message(text: str) -> bool:
    """Return True when the patient indicates that the issue remains unresolved."""
    return _matches_any(text, UNRESOLVED_PATTERNS)


def should_escalate(
    transcript: str,
    confidence: float = 1.0,
    relevance_score: float = 1.0,
    unresolved_turns: int = 0,
    confidence_threshold: float = 0.50,
    relevance_threshold: float = 0.45,
    max_unresolved_turns: int = 2,
) -> dict[str, Any]:
    """
    Decide whether a conversation should be escalated.

    Emergency detection is deliberately excluded here.
    app.py must process emergencies before calling this function.
    """

    reasons = []

    if detect_human_request(transcript):
        reasons.append("patient_requested_human")

    if detect_unresolved_message(transcript):
        reasons.append("patient_issue_unresolved")

    if confidence < confidence_threshold:
        reasons.append("low_intent_confidence")

    if relevance_score < relevance_threshold:
        reasons.append("low_knowledge_relevance")

    if unresolved_turns >= max_unresolved_turns:
        reasons.append("repeated_unresolved_questions")

    return {
        "should_escalate": bool(reasons),
        "reasons": reasons,
        "unresolved_turns": unresolved_turns,
    }


def create_staff_summary(
    transcript: str,
    intent: str = "unknown",
    matched_category: str | None = None,
    conversation_history: list[dict[str, str]] | None = None,
    escalation_reasons: list[str] | None = None,
) -> dict[str, Any]:
    """
    Prepare a structured handoff summary for hospital support staff.

    This function does not invent patient details.
    """

    history = conversation_history or []
    reasons = escalation_reasons or []

    return {
        "summary": (
            "Patient requires assistance from hospital support staff. "
            "Please review the conversation and contact the patient "
            "through the hospital's approved support channel."
        ),
        "latest_patient_message": transcript,
        "detected_intent": intent,
        "matched_category": matched_category,
        "conversation_history": history,
        "escalation_reasons": reasons,
        "status": "pending",
        "priority": "high" if "patient_requested_human" in reasons else "normal",
    }


def get_escalation_message(language: str = "ta") -> str:
    """Return a patient-facing escalation message in the requested language."""

    if (language or "").lower().startswith("ta"):
        return (
            "உங்கள் கேள்விக்கு உதவ மருத்துவமனை பணியாளரின் "
            "உதவியைப் பெற ஏற்பாடு செய்ய வேண்டும். "
            "தயவுசெய்து மருத்துவமனையின் உதவி மையத்தைத் தொடர்பு கொள்ளுங்கள்."
        )

    return (
        "Your question requires assistance from hospital support staff. "
        "Please contact the hospital help desk for further assistance."
    )


def reset_escalation_state() -> dict[str, Any]:
    """Create a fresh escalation state for a new conversation."""

    return {
        "unresolved_turns": 0,
        "escalation_requested": False,
        "escalation_status": "not_required",
        "escalation_reasons": [],
    }


def update_escalation_state(
    state: dict[str, Any] | None,
    transcript: str,
    confidence: float = 1.0,
    relevance_score: float = 1.0,
) -> dict[str, Any]:
    """Update unresolved-turn tracking for one conversation."""

    current_state = dict(state or reset_escalation_state())

    if detect_unresolved_message(transcript):
        current_state["unresolved_turns"] = (
            current_state.get("unresolved_turns", 0) + 1
        )
    else:
        current_state["unresolved_turns"] = 0

    decision = should_escalate(
        transcript=transcript,
        confidence=confidence,
        relevance_score=relevance_score,
        unresolved_turns=current_state["unresolved_turns"],
    )

    current_state["escalation_requested"] = decision["should_escalate"]
    current_state["escalation_reasons"] = decision["reasons"]

    if decision["should_escalate"]:
        current_state["escalation_status"] = "pending"

    return current_state
