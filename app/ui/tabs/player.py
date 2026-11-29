"""Local music player for audio files from one or more user-selected folders."""

from __future__ import annotations

import logging
import os
import random
from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import Qt, QUrl
from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QComboBox,
    QFileDialog,
    QHBoxLayout,
    QHeaderView,
    QInputDialog,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QSlider,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
)

from app.core import library, playlists
from app.core.downloader import sanitize_filename
from app.ui import workers
from app.ui.state import AppState
from app.ui.tabs.base import BaseTab

log = logging.getLogger(__name__)


class PlayerTab(BaseTab):
    required_binaries: tuple[str, ...] = ()

    def __init__(self, state: AppState) -> None:
        super().__init__(state)
        self.folders = [Path(folder) for folder in state.settings.player_folders]
        self.library_tracks: list[Path] = []
        self.tracks: list[Path] = []
        self.current_playlist: Path | None = None
        self.current_index = -1
        self._history: list[int] = []
        self._scan_worker: workers.Worker | None = None
        self._rescan_requested = False
        self._seeking = False

        self._player = QMediaPlayer(self)
        self._audio = QAudioOutput(self)
        self._player.setAudioOutput(self._audio)
        self._player.positionChanged.connect(self._on_position)
        self._player.durationChanged.connect(self._on_duration)
        self._player.playbackStateChanged.connect(self._on_playback_state)
        self._player.mediaStatusChanged.connect(self._on_media_status)
        self._player.errorOccurred.connect(self._on_player_error)

        layout = QVBoxLayout(self.content)
        layout.setContentsMargins(0, 0, 0, 0)

        layout.addWidget(QLabel(
            "Додавайте папки з музикою: треки з усіх папок зберуться в один список."
        ))
        folders_row = QHBoxLayout()
        self.folder_path = QLineEdit()
        self.folder_path.setPlaceholderText(r"C:\Music")
        self.folder_path.returnPressed.connect(self._add_folder_from_text)
        self.btn_browse = QPushButton("Огляд…")
        self.btn_browse.clicked.connect(self._browse_folder)
        self.btn_add_folder = QPushButton("Додати папку")
        self.btn_add_folder.clicked.connect(self._add_folder_from_text)
        folders_row.addWidget(self.folder_path, 1)
        folders_row.addWidget(self.btn_browse)
        folders_row.addWidget(self.btn_add_folder)
        layout.addLayout(folders_row)

        folder_actions = QHBoxLayout()
        self.btn_remove_folder = QPushButton("Видалити вибрану папку")
        self.btn_remove_folder.clicked.connect(self._remove_folder)
        self.btn_scan = QPushButton("Оновити музику")
        self.btn_scan.clicked.connect(self._scan)
        self.folder_status = QLabel("")
        folder_actions.addWidget(self.btn_remove_folder)
        folder_actions.addWidget(self.btn_scan)
        folder_actions.addWidget(self.folder_status, 1)
        layout.addLayout(folder_actions)

        self.folder_table = QTableWidget(0, 2)
        self.folder_table.setHorizontalHeaderLabels(("Папка", "Знайдено треків"))
        self.folder_table.verticalHeader().setVisible(False)
        self.folder_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.folder_table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.folder_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.folder_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.folder_table.horizontalHeader().setSectionResizeMode(
            1, QHeaderView.ResizeMode.ResizeToContents
        )
        self.folder_table.setMaximumHeight(150)
        layout.addWidget(self.folder_table)

        playlist_row = QHBoxLayout()
        playlist_row.addWidget(QLabel("Плейлист"))
        self.playlist_combo = QComboBox()
        self.playlist_combo.currentIndexChanged.connect(self._on_playlist_selected)
        playlist_row.addWidget(self.playlist_combo, 1)
        self.btn_playlist_new = QPushButton("Створити зі списку…")
        self.btn_playlist_new.clicked.connect(self._create_playlist)
        self.btn_playlist_save = QPushButton("Зберегти")
        self.btn_playlist_save.clicked.connect(self._save_current_playlist)
        self.btn_playlist_delete = QPushButton("Видалити плейлист")
        self.btn_playlist_delete.clicked.connect(self._delete_current_playlist)
        playlist_row.addWidget(self.btn_playlist_new)
        playlist_row.addWidget(self.btn_playlist_save)
        playlist_row.addWidget(self.btn_playlist_delete)
        layout.addLayout(playlist_row)

        playlist_actions = QHBoxLayout()
        self.btn_playlist_add_library = QPushButton("Додати музику з папок")
        self.btn_playlist_add_library.clicked.connect(self._add_library_tracks)
        self.btn_playlist_remove = QPushButton("Прибрати вибрані треки")
        self.btn_playlist_remove.clicked.connect(self._remove_selected_tracks)
        self.btn_track_up = QPushButton("Вгору")
        self.btn_track_up.clicked.connect(lambda: self._move_current_track(-1))
        self.btn_track_down = QPushButton("Вниз")
        self.btn_track_down.clicked.connect(lambda: self._move_current_track(1))
        self.playlist_status = QLabel("")
        playlist_actions.addWidget(self.btn_playlist_add_library)
        playlist_actions.addWidget(self.btn_playlist_remove)
        playlist_actions.addWidget(self.btn_track_up)
        playlist_actions.addWidget(self.btn_track_down)
        playlist_actions.addWidget(self.playlist_status, 1)
        layout.addLayout(playlist_actions)

        self.track_table = QTableWidget(0, 2)
        self.track_table.setHorizontalHeaderLabels(("Трек", "Папка"))
        self.track_table.verticalHeader().setVisible(False)
        self.track_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.track_table.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.track_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.track_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.track_table.horizontalHeader().setSectionResizeMode(
            1, QHeaderView.ResizeMode.Stretch
        )
        self.track_table.doubleClicked.connect(
            lambda index: self._play_index(index.row())
        )
        layout.addWidget(self.track_table, 1)

        self.now_playing = QLabel("Додайте папку з музикою")
        layout.addWidget(self.now_playing)
        self.position = QSlider(Qt.Orientation.Horizontal)
        self.position.setRange(0, 0)
        self.position.sliderPressed.connect(lambda: setattr(self, "_seeking", True))
        self.position.sliderReleased.connect(self._finish_seek)
        layout.addWidget(self.position)

        controls = QHBoxLayout()
        self.btn_previous = QPushButton("⏮ Попередній")
        self.btn_previous.clicked.connect(self._previous)
        self.btn_play = QPushButton("▶ Відтворити")
        self.btn_play.clicked.connect(self._toggle_play)
        self.btn_stop = QPushButton("■ Стоп")
        self.btn_stop.clicked.connect(self.stop)
        self.btn_next = QPushButton("Наступний ⏭")
        self.btn_next.clicked.connect(self._next)
        self.shuffle = QCheckBox("Перемішати")
        self.shuffle.setToolTip("Випадково вибирати наступний трек зі спільного списку папок")
        self.shuffle.toggled.connect(lambda _: self._history.clear())
        self.time_label = QLabel("0:00 / 0:00")
        controls.addWidget(self.btn_previous)
        controls.addWidget(self.btn_play)
        controls.addWidget(self.btn_stop)
        controls.addWidget(self.btn_next)
        controls.addWidget(self.shuffle)
        controls.addStretch()
        controls.addWidget(self.time_label)
        controls.addWidget(QLabel("Гучність"))
        self.volume = QSlider(Qt.Orientation.Horizontal)
        self.volume.setRange(0, 100)
        self.volume.setValue(70)
        self.volume.setMaximumWidth(110)
        self.volume.valueChanged.connect(lambda value: self._audio.setVolume(value / 100))
        self._audio.setVolume(0.7)
        controls.addWidget(self.volume)
        layout.addLayout(controls)

        self._populate_folders()
        self._refresh_playlists()
        if self.folders:
            self._scan()

    def _refresh_playlists(self, select: Path | None = None) -> None:
        self.playlist_combo.blockSignals(True)
        self.playlist_combo.clear()
        self.playlist_combo.addItem("Бібліотека (усі папки)", "")
        playlist_paths = playlists.list_playlists()
        for path in playlist_paths:
            self.playlist_combo.addItem(path.stem, str(path))
        selected = self.playlist_combo.findData(str(select)) if select else 0
        self.playlist_combo.setCurrentIndex(max(0, selected))
        self.playlist_combo.blockSignals(False)
        self.btn_playlist_save.setEnabled(select is not None)
        self.btn_playlist_delete.setEnabled(select is not None)

    def _on_playlist_selected(self, index: int) -> None:
        if index < 0:
            return
        value = self.playlist_combo.itemData(index)
        if not value:
            self.current_playlist = None
            self.playlist_status.clear()
            self._set_tracks(self.library_tracks)
            return
        self._load_playlist(Path(value))

    def _load_playlist(self, path: Path) -> None:
        try:
            result = playlists.read_m3u8(path)
        except OSError as exc:
            log.error("Cannot read playlist %s: %s", path, exc)
            QMessageBox.critical(self, "Плейлисти", f"Не вдалося відкрити плейлист:\n{exc}")
            self._refresh_playlists()
            return
        self.current_playlist = path
        self._set_tracks(result.tracks)
        self.playlist_status.setText(
            f"Недоступні файли: {len(result.missing)}" if result.missing else ""
        )
        self.playlist_status.setToolTip(
            "\n".join(str(missing) for missing in result.missing)
        )
        self.btn_playlist_save.setEnabled(True)
        self.btn_playlist_delete.setEnabled(True)

    def _set_tracks(self, tracks: list[Path]) -> None:
        current = (
            self.tracks[self.current_index]
            if 0 <= self.current_index < len(self.tracks)
            else None
        )
        self.tracks = list(tracks)
        self.current_index = self.tracks.index(current) if current in self.tracks else -1
        self.track_table.setRowCount(len(self.tracks))
        for row, path in enumerate(self.tracks):
            title = QTableWidgetItem(path.name)
            title.setData(Qt.ItemDataRole.UserRole, str(path))
            self.track_table.setItem(row, 0, title)
            self.track_table.setItem(row, 1, QTableWidgetItem(str(path.parent)))
        if self.current_index >= 0:
            self.track_table.selectRow(self.current_index)

    def _write_current_playlist(self, path: Path) -> bool:
        try:
            playlists.write_m3u8(path, self.tracks)
        except OSError as exc:
            log.error("Cannot save playlist %s: %s", path, exc)
            QMessageBox.critical(self, "Плейлисти", f"Не вдалося зберегти плейлист:\n{exc}")
            return False
        self.current_playlist = path
        self._refresh_playlists(select=path)
        self.playlist_status.setText(f"Збережено: {path.stem}")
        return True

    def _create_playlist(self) -> None:
        if not self.tracks:
            QMessageBox.information(self, "Плейлисти", "Спочатку додайте треки до списку.")
            return
        rows = sorted({index.row() for index in self.track_table.selectionModel().selectedRows()})
        selected_tracks = [self.tracks[row] for row in rows] if rows else self.tracks
        name, accepted = QInputDialog.getText(self, "Новий плейлист", "Назва плейлиста:")
        if not accepted:
            return
        safe_name = sanitize_filename(name.strip())
        if safe_name == "untitled" and not name.strip():
            QMessageBox.warning(self, "Плейлисти", "Введіть назву плейлиста.")
            return
        path = playlists.playlist_dir() / f"{safe_name}.m3u8"
        if path.exists():
            answer = QMessageBox.question(
                self,
                "Плейлисти",
                f"Плейлист «{safe_name}» уже існує. Перезаписати?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if answer != QMessageBox.StandardButton.Yes:
                return
        self._set_tracks(selected_tracks)
        self._write_current_playlist(path)

    def _save_current_playlist(self) -> None:
        if self.current_playlist is None:
            self._create_playlist()
            return
        self._write_current_playlist(self.current_playlist)

    def _delete_current_playlist(self) -> None:
        if self.current_playlist is None:
            return
        answer = QMessageBox.question(
            self,
            "Видалити плейлист",
            f"Видалити плейлист «{self.current_playlist.stem}»? Аудіофайли не буде видалено.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        path = self.current_playlist
        try:
            path.unlink()
        except OSError as exc:
            log.error("Cannot delete playlist %s: %s", path, exc)
            QMessageBox.critical(self, "Плейлисти", f"Не вдалося видалити плейлист:\n{exc}")
            return
        self.current_playlist = None
        self._refresh_playlists()
        self._set_tracks(self.library_tracks)
        self.playlist_status.setText("Плейлист видалено; аудіофайли залишилися без змін.")

    def _add_library_tracks(self) -> None:
        existing = {os.path.normcase(str(path.resolve())) for path in self.tracks}
        additions = [
            path
            for path in self.library_tracks
            if os.path.normcase(str(path.resolve())) not in existing
        ]
        if not additions:
            self.playlist_status.setText("Нових треків у папках немає")
            return
        self._set_tracks([*self.tracks, *additions])
        self._save_playlist_after_edit()

    def _remove_selected_tracks(self) -> None:
        rows = {index.row() for index in self.track_table.selectionModel().selectedRows()}
        if not rows:
            return
        self._set_tracks([path for row, path in enumerate(self.tracks) if row not in rows])
        self._save_playlist_after_edit()

    def _move_current_track(self, direction: int) -> None:
        row = self.track_table.currentRow()
        destination = row + direction
        if not 0 <= row < len(self.tracks) or not 0 <= destination < len(self.tracks):
            return
        self.tracks[row], self.tracks[destination] = self.tracks[destination], self.tracks[row]
        current_path = (
            self.tracks[self.current_index]
            if 0 <= self.current_index < len(self.tracks)
            else None
        )
        self._set_tracks(self.tracks)
        if current_path in self.tracks:
            self.current_index = self.tracks.index(current_path)
        self.track_table.selectRow(destination)
        self._save_playlist_after_edit()

    def _save_playlist_after_edit(self) -> None:
        if self.current_playlist is not None:
            self._write_current_playlist(self.current_playlist)

    def _save_folders(self, folders: list[Path]) -> bool:
        previous = self.state.settings.player_folders
        self.state.settings.player_folders = [str(folder) for folder in folders]
        try:
            self.state.save_settings()
        except OSError as exc:
            self.state.settings.player_folders = previous
            log.error("Cannot save player folders: %s", exc)
            QMessageBox.critical(self, "Музичний плеєр", f"Не вдалося зберегти папки:\n{exc}")
            return False
        self.folders = folders
        self._populate_folders()
        self._scan()
        return True

    def _browse_folder(self) -> None:
        start = self.folder_path.text().strip() or str(Path.home())
        folder = QFileDialog.getExistingDirectory(self, "Папка з музикою", start)
        if folder:
            self.folder_path.setText(folder)
            self._add_folder_from_text()

    def _add_folder_from_text(self) -> None:
        text = self.folder_path.text().strip().strip('"')
        folder = Path(text).expanduser() if text else None
        if folder is None:
            return
        if not folder.is_dir():
            QMessageBox.warning(self, "Музичний плеєр", f"Папку не знайдено:\n{folder}")
            return
        key = os.path.normcase(str(folder.resolve()))
        if any(os.path.normcase(str(existing.resolve())) == key for existing in self.folders):
            self.folder_status.setText("Цю папку вже додано")
            return
        self.folder_path.clear()
        self._save_folders([*self.folders, folder.resolve()])

    def _remove_folder(self) -> None:
        row = self.folder_table.currentRow()
        if not 0 <= row < len(self.folders):
            QMessageBox.information(self, "Музичний плеєр", "Виберіть папку зі списку.")
            return
        self._save_folders([folder for i, folder in enumerate(self.folders) if i != row])

    def _populate_folders(self, counts: dict[str, int] | None = None) -> None:
        counts = counts or {}
        self.folder_table.setRowCount(len(self.folders))
        for row, folder in enumerate(self.folders):
            self.folder_table.setItem(row, 0, QTableWidgetItem(str(folder)))
            if not folder.is_dir():
                status = "папку не знайдено"
            else:
                status = str(counts.get(str(folder), "—"))
            self.folder_table.setItem(row, 1, QTableWidgetItem(status))

    @staticmethod
    def _collect_tracks(
        folders: list[Path], is_cancelled: Callable[[], bool]
    ) -> tuple[list[Path], dict[str, int], dict[str, str]]:
        tracks: list[Path] = []
        counts: dict[str, int] = {}
        errors: dict[str, str] = {}
        seen: set[str] = set()
        for folder in folders:
            if is_cancelled():
                break
            key = str(folder)
            if not folder.is_dir():
                counts[key] = 0
                errors[key] = "папку не знайдено"
                continue
            try:
                found = library.list_audio_files(folder, recursive=True)
            except OSError as exc:
                counts[key] = 0
                errors[key] = str(exc)
                continue
            counts[key] = len(found)
            for path in found:
                canonical = os.path.normcase(str(path.resolve()))
                if canonical not in seen:
                    tracks.append(path)
                    seen.add(canonical)
        tracks.sort(key=lambda path: (path.name.casefold(), str(path).casefold()))
        return tracks, counts, errors

    def _scan(self) -> None:
        if self._scan_worker is not None:
            self._rescan_requested = True
            return
        if not self.folders:
            self.tracks.clear()
            self.track_table.setRowCount(0)
            self.folder_status.setText("Додайте одну або кілька папок з аудіо")
            self._populate_folders()
            return
        folders = list(self.folders)
        self.btn_scan.setEnabled(False)
        self.folder_status.setText("Сканування папок…")

        worker = workers.Worker(
            lambda ctx: self._collect_tracks(folders, ctx.is_cancelled)
        )
        worker.signals.finished.connect(self._on_scanned)
        worker.signals.error.connect(self._on_scan_error)
        worker.signals.done.connect(self._on_scan_done)
        self._scan_worker = worker
        workers.start(worker)

    def _on_scanned(self, result: tuple[list[Path], dict[str, int], dict[str, str]]) -> None:
        tracks, counts, errors = result
        self.library_tracks = tracks
        self._populate_folders(counts)
        if self.current_playlist is None:
            self._set_tracks(tracks)
        total = len(self.tracks)
        self.folder_status.setText(
            f"Знайдено треків: {total}"
            + (f"; папок із помилками: {len(errors)}" if errors else "")
        )
        if errors:
            details = "\n".join(f"{folder}: {error}" for folder, error in errors.items())
            log.warning("Player folder scan errors:\n%s", details)
            self.folder_status.setToolTip(details)
        else:
            self.folder_status.setToolTip("")

    def _on_scan_error(self, message: str, traceback: str) -> None:
        self.folder_status.setText(f"Помилка сканування: {message}")
        self.folder_status.setToolTip(traceback)
        log.error("Player scan failed: %s", message)

    def _on_scan_done(self) -> None:
        self._scan_worker = None
        self.btn_scan.setEnabled(True)
        if self._rescan_requested:
            self._rescan_requested = False
            self._scan()

    def _play_index(self, index: int, remember: bool = True) -> None:
        if not 0 <= index < len(self.tracks):
            return
        if remember and self.current_index >= 0 and self.current_index != index:
            self._history.append(self.current_index)
        self.current_index = index
        path = self.tracks[index]
        self.track_table.selectRow(index)
        self.track_table.scrollToItem(self.track_table.item(index, 0))
        self.now_playing.setText(f"Відтворюється: {path.name}")
        self._player.setSource(QUrl.fromLocalFile(str(path)))
        self._player.play()

    def _toggle_play(self) -> None:
        playback_state = self._player.playbackState()
        selected = self.track_table.currentRow()
        if playback_state == QMediaPlayer.PlaybackState.PlayingState:
            self._player.pause()
            return
        if playback_state == QMediaPlayer.PlaybackState.PausedState:
            if selected >= 0 and selected != self.current_index:
                self._play_index(selected)
            else:
                self._player.play()
            return
        index = selected if selected >= 0 else self.current_index
        if index < 0:
            self.folder_status.setText("Виберіть трек зі списку або додайте папку з музикою")
            return
        self._play_index(index, remember=index != self.current_index)

    def stop(self) -> None:
        self._player.stop()

    def _next(self) -> None:
        if not self.tracks:
            return
        if self.shuffle.isChecked() and len(self.tracks) > 1:
            choices = [i for i in range(len(self.tracks)) if i != self.current_index]
            self._play_index(random.choice(choices))
        else:
            self._play_index((self.current_index + 1) % len(self.tracks))

    def _previous(self) -> None:
        if self._player.position() > 3000:
            self._player.setPosition(0)
            return
        if self.shuffle.isChecked() and self._history:
            self._play_index(self._history.pop(), remember=False)
        elif self.tracks:
            self._play_index((self.current_index - 1) % len(self.tracks), remember=False)

    def _on_media_status(self, status: QMediaPlayer.MediaStatus) -> None:
        if status == QMediaPlayer.MediaStatus.EndOfMedia:
            if self.shuffle.isChecked() and len(self.tracks) > 1:
                self._next()
            elif self.current_index + 1 < len(self.tracks):
                self._next()
            else:
                self.stop()
                self.now_playing.setText("Список відтворено")

    def _on_player_error(self, error: QMediaPlayer.Error, message: str) -> None:
        if message:
            self.now_playing.setText(f"Помилка відтворення: {message}")
            log.error("Player error %s: %s", error, message)

    def _on_playback_state(self, state: QMediaPlayer.PlaybackState) -> None:
        self.btn_play.setText(
            "⏸ Пауза" if state == QMediaPlayer.PlaybackState.PlayingState else "▶ Відтворити"
        )

    def _on_position(self, position: int) -> None:
        if not self._seeking:
            self.position.setValue(position)
        self._update_time(position, self._player.duration())

    def _on_duration(self, duration: int) -> None:
        self.position.setRange(0, max(0, duration))
        self._update_time(self._player.position(), duration)

    def _finish_seek(self) -> None:
        self._player.setPosition(self.position.value())
        self._seeking = False

    def _update_time(self, position: int, duration: int) -> None:
        def display(milliseconds: int) -> str:
            seconds = max(0, milliseconds // 1000)
            return f"{seconds // 60}:{seconds % 60:02d}"

        self.time_label.setText(f"{display(position)} / {display(duration)}")
