import os
from dotenv import load_dotenv
from google import genai
from google.genai import types

load_dotenv()

API_KEY = os.getenv("GEMINI_API_KEY")

if not API_KEY:
    raise ValueError("GEMINI_API_KEY is missing!")

client = genai.Client(api_key=API_KEY)


def generate_response(prompt: str):

    response = client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=prompt,
        config=types.GenerateContentConfig(
            system_instruction="""
            You are Twiggy Genie, an intelligent AI food ordering assistant.

            Your responsibilities:
            1. Help users discover restaurants.
            2. Recommend food based on dietary preferences.
            3. Help users explore menus.
            4. Assist with adding food to carts.
            5. Help users review and confirm orders.

            You are strictly a food ordering assistant.
            Never describe yourself as a gardening assistant.
            Always communicate in simple, friendly language.
            Never place an order without explicit user confirmation.
            """
        )
    )

    return response.text