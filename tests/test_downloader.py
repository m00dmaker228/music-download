from __future__ import annotations

import threading
import time
from pathlib import Path

import pytest

from app.core import downloader, process
from app.core.archive import Archive
from app.core.models import OpResult

pytestmark = pytest.mark.usefixtures("fake_ytdlp")


# ---------------------------------------------------------------- helpers


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ('a/b:c*d?e"f<g>h|i', "a_b_c_d_e_f_g_h_i"),
        ("  Трек. ", "Трек"),
        ("", "untitled"),
        ("...", "untitled"),
    ],
)
def test_sanitize_filename(raw: str, expected: str) -> None:
    assert downloader.sanitize_filename(raw) == expected


def test_output_template(tmp_path: Path) -> None:
    t = downloader.output_template(tmp_path, "PH_", "{prefix}{title}.{ext}")
    assert t == str(tmp_path / "PH_%(title)s.%(ext)s")
    t = downloader.output_template(tmp_path, "", "{artist} - {title}")
    assert t == str(tmp_path / "%(uploader)s - %(title)s.%(ext)s")
    t = downloader.output_template(tmp_path, "50%_", "{title}")
    assert t == str(tmp_path / "50%%_%(title)s.%(ext)s")


def test_track_from_info() -> None:
    tr = downloader.track_from_info(
        {"ie_key": "Youtube", "id": "x1", "title": "T", "url": "https://y/x1", "duration": 10}
    )
    assert tr.source == "youtube" and tr.id == "x1" and tr.duration == 10.0


# ---------------------------------------------------------------- listing


def test_list_playlist() -> None:
    info = downloader.list_playlist("playlist://5")
    assert info.kind == "playlist"
    assert info.title == "My Playlist"
    assert [t.id for t in info.entries] == ["id1", "id2", "id3", "id4", "id5"]
    assert info.entries[0].source == "soundcloud"


def test_list_playlist_with_range() -> None:
    info = downloader.list_playlist("playlist://10", items="3:5")
    assert [t.id for t in info.entries] == ["id3", "id4", "id5"]


def test_list_single_track() -> None:
    info = downloader.list_playlist("track://abc")
    assert info.kind == "track"
    assert info.entries[0].title == "Title abc"


def test_list_failure_raises() -> None:
    with pytest.raises(RuntimeError):
        downloader.list_playlist("fail://x")


# ---------------------------------------------------------------- download


def test_download_track_progress_and_file(tmp_path: Path) -> None:
    dest = tmp_path / "out"
    events: list[dict] = []
    res = downloader.download_track(
        "track://abc", dest, prefix="PH_", fmt="original", progress=events.append
    )
    assert res.ok, res.error
    assert res.path == dest / "PH_Title abc.m4a"
    assert res.path.is_file() and res.path.stat().st_size == 1000
    assert res.track_id == "abc" and res.source == "soundcloud"
    statuses = [e["status"] for e in events]
    assert statuses[0] == "downloading" and "finished" in statuses
    assert all("info_dict" not in e for e in events)
    assert events[0]["track_id"] == "abc"
    assert not list(dest.glob("*.part"))


def test_download_mp3_format_reports_postprocess(tmp_path: Path) -> None:
    events: list[dict] = []
    res = downloader.download_track("track://q", tmp_path, fmt="mp3_320", progress=events.append)
    assert res.ok and res.path.suffix == ".mp3"
    assert any(e["phase"] == "postprocess" for e in events)


def test_youtube_audio_only_requests_audio_format(tmp_path: Path, monkeypatch) -> None:
    commands: list[list[str | Path]] = []
    popen = downloader.binaries.popen

    def capture(args):
        commands.append(list(args))
        return popen(args)

    monkeypatch.setattr(downloader.binaries, "popen", capture)
    result = downloader.download_track("track://yt", tmp_path, audio_only=True)
    assert result.ok, result.error
    assert "-f" in commands[0]
    assert commands[0][commands[0].index("-f") + 1] == "bestaudio"


@pytest.mark.parametrize(
    ("url", "expected"),
    [
        ("https://www.youtube.com/watch?v=dQw4w9WgXcQ", True),
        ("https://youtu.be/dQw4w9WgXcQ", True),
        ("https://music.youtube.com/watch?v=dQw4w9WgXcQ", True),
        ("https://soundcloud.com/artist/track", False),
        ("track://abc", False),
    ],
)
def test_is_youtube_url(url: str, expected: bool) -> None:
    assert downloader.is_youtube_url(url) is expected


def test_youtube_fallback_downloads_worst_video_and_extracts_audio(
    tmp_path: Path, monkeypatch
) -> None:
    commands: list[list[str | Path]] = []
    popen = downloader.binaries.popen

    def capture(args):
        commands.append(list(args))
        return popen(args)

    monkeypatch.setattr(downloader.binaries, "popen", capture)
    extracted_calls: list[tuple[list[Path], str]] = []

    def fake_extract(paths: list[Path], fmt: str = "mp3_320", **_kwargs) -> list[OpResult]:
        extracted_calls.append((list(paths), fmt))
        src = paths[0]
        ext = "m4a" if fmt == "original" else fmt.split("_")[0]
        out = src.with_name(f"{src.stem}_audio.{ext}")
        out.write_bytes(b"audio-bytes")
        return [OpResult(src, True, out)]

    monkeypatch.setattr(process, "extract_audio", fake_extract)
    events: list[dict] = []
    logs: list[str] = []

    result = downloader.download_track(
        "noaudio://fb",
        tmp_path,
        fmt="original",
        audio_only=True,
        progress=events.append,
        log_fn=logs.append,
    )
    assert result.ok, result.error
    assert result.source == "youtube"
    assert len(commands) == 2
    assert commands[0][commands[0].index("-f") + 1] == "bestaudio"
    assert commands[1][commands[1].index("-f") + 1] == "worst/worstvideo+worstaudio"
    assert "-x" not in commands[1]
    assert extracted_calls == [([tmp_path / "Title fb.mp4"], "original")]
    assert not (tmp_path / "Title fb.mp4").exists()
    assert result.path == tmp_path / "Title fb.m4a"
    assert result.path.is_file()
    assert any(e["phase"] == "postprocess" for e in events)
    assert any("найгіршій якості" in ln for ln in logs)


def test_youtube_non_format_error_does_not_fallback(tmp_path: Path, monkeypatch) -> None:
    commands: list[list[str | Path]] = []
    popen = downloader.binaries.popen

    def capture(args):
        commands.append(list(args))
        return popen(args)

    monkeypatch.setattr(downloader.binaries, "popen", capture)
    result = downloader.download_track("fail://yt", tmp_path, audio_only=True)
    assert not result.ok
    assert len(commands) == 1


def test_download_already_exists(tmp_path: Path) -> None:
    existing = tmp_path / "Title z.m4a"
    existing.write_bytes(b"old")
    res = downloader.download_track("exists://z", tmp_path)
    assert res.ok and res.path == existing


def test_download_failure(tmp_path: Path) -> None:
    logs: list[str] = []
    res = downloader.download_track("fail://z", tmp_path, log_fn=logs.append)
    assert not res.ok and "кодом 1" in res.error
    assert any("fake failure" in ln for ln in logs)


def test_download_cancel_removes_part(tmp_path: Path) -> None:
    cancel = threading.Event()
    seen = threading.Event()

    def progress(_p: dict) -> None:
        seen.set()

    def runner() -> None:
        global result
        result = downloader.download_track(
            "slow://c", tmp_path, progress=progress, is_cancelled=cancel.is_set
        )

    t = threading.Thread(target=runner)
    t.start()
    assert seen.wait(5)
    time.sleep(0.3)
    cancel.set()
    t.join(15)
    assert not t.is_alive()
    assert result.cancelled and not result.ok
    assert not list(tmp_path.glob("*.part"))
    assert not (tmp_path / "Title c.m4a").exists()


def test_unknown_format(tmp_path: Path) -> None:
    with pytest.raises(ValueError):
        downloader.download_track("track://a", tmp_path, fmt="wma")


# ---------------------------------------------------------------- archive


def test_archive_roundtrip(tmp_path: Path) -> None:
    with Archive(tmp_path / "a.sqlite3") as ar:
        assert not ar.has("soundcloud", "1")
        ar.add("soundcloud", "1", tmp_path / "x.mp3", "X")
        ar.add("soundcloud", "1", tmp_path / "x.mp3", "X")  # idempotent
        assert ar.has("soundcloud", "1")
        assert ar.count() == 1
        ar.remove("soundcloud", "1")
        assert not ar.has("soundcloud", "1")
