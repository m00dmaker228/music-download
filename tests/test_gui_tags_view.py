from __future__ import annotations

import os
from pathlib import Path

import pytest

pytest.importorskip("PySide6")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QEventLoop, QTimer  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from app.core import tags  # noqa: E402
from app.ui.state import AppState  # noqa: E402
from app.ui.tabs.tags import TagsTab  # noqa: E402


@pytest.fixture(scope="module")
def qapp():
    yield QApplication.instance() or QApplication([])


def _wait_for_rows(tab: TagsTab) -> None:
    loop = QEventLoop()
    timer = QTimer()
    timer.setInterval(10)
    timer.timeout.connect(
        lambda: loop.quit() if tab.view_table.rowCount() else None
    )
    timer.start()
    QTimer.singleShot(2000, loop.quit)
    loop.exec()
    timer.stop()


def test_view_tags_button_shows_selected_file_tags(qapp, tmp_path: Path, monkeypatch) -> None:
    state = AppState()
    path = tmp_path / "track.mp3"
    state.selection = [path]
    monkeypatch.setattr(tags, "read_tags", lambda _path: [("TIT2", "Track title")])

    tab = TagsTab(state)
    tab.btn_view.click()
    _wait_for_rows(tab)

    assert tab.view_table.rowCount() == 1
    assert tab.view_table.item(0, 0).text() == "TIT2"
    assert tab.view_table.item(0, 1).text() == "Track title"
    state.library_cache.close()
    state.archive.close()
