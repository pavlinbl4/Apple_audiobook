import os
from pathlib import Path

from pydub import AudioSegment
import subprocess
from mutagen.mp4 import MP4, MP4Cover
from loguru import logger
from tqdm import tqdm

def create_audiobook_with_metadata(
        input_folder,
        output_file,
        cover_image=None,
        metadata=None,
        chapter_titles=None
):
    """
    Создаёт аудиокнигу в формате M4B с обложкой, метаданными и главами.

    :param input_folder: Папка с MP3-файлами (каждый файл — глава).
    :param output_file: Итоговый файл (например, "audiobook.m4b").
    :param cover_image: Путь к обложке (JPEG/PNG). Если None — обложка не добавляется.
    :param metadata: Словарь с метаданными, например:
        {
            "title": "Название книги",
            "artist": "Автор",
            "album": "Аудиокнига",
            "year": "2024",
            "genre": "Audiobook"
        }
    :param chapter_titles: Список названий глав (если None — "Chapter 1", "Chapter 2" и т. д.).
    """
    # Проверяем расширение
    if not output_file.lower().endswith((".m4b", ".m4a")):
        output_file += ".m4b"

    # Создаем папку для выходного файла, если её нет
    os.makedirs(os.path.dirname(output_file), exist_ok=True)

    # Получаем список MP3-файлов с индикатором
    print("🔍 Поиск MP3-файлов...")
    mp3_files = sorted([
        os.path.join(input_folder, f)
        for f in tqdm(os.listdir(input_folder), desc="Сканирование папки")
        if f.endswith(".mp3")
    ])

    if not mp3_files:
        raise ValueError("В папке нет MP3-файлов!")

    # Создаём временный файл списка для конкатенации
    tmp_filelist = "tmp_filelist.txt"
    chapters_file = "chapters.txt"

    try:
        # Записываем список файлов с индикатором
        print("📝 Создание временных файлов...")
        with open(tmp_filelist, "w", encoding='utf-8') as f:
            for mp3 in tqdm(mp3_files, desc="Подготовка файлов"):
                f.write(f"file '{mp3}'\n")

        # Рассчитываем длительность глав с прогресс-баром
        chapters = []
        start_time = 0
        print("⏳ Анализ длительности глав...")
        for i, mp3 in enumerate(tqdm(mp3_files, desc="Обработка глав"), 1):
            try:
                audio = AudioSegment.from_mp3(mp3)
                duration = int(audio.duration_seconds * 1000)
                chapters.append({
                    "start": start_time,
                    "end": start_time + duration,
                    # "title": f"Chapter {i}" if chapter_titles is None else chapter_titles[i - 1]
                    "title": f"{Path(mp3).stem}" if chapter_titles is None else chapter_titles[i - 1]
                })
                start_time += duration
            except Exception as e:
                logger.warning(f"Ошибка при обработке файла {mp3}: {str(e)}")
                continue

        # Генерируем файл метаданных глав
        with open(chapters_file, "w", encoding='utf-8') as f:
            f.write(";FFMETADATA1\n")
            for chap in chapters:
                f.write(
                    f"[CHAPTER]\nTIMEBASE=1/1000\n"
                    f"START={chap['start']}\nEND={chap['end']}\n"
                    f"title={chap['title']}\n\n"
                )

        # Формируем команду FFmpeg
        ffmpeg_cmd = [
            "ffmpeg",
            "-f", "concat",
            "-safe", "0",
            "-i", tmp_filelist,
            "-i", chapters_file,
            "-map_metadata", "1",
            "-c:a", "aac",
            "-b:a", "64k",
            "-ar", "22050",
            "-ac", "1",
            "-movflags", "+faststart",
            "-y",
            output_file
        ]

        # Добавляем обложку, если она указана
        if cover_image and os.path.exists(cover_image):
            ffmpeg_cmd.extend(["-i", cover_image, "-map", "2", "-disposition:v", "attached_pic"])

        # Запуск FFmpeg с индикатором
        print("🎧 Создание аудиокниги...")
        with tqdm(total=100, desc="Прогресс") as pbar:
            process = subprocess.Popen(
                ffmpeg_cmd,
                stderr=subprocess.PIPE,
                universal_newlines=True
            )

            # Обновление прогресс-бара на основе вывода FFmpeg
            for line in process.stderr:
                if "time=" in line:
                    pbar.update(1)

        # Добавляем метаданные через mutagen
        if metadata or cover_image:
            print("📝 Добавление метаданных...")
            try:
                audio = MP4(output_file)
                if metadata:
                    audio["\xa9nam"] = metadata.get("title", "Аудиокнига")
                    audio["\xa9ART"] = metadata.get("artist", "Неизвестный автор")
                    audio["\xa9alb"] = metadata.get("album", "Аудиокнига")
                    audio["\xa9day"] = metadata.get("year", "2024")
                    audio["\xa9gen"] = metadata.get("genre", "Audiobook")
                if cover_image and os.path.exists(cover_image):
                    with open(cover_image, "rb") as f:
                        audio["covr"] = [MP4Cover(f.read(), imageformat=MP4Cover.FORMAT_JPEG)]
                audio.save()
            except Exception as e:
                print(f"⚠️ Ошибка метаданных: {str(e)}")

        print(f"\n✅ Аудиокнига успешно создана: {os.path.abspath(output_file)}")

    except Exception as e:
        logger.error(f"\n❌ Критическая ошибка: {str(e)}")
        raise
    finally:
        # Удаление временных файлов
        for f in [tmp_filelist, chapters_file]:
            try:
                if os.path.exists(f):
                    os.remove(f)
            except:
                pass


# Пример использования
if __name__ == "__main__":
    audiobook_name = "English with The Hobbit_3"
    input_folder = "/Users/evgeniy/Music/YouTube/English with The Hobbit/2"
    output_file = f"{input_folder}/Audiobook/{audiobook_name}"


    create_audiobook_with_metadata(
        input_folder=input_folder,
        output_file=output_file,
        cover_image="/Users/evgeniy/Pictures/Screenshot 2025-08-16 at 19.15.17.jpg",
        metadata={
            "title": audiobook_name,
            "artist": "Alex",
            # "album": "Audiobook",
            "year": "2025",
            "genre": "Education"
        },
        # chapter_titles=["Начало", "Середина", "Конец"]
    )
