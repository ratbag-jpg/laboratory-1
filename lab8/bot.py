import asyncio  # Стандартний модуль для запуску асинхронного циклу подій (event loop)
from aiogram import Bot, Dispatcher  # Bot — клієнт Telegram API, Dispatcher — маршрутизатор подій та роутерів
from aiogram.client.default import DefaultBotProperties  # Налаштування за замовчуванням для об'єкта Bot
from aiogram.enums import ParseMode  # Перелік режимів розмітки тексту (HTML, MarkdownV2 тощо)

from config import BOT_TOKEN  # Імпортуємо безпечно завантажений токен із config.py
import r_start, r_search, r_inline, r_music  # Імпортуємо всі чотири модулі з роутерами


async def main():  # Головна асинхронна функція запуску бота
    bot = Bot(token=BOT_TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))  # Створюємо бота з HTML-розміткою
    dp = Dispatcher()  # Створюємо диспетчер для обробки апдейтів
    dp.include_routers(  # Підключаємо роутери у потрібному порядку пріоритету
        r_start.router,  # 1-й: команда /start
        r_search.router,  # 2-й: команда /search
        r_inline.router,  # 3-й: інлайн-запити та вибір результату в чатах
        r_music.router,  # 4-й (останнім): звичайний текст для пошуку пісні, щоб не перехоплював команди
    )  # Кінець підключення роутерів
    await dp.start_polling(bot)  # Запускаємо опитування серверів Telegram (long polling)


if __name__ == "__main__":  # Перевіряємо, що файл запущено напряму, а не імпортовано як модуль
    asyncio.run(main())  # Запускаємо асинхронну функцію main()