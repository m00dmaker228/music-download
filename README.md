# Music Toolbox

Десктопний додаток (PySide6) для завантаження треків через yt-dlp, роботи з тегами
та обробки аудіо через ffmpeg. Заміна ручних Python-скриптів графічним інтерфейсом.
Тільки для особистого використання.

## Стан

| Етап | Статус |
|---|---|
| 1. Скелет, вікно, `binaries.py`, `workers.py` | ✅ готово |
| 2. `downloader.py` | ⏳ |
| 3. `library.py` + файловий браузер | ⏳ (базовий список файлів уже є) |
| 4. Вкладка «Завантажити» + профілі | ⏳ |
| 5. `tags.py` + вкладка «Теги» | ⏳ |
| 6. `process.py` + вкладка «Обробка» | ⏳ |
| 7. `search.py` + вкладка «Пошук» | ⏳ |
| 8. Реліз (Inno Setup, AppImage/.deb, CI) | ⏳ (є `pyinstaller.spec` і CI для тестів) |

## Запуск із вихідного коду

Потрібен Python 3.12 і [uv](https://docs.astral.sh/uv/).

```bash
uv sync                 # створює .venv і ставить залежності
uv run music-toolbox    # або: uv run python -m app.main
```

Без uv:

```bash
python -m venv .venv && . .venv/bin/activate    # Windows: .venv\Scripts\activate
pip install -e . pytest ruff
python -m app.main
```

При першому запуску додаток відкриє вкладку «Налаштування» і покаже, яких програм
бракує. Кнопки «Встановити / оновити yt-dlp» і «Встановити / оновити ffmpeg + ffprobe»
завантажать бінарники в папку даних:

- Windows: `%LOCALAPPDATA%\MusicToolbox\bin`
- Linux: `~/.local/share/MusicToolbox/bin`

Порядок пошуку бінарників: папка даних → `bin/` поряд із виконуваним файлом → `PATH`.

Файли конфігурації (`settings.json`, пізніше `profiles.json`, `presets.json`):
Windows — та сама папка `%LOCALAPPDATA%\MusicToolbox`, Linux — `~/.config/MusicToolbox`.
Лог: `<папка даних>/logs/music-toolbox.log`.

Змінні `MUSIC_TOOLBOX_DATA_DIR` і `MUSIC_TOOLBOX_CONFIG_DIR` перевизначають ці шляхи
(використовуються в тестах).

## Тести й лінт

```bash
uv run pytest
uv run ruff check
```

Тести `core/` не потребують Qt і мережі: бінарники підміняються скриптами, завантаження —
фейковою відповіддю. `tests/test_workers.py` пропускається, якщо PySide6 не встановлено.
Фікстура `sine_wav` (для етапів 5–6) генерує синтетичний WAV через ffmpeg, якщо він є в PATH.

## Структура

```
app/
  main.py              точка входу
  core/                без Qt
    paths.py           папки даних/конфігів/бінарників
    binaries.py        find / version / install / popen для yt-dlp, ffmpeg, ffprobe
    models.py          OpResult, Track, QueueItem, Profile, Preset, ...
    settings.py        settings.json
    logsetup.py        файловий лог
  ui/
    main_window.py     QSplitter: файловий браузер | вкладки
    workers.py         Worker(QRunnable) + WorkerContext (progress/log/cancel)
    state.py           спільний стан: налаштування, статус бінарників
    logbus.py          logging → GUI
    file_browser.py    панель «Файли»
    tabs/              download, search, tags, process, settings
legacy/                старі скрипти (не імпортуються)
build/                 pyinstaller.spec
tests/
```

## Збірка (попередньо)

```bash
uv run pyinstaller build/pyinstaller.spec
```

Результат — папка `dist/MusicToolbox/`. Inno Setup, AppImage і .deb — етап 8.

## Контракти для наступних етапів

- `core/tags.py`, `core/process.py`: `fn(paths: list[Path], **params, progress=None) -> list[OpResult]`.
- Довгі операції в UI — тільки через `ui/workers.py`; задача отримує `WorkerContext`
  з `progress(**payload)`, `log(msg)`, `is_cancelled()`.
- Усі зовнішні процеси запускаються через `binaries.popen()` / `binaries.run()`:
  повна команда в лозі, utf-8, `CREATE_NO_WINDOW` на Windows.
