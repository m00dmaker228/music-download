"""Main window: file browser on the left, feature tabs on the right."""

from __future__ import annotations

import logging

from PySide6.QtCore import QSettings, Qt, QTimer
from PySide6.QtWidgets import QLabel, QMainWindow, QSplitter, QTabWidget

from app.core import paths
from app.ui.file_browser import FileBrowser
from app.ui.state import AppState
from app.ui.tabs.download import DownloadTab
from app.ui.tabs.process import ProcessTab
from app.ui.tabs.search import SearchTab
from app.ui.tabs.settings import SettingsTab
from app.ui.tabs.tags import TagsTab

log = logging.getLogger(__name__)


class MainWindow(QMainWindow):
    def __init__(self, state: AppState) -> None:
        super().__init__()
        self.state = state
        self.setWindowTitle(paths.APP_DISPLAY_NAME)
        self.resize(1200, 760)

        self.file_browser = FileBrowser(state)

        self.tabs = QTabWidget()
        self.download_tab = DownloadTab(state)
        self.search_tab = SearchTab(state)
        self.tags_tab = TagsTab(state)
        self.process_tab = ProcessTab(state)
        self.settings_tab = SettingsTab(state)
        self.tabs.addTab(self.download_tab, "Завантажити")
        self.tabs.addTab(self.search_tab, "Пошук")
        self.tabs.addTab(self.tags_tab, "Теги")
        self.tabs.addTab(self.process_tab, "Обробка")
        self.tabs.addTab(self.settings_tab, "Налаштування")

        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.addWidget(self.file_browser)
        splitter.addWidget(self.tabs)
        splitter.setStretchFactor(0, 2)
        splitter.setStretchFactor(1, 3)
        splitter.setSizes([450, 750])
        self.splitter = splitter
        self.setCentralWidget(splitter)

        self.status_bins = QLabel()
        self.status_sel = QLabel()
        self.statusBar().addWidget(self.status_sel, 1)
        self.statusBar().addPermanentWidget(self.status_bins)

        state.binaries_changed.connect(self._on_binaries)
        self.file_browser.selection_changed.connect(
            lambda sel: self.status_sel.setText(f"Вибрано файлів: {len(sel)}")
        )
        self.status_sel.setText("Вибрано файлів: 0")
        self.status_bins.setText("Перевірка програм…")

        self._restore_geometry()
        # Probe binaries after the window is shown so start-up never blocks.
        QTimer.singleShot(0, state.refresh_binaries)

    def _on_binaries(self, statuses: dict) -> None:
        missing = [n for n, s in statuses.items() if not s.available]
        if missing:
            self.status_bins.setText("Відсутні: " + ", ".join(missing))
            self.status_bins.setStyleSheet("color: #b02a37;")
            self.tabs.setCurrentWidget(self.settings_tab)
        else:
            parts = [f"{n} {s.version or '?'}" for n, s in statuses.items()]
            self.status_bins.setText(" · ".join(parts))
            self.status_bins.setStyleSheet("")

    # ---- window geometry persistence (Qt-native, separate from settings.json)
    def _qsettings(self) -> QSettings:
        return QSettings("MusicToolbox", "MusicToolbox")

    def _restore_geometry(self) -> None:
        qs = self._qsettings()
        geo = qs.value("main/geometry")
        if geo is not None:
            self.restoreGeometry(geo)
        split = qs.value("main/splitter")
        if split is not None:
            self.splitter.restoreState(split)

    def closeEvent(self, event) -> None:  # noqa: N802 — Qt override
        qs = self._qsettings()
        qs.setValue("main/geometry", self.saveGeometry())
        qs.setValue("main/splitter", self.splitter.saveState())
        super().closeEvent(event)
