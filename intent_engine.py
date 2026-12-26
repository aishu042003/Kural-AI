import re

# --------------------------------
# KURAL AI - HOSPITAL INTENTS
# --------------------------------

# Tamil entries are often word stems, because Tamil adds suffixes to words.
# Order matters: when two intents tie, the one listed first wins.
INTENTS = {
    "emergency": [
        "emergency", "urgent", "ambulance", "accident", "chest pain",
        "heart attack", "stroke", "unconscious", "not breathing", "can't breathe",
        "cannot breathe", "difficulty breathing", "heavy bleeding",
        "severe bleeding", "poisoning", "seizure", "suicide",
        "அவசர", "ஆம்புலன்ஸ்", "விபத்து", "நெஞ்சு வலி", "நெஞ்சுவலி", "மாரடைப்பு",
        "மயக்கம்", "மூச்சு விட முடிய", "மூச்சுத் திணற", "ரத்தப்போக்கு",
        "இரத்தப்போக்கு", "விஷம்", "வலிப்பு", "தற்கொலை",
    ],
    "appointments": [
        "appointment", "book", "booking", "அப்பாயின்ட்மென்ட்",
        "அப்பாயிண்ட்மென்ட்", "சந்திப்பு", "முன்பதிவு", "புக்",
    ],
    "departments": [
        "department", "specialty", "speciality", "specialities", "specialties",
        "பிரிவு", "துறை", "டிபார்ட்மெண்ட்", "டிபார்ட்மென்ட்",
    ],
    "doctor_information": [
        "doctor", "specialist", "physician", "மருத்துவர்", "டாக்டர்",
    ],
    "admission_discharge": [
        "admission", "admit", "admitted", "discharge", "discharged", "அட்மிஷன்",
        "அனுமதிக்க", "உள்நோயாளி", "டிஸ்சார்ஜ்",
    ],
    "timings": [
        "timing", "visiting hours", "opening hours", "working hours", "நேரம்",
        "பார்வையாளர்", "டைமிங்",
    ],
    "billing": [
        "billing", "bill", "payment", "pay", "கட்டண", "பணம்", "பில்", "செலுத்த",
    ],
    "insurance": [
        "insurance", "cashless", "காப்பீடு", "காப்பீட்", "இன்சூரன்ஸ்",
    ],
    "reports": [
        "report", "test result", "அறிக்கை", "ரிப்போர்ட்", "பரிசோதனை முடிவு",
    ],
    "hospital_contact": [
        "contact", "phone", "telephone", "hospital number", "தொடர்பு",
        "தொலைபேசி", "போன் நம்பர்",
    ],
}


def _matches(text: str, keyword: str) -> bool:
    if keyword.isascii():
        # Whole words only, so "pay" does not match "paying attention"
        return re.search(rf"\b{re.escape(keyword)}s?\b", text) is not None
    return keyword in text


def _result(intent: str, confidence: str) -> dict:
    return {"intent": intent, "confidence": confidence}


def detect_intent(text: str):
    if not isinstance(text, str) or not text.strip():
        return _result("general_query", "fallback")

    user_text = text.lower().replace("’", "'").strip()

    # Emergency takes priority over everything else
    if any(_matches(user_text, word) for word in INTENTS["emergency"]):
        return _result("emergency", "keyword_match")

    # Otherwise pick the intent with the most keyword matches
    scores = {
        intent: sum(_matches(user_text, word) for word in words)
        for intent, words in INTENTS.items()
        if intent != "emergency"
    }
    best = max(scores, key=scores.get)

    if scores[best] == 0:
        return _result("general_query", "fallback")

    return _result(best, "keyword_match")