
from intent_engine import detect_intent

test_questions = [
    "மருத்துவமனையில் அப்பாயின்ட்மென்ட் எப்படி புக் செய்வது?",
    "What departments are available?",
    "எனக்கு மருத்துவரை பார்க்க வேண்டும்",
    "What are the hospital visiting hours?",
    "How can I pay my hospital bill?",
    "Does the hospital accept insurance?",
    "எனது மருத்துவ அறிக்கை வேண்டும்",
    "What is the hospital phone number?",
    "அவசர சிகிச்சை வேண்டும்"
]

print("\n--- KURAL AI HOSPITAL INTENT TEST ---")

for question in test_questions:

    result = detect_intent(question)

    print("\nQuestion:", question)
    print("Detected Intent:", result["intent"])
    print("Confidence:", result["confidence"])
