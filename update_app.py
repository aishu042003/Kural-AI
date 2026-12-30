from pathlib import Path

path = Path("app.py")
code = path.read_text(encoding="utf-8-sig")

old = 'STT_MODE = "transcribe"'
new = 'STT_MODE = "codemix"'

if old in code:
    code = code.replace(old, new, 1)
    path.write_text(code, encoding="utf-8")
    print("SUCCESS: KURAL AI speech mode updated.")
elif new in code:
    print("Speech mode is already set to codemix.")
else:
    print("Could not find STT_MODE. No changes made.")

print("Hospital:", "Demo Hospital")
print("Voice:", "Priya")
print("FAQ source:", "data/hospital_faqs.json")
