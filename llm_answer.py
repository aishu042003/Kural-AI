"""Reword a retrieved FAQ answer with an LLM, using only that source."""
import asyncio
import logging
import re

logger = logging.getLogger("kural_ai")

LLM_MODEL = "sarvam-105b-conversations"
TIMEOUT_SECONDS = 4

SYSTEM_PROMPT = (
    "You are a polite hospital support assistant. Answer the patient in {language}, "
    "in at most two short sentences. Use only facts from the SOURCE. Never add "
    "timings, names, prices, phone numbers or medical advice. If the SOURCE does "
    "not answer the question, reply exactly NOT_FOUND."
)


async def grounded_answer(client, question: str, source: str, language: str) -> str:
    """Return the LLM answer, "NOT_FOUND", or the approved source if unsure."""
    try:
        result = await asyncio.wait_for(
            client.chat.completions(
                model=LLM_MODEL,
                temperature=0.2,
                max_tokens=300,
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT.format(
                        language="Tamil script" if language == "ta" else "English")},
                    {"role": "user", "content": f"SOURCE: {source}\n\nQUESTION: {question}"},
                ],
            ),
            timeout=TIMEOUT_SECONDS,
        )
        answer = (result.choices[0].message.content or "").strip()
    except Exception:
        logger.exception("LLM failed, using the approved answer")
        return source

    if "NOT_FOUND" in answer:
        return "NOT_FOUND"

    # Guardrails: no new numbers, and Tamil questions need Tamil answers
    invented = set(re.findall(r"\d+", answer)) - set(re.findall(r"\d+", source))
    wrong_language = language == "ta" and not re.search(r"[\u0B80-\u0BFF]", answer)
    if not answer or invented or wrong_language:
        return source
    return answer