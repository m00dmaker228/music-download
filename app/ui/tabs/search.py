"""Tab «Пошук» — stage 7 (core/search.py)."""

from __future__ import annotations

from app.ui.state import AppState
from app.ui.tabs.base import PlaceholderTab


class SearchTab(PlaceholderTab):
    required_binaries = ("yt-dlp",)

    def __init__(self, state: AppState) -> None:
        super().__init__(
            state,
            stage=7,
            title="Пошук",
            items=[
                "Поле «назва — виконавець», джерела SoundCloud / YouTube (паралельно)",
                "Довідкові метадані з iTunes Search API",
                "Таблиця результатів, подвійний клік — відкрити в браузері",
                "«Завантажити вибране» з префіксом → у чергу",
            ],
        )
