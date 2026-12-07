import asyncio  # Модуль для запуску блокуючих функцій у паралельному потоці (to_thread)
import glob  # Модуль для пошуку тимчасових файлів за шаблоном (наприклад dl_abc.*)
import os  # Модуль для видалення та перейменування файлів на диску
import re  # Регулярні вирази для чистки назв від зайвих тегів і заборонених символів
import yt_dlp  # Бібліотека для пошуку треків і завантаження аудіо/обкладинок
from aiogram import Router, F  # Router для маршрутизації, F — зручний фільтр умов в aiogram 3
from aiogram.types import (  # Типи об'єктів Telegram у aiogram
    Message,  # Вхідне повідомлення
    CallbackQuery,  # Натискання на inline-кнопку під повідомленням
    InlineKeyboardMarkup,  # Контейнер inline-клавіатури
    InlineKeyboardButton,  # Окрема кнопка під повідомленням
    FSInputFile,  # Обгортка для відправки локального файлу з диска в Telegram
)

router = Router()  # Створюємо роутер для музичного пошуку та відправки MP3


def parse_artist_title(raw_title: str, uploader: str) -> tuple[str, str]:  # Виділяємо виконавця і назву пісні
    cleaned = re.sub(  # Прибираємо типові приписки типу [Official Video], (Lyrics), (Audio)
        r"\s*[\(\[](official\s*(video|audio|lyric\s*video|music\s*video)|lyric\s*video|lyrics|audio|hd|hq|4k)[\)\]]",  # Патерн тегів
        "",  # Замінюємо знайдені теги на порожній рядок
        raw_title,  # Вхідна назва треку з YouTube
        flags=re.IGNORECASE,  # Ігноруємо регістр літер (Official / official)
    ).strip()  # Прибираємо зайві пробіли по краях

    if " - " in cleaned:  # Якщо у назві є розділювач " - "
        artist, title = cleaned.split(" - ", 1)  # Ділимо на виконавця та назву пісні
        return artist.strip(), title.strip()  # Повертаємо очищені значення
    if " – " in cleaned:  # Якщо використано довге тире " – "
        artist, title = cleaned.split(" – ", 1)  # Ділимо за довгим тире
        return artist.strip(), title.strip()  # Повертаємо виконавця і назву

    clean_uploader = re.sub(r"\s*-\s*Topic$", "", uploader or "", flags=re.IGNORECASE).strip()  # Прибираємо "- Topic" у авто-каналів
    return (clean_uploader or "Unknown"), cleaned  # Якщо розділювача немає — автор каналу стає виконавцем


def search_songs(q: str):  # Функція пошуку списку з 5 треків за текстовим запитом
    with yt_dlp.YoutubeDL({"quiet": True, "extract_flat": True, "noplaylist": True}) as ydl:  # Налаштування без зайвих логів і скачування
        res = ydl.extract_info(f"ytsearch5:{q}", download=False)  # Шукаємо 5 перших збігів на YouTube без завантаження
        return [e for e in res.get("entries", []) if e]  # Повертаємо список знайдених записів (відкидаючи None)


def download_mp3_with_cover(vid: str) -> tuple[str, str, str, str | None]:  # Качає MP3 та обкладинку за ID відео
    prefix = f"dl_{vid}"  # Унікальний префікс тимчасових файлів для конкретного завантаження
    opts = {  # Опції yt_dlp для витягування аудіо в MP3 та завантаження обкладинки
        "format": "bestaudio/best",  # Обираємо найкращу якість аудіопотоку
        "outtmpl": f"{prefix}.%(ext)s",  # Шаблон імені тимчасового файлу
        "writethumbnail": True,  # Скачуємо обкладинку відео
        "quiet": True,  # Приховуємо зайвий вивід yt_dlp у консоль
        "noplaylist": True,  # Забороняємо завантаження цілих плейлистів
        "postprocessors": [  # Постобробка через FFmpeg
            {
                "key": "FFmpegExtractAudio",  # Перекодовуємо аудіо у потрібний формат
                "preferredcodec": "mp3",  # Формат файлу — MP3
                "preferredquality": "192",  # Бітрейт 192 kbps
            },
            {
                "key": "FFmpegThumbnailsConvertor",  # Конвертуємо обкладинку
                "format": "jpg",  # У формат JPG для коректного відображення в Telegram
            },
            {
                "key": "EmbedThumbnail",  # Вшиваємо обкладинку безпосередньо в метадані MP3-файлу
            },
        ],
    }  # Кінець словника opts

    with yt_dlp.YoutubeDL(opts) as ydl:  # Запускаємо yt-dlp із заданими опціями
        info = ydl.extract_info(f"https://youtu.be/{vid}", download=True)  # Завантажуємо та обробляємо трек
        raw_title = info.get("title", "Track")  # Отримуємо оригінальну назву треку
        uploader = info.get("artist") or info.get("uploader", "Unknown")  # Беремо артиста або назву каналу

    artist, title = parse_artist_title(raw_title, uploader)  # Отримуємо чисті поля виконавця і назви пісні
    safe_name = re.sub(r'[\\/*?:"<>|]', "", f"{artist} - {title}").strip() or vid  # Прибираємо заборонені в Windows символи
    mp3_path = f"{safe_name}.mp3"  # Підсумкове ім'я MP3-файлу

    if os.path.exists(mp3_path):  # Якщо файл із такою назвою вже існує на диску
        os.remove(mp3_path)  # Видаляємо старий, щоб уникнути конфлікту при перейменуванні
    if os.path.exists(f"{prefix}.mp3"):  # Перевіряємо, чи створився конвертований MP3
        os.rename(f"{prefix}.mp3", mp3_path)  # Перейменовуємо файл у читабельну назву "Виконавець - Назва.mp3"

    thumb_path = None  # Змінна для шляху до файлу обкладинки
    for ext in ("jpg", "jpeg", "webp", "png"):  # Перевіряємо можливі розширення скачаної обкладинки
        candidate = f"{prefix}.{ext}"  # Формуємо шлях кандидата
        if os.path.exists(candidate):  # Якщо файл обкладинки знайдено на диску
            thumb_path = candidate  # Зберігаємо його шлях
            break  # Зупиняємо пошук обкладинки

    return mp3_path, title, artist, thumb_path  # Повертаємо шлях до MP3, назву, виконавця та шлях до обкладинки


def cleanup_files(vid: str, mp3_path: str | None, thumb_path: str | None):  # Прибираємо тимчасові файли після відправки
    for p in (mp3_path, thumb_path):  # Перебираємо підсумковий MP3 та файл обкладинки
        if p and os.path.exists(p):  # Якщо шлях вказаний і файл існує
            try:
                os.remove(p)  # Видаляємо файл, щоб не засмічувати диск
            except OSError:  # Ігноруємо помилку, якщо файл уже зайнятий/видалений
                pass  # Продовжуємо очищення
    for leftover in glob.glob(f"dl_{vid}.*"):  # Шукаємо будь-які інші залишкові файли з цим префіксом
        try:
            os.remove(leftover)  # Видаляємо залишковий файл
        except OSError:  # Якщо видалити не вдалося
            pass  # Безпечно пропускаємо


@router.message(F.text & ~F.text.startswith("/"))  # Ловимо звичайний текст, який НЕ починається зі слеша "/" (не команда)
async def pick_song(msg: Message):  # Хендлер пошуку пісні та формування списку кнопок
    items = await asyncio.to_thread(search_songs, msg.text.strip())  # Шукаємо треки в окремому потоці, щоб не блокувати event loop
    if not items:  # Якщо список порожній
        await msg.answer("Нічого не знайдено.")  # Повідомляємо користувача
        return  # Виходимо з функції

    kb = InlineKeyboardMarkup(inline_keyboard=[  # Створюємо клавіатуру з кнопками вибору пісні
        [InlineKeyboardButton(text=f"🎧 {i.get('title', 'Трек')[:40]}", callback_data=f"dl:{i['id']}")]  # Кнопка з ID відео в callback_data
        for i in items  # По одній кнопці на кожен знайдений трек
    ])  # Кінець створення клавіатури
    await msg.answer("Обери трек:", reply_markup=kb)  # Надсилаємо список варіантів з кнопками


@router.callback_query(F.data.startswith("dl:"))  # Реагуємо на натискання кнопки, чий callback_data починається з "dl:"
async def send_mp3(cb: CallbackQuery):  # Хендлер завантаження та відправки обраного MP3
    vid = cb.data.split(":", 1)[1]  # Дістаємо YouTube video_id після "dl:"
    await cb.answer("Качаю...")  # Показуємо коротке спливне сповіщення зверху в Telegram
    mp3 = None  # Ініціалізуємо змінну шляху до MP3
    thumb = None  # Ініціалізуємо змінну шляху до обкладинки
    try:
        mp3, title, artist, thumb = await asyncio.to_thread(download_mp3_with_cover, vid)  # Завантажуємо MP3 та обкладинку у фоновому потоці
        thumb_file = FSInputFile(thumb) if thumb and os.path.exists(thumb) else None  # Готуємо обкладинку для відправки в Telegram

        await cb.message.answer_audio(  # Відправляємо аудіофайл у чат у вигляді плеєра
            FSInputFile(mp3),  # Сам MP3-файл з диска
            title=title,  # Назва пісні у плеєрі
            performer=artist,  # Виконавець пісні у плеєрі
            thumbnail=thumb_file,  # Обкладинка треку у плеєрі
        )  # Кінець відправки аудіо
    finally:  # Блок виконається завжди — і при успіху, і при помилці
        cleanup_files(vid, mp3, thumb)  # Видаляємо тимчасові MP3 та картинки з диска