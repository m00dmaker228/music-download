from __future__ import annotations

import os
from pathlib import Path

import pytest

pytest.importorskip("PySide6")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QEventLoop, QTimer  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from app.core import playlists  # noqa: E402
from app.core.settings import Settings, save  # noqa: E402
from app.ui.state import AppState  # noqa: E402
from app.ui.tabs.player import PlayerTab  # noqa: E402


@pytest.fixture(scope="module")
def qapp():
    yield QApplication.instance() or QApplication([])


def _wait_for_scan(tab: PlayerTab) -> None:
    loop = QEventLoop()
    timer = QTimer()
    timer.setInterval(10)
    timer.timeout.connect(
        lambda: loop.quit() if tab._scan_worker is None else None
    )
    timer.start()
    QTimer.singleShot(5000, loop.quit)
    loop.exec()
    timer.stop()
    assert tab._scan_worker is None


def test_player_scans_and_combines_multiple_folders(qapp, tmp_path: Path) -> None:
    first = tmp_path / "folder-one"
    nested = first / "nested"
    second = tmp_path / "folder-two"
    nested.mkdir(parents=True)
    second.mkdir()
    (first / "alpha.mp3").write_bytes(b"audio")
    (nested / "beta.flac").write_bytes(b"audio")
    (second / "gamma.ogg").write_bytes(b"audio")
    save(Settings(player_folders=[str(first), str(second)]))

    state = AppState()
    tab = PlayerTab(state)
    _wait_for_scan(tab)

    assert tab.track_table.rowCount() == 3
    names = {tab.track_table.item(row, 0).text() for row in range(tab.track_table.rowCount())}
    assert names == {"alpha.mp3", "beta.flac", "gamma.ogg"}
    assert "Знайдено треків: 3" in tab.folder_status.text()
    state.library_cache.close()
    state.archive.close()


def test_playlist_reordering_is_saved_without_copying_audio(qapp, tmp_path: Path) -> None:
    first = tmp_path / "first.mp3"
    second = tmp_path / "second.flac"
    first.write_bytes(b"first")
    second.write_bytes(b"second")
    playlist = tmp_path / "mix.m3u8"
    playlists.write_m3u8(playlist, [first, second])
    save(Settings(player_folders=[]))

    state = AppState()
    tab = PlayerTab(state)
    tab._load_playlist(playlist)
    tab.track_table.setCurrentCell(0, 0)
    tab._move_current_track(1)

    assert tab.tracks == [second.resolve(), first.resolve()]
    assert playlists.read_m3u8(playlist).tracks == tab.tracks
    assert first.read_bytes() == b"first"
    assert second.read_bytes() == b"second"
    state.library_cache.close()
    state.archive.close()
