import os
from datetime import datetime
from zoneinfo import ZoneInfo
import requests
from google import genai
from google.genai import types

bugun = datetime.now(ZoneInfo("Asia/Tashkent")).date().isoformat()

mavzu = None
with open("mavzular.txt", encoding="utf-8") as f:
    for qator in f:
        sana, _, matn = qator.partition("|")
        if sana.strip() == bugun:
            mavzu = matn.strip()

if not mavzu:
    raise SystemExit(f"{bugun} uchun mavzu yozilmagan")

client = genai.Client()
javob = client.models.generate_content(
    model="gemini-3.8-flash",
    config=types.GenerateContentConfig(
        system_instruction="Sen Telegram kanal muallifisan. O'zbek tilida, sodda va "
        "qiziqarli yoz. 1500 belgidan oshirma. Markdown ishlatma. "
        "Fakt va raqam to'qima. Faqat post matnini qaytar."
    ),
    contents=f"Mavzu: {mavzu}",
)

r = requests.post(
    f"https://api.telegram.org/bot{os.environ['BOT_TOKEN']}/sendMessage",
    json={"chat_id": os.environ["KANAL"], "text": javob.text},
    timeout=30,
)
if not r.ok:
    raise SystemExit(f"Telegram xatosi: {r.text}")
