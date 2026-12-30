import json
from pathlib import Path

path = Path("data/knowledge_base/hospital_faq.json")

data = json.loads(path.read_text(encoding="utf-8-sig"))
data["hospital_name"] = "Demo Hospital"

path.write_text(
    json.dumps(data, ensure_ascii=False, indent=4),
    encoding="utf-8"
)

print("SUCCESS: Hospital name updated.")
print("Hospital:", data["hospital_name"])
print("Total FAQs:", len(data["faqs"]))
