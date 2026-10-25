"""Left panel: files of the working folder with multi-selection.

Stage 1: basic listing (name, format, size). Stage 3 replaces the model with
`core/library.py` data (duration, bitrate, tags, album) and adds filters.
"""

from __future__ import annotations

import logging
import os
import subprocess
import sys
from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QAbstractItemView,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from app.ui.state import AppState

log = logging.getLogger(__name__)

AUDIO_EXT = {
    ".mp3",
    ".m4a",
    ".mp4",
    ".aac",
    ".flac",
    ".ogg",
    ".oga",
    ".opus",
    ".wav",
    ".aiff",
    ".aif",
}


def human_size(n: int) -> str:
    size = float(n)
    for unit in ("Б", "КБ", "МБ", "ГБ"):
        if size < 1024 or unit == "ГБ":
            return f"{size:.0f} {unit}" if unit == "Б" else f"{size:.1f} {unit}"
        size /= 1024
    return f"{size:.1f} ГБ"


def open_in_file_manager(path: Path) -> None:
    try:
        if sys.platform == "win32":
            os.startfile(str(path))  # type: ignore[attr-defined]
        elif sys.platform == "darwin":
            subprocess.Popen(["open", str(path)])
        else:
            subprocess.Popen(["xdg-open", str(path)])
    except OSError as exc:
        log.error("Cannot open %s: %s", path, exc)


class FileBrowser(QWidget):
    selection_changed = Signal(list)  # list[Path]

    COLUMNS = ("Назва", "Префікс", "Формат", "Розмір")

    def __init__(self, state: AppState, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.state = state
        self._paths: list[Path] = []

        self.filter_edit = QLineEdit()
        self.filter_edit.setPlaceholderText("Фільтр за назвою…")
        self.filter_edit.setClearButtonEnabled(True)
        self.filter_edit.textChanged.connect(self._apply_filter)

        self.table = QTableWidget(0, len(self.COLUMNS))
        self.table.setHorizontalHeaderLabels(self.COLUMNS)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.verticalHeader().setVisible(False)
        self.table.setSortingEnabled(True)
        hdr = self.table.horizontalHeader()
        hdr.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        for i in range(1, len(self.COLUMNS)):
            hdr.setSectionResizeMode(i, QHeaderView.ResizeMode.ResizeToContents)
        self.table.itemSelectionChanged.connect(self._emit_selection)

        btn_refresh = QPushButton("Оновити")
        btn_refresh.clicked.connect(self.refresh)
        btn_open = QPushButton("Відкрити папку")
        btn_open.clicked.connect(self._open_folder)
        btn_all = QPushButton("Вибрати всі")
        btn_all.clicked.connect(self.table.selectAll)
        btn_rename = QPushButton("Перейменувати")
        btn_rename.setEnabled(False)
        btn_rename.setToolTip("Етап 3")
        btn_delete = QPushButton("Видалити")
        btn_delete.setEnabled(False)
        btn_delete.setToolTip("Етап 3")

        buttons = QHBoxLayout()
        for b in (btn_refresh, btn_open, btn_all, btn_rename, btn_delete):
            buttons.addWidget(b)
        buttons.addStretch()

        self.path_label = QLabel()
        self.path_label.setWordWrap(True)
        self.count_label = QLabel()

        layout = QVBoxLayout(self)
        layout.setContentsMargins(4, 4, 4, 4)
        layout.addWidget(QLabel("<b>Файли</b>"))
        layout.addWidget(self.path_label)
        layout.addWidget(self.filter_edit)
        layout.addWidget(self.table, 1)
        layout.addWidget(self.count_label)
        layout.addLayout(buttons)

        state.settings_changed.connect(self.refresh)
        self.refresh()

    # ---- public
    def selected_paths(self) -> list[Path]:
        rows = sorted({i.row() for i in self.table.selectedItems()})
        out: list[Path] = []
        for r in rows:
            item = self.table.item(r, 0)
            if item is not None:
                out.append(Path(item.data(Qt.ItemDataRole.UserRole)))
        return out

    def refresh(self) -> None:
        work = self.state.settings.work_path
        self.path_label.setText(str(work))
        files: list[Path] = []
        if work.is_dir():
            it = work.rglob("*") if self.state.settings.recursive_scan else work.iterdir()
            files = sorted(
                (p for p in it if p.is_file() and p.suffix.lower() in AUDIO_EXT),
                key=lambda p: p.name.lower(),
            )
        self._paths = files
        self._fill(files)

    # ---- internals
    def _fill(self, files: list[Path]) -> None:
        self.table.setSortingEnabled(False)
        self.table.setRowCount(0)
        for p in files:
            row = self.table.rowCount()
            self.table.insertRow(row)
            name_item = QTableWidgetItem(p.name)
            name_item.setData(Qt.ItemDataRole.UserRole, str(p))
            prefix = p.stem.split("_", 1)[0] + "_" if "_" in p.stem else ""
            try:
                size = p.stat().st_size
            except OSError:
                size = 0
            size_item = QTableWidgetItem(human_size(size))
            size_item.setData(Qt.ItemDataRole.UserRole, size)
            for col, item in enumerate(
                (
                    name_item,
                    QTableWidgetItem(prefix),
                    QTableWidgetItem(p.suffix[1:].lower()),
                    size_item,
                )
            ):
                self.table.setItem(row, col, item)
        self.table.setSortingEnabled(True)
        self.count_label.setText(f"Файлів: {len(files)}")
        self._emit_selection()

    def _apply_filter(self, text: str) -> None:
        needle = text.strip().lower()
        files = [p for p in self._paths if needle in p.name.lower()] if needle else self._paths
        self._fill(files)

    def _emit_selection(self) -> None:
        self.selection_changed.emit(self.selected_paths())

    def _open_folder(self) -> None:
        work = self.state.settings.work_path
        if not work.is_dir():
            if (
                QMessageBox.question(self, "Робоча папка", f"Папки {work} не існує. Створити?")
                == QMessageBox.StandardButton.Yes
            ):
                work.mkdir(parents=True, exist_ok=True)
                self.refresh()
            else:
                return
        open_in_file_manager(work)
