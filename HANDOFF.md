# Handoff: Music Toolbox

Цей документ передає контекст іншому чату/комп'ютеру. Робота ще не завершена повною
перевіркою; зміни залишені незакоміченими.

## Початковий запит

Користувач українською попросив:

- пояснити, як налаштувати Git-користувача;
- пояснити, як встановити Python-пакети проєкту;
- додати встановлення всіх потрібних компонентів однією кнопкою;
- для YouTube завантажувати саме аудіодоріжку;
- якщо це неможливо — завантажувати відео в найгіршій якості та додати витяг аудіо з відео.

Уточнено через форму: «одна кнопка» в застосунку має встановлювати yt-dlp, ffmpeg і
ffprobe. Python-залежності встановлюються окремо через `uv sync --group dev`.

## Перевірені факти про проєкт

- Python 3.12 + PySide6; Python-залежності описані в `pyproject.toml`.
- `app/core/binaries.py` уже мав інсталятори yt-dlp і ffmpeg/ffprobe, а
  `app/ui/tabs/settings.py` — дві окремі кнопки для них.
- YouTube і SoundCloud завантажуються через `yt-dlp`; черга викликає
  `downloader.download_track()` у `app/ui/queue.py`.
- Для обробки вже є спільний механізм ffmpeg batch-операцій в `app/core/process.py`;
  результати з'являються через `BatchPanel`.
- Панель «Файли» показує аудіо, а не відео. Тому операція витягу відео відкриває
  системний діалог вибору відеофайлів окремо.
- README раніше описував окреме встановлення yt-dlp та ffmpeg; інструкції Git і
  Windows-команди встановлення Python-залежностей були відсутні.

## Що вже змінено

- Додана масова дія «Додати префікс» у лівій панелі «Файли».
  - Якщо вибрано файли — змінюються лише вибрані.
  - Якщо нічого не вибрано — змінюються всі файли поточного сканованого каталогу.
  - Назви вже з тим самим префіксом пропускаються.
  - Недопустимі символи Windows (`< > : " / \ | ? *`) блокуються.
  - Конфлікти імен отримують `_2`, `_3` тощо.
- Увімкнено core-операцію `rename_prefix`; вона пропускає файли, які вже мають префікс.
- Додано unit-тести в `tests/test_prefix_unit.py`; локально: 3 passed.

- `app/core/binaries.py`: додана `install_all()`, що послідовно викликає інсталятори
  yt-dlp та ffmpeg/ffprobe й передає їм прогрес і скасування.
- `app/ui/tabs/settings.py`: додана кнопка «Встановити всі компоненти»; інші кнопки
  встановлення залишені.
- `app/core/downloader.py` та `app/ui/queue.py`:
  - для треків із джерелом YouTube (або YouTube URL через `is_youtube_url()`) передається
    `audio_only=True`, що спочатку запитує `-f bestaudio`;
  - якщо окремий аудіопотік недоступний (помилка формату yt-dlp), `download_track`
    автоматично завантажує відео в найгіршій якості (`-f worst/worstvideo+worstaudio`),
    витягує з нього аудіодоріжку через `process.extract_audio()`, прибирає тимчасове відео
    і повертає аудіофайл.
- `app/ui/tabs/settings.py`: підпис формату `original` уточнений для YouTube.
- `app/core/process.py`: додана batch-операція `extract_audio` у форматах з
  `CONVERT_FORMATS` та `original` (stream copy сумісної аудіодоріжки через `ffprobe` або
  fallback до AAC `.m4a`); використовує `-map 0:a:0 -vn`.
- `app/ui/tabs/process.py`: додана операція «Витягти аудіо з відео» з вибором відеофайлів
  та підтримкою формату «Оригінал (без перекодування)».
- Тести додані для `install_all`, GUI-кнопки «Встановити всі компоненти» (`tests/test_gui_settings.py`),
  аудіо-only та fallback-завантаження YouTube (`tests/test_downloader.py`, `tests/fake_ytdlp.py`),
  а також витягу аудіо (`tests/test_process.py`, `tests/test_extract_audio_unit.py`).
- `build_exe.sh` та `.gitignore`: додано скрипт збірки виконуваного файлу однією командою
  (`dist/MusicToolbox/MusicToolbox.exe` + ярлик `MusicToolbox.lnk` у корені проєкту, або
  `--onefile` для одного автономного `dist/MusicToolbox.exe`).
- `app/ui/file_browser.py`: додано кнопку «Вибрати папку…» для швидкої зміни робочої папки
  (звідки беруться файли).
- `app/core/models.py`, `app/ui/queue.py`, `app/ui/tabs/download.py`: додано вибір папки
  збереження результату («Куди зберігати») безпосередньо у вкладці «Завантажити».
- `app/core/process.py`, `app/ui/tabs/process.py`: у `OutputPolicy` додано `output_dir`; у
  вкладці «Обробка» додано вибір «Папка з відео (звідки)» для `extract_audio` та
  «Куди зберігати результат» для всіх операцій обробки.
- `README.md`: додані PowerShell-команди для Git `user.name`/`user.email`, встановлення
  Python-пакетів через uv, опис однієї кнопки, `build_exe.sh` та аудіо-функцій (включно з fallback).

## Важливе питання (закрито)

Fallback YouTube (`bestaudio` → найгірша якість відео `worst/worstvideo+worstaudio` →
автоматичний витяг аудіо через `process.extract_audio` → видалення тимчасового відео)
реалізований і покритий тестами. Окрема ручна операція «Витягти аудіо з відео» у вкладці
«Обробка» також збережена.

## Перевірка, виконана в цьому середовищі

Команда `uv run pytest ...` не запустилась: `uv trampoline failed to canonicalize script path`.
Прямий запуск через `.venv`:

```powershell
.\.venv\Scripts\python.exe -m pytest tests\test_downloader.py
```

Результат: **18 passed**.

Lint змінених Python-файлів:

```powershell
.\.venv\Scripts\ruff.exe check app\core\binaries.py app\core\downloader.py app\core\process.py app\ui\queue.py app\ui\tabs\settings.py app\ui\tabs\process.py tests\test_binaries.py tests\test_downloader.py tests\test_process.py
```

Результат: **All checks passed**.

Ширший вибірковий запуск:

```powershell
.\.venv\Scripts\python.exe -m pytest tests\test_binaries.py tests\test_downloader.py tests\test_process.py
```

Результат: **4 failed, 38 passed, 34 skipped**. Чотири помилки в `tests/test_binaries.py`
стосуються запуску тестових fake-бінарників у Windows (`WinError 216`); одна з них —
`test_version_runs_binary`, де версія повернулась `None`. Причина ще не діагностована.
34 тести пропущені через відсутність `ffmpeg`/`ffprobe` у `PATH`, тому новий тест
`extract_audio` не був виконаний тут. Це не підтверджує, що повний набір тестів проходить.

Pylance раніше підтвердив сумісність старої сигнатури `download_track` з 7 call sites.
Після переміщення нового параметра в кінець повторну перевірку сигнатури не отримано:
інструмент повернув, що не знайшов call sites у переданій позиції.

## Змінені файли в робочому дереві

```text
README.md
app/core/binaries.py
app/core/downloader.py
app/core/process.py
app/ui/queue.py
app/ui/tabs/process.py
app/ui/tabs/settings.py
tests/test_binaries.py
tests/test_downloader.py
tests/test_process.py
```

`uv.lock` був незакоміченим/не відстежуваним (`?? uv.lock`) уже під час першої
перевірки статусу; його не змінювати й не видаляти без окремої перевірки власника.
Коміти не створювались.

## Рекомендовані наступні кроки

1. Переглянути незакомічений diff і цей handoff перед подальшими змінами.
2. Вирішити та реалізувати/задокументувати fallback YouTube, якщо він потрібен.
3. Перевірити відкриття кнопки «Встановити всі компоненти», прогрес, скасування та
   оновлення статусів через GUI (можна додати цільовий GUI-тест).
4. Запустити тести бінарників у відповідному Windows CI або розібрати `WinError 216`;
   не вважати помилку спричиненою новою логікою без порівняння з базовою гілкою.
5. Запустити `tests/test_process.py` на системі з `ffmpeg` і `ffprobe` у `PATH`;
   перевірити MP4 → MP3 та відсутність відеопотоку у вихідному файлі.
6. Повторно запустити lint і повний тестовий набір; після цього підсумувати статус
   користувачу. Не комітити без запиту.

## Команди для іншого Windows-ПК

У корені проєкту:

```powershell
py -3.12 -m pip install --upgrade uv
uv sync --group dev
uv run music-toolbox
```

Поточну локальну роботу для Git можна налаштувати так (не виконувалось агентом):

```powershell
git config --global user.name "Ваше ім'я"
git config --global user.email "адреса@example.com"
git config --global --list
```

Це лише ім'я автора комітів і email, не створення GitHub-акаунта та не авторизація.
Щоб конфігурація діяла лише в поточному репозиторії, замінити `--global` на `--local`.
