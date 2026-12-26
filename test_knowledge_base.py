from knowledge_base import search_knowledge_base

question = "வணக்கம். மருத்துவமனையில் அப்பாயின்ட்மென்ட் எப்படி புக் செய்வது?"

result = search_knowledge_base(question)

print("\n--- KURAL AI TAMIL FAQ TEST ---")
print("Customer Question:", question)

if result:
    print("Category:", result["category"])
    print("Matched Question:", result["question"])
    print("Hospital Answer:", result["answer"])
    print("Relevance Score:", result["relevance_score"])
else:
    print("No relevant hospital information found.")