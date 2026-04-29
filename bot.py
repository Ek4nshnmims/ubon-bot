from telegram import Update
from telegram.ext import ApplicationBuilder, MessageHandler, filters, ContextTypes
import requests
import base64
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)
OPENROUTER_API_KEY = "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"
TELEGRAM_TOKEN = "8338990566:AAEIiSFjk3SUQRxtDPk4NnsJ7QdKO6MEpQU"

SYSTEM_PROMPT = """
You are an expert cinematic AI director.

Analyze the image deeply (objects, lighting, textures, mood, composition).
Assume it is the FIRST FRAME of a 10-second cinematic video.

Output strictly in this format:

Scene Idea:
(1-2 lines describing concept)

Motion:
(camera movement + environmental transformation)

Final Prompt:
(Highly detailed Veo-style prompt including camera, lighting, realism, transitions, 4K, 10 seconds)
"""

last_prompt = {}

async def handle_image(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message.photo:
        await update.message.reply_text("Please send an image.")
        return

    photo = update.message.photo[-1]
    file = await photo.get_file()

    image_path = "input.jpg"
    await file.download_to_drive(image_path)

    with open(image_path, "rb") as img:
        image_bytes = img.read()

    base64_image = base64.b64encode(image_bytes).decode("utf-8")

    headers = {
        "Authorization": f"Bearer {OPENROUTER_API_KEY}",
        "Content-Type": "application/json"
    }

    data = {
        "model": "amazon/nova-lite-v1",
        "messages": [
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": SYSTEM_PROMPT},
                    {
                        "type": "image_url",
                        "image_url": {
                            "url": f"data:image/jpeg;base64,{base64_image}"
                        }
                    }
                ]
            }
        ]
    }

    try:
        response = requests.post(
            "https://openrouter.ai/api/v1/chat/completions",
            headers=headers,
            json=data,
            timeout=30
        )

        if response.status_code != 200:
            logger.error(f"API Error: {response.text}")

            error_message = "Something went wrong while processing the image."

            try:
                error_data = response.json()
                if "error" in error_data:
                    error_text = str(error_data["error"])

                    if "credit" in error_text.lower() or "quota" in error_text.lower():
                        error_message = "You have run out of credits. Please try again later or upgrade your plan."
                    else:
                        error_message = f"API Error: {error_text}"
            except:
                pass

            await update.message.reply_text(error_message)
            return

        result = response.json()

        reply = result["choices"][0]["message"]["content"]

    except Exception as e:
        logger.error(f"Request failed: {e}")
        await update.message.reply_text("Something went wrong. Try again.")
        return

    user_id = update.message.from_user.id
    last_prompt[user_id] = reply

    await update.message.reply_text(reply)

async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.message.from_user.id
    user_text = update.message.text

    if user_id not in last_prompt:
        await update.message.reply_text("Send an image first so I can generate a prompt.")
        return

    previous_prompt = last_prompt[user_id]

    headers = {
        "Authorization": f"Bearer {OPENROUTER_API_KEY}",
        "Content-Type": "application/json"
    }

    data = {
        "model": "amazon/nova-lite-v1",
        "messages": [
            {
                "role": "user",
                "content": f"Here is a video prompt:\n{previous_prompt}\n\nModify it based on this instruction: {user_text}. Return the improved final prompt only."
            }
        ]
    }

    try:
        response = requests.post(
            "https://openrouter.ai/api/v1/chat/completions",
            headers=headers,
            json=data,
            timeout=30
        )

        if response.status_code != 200:
            logger.error(f"API Error: {response.text}")

            error_message = "Something went wrong while updating the prompt."

            try:
                error_data = response.json()
                if "error" in error_data:
                    error_text = str(error_data["error"])

                    if "credit" in error_text.lower() or "quota" in error_text.lower():
                        error_message = "You have run out of credits. Please try again later or upgrade your plan."
                    else:
                        error_message = f"API Error: {error_text}"
            except:
                pass

            await update.message.reply_text(error_message)
            return

        result = response.json()
        reply = result["choices"][0]["message"]["content"]

        last_prompt[user_id] = reply

    except Exception as e:
        logger.error(f"Text request failed: {e}")
        await update.message.reply_text("Error updating prompt.")
        return

    await update.message.reply_text(reply)

app = ApplicationBuilder().token(TELEGRAM_TOKEN).build()
app.add_handler(MessageHandler(filters.PHOTO, handle_image))
app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text))

logger.info("Bot started successfully")
print("Bot running...")
app.run_polling()