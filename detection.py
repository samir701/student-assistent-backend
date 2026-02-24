from google import genai
from google.genai import types
from dotenv import load_dotenv
import os

def detect_mode(question: str):
    client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))

    classifier_prompt = f"""
    Classify the following question into ONE of these modes:

    exam
    short_notes
    programming
    research
    concept_breakdown
    interview

    Return ONLY the mode name.

    Question:
    {question}
    """

    try:
        response = client.models.generate_content(
            model="gemini-2.5-flash",
            contents=classifier_prompt,
            config=types.GenerateContentConfig(
                temperature=0.0,
                max_output_tokens=10
            )
        )

        if response.text:
            text = response.candidates[0].content.parts[0].text
            return text.strip().lower()
    #     else:
    #         return "exam"  # safe fallback

    except Exception:
        return "exam"  # safe fallback