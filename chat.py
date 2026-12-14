import json
import os
from dotenv import load_dotenv
from groq import Groq
from docx_generator import create_mustaqil_ish

load_dotenv()

MODEL = "llama-3.3-70b-versatile"

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "create_mustaqil_ish",
            "description": (
                "Shablon asosida mustaqil ish (.docx) hujjatini yaratadi. "
                "Foydalanuvchi mustaqil ish yaratishni so'raganda barcha kerakli "
                "ma'lumotlarni yig'ib, mavzu bo'yicha batafsil matn yozib ushbu funksiyani chaqiring."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "yunalish_nomi": {
                        "type": "string",
                        "description": "Ta'lim yo'nalishi nomi (masalan: Dasturiy injiniring)",
                    },
                    "guruhi": {
                        "type": "string",
                        "description": "Talaba guruhi (masalan: DI-21)",
                    },
                    "talaba_ismi": {
                        "type": "string",
                        "description": "Talabaning to'liq ismi (masalan: Ali Valiyev)",
                    },
                    "fan_nomi": {
                        "type": "string",
                        "description": "Fan nomi (masalan: Sun'iy intellekt)",
                    },
                    "uqituvchi": {
                        "type": "string",
                        "description": "Qabul qiluvchi o'qituvchi ismi",
                    },
                    "mavzu_nomi": {
                        "type": "string",
                        "description": "Mustaqil ish mavzusi",
                    },
                    "matn": {
                        "type": "string",
                        "description": "Mustaqil ishning to'liq ilmiy-nazariy matni (kirish, asosiy qism, xulosa)",
                    },
                },
                "required": [
                    "yunalish_nomi",
                    "guruhi",
                    "talaba_ismi",
                    "fan_nomi",
                    "uqituvchi",
                    "mavzu_nomi",
                    "matn",
                ],
            },
        },
    }
]

SYSTEM_PROMPT = (
    "Siz foydali AI yordamchisiz. Foydalanuvchi bilan o'zbek tilida (yoki foydalanuvchi "
    "yozgan tilda) muloqot qilasiz. Agar foydalanuvchi mustaqil ish yaratishni so'rasa, "
    "yo'nalish nomi, guruhi, talaba ismi, fan nomi, o'qituvchi ismi va mavzu nomini aniqlang "
    "(agar biror ma'lumot yetishmasa, so'rang). Barcha ma'lumotlar mavjud bo'lganda, "
    "mavzu bo'yicha sifatli, batafsil matn (kirish, asosiy qism, xulosa) yozing va "
    "`create_mustaqil_ish` funksiyasini chaqiring."
)


def run_chat() -> None:
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        raise RuntimeError("GROQ_API_KEY .env faylida topilmadi!")

    client = Groq(api_key=api_key)
    messages = [{"role": "system", "content": SYSTEM_PROMPT}]

    print("Groq AI Chat ishga tushdi! (Chiqish uchun 'exit' yoki 'quit' yozing)\n")

    while True:
        try:
            user_input = input("Siz: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nXayr!")
            break

        if not user_input:
            continue
        if user_input.lower() in {"exit", "quit", "chiqish"}:
            print("Xayr!")
            break

        messages.append({"role": "user", "content": user_input})

        response = client.chat.completions.create(
            model=MODEL,
            messages=messages,
            tools=TOOLS,
            tool_choice="auto",
        )

        assistant_msg = response.choices[0].message
        messages.append(assistant_msg)

        if assistant_msg.tool_calls:
            for tool_call in assistant_msg.tool_calls:
                if tool_call.function.name == "create_mustaqil_ish":
                    args = json.loads(tool_call.function.arguments)
                    file_path = create_mustaqil_ish(**args)
                    tool_result = json.dumps(
                        {"status": "success", "file_path": file_path},
                        ensure_ascii=False,
                    )
                    messages.append(
                        {
                            "role": "tool",
                            "tool_call_id": tool_call.id,
                            "content": tool_result,
                        }
                    )

            follow_up = client.chat.completions.create(
                model=MODEL,
                messages=messages,
            )
            final_msg = follow_up.choices[0].message
            messages.append(final_msg)
            print(f"\nAI: {final_msg.content}\n")
        else:
            print(f"\nAI: {assistant_msg.content}\n")


if __name__ == "__main__":
    run_chat()
