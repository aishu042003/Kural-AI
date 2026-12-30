from knowledge_base import search_knowledge_base

questions = [
    "How can I book an appointment?",
    "என்னென்ன மருத்துவப் பிரிவுகள் உள்ளன?",
    "How do I pay hospital charges?",
    "Enakku doctor appointment venum",
    "How can I get my medical reports?",
    "அவசர உதவி வேண்டும்",
]

for question in questions:
    result = search_knowledge_base(question)

    if result:
        print(
            question,
            "=>",
            result["category"],
            result["relevance_score"]
        )
    else:
        print(question, "=> NO MATCH")