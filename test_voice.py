from services.sarvam_service import sarvam

print("=" * 45)
print("KURAL AI - DEMO HOSPITAL VOICE TEST")
print("=" * 45)

message = "வணக்கம்! டெமோ மருத்துவமனைக்கு உங்களை அன்புடன் வரவேற்கிறோம். உங்களுக்கு எவ்வாறு உதவ வேண்டும்?"

try:
    print("Generating Tamil voice...")

    audio_path = sarvam.text_to_speech(
        message,
        language="ta-IN"
    )

    print("SUCCESS! Tamil voice generated.")
    print("Audio file:", audio_path)

except Exception as e:
    print("VOICE ERROR:", str(e))
