from aiogram import Router  # Імпортуємо Router для розбиття обробників по окремих файлах
from aiogram.filters import CommandStart  # Фільтр, який спрацьовує на команду /start
from aiogram.types import Message  # Тип вхідного повідомлення від користувача

router = Router()  # Створюємо окремий роутер для базових команд


@router.message(CommandStart())  # Реєструємо хендлер на /start у цьому роутері
async def start(msg: Message):  # Асинхронна функція-обробник команди /start
    await msg.answer(  # Відправляємо користувачу вітальне повідомлення з підказкою команд
        "Напиши назву пісні — дам список і MP3.\n"  # Пояснення основного сценарію пошуку треку
        "Або: <code>/search Виконавець</code> чи <code>/search Виконавець - Альбом</code>."  # Підказка по /search
    )  # Кінець виклику відправки повідомлення