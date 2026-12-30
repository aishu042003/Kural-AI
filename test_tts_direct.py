
import asyncio
from sarvamai import AsyncSarvamAI
from config import SARVAM_API_KEY


async def main():
    client = AsyncSarvamAI(
        api_subscription_key=SARVAM_API_KEY
    )

    try:
        result = await client.text_to_speech.convert(
            text="வணக்கம்! டெமோ மருத்துவமனைக்கு வரவேற்கிறோம்.",
            language_code="ta-IN",
            speaker="gokul",
            model="bulbul:v3",
            output_audio_codec="wav",
        )

        print("\nTTS SUCCESS")
        print("Audio returned:", bool(result.audios))
        print("Audio count:", len(result.audios))

        if result.audios:
            print("First audio length:", len(result.audios[0]))

    except Exception as error:
        print("\nTTS FAILED")
        print("Error type:", type(error).__name__)
        print("Error:", repr(error))
        print("Status code:", getattr(error, "status_code", None))
        print("Error body:", getattr(error, "body", None))
        print("Error message:", getattr(error, "message", None))
        print("Response:", getattr(error, "response", None))


asyncio.run(main())
