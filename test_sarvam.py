
from sarvamai import SarvamAI
from config import SARVAM_API_KEY

client = SarvamAI(
    api_subscription_key=SARVAM_API_KEY
)

try:
    response = client.speech_to_text.transcribe(
        file=open("test_audio.wav", "rb"),
        model="saaras:v4",
        mode="transcribe",
        language_code="ta-IN"
    )

    print("\n--- KURAL AI: TAMIL TRANSCRIPTION ---")
    print("Detected language:", response.language_code)
    print("Transcript:", response.transcript)

except Exception as error:
    print("SARVAM API ERROR:", error)
