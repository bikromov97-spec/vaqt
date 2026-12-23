import os
import time
import requests
from google import genai
from google.genai import types

TOKEN = os.environ["BOT_TOKEN"]
KANAL = os.environ["KANAL"]
ADMIN = int(os.environ["ADMIN_ID"])
client = genai.Client()


def tg(method, **data):
    for urinish in range(5):
        try:
            r = requests.post(f"https://api.telegram.org/bot{TOKEN}/{method}", json=data, timeout=60)
            break
        except (requests.ConnectionError, requests.Timeout):
            if urinish == 4:
                raise
            time.sleep(5)
    if not r.ok:
        raise SystemExit(f"Telegram xatosi: {r.text}")
    return r.json()["result"]

def yubor(chat, matn, rasm, **extra):
    if rasm:
        return tg("sendPhoto", chat_id=chat, photo=rasm, caption=matn[:1024], **extra)
    return tg("sendMessage", chat_id=chat, text=matn[:4096], **extra)


def yoz(mavzu):
    from google.genai import errors
    for urinish in range(5):
        try:
            javob = client.models.generate_content(
                model="gemini-3.8-flash",
                config=types.GenerateContentConfig(
                    system_instruction="Sen Telegram kanal muallifisan. O'zbek tilida, sodda va "
                    "qiziqarli yoz. 900 belgidan oshirma. Markdown ishlatma. "
                    "Fakt va raqam to'qima. Faqat post matnini qaytar."
                ),
                contents=f"Mavzu: {mavzu}",
            )
            return javob.text
        except errors.ServerError:
            if urinish == 4:
                tg("sendMessage", chat_id=ADMIN, text="Google serveri band. Keyinroq qayta ishga tushiring.")
                raise
            time.sleep(30 * (urinish + 1))


# Eski xabarlarni o'tkazib yuboramiz
eski = tg("getUpdates", offset=-1)
offset = eski[-1]["update_id"] + 1 if eski else 0
tugash = time.time() + 60 * 60  # 1 soat kutadi


def kut():
    global offset
    while time.time() < tugash:
        for u in tg("getUpdates", offset=offset, timeout=30):
            offset = u["update_id"] + 1
            x = u.get("message") or u.get("callback_query")
            if x and x["from"]["id"] == ADMIN:
                return u
    tg("sendMessage", chat_id=ADMIN, text="Vaqt tugadi, post chiqmadi.")
    raise SystemExit


tg("sendMessage", chat_id=ADMIN, text="Bugungi mavzuni yozing. Rasm bilan ham yuborsangiz bo'ladi.")
while True:
    m = kut().get("message", {})
    mavzu = m.get("text") or m.get("caption")
    if mavzu and not mavzu.startswith("/"):
        break
rasm = m["photo"][-1]["file_id"] if "photo" in m else None

tugmalar = {"inline_keyboard": [[
    {"text": "✅ Chiqarish", "callback_data": "ha"},
    {"text": "🔄 Qayta", "callback_data": "qayta"},
    {"text": "❌ Bekor", "callback_data": "yoq"},
]]}

while True:
    post = yoz(mavzu)
    xabar = yubor(ADMIN, post, rasm, reply_markup=tugmalar)
    while True:
        q = kut().get("callback_query")
        if q and q["message"]["message_id"] == xabar["message_id"]:
            break
    tg("answerCallbackQuery", callback_query_id=q["id"])
    if q["data"] != "qayta":
        break

if q["data"] == "ha":
    yubor(KANAL, post, rasm)
    tg("sendMessage", chat_id=ADMIN, text="Kanalga chiqdi ✅")
else:
    tg("sendMessage", chat_id=ADMIN, text="Bekor qilindi.")
