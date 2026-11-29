"""Offscreen GUI tests for selecting source and destination folders."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

pytest.importorskip("PySide6")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication, QFileDialog  # noqa: E402

from app.core import downloader, process  # noqa: E402
from app.core.models import OpResult, Track  # noqa: E402
from app.ui.file_browser import FileBrowser  # noqa: E402
from app.ui.state import AppState  # noqa: E402
from app.ui.tabs.download import DownloadTab  # noqa: E402
from app.ui.tabs.process import ProcessTab  # noqa: E402
from tests.test_gui_tags import wait_until  # noqa: E402


@pytest.fixture(scope="module")
def qapp():
    yield QApplication.instance() or QApplication([])


def test_file_browser_choose_folder_updates_settings_and_download_dest(
    qapp, tmp_path: Path, monkeypatch
) -> None:
    folder = tmp_path / "my_music"
    folder.mkdir()

    state = AppState()
    browser = FileBrowser(state)
    dl_tab = DownloadTab(state)

    monkeypatch.setattr(QFileDialog, "getExistingDirectory", lambda *a, **k: str(folder))
    browser.btn_choose_dir.click()

    assert state.settings.work_dir == str(folder)
    assert dl_tab.current_dest_dir() == folder
    browser.close()
    dl_tab.close()


def test_download_tab_uses_custom_destination_folder(
    qapp, tmp_path: Path, monkeypatch
) -> None:
    custom_dest = tmp_path / "custom_dl"
    seen_dests: list[Path] = []

    def fake_download(url, dest_dir, **_kwargs):
        seen_dests.append(Path(dest_dir))
        out = Path(dest_dir) / "song.m4a"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(b"ok")
        return downloader.DownloadResult(ok=True, path=out, source="youtube", track_id="1")

    monkeypatch.setattr(downloader, "download_track", fake_download)

    state = AppState()
    dl_tab = DownloadTab(state)
    monkeypatch.setattr(QFileDialog, "getExistingDirectory", lambda *a, **k: str(custom_dest))
    dl_tab.btn_dest_browse.click()
    assert dl_tab.current_dest_dir() == custom_dest

    dl_tab.enqueue_tracks(
        [Track(source="youtube", id="1", title="Song", url="https://youtu.be/1")],
        "",
        "original",
    )
    wait_until(lambda: dl_tab.controller.active == 0 and len(seen_dests) == 1)
    assert seen_dests == [custom_dest]
    assert (custom_dest / "song.m4a").is_file()
    dl_tab.close()


def test_process_tab_extract_audio_from_source_folder_to_output_folder(
    qapp, tmp_path: Path, monkeypatch
) -> None:
    src_dir = tmp_path / "videos"
    out_dir = tmp_path / "audio_out"
    src_dir.mkdir()
    (src_dir / "clip1.mp4").write_bytes(b"v1")
    (src_dir / "clip2.mkv").write_bytes(b"v2")
    (src_dir / "notes.txt").write_text("ignore", encoding="utf-8")

    captured: list[tuple[list[Path], Path | None]] = []

    def fake_extract(paths, fmt="mp3_320", progress=None, is_cancelled=None, policy=None):
        if paths:
            captured.append((list(paths), policy.output_dir if policy else None))
        return [OpResult(p, True, (policy.output_dir or p.parent) / f"{p.stem}.mp3") for p in paths]

    monkeypatch.setitem(process.FUNCTIONS, "extract_audio", fake_extract)

    state = AppState()
    tab = ProcessTab(state)
    for row in range(tab.op_list.count()):
        tab.op_list.setCurrentRow(row)
        if tab.current_spec().key == "extract_audio":
            break
    assert tab.current_spec().key == "extract_audio"
    assert not tab.video_src_widget.isHidden()

    tab.video_src_dir.setText(str(src_dir))
    tab.output_dir.setText(str(out_dir))
    tab.btn_run.click()
    wait_until(lambda: not tab.batch.busy and len(captured) == 1)

    paths, policy_out = captured[0]
    assert [p.name for p in paths] == ["clip1.mp4", "clip2.mkv"]
    assert policy_out == out_dir
    tab.close()
