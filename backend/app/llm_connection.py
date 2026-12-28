import os

from dotenv import load_dotenv
from openai import OpenAI

from backend.app.database import BASE_DIR


load_dotenv(BASE_DIR / ".env")

api_key = os.getenv("GEMINI_API_KEY")

if not api_key:
    raise ValueError(
        "GEMINI_API_KEY is missing"
    )


client = OpenAI(
    api_key=api_key,
    base_url=(
        "https://generativelanguage.googleapis.com"
        "/v1beta/openai/"
    )
)


response = client.chat.completions.create(

    model=os.getenv(
        "GEMINI_MODEL",
        "gemini-3.1-flash-lite"
    ),

    messages=[
        {
            "role": "system",
            "content": (
                "You are PayPilot, an accounts "
                "receivable assistant."
            )
        },
        {
            "role": "user",
            "content": (
                "What is a partially paid invoice? "
                "Explain in one sentence."
            )
        }
    ]
)


print(response.choices[0].message.content)