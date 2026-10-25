"""Tab «Теги» — stage 5 (core/tags.py)."""

from __future__ import annotations

from app.ui.state import AppState
from app.ui.tabs.base import PlaceholderTab


class TagsTab(PlaceholderTab):
    required_binaries = ("ffmpeg", "ffprobe")

    def __init__(self, state: AppState) -> None:
        super().__init__(
            state,
            stage=5,
            title="Теги",
            items=[
                "Очистити всі метадані",
                "Записати album = префікс з назви файлу",
                "Записати title/artist із назви файлу за шаблоном",
                "Видалити обкладинку / Додати обкладинку з файлу",
                "Переглянути теги вибраного файлу",
            ],
        )
