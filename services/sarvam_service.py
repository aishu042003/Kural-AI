import os
import base64
import requests

from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

API_KEY = os.getenv("SARVAM_API_KEY")
BASE_URL = "https://api.sarvam.ai"

AUDIO_DIR = Path("data/audio")
AUDIO_DIR.mkdir(parents=True, exist_ok=True)


class SarvamService:

    def __init__(self):
        if not API_KEY:
            raise ValueError("SARVAM_API_KEY missing in .env file")

        self.headers = {
            "api-subscription-key": API_KEY
        }

    # PATIENT SPEECH TO TEXT
    def speech_to_text(self, audio_path):

        audio_path = Path(audio_path)

        if not audio_path.exists():
            raise FileNotFoundError(f"Audio file not found: {audio_path}")

        url = f"{BASE_URL}/speech-to-text"

        with open(audio_path, "rb") as audio:
            files = {
                "file": (audio_path.name, audio, "audio/mpeg")
            }

            data = {
                "model": "saaras:v4",
                "language_code": "unknown",
                "mode": "codemix"
            }

            response = requests.post(
                url,
                headers=self.headers,
                files=files,
                data=data,
                timeout=120
            )

        if response.status_code != 200:
            raise Exception(
                f"Sarvam STT Error {response.status_code}: {response.text}"
            )

        result = response.json()

        return {
            "transcript": result.get("transcript", ""),
            "language": result.get("language_code"),
            "request_id": result.get("request_id")
        }

    # FEMALE TAMIL VOICE GENERATION
    def text_to_speech(self, text, language="ta-IN"):

        url = f"{BASE_URL}/text-to-speech"

        payload = {
            "text": text[:2500],
            "model": "bulbul:v3",
            "language_code": language,
            "speaker": "priya",
            "pace": 1.0,
            "speech_sample_rate": 22050,
            "output_audio_codec": "mp3"
        }

        response = requests.post(
            url,
            headers={
                **self.headers,
                "Content-Type": "application/json"
            },
            json=payload,
            timeout=120
        )

        if response.status_code != 200:
            raise Exception(
                f"Sarvam TTS Error {response.status_code}: {response.text}"
            )

        result = response.json()
        audio_data = base64.b64decode(result["audios"][0])

        output_path = AUDIO_DIR / "hospital_response.mp3"

        with open(output_path, "wb") as audio_file:
            audio_file.write(audio_data)

        return str(output_path)


sarvam = SarvamService()
