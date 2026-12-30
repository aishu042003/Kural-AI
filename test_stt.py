from services.sarvam_service import sarvam

audio_file = "data/audio/hospital_response.mp3"

print("KURAL AI - SPEECH RECOGNITION TEST")

try:
    result = sarvam.speech_to_text(audio_file)

    print("\nTRANSCRIPTION SUCCESS!")
    print("Recognized text:", result["transcript"])
    print("Detected language:", result["language"])
    print("Request ID:", result["request_id"])

except Exception as e:
    print("\nSTT ERROR:", str(e))
