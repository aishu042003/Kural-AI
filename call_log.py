"""Human handoff rules and call logging (SQLite). Run `python call_log.py` to view handoffs."""
import asyncio
import re
import sqlite3
from contextlib import closing
from pathlib import Path

DB_FILE = Path(__file__).parent / "calls.db"
RETENTION_DAYS = 90
LLM_MODEL = "sarvam-105b-conversations"

HUMAN_REQUEST = re.compile(
    r"\b(human|real person|staff member|(talk|speak) (to|with) (a |an )?"
    r"(person|agent|someone|staff))\b|(மனிதர|ஊழியர|நபர|ஆள)\S* ?பேச",
    re.IGNORECASE)
NEGATIVE = re.compile(
    r"\b(angry|useless|worst|frustrated|terrible|complaint|complain)\b|மோசம்|கோபம்|புகார்|பயனில்லை",
    re.IGNORECASE)

# No live agent queue exists yet, so never tell the patient a transfer happened
HANDOFF_REPLIES = {
    "ta": "உங்கள் கோரிக்கை ஊழியர்களுக்காகப் பதிவு செய்யப்பட்டது. உடனடி உதவிக்கு மருத்துவமனை வரவேற்பு மையத்தைத் தொடர்புகொள்ளவும்.",
    "en": "I have recorded your request for our staff. For immediate help, please contact the hospital reception.",
}

unresolved_turns: dict[str, int] = {}  # cleared when the server restarts


def escalation_reason(session: str | None, transcript: str, outcome: str) -> str | None:
    if outcome == "emergency_priority":
        return "emergency"
    if HUMAN_REQUEST.search(transcript):
        return "asked for a human"
    if NEGATIVE.search(transcript):
        return "negative sentiment"
    if not session:
        return None
    if outcome in ("fallback", "no_speech"):
        unresolved_turns[session] = unresolved_turns.get(session, 0) + 1
        if unresolved_turns[session] >= 2:
            unresolved_turns.pop(session)
            return "2 unresolved turns"
    else:
        unresolved_turns.pop(session, None)
    return None


def mask(text: str) -> str:
    """Hide phone numbers and other long numbers."""
    return re.sub(r"\+?\d(?:[\s-]?\d){5,}", "[number hidden]", text)


def connect() -> sqlite3.Connection:
    db = sqlite3.connect(DB_FILE)
    db.execute("""CREATE TABLE IF NOT EXISTS calls (
        id INTEGER PRIMARY KEY, time TEXT DEFAULT CURRENT_TIMESTAMP, session TEXT,
        transcript TEXT, reply TEXT, intent TEXT, source_id INTEGER, outcome TEXT,
        escalation TEXT, summary TEXT, seconds REAL)""")
    return db


async def summarise(client, transcript: str, intent: str | None, reason: str) -> str:
    """Short English summary for the staff member."""
    try:
        result = await asyncio.wait_for(client.chat.completions(
            model=LLM_MODEL, temperature=0.2, max_tokens=150,
            messages=[{"role": "user", "content":
                       "Summarise this patient's request in one English sentence. "
                       f"Do not add facts.\n\n{transcript}"}]), timeout=10)
        return result.choices[0].message.content.strip()
    except Exception:
        return f"Handoff ({reason}). Intent: {intent or 'unknown'}. See the transcript."


async def record(client, session, response, reason, seconds):
    """Runs after the reply is sent, so it never slows the patient down."""
    transcript = mask(response.transcript)
    summary = await summarise(client, transcript, response.intent, reason) if reason else None
    with closing(connect()) as db, db:
        db.execute("DELETE FROM calls WHERE time < datetime('now', ?)",
                   (f"-{RETENTION_DAYS} days",))
        db.execute("""INSERT INTO calls (session, transcript, reply, intent, source_id,
                      outcome, escalation, summary, seconds) VALUES (?,?,?,?,?,?,?,?,?)""",
                   (session, transcript, response.reply, response.intent, response.source_id,
                    response.response_source.value, reason, summary, round(seconds, 2)))


if __name__ == "__main__":
    with closing(connect()) as db:
        for row in db.execute("SELECT time, escalation, summary, transcript FROM calls "
                              "WHERE escalation IS NOT NULL ORDER BY id DESC LIMIT 20"):
            print(*row, sep=" | ")