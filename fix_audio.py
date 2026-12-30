from pathlib import Path

file = Path("services/sarvam_service.py")
code = file.read_text(encoding="utf-8-sig")

old = '"file": (audio_path.name, audio)'
new = '"file": (audio_path.name, audio, "audio/mpeg")'

if old in code:
    code = code.replace(old, new)
    file.write_text(code, encoding="utf-8")
    print("SUCCESS: Audio MIME type updated.")
elif new in code:
    print("Already updated.")
else:
    print("Could not find the expected upload code. No changes made.")
