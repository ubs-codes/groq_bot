import os
from dotenv import load_dotenv
from groq import AsyncGroq

load_dotenv()

MODEL = "llama-3.3-70b-versatile"


def _get_client() -> AsyncGroq:
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        raise RuntimeError("GROQ_API_KEY .env faylida topilmadi!")
    return AsyncGroq(api_key=api_key)


async def generate_mustaqil_ish_text(fan_nomi: str, mavzu_nomi: str) -> str:
    """Generate structured academic text for mustaqil ish using Groq AI."""
    client = _get_client()
    prompt = (
        f"'{fan_nomi}' fanidan '{mavzu_nomi}' mavzusida universitet talabasi uchun "
        f"mustaqil ish matnini o'zbek tilida yozing.\n"
        f"Tuzilishi: Kirish, Asosiy qism (2-3 ta bo'lim), Xulosa.\n"
        f"Matn ilmiy, aniq, ravon va tushunarli bo'lsin."
    )
    response = await client.chat.completions.create(
        model=MODEL,
        messages=[
            {
                "role": "system",
                "content": "Siz oliy ta'lim muassasalari uchun ilmiy-o'quv matnlar yozuvchi yordamchisiz.",
            },
            {"role": "user", "content": prompt},
        ],
    )
    return response.choices[0].message.content.strip()


async def chat_with_ai(user_message: str) -> str:
    """Simple AI chat response using Groq."""
    client = _get_client()
    response = await client.chat.completions.create(
        model=MODEL,
        messages=[
            {
                "role": "system",
                "content": "Siz foydali AI yordamchisiz. O'zbek tilida aniq va qisqa javob bering.",
            },
            {"role": "user", "content": user_message},
        ],
    )
    return response.choices[0].message.content.strip()
