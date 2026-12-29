
import os
from dotenv import load_dotenv
from sarvamai import SarvamAI

load_dotenv()

api_key = os.getenv("SARVAM_API_KEY")

if not api_key:
    raise ValueError("SARVAM_API_KEY is missing!")

client = SarvamAI(api_subscription_key=api_key)

try:
    response = client.text.translate(
        input="Hello, welcome to Kural AI!",
        source_language_code="en-IN",
        target_language_code="ta-IN",
        model="mayura:v1"
    )

    print("Sarvam API connection successful!")
    print("Tamil Translation:")
    print(response)

except Exception as e:
    print("API request failed:")
    print(e)
