"""Find byte-identical audio files in the music folders configured in the player."""

from __future__ import annotations

import logging
from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QAbstractItemView,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QProgressBar,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
)

from app.core import duplicates
from app.ui import workers
from app.ui.file_browser import open_in_file_manager
from app.ui.state import AppState
from app.ui.tabs.base import BaseTab

log = logging.getLogger(__name__)


def _format_size(size: int) -> str:
    value = float(size)
    for unit in ("Б", "КБ", "МБ", "ГБ", "ТБ"):
        if value < 1024 or unit == "ТБ":
            return f"{value:.1f} {unit}" if unit != "Б" else f"{size} Б"
        value /= 1024
    return f"{size} Б"


class DuplicateTab(BaseTab):
    required_binaries: tuple[str, ...] = ()
    open_player_requested = Signal()

    def __init__(self, state: AppState) -> None:
        super().__init__(state)
        self._worker: workers.Worker | None = None

        layout = QVBoxLayout(self.content)
        layout.addWidget(QLabel(
            "Пошук точних копій за розміром і SHA-256 у папках із вкладки «Плеєр». "
            "Файли не видаляються."
        ))

        actions = QHBoxLayout()
        self.btn_scan = QPushButton("Знайти дублікати")
        self.btn_scan.clicked.connect(self._scan)
        self.btn_cancel = QPushButton("Скасувати")
        self.btn_cancel.setEnabled(False)
        self.btn_cancel.clicked.connect(self._cancel)
        self.btn_open_player = QPushButton("Налаштувати музичні папки")
        self.btn_open_player.clicked.connect(self.open_player_requested.emit)
        actions.addWidget(self.btn_scan)
        actions.addWidget(self.btn_cancel)
        actions.addWidget(self.btn_open_player)
        self.status = QLabel("")
        actions.addWidget(self.status, 1)
        layout.addLayout(actions)

        self.progress = QProgressBar()
        self.progress.setRange(0, 1)
        self.progress.setValue(0)
        self.progress.setFormat("Очікування")
        layout.addWidget(self.progress)

        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(
            ("Група", "Файл", "Папка", "Розмір", "SHA-256")
        )
        self.table.verticalHeader().setVisible(False)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.horizontalHeader().setSectionResizeMode(
            0, QHeaderView.ResizeMode.ResizeToContents
        )
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(
            3, QHeaderView.ResizeMode.ResizeToContents
        )
        self.table.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeMode.Stretch)
        self.table.doubleClicked.connect(self._open_selected_folder)
        layout.addWidget(self.table, 1)

    def _scan(self) -> None:
        if self._worker is not None:
            return
        folders = [Path(folder) for folder in self.state.settings.player_folders]
        if not folders:
            self.status.setText("Спочатку додайте музичні папки у вкладці «Плеєр».")
            return

        self.btn_scan.setEnabled(False)
        self.btn_cancel.setEnabled(True)
        self.table.setRowCount(0)
        self.progress.setRange(0, 0)
        self.progress.setFormat("Сканування папок…")
        self.status.setText("Пошук аудіофайлів…")

        def task(ctx: workers.WorkerContext) -> duplicates.DuplicateScanResult:
            return duplicates.find_exact_duplicates(
                folders,
                progress=lambda done, total, path: ctx.progress(
                    done=done, total=total, name=path.name
                ),
                is_cancelled=ctx.is_cancelled,
            )

        worker = workers.Worker(task)
        worker.signals.progress.connect(self._on_progress)
        worker.signals.finished.connect(self._on_scanned)
        worker.signals.error.connect(self._on_scan_error)
        worker.signals.done.connect(self._on_scan_done)
        self._worker = worker
        workers.start(worker)

    def _cancel(self) -> None:
        if self._worker is not None:
            self._worker.cancel()
            self.status.setText("Скасування сканування…")

    def _on_progress(self, payload: dict) -> None:
        total = int(payload["total"])
        done = int(payload["done"])
        self.progress.setRange(0, max(1, total))
        self.progress.setValue(done)
        self.progress.setFormat(f"Хешування {done}/{total}")
        self.status.setText(f"Перевіряється: {payload['name']}")

    def _on_scanned(self, result: duplicates.DuplicateScanResult) -> None:
        self.table.setRowCount(0)
        for group_index, group in enumerate(result.groups, 1):
            for path in group.paths:
                row = self.table.rowCount()
                self.table.insertRow(row)
                values = (
                    f"{group_index} ({len(group.paths)} файли)",
                    path.name,
                    str(path.parent),
                    _format_size(group.size_bytes),
                    group.sha256,
                )
                for column, value in enumerate(values):
                    item = QTableWidgetItem(value)
                    if column == 1:
                        item.setData(Qt.ItemDataRole.UserRole, str(path))
                    self.table.setItem(row, column, item)

        if result.cancelled:
            self.status.setText("Сканування скасовано; неповні результати не показано.")
        else:
            file_count = sum(len(group.paths) for group in result.groups)
            self.status.setText(
                f"Груп дублікатів: {len(result.groups)}; файлів у групах: {file_count}"
                if result.groups
                else "Точних дублікатів не знайдено."
            )
        if result.errors:
            details = "\n".join(result.errors)
            self.status.setToolTip(details)
            log.warning("Duplicate scan completed with errors:\n%s", details)
            self.status.setText(self.status.text() + f"; помилок: {len(result.errors)}")
        else:
            self.status.setToolTip("")
        self.progress.setRange(0, 1)
        self.progress.setValue(1)
        self.progress.setFormat("Завершено")

    def _on_scan_error(self, message: str, traceback: str) -> None:
        self.status.setText(f"Помилка пошуку дублікатів: {message}")
        self.status.setToolTip(traceback)
        log.error("Duplicate scan failed: %s", message)

    def _on_scan_done(self) -> None:
        self._worker = None
        self.btn_scan.setEnabled(True)
        self.btn_cancel.setEnabled(False)

    def _open_selected_folder(self, index) -> None:
        item = self.table.item(index.row(), 1)
        if item is not None:
            open_in_file_manager(Path(item.data(Qt.ItemDataRole.UserRole)).parent)

