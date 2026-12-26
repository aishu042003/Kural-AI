
import os
from dotenv import load_dotenv

load_dotenv()

SARVAM_API_KEY = os.getenv("SARVAM_API_KEY")

if not SARVAM_API_KEY:
    raise ValueError("Sarvam API key is missing. Check your .env file.")

print("Sarvam API key loaded successfully!")
