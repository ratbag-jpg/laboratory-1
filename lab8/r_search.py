import aiohttp  # Асинхронний HTTP-клієнт для запитів до зовнішніх API без блокування бота
from aiogram import Router  # Клас роутера aiogram для групування хендлерів
from aiogram.filters import Command  # Фільтр для відлову довільної команди, наприклад /search
from aiogram.types import Message  # Тип повідомлення Telegram

router = Router()  # Створюємо роутер для логіки пошуку інфо про артиста/альбом
HEADERS = {"User-Agent": "Lab8MusicBot/1.0 (student@example.com)"}  # Заголовок User-Agent (вимога API Вікіпедії)


async def wiki_summary(query: str) -> str | None:  # Асинхронна функція отримання короткої статті з Вікіпедії
    for lang in ("uk", "en"):  # Перебираємо спочатку українську Вікіпедію, потім англійську
        search_url = f"https://{lang}.wikipedia.org/w/api.php"  # Формуємо URL пошукового API обраної мови
        params = {"action": "opensearch", "search": query, "limit": 1, "format": "json"}  # Параметри пошуку статті
        async with aiohttp.ClientSession(headers=HEADERS) as s:  # Відкриваємо асинхронну HTTP-сесію
            async with s.get(search_url, params=params) as r:  # Робимо GET-запит до пошуку Вікіпедії
                if r.status != 200:  # Якщо сервер повернув не 200 OK
                    continue  # Переходимо до наступної мови
                data = await r.json()  # Парсимо JSON-відповідь від Вікіпедії
                if not data[1]:  # data[1] містить список знайдених заголовків; якщо він порожній
                    continue  # Шукаємо в іншій мовній версії
                title = data[1][0]  # Беремо перший (найрелевантніший) заголовок статті

            sum_url = f"https://{lang}.wikipedia.org/api/rest_v1/page/summary/{title}"  # URL для отримання короткого опису
            async with s.get(sum_url) as r:  # Робимо запит на summary знайденої сторінки
                if r.status == 200:  # Якщо стаття успішно отримана
                    info = await r.json()  # Розбираємо JSON з даними статті
                    extract = info.get("extract")  # Дістаємо текст короткого опису (біографія/опис альбому)
                    page_url = info.get("content_urls", {}).get("desktop", {}).get("page", "")  # Посилання на статтю
                    if extract:  # Якщо опис не порожній
                        return (  # Повертаємо форматований HTML-текст для Telegram
                            f"📖 <b>{info.get('title', title)}</b>\n\n"  # Жирний заголовок статті
                            f"{extract}\n\n"  # Сам текст довідки
                            f"🔗 <a href=\"{page_url}\">Читати далі</a>"  # Клікабельне посилання на повну статтю
                        )  # Кінець повернення рядка
    return None  # Якщо нічого не знайдено ні в uk, ні в en — повертаємо None


@router.message(Command("search"))  # Хендлер реагує на команду /search у чаті з ботом
async def search_info(msg: Message):  # Функція обробки команди /search
    parts = msg.text.split(maxsplit=1)  # Ділимо текст повідомлення максимум на 2 частини: команду і аргумент
    if len(parts) < 2:  # Якщо після /search користувач нічого не написав
        await msg.answer(  # Показуємо приклад правильного використання команди
            "Приклад: <code>/search Bring Me the Horizon</code> або "  # Приклад пошуку виконавця
            "<code>/search Bring Me the Horizon - Sempiternal</code>"  # Приклад пошуку виконавця та альбому
        )  # Кінець відповіді
        return  # Завершуємо виконання хендлера

    raw = parts[1].strip()  # Прибираємо зайві пробіли з країв запиту
    query = raw.split("-", 1)[1].strip() if "-" in raw else raw  # Якщо є "-", беремо назву альбому; інакше весь запит

    text = await wiki_summary(query)  # Шукаємо довідку у Вікіпедії за сформованим запитом
    if not text and "-" in raw:  # Якщо окремої статті про альбом не знайшли, а "-" був у запиті
        text = await wiki_summary(raw.replace("-", ""))  # Пробуємо пошукати разом (виконавець + альбом)

    await msg.answer(text or f"Не знайшов довідку про «{raw}» у Вікіпедії.")  # Відправляємо результат або повідомлення про відсутність