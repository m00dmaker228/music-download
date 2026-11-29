"""Offscreen GUI tests for SettingsTab one-click binary installation."""

from __future__ import annotations

import os
import threading
from pathlib import Path

import pytest

pytest.importorskip("PySide6")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication, QMessageBox  # noqa: E402

from app.core import binaries  # noqa: E402
from app.core.models import BinaryStatus  # noqa: E402
from app.ui.state import AppState  # noqa: E402
from app.ui.tabs.settings import SettingsTab  # noqa: E402
from tests.test_gui_tags import wait_until  # noqa: E402


@pytest.fixture(scope="module")
def qapp():
    yield QApplication.instance() or QApplication([])


def test_install_all_button_shows_progress_and_refreshes_statuses(
    qapp, tmp_path: Path, monkeypatch
) -> None:
    installed_paths = [
        tmp_path / "yt-dlp.exe",
        tmp_path / "ffmpeg.exe",
        tmp_path / "ffprobe.exe",
    ]
    statuses = {
        "yt-dlp": BinaryStatus("yt-dlp", installed_paths[0], "2026.10.01"),
        "ffmpeg": BinaryStatus("ffmpeg", installed_paths[1], "8.0-gpl"),
        "ffprobe": BinaryStatus("ffprobe", installed_paths[2], "8.0-gpl"),
    }
    monkeypatch.setattr(binaries, "status_all", lambda: statuses)

    gate = threading.Event()
    started = threading.Event()

    def fake_install_all(progress, is_cancelled):
        progress("yt-dlp.exe", 50, 100)
        started.set()
        gate.wait(5)
        progress("extract", 0, 0)
        return installed_paths

    monkeypatch.setattr(binaries, "install_all", fake_install_all)
    info_msgs: list[str] = []
    monkeypatch.setattr(
        QMessageBox, "information", lambda _p, _t, text, *a, **k: info_msgs.append(text)
    )

    state = AppState()
    tab = SettingsTab(state)
    tab.show()

    assert tab.btn_all.isEnabled()
    tab.btn_all.click()
    assert started.wait(5)
    wait_until(lambda: not tab.btn_all.isEnabled() and tab.btn_cancel.isEnabled())
    wait_until(lambda: "yt-dlp.exe" in tab.install_label.text())
    assert tab.install_progress.value() == 50

    gate.set()
    wait_until(lambda: bool(info_msgs) and tab.btn_all.isEnabled())
    assert "yt-dlp.exe" in info_msgs[0]
    assert "ffmpeg.exe" in info_msgs[0]
    assert "ffprobe.exe" in info_msgs[0]
    wait_until(lambda: tab.bin_table.item(1, 2).text() == "8.0-gpl")
    assert tab.bin_table.item(0, 2).text() == "2026.10.01"
    assert tab.bin_table.item(2, 2).text() == "8.0-gpl"
    tab.close()


def test_install_all_button_can_be_cancelled(qapp, monkeypatch) -> None:
    monkeypatch.setattr(
        binaries, "status_all", lambda: {n: BinaryStatus(n, None, None) for n in binaries.NAMES}
    )
    started = threading.Event()

    def fake_install_all(progress, is_cancelled):
        started.set()
        for _ in range(100):
            if is_cancelled():
                raise binaries.CancelledError("cancelled")
            threading.Event().wait(0.05)
        return []

    monkeypatch.setattr(binaries, "install_all", fake_install_all)
    info_msgs: list[str] = []
    monkeypatch.setattr(
        QMessageBox, "information", lambda _p, _t, text, *a, **k: info_msgs.append(text)
    )

    state = AppState()
    tab = SettingsTab(state)
    tab.show()

    tab.btn_all.click()
    assert started.wait(5)
    wait_until(lambda: tab.btn_cancel.isEnabled())
    tab.btn_cancel.click()
    wait_until(lambda: bool(info_msgs) and tab.btn_all.isEnabled())
    assert "скасовано" in info_msgs[0].lower()
    tab.close()
