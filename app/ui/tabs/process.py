"""Tab «Обробка» — stage 6 (core/process.py)."""

from __future__ import annotations

from app.ui.state import AppState
from app.ui.tabs.base import PlaceholderTab


class ProcessTab(PlaceholderTab):
    required_binaries = ("ffmpeg", "ffprobe")

    def __init__(self, state: AppState) -> None:
        super().__init__(
            state,
            stage=6,
            title="Обробка",
            items=[
                "Темп, тон, швидкість+тон, slowed+reverb",
                "Обрізати (з прослуховуванням фрагмента), fade in/out",
                "Нормалізація loudnorm, конвертація, об'єднання, вирізати тишу",
                "Пресети операцій, пакетний запуск із прогресом по файлу",
            ],
        )
