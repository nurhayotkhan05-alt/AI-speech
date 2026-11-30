import threading
import time
import requests
from telegram.ext import Updater, CommandHandler, MessageHandler, Filters

import google.generativeai as genai
from io import BytesIO


GEMINI_API_KEY = ""
BOT_TOKEN = ""

genai.configure(api_key=GEMINI_API_KEY)
model = genai.GenerativeModel('gemini-2.5-flash')

users = {}


def hadle_massege(update,context):
    user_id = update.effective_user.id
    text = update.message.text

    if user_id not in users:
        users[user_id] = []
    users[user_id].append(f"Foydalanuvchilar: {text}")
    prompt = "\n".join(users[user_id])
    response = model.generate_content(prompt)
    answer = response.text
    users[user_id].append(f"Bot: {answer}")
    update.message.reply_text(answer[:4096])

def generative_image(update, context):
    prompt = " ".join(context.args)

    if not prompt:
        update.message.reply_text("Misol /image cat astronaut")
        return

    msg = update.message.reply_text("Rasm yaratilmoqda... 0%")

    def fake_progress():
        percent = 0
        while percent < 90:
            try:
                percent += 10
                msg.edit_text(f"Rasm yaratilmoqda... {percent}%")
                time.sleep(1)
            except:
                break

    threading.Thread(target=fake_progress, daemon=True).start()

    try:
        url = f"https://image.pollinations.ai/prompt/{prompt}"
        img = requests.get(url, timeout=120).content

        msg.edit_text("Rasm tayyor !")
        update.message.reply_photo(photo=BytesIO(img))

    except Exception as e:
        msg.edit_text(f"Xatolik: {e}")


updater = Updater(BOT_TOKEN, use_context=True)

dp = updater.dispatcher
dp.add_handler(CommandHandler("image", generative_image))
dp.add_handler(MessageHandler(Filters.text & ~Filters.command, handle_message))

print("Bot ishga tushdi...")
updater.start_polling()
updater.idle()


