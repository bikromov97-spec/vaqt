import os
import time
import requests
from google import genai
from google.genai import types, errors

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


# ---------- AGENT ASBOBLARI ----------
def oldingi_postlar() -> str:
    """Kanalda avval chiqqan postlarni qaytaradi."""
    tg("sendMessage", chat_id=ADMIN, text="📚 Oldingi postlarni ko'ryapman")
    try:
        with open("postlar.txt", encoding="utf-8") as f:
            return f.read()[-5000:] or "Hali post yo'q"
    except FileNotFoundError:
        return "Hali post yo'q"


def vikipediya_qidir(sorov: str, til: str) -> str:
    """Vikipediyadan ma'lumot qidiradi. til: 'uz', 'ru' yoki 'en'."""
    tg("sendMessage", chat_id=ADMIN, text=f"🔎 Qidiryapman ({til}): {sorov}")
    if til not in ("uz", "ru", "en"):
        til = "uz"
    try:
        r = requests.get(
            f"https://{til}.wikipedia.org/w/api.php",
            params={"action": "query", "format": "json", "generator": "search",
                    "gsrsearch": sorov, "gsrlimit": 3, "prop": "extracts",
                    "exintro": 1, "explaintext": 1},
            headers={"User-Agent": "kanal-bot/1.0"},
            timeout=30,
        )
        sahifalar = r.json().get("query", {}).get("pages", {}).values()
        natija = "\n\n".join(f"{s['title']}: {s.get('extract', '')[:1500]}" for s in sahifalar)
        return natija or "Hech narsa topilmadi"
    except Exception as e:
        return f"Qidiruvda xato: {e}"


KORSATMA = """Sen Telegram kanalining AI agentisan. Maqsad: foydali va to'g'ri post tayyorlash.
Avval oldingi postlarni ko'r va takrorlama. Fakt kerak bo'lsa Vikipediyadan qidir,
natija yetarli bo'lmasa boshqa so'rov yoki boshqa tilda qidir.
Mavzu berilmasa yoki 'o'zing tanla' deyilsa, mavzuni o'zing tanla.
Yakunlashdan oldin matnni tekshir: xato, takror va to'qilgan fakt bo'lmasin.
Javob: faqat o'zbek tilidagi post matni, 900 belgigacha, Markdownsiz."""


def yoz(mavzu):
    xato = "bo'sh javob"
    for model in ["gemini-3.5-flash-lite", "gemini-3.1-flash-lite", "gemini-3.8-flash"]:
        try:
            javob = client.models.generate_content(
                model=model,
                config=types.GenerateContentConfig(
                    system_instruction=KORSATMA,
                    tools=[oldingi_postlar, vikipediya_qidir],
                    automatic_function_calling=types.AutomaticFunctionCallingConfig(
                        maximum_remote_calls=8
                    ),
                ),
                contents=f"Topshiriq: {mavzu}",
            )
            if javob.text:
                return javob.text
        except errors.APIError as e:
            xato = f"{e.code} {e.message}"
            time.sleep(20)
    tg("sendMessage", chat_id=ADMIN, text=f"Xato: {xato}"[:4000])
    raise SystemExit(1)


# ---------- TELEGRAM ----------
eski = tg("getUpdates", offset=-1)
offset = eski[-1]["update_id"] + 1 if eski else 0
tugash = time.time() + 60 * 60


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


tg("sendMessage", chat_id=ADMIN, text="Mavzuni yozing yoki 'o'zing tanla' deng.")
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
    with open("postlar.txt", "a", encoding="utf-8") as f:
        f.write(post + "\n---\n")
    tg("sendMessage", chat_id=ADMIN, text="Kanalga chiqdi ✅")
else:
    tg("sendMessage", chat_id=ADMIN, text="Bekor qilindi.")
