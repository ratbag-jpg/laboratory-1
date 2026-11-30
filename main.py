import os
import telebot
from dotenv import load_dotenv

# 1. Дістаємо токен із секретного файлу .env
load_dotenv()
TOKEN = os.getenv("BOT_TOKEN")

# 2. Підключаємося до бота
bot = telebot.TeleBot(TOKEN)

# 3. Команда /start
@bot.message_handler(commands=["start"])
def start(message):
    bot.send_message(message.chat.id, "Привіт! Напиши мені щось, і я повторю.")

# 4. Ехо — відповідає тим самим текстом, що надіслав користувач
@bot.message_handler(content_types=["text"])
def echo(message):
    bot.send_message(message.chat.id, message.text)

# 5. Обов'язкова точка входу (запуск бота)
if __name__ == "__main__":
    print("Бот працює...")
    bot.infinity_polling()