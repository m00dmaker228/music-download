"""Tab «Завантажити» — stage 4 (queue UI) on top of stage 2 (core/downloader.py)."""

from __future__ import annotations

from app.ui.state import AppState
from app.ui.tabs.base import PlaceholderTab


class DownloadTab(PlaceholderTab):
    required_binaries = ("yt-dlp", "ffmpeg")

    def __init__(self, state: AppState) -> None:
        super().__init__(
            state,
            stage=4,
            title="Завантажити",
            items=[
                "URL + префікс + діапазон + формат → «Додати в чергу»",
                "Профілі плейлистів (CRUD, «Запустити вибрані профілі»)",
                "Черга з прогресом по треку, пауза / продовжити / скасувати все",
                "Пропуск уже завантажених (SQLite-архів)",
            ],
        )
