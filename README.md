# OFF-topic — cinematic short (cinetic_v1)

Короткий анимационный ролик (24 с, 1920×1080, 60 fps): улица с неоновой вывеской «OFF-topic», интерьер бара, диалог трёх персонажей, финальный неоновый заголовок.

Результат: Off-topic\final\OFF-topic_cinetic_v1.mp4

## Стек и инструменты

- Python 3.14
- Pillow (PIL) — рендер кадров, маски, шрифты, композитинг
- NumPy — массивы изображений, screen-блендинг свечения
- SciPy — синтез звуковой дорожки (audio_synth.py)
- `cinetic-studio` (stage.py) — рендер кадров с motion blur, сведение видео+аудио, LUFS-нормализация
- FFmpeg (через `static-ffmpeg`) — кодирование H.264, муксинг
- Шрифты:
  - Pixelify Sans (VF) — заголовки, неон, пузыри
  - Press Start 2P — вспомогательный пиксельный шрифт

## Модели

- DeepSeek V4.1 FLASH 1214 — общая концепция и сценарий на начальном этапе
- Beam Contributor — правки и доработки кода/рендера

## Структура проекта

- `film/` — сцены (street, barscene, show), персонажи (chars), оверлеи, конфиг, синтез звука
- `tools/` — рендер (render_film.py), QA (qa_audio, contact_sheet)
- `docs/` — раскадровка
- `fonts/`, `audio/`, `work/`, `final/`

## Рендер

```bash
python tools/render_film.py all
```

Требуется переменная окружения `CINETIC_STAGE` → путь к скриптам `cinetic-studio`.

## Пошаговый процесс создания

1. Концепция и раскадровка (docs/STORIOBORD.md).
2. Генерация персонажей и фона.
3. Код сцен: street.py (улица/неон), barscene.py (интерьер), show.py (персонажи/пузыри), overlays.py (финальный заголовок).
4. Синтез звука: audio_synth.py → mix_raw.wav, music_raw.wav.
5. Рендер кадров: stage.render → work/picture.mp4.
6. Сведение: stage.finish → final/OFF-topic_cinetic_v1.mp4 (LUFS -15).
7. QA: contact_sheet.py, qa_audio.py.