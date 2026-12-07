import asyncio  # Для неблокуючого запуску yt-dlp у потоці
import glob  # Для пошуку тимчасових файлів за маскою
import os  # Для роботи з файлами на диску
import re  # Для очищення назв та формування безпечних імен файлів
import yt_dlp  # Для пошуку та завантаження аудіо/обкладинок
from aiogram import Router, Bot  # Router — для роутера, Bot — для викликів API (редагування інлайн-повідомлень)
from aiogram.types import (  # Типи для інлайн-режиму та медіа
    InlineQuery,  # Вхідний запит "@bot_name текст" з будь-якого чату
    InlineQueryResultArticle,  # Картка результату у випадаючому списку інлайн-пошуку
    InputTextMessageContent,  # Текст, який одразу вставиться в чат після вибору картки
    InlineKeyboardMarkup,  # Клавіатура під повідомленням
    InlineKeyboardButton,  # Кнопка під повідомленням
    ChosenInlineResult,  # Подія вибору користувачем конкретного варіанту з інлайн-списку
    FSInputFile,  # Локальний файл для завантаження на сервери Telegram
    InputMediaAudio,  # Медіа-об'єкт аудіо для заміни повідомлення через edit_message_media
)

router = Router()  # Створюємо роутер для інлайн-пошуку в чатах


def parse_artist_title(raw_title: str, uploader: str) -> tuple[str, str]:  # Виділяємо виконавця і назву пісні
    cleaned = re.sub(  # Прибираємо зайві теги типу [Official Video], (Lyrics) тощо
        r"\s*[\(\[](official\s*(video|audio|lyric\s*video|music\s*video)|lyric\s*video|lyrics|audio|hd|hq|4k)[\)\]]",  # Шаблон тегів
        "",  # Видаляємо тег
        raw_title,  # Назва відео
        flags=re.IGNORECASE,  # Незалежно від регістру
    ).strip()  # Прибираємо крайні пробіли

    if " - " in cleaned:  # Якщо є розділювач " - "
        artist, title = cleaned.split(" - ", 1)  # Розділяємо на виконавця і назву
        return artist.strip(), title.strip()  # Повертаємо пару
    if " – " in cleaned:  # Якщо є довге тире " – "
        artist, title = cleaned.split(" – ", 1)  # Розділяємо за довгим тире
        return artist.strip(), title.strip()  # Повертаємо пару

    clean_uploader = re.sub(r"\s*-\s*Topic$", "", uploader or "", flags=re.IGNORECASE).strip()  # Чистимо "- Topic"
    return (clean_uploader or "Unknown"), cleaned  # Повертаємо виконавця та назву


def yt_find(q: str):  # Пошук 5 треків для випадаючого списку "@bot_name запит"
    with yt_dlp.YoutubeDL({"quiet": True, "extract_flat": True, "noplaylist": True}) as ydl:  # Швидкий пошук без скачування
        res = ydl.extract_info(f"ytsearch5:{q}", download=False)  # Отримуємо перші 5 результатів
        return [e for e in res.get("entries", []) if e]  # Фільтруємо порожні записи


def download_mp3_with_cover(vid: str) -> tuple[str, str, str, str | None]:  # Качає MP3 та обкладинку для інлайн-вибору
    prefix = f"inline_{vid}"  # Префікс тимчасових файлів інлайн-режиму
    opts = {  # Налаштування yt-dlp
        "format": "bestaudio/best",  # Найкраще доступне аудіо
        "outtmpl": f"{prefix}.%(ext)s",  # Шлях тимчасового файлу
        "writethumbnail": True,  # Завантажуємо обкладинку
        "quiet": True,  # Без зайвих логів
        "noplaylist": True,  # Тільки одне відео
        "postprocessors": [  # Конвертація в MP3 та робота з обкладинкою через FFmpeg
            {"key": "FFmpegExtractAudio", "preferredcodec": "mp3", "preferredquality": "192"},  # У MP3 192kbps
            {"key": "FFmpegThumbnailsConvertor", "format": "jpg"},  # Обкладинка у JPG
            {"key": "EmbedThumbnail"},  # Вшиваємо обкладинку у сам MP3
        ],
    }  # Кінець opts

    with yt_dlp.YoutubeDL(opts) as ydl:  # Запускаємо завантаження та постобробку
        info = ydl.extract_info(f"https://youtu.be/{vid}", download=True)  # Отримуємо метадані та скачуємо файл
        raw_title = info.get("title", "Track")  # Назва відео/треку
        uploader = info.get("artist") or info.get("uploader", "Unknown")  # Виконавець або канал

    artist, title = parse_artist_title(raw_title, uploader)  # Розділяємо на виконавця і назву
    safe_name = re.sub(r'[\\/*?:"<>|]', "", f"{artist} - {title}").strip() or vid  # Безпечне ім'я файлу
    mp3_path = f"{safe_name}.mp3"  # Підсумковий шлях до MP3

    if os.path.exists(mp3_path):  # Якщо файл вже існує
        os.remove(mp3_path)  # Видаляємо старий файл
    if os.path.exists(f"{prefix}.mp3"):  # Якщо з'явився конвертований файл
        os.rename(f"{prefix}.mp3", mp3_path)  # Перейменовуємо у "Виконавець - Назва.mp3"

    thumb_path = None  # Шлях до обкладинки
    for ext in ("jpg", "jpeg", "webp", "png"):  # Шукаємо файл обкладинки за розширенням
        candidate = f"{prefix}.{ext}"  # Можливе ім'я файлу обкладинки
        if os.path.exists(candidate):  # Якщо файл знайдено
            thumb_path = candidate  # Запам'ятовуємо шлях
            break  # Виходимо з циклу

    return mp3_path, title, artist, thumb_path  # Повертаємо дані готового треку


def cleanup_files(vid: str, mp3_path: str | None, thumb_path: str | None):  # Видаляємо тимчасові файли з диска
    for p in (mp3_path, thumb_path):  # Перебираємо MP3 та обкладинку
        if p and os.path.exists(p):  # Якщо файл існує
            try:
                os.remove(p)  # Видаляємо його
            except OSError:  # Якщо виникла системна помилка видалення
                pass  # Ігноруємо
    for leftover in glob.glob(f"inline_{vid}.*"):  # Видаляємо всі інші тимчасові файли з цим префіксом
        try:
            os.remove(leftover)  # Видаляємо файл
        except OSError:  # Якщо не вдалося видалити
            pass  # Пропускаємо


@router.inline_query()  # Хендлер обробляє запити виду "@bot_name назва_пісні" у будь-якому чаті
async def inline_search(q: InlineQuery):  # Функція формування випадаючого списку варіантів
    text = q.query.strip()  # Отримуємо пошуковий запит після юзернейма бота
    if len(text) < 2:  # Не робимо пошук на порожній рядок або 1 символ
        return  # Виходимо

    items = await asyncio.to_thread(yt_find, text)  # Шукаємо 5 треків у фоновому потоці
    stub_kb = InlineKeyboardMarkup(inline_keyboard=[  # Тимчасова кнопка (дозволяє Telegram оновлювати повідомлення)
        [InlineKeyboardButton(text="⏳ Завантажується MP3...", callback_data="noop")]  # Текст статусу на кнопці
    ])  # Кінець клавіатури

    cards = [  # Формуємо список карток для спливного меню
        InlineQueryResultArticle(  # Окрема картка треку в інлайн-списку
            id=i["id"],  # ID відео передамо далі в chosen_inline_result.result_id
            title=i.get("title", "Трек"),  # Заголовок картки у списку
            description=i.get("uploader", ""),  # Опис (автор/канал) під заголовком
            reply_markup=stub_kb,  # Кнопка на тимчасовому повідомленні
            input_message_content=InputTextMessageContent(  # Текст, який з'явиться в чаті одразу після кліку
                message_text=f"⏳ Завантажую <b>{i.get('title')}</b>..."  # Повідомлення про початок завантаження
            ),
        )
        for i in items  # Для кожного знайденого треку
    ]  # Кінець списку cards
    await q.answer(cards, cache_time=10, is_personal=True)  # Відправляємо список варіантів у Telegram


@router.chosen_inline_result()  # Спрацьовує, коли користувач натискає на обраний трек у списку в чаті
async def on_inline_chosen(chosen: ChosenInlineResult, bot: Bot):  # Асинхронний обробник вибору інлайн-результату
    if not chosen.inline_message_id:  # Якщо повідомлення не має inline_message_id (наприклад, не увімкнено feedback)
        return  # Не можемо відредагувати його в чаті

    vid = chosen.result_id  # Отримуємо ID обраного треку
    mp3 = None  # Шлях до MP3
    thumb = None  # Шлях до обкладинки
    try:
        mp3, title, artist, thumb = await asyncio.to_thread(download_mp3_with_cover, vid)  # Качаємо MP3 і обкладинку
        thumb_file = FSInputFile(thumb) if thumb and os.path.exists(thumb) else None  # Готуємо обкладинку до відправки

        uploaded = await bot.send_audio(  # Завантажуємо аудіо в особистий чат користувача, щоб отримати file_id від Telegram
            chat_id=chosen.from_user.id,  # ID користувача, який обрав трек
            audio=FSInputFile(mp3),  # Сам файл MP3
            title=title,  # Назва пісні
            performer=artist,  # Виконавець
            thumbnail=thumb_file,  # Обкладинка
        )  # Кінець завантаження на сервери Telegram
        file_id = uploaded.audio.file_id  # Отримуємо постійний file_id завантаженого аудіо в Telegram
        thumb_file_id = uploaded.audio.thumbnail.file_id if uploaded.audio.thumbnail else None  # Отримуємо file_id обкладинки
        await bot.delete_message(chat_id=chosen.from_user.id, message_id=uploaded.message_id)  # Видаляємо службове повідомлення з ЛС

        await bot.edit_message_media(  # Замінюємо тимчасове повідомлення в чаті на готовий MP3-плеєр
            inline_message_id=chosen.inline_message_id,  # Ідентифікатор інлайн-повідомлення в чаті
            media=InputMediaAudio(  # Новий медіа-вміст повідомлення
                media=file_id,  # Передаємо готовий file_id (вимога Telegram для редагування інлайн-повідомлень)
                title=title,  # Назва треку
                performer=artist,  # Виконавець треку
                thumbnail=thumb_file_id,  # Обкладинка треку
            ),
        )  # Кінець редагування повідомлення в чаті
    except Exception as e:  # Якщо під час завантаження чи відправки сталася помилка
        await bot.edit_message_text(  # Замінюємо повідомлення в чаті на текст помилки
            inline_message_id=chosen.inline_message_id,  # ID того самого інлайн-повідомлення
            text=f"Не вдалося завантажити MP3: {e}",  # Текст помилки для користувача
        )  # Кінець оновлення тексту
    finally:  # Обов'язково виконуємо очищення дисків
        cleanup_files(vid, mp3, thumb)  # Видаляємо тимчасові MP3 та обкладинки