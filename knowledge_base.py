
"""KURAL AI - Lightweight Tamil and English hospital FAQ search."""

import json
import re
from pathlib import Path

from rank_bm25 import BM25Okapi

FAQ_FILE = Path(__file__).parent / "data" / "hospital_faqs.json"

RRF_K = 60
MIN_RELEVANCE_SCORE = 0.05

_FAQ_DATA = None
_BM25 = None
_PASSAGES = None
_LAST_MODIFIED = None


def tokenize(text: str) -> list[str]:
    """Tokenize English, Tamil and Tanglish without splitting Tamil letters."""
    text = str(text or "").lower()
    return [
        word for word in re.split(r"[\s.,?!;:()\"'/\-]+", text)
        if len(word) > 1
    ]


def load_faqs():
    """Load FAQs and rebuild the keyword index when the file changes."""
    global _FAQ_DATA, _BM25, _PASSAGES, _LAST_MODIFIED

    if not FAQ_FILE.exists():
        raise FileNotFoundError(f"FAQ file not found: {FAQ_FILE}")

    modified = FAQ_FILE.stat().st_mtime

    if _FAQ_DATA is not None and modified == _LAST_MODIFIED:
        return _FAQ_DATA, _BM25, _PASSAGES

    with FAQ_FILE.open("r", encoding="utf-8") as file:
        faqs = json.load(file)

    if not isinstance(faqs, list):
        raise ValueError("FAQ database must contain a JSON list.")

    passages = []
    owners = []

    for number, faq in enumerate(faqs):
        if not isinstance(faq, dict):
            continue

        fields = [
            faq.get("question", ""),
            faq.get("question_en", ""),
            faq.get("answer", ""),
            faq.get("answer_en", ""),
        ]

        keywords = faq.get("keywords", [])
        if isinstance(keywords, list):
            fields.extend(keywords)

        passage = " ".join(str(value) for value in fields if value)

        passages.append(tokenize(passage))
        owners.append(number)

    if not passages:
        raise ValueError("No searchable FAQ content found.")

    _FAQ_DATA = faqs
    _BM25 = BM25Okapi(passages)
    _PASSAGES = owners
    _LAST_MODIFIED = modified

    return _FAQ_DATA, _BM25, _PASSAGES


def search_knowledge_base(customer_question: str):
    """Search hospital FAQs using lightweight multilingual keyword matching."""

    query = str(customer_question or "").strip()

    if not query:
        return None

    faqs, bm25, owners = load_faqs()

    tokens = tokenize(query)

    if not tokens:
        return None

    scores = bm25.get_scores(tokens)

    if not len(scores):
        return None

    ranked = sorted(
        range(len(scores)),
        key=lambda index: scores[index],
        reverse=True,
    )

    best_score = float(scores[ranked[0]])

    if best_score <= 0:
        return None

    # Normalize the score for consistent threshold handling.
    max_score = max(float(score) for score in scores)

    if max_score <= 0:
        return None

    relevance = best_score / (best_score + 2.0)

    if relevance < MIN_RELEVANCE_SCORE:
        return None

    faq_number = owners[ranked[0]]
    faq = faqs[faq_number]

    return {
        "category": faq.get("category"),
        "question": faq.get("question"),
        "answer": faq.get("answer"),
        "answer_en": faq.get("answer_en"),
        "source_id": faq.get("id"),
        "relevance_score": round(relevance, 3),
    }


if __name__ == "__main__":
    print("KURAL AI - Lightweight FAQ Search Test")

    test_questions = [
        "How can I book an appointment?",
        "என்னென்ன மருத்துவப் பிரிவுகள் உள்ளன?",
        "How do I pay hospital charges?",
        "Enakku doctor appointment venum",
        "How can I get my medical reports?",
        "அவசர உதவி வேண்டும்",
    ]

    for question in test_questions:
        result = search_knowledge_base(question)

        if result:
            print(
                f"\nQuestion: {question}\n"
                f"Category: {result['category']}\n"
                f"Relevance: {result['relevance_score']}\n"
                f"Answer: {result['answer']}"
            )
        else:
            print(f"\nQuestion: {question}\nNo matching FAQ found.")
