from pathlib import Path

from app.core import playlists


def test_m3u8_roundtrip_references_files_without_copying(tmp_path: Path) -> None:
    first = tmp_path / "folder one" / "track 1.mp3"
    second = tmp_path / "folder two" / "трек.flac"
    first.parent.mkdir()
    second.parent.mkdir()
    first.write_bytes(b"one")
    second.write_bytes(b"two")
    playlist = tmp_path / "lists" / "mix.m3u8"

    playlists.write_m3u8(playlist, [first, second])
    loaded = playlists.read_m3u8(playlist)

    assert loaded.tracks == [first.resolve(), second.resolve()]
    assert loaded.missing == []
    assert first.read_bytes() == b"one" and second.read_bytes() == b"two"
    assert "track 1.mp3" in playlist.read_text(encoding="utf-8")


def test_m3u8_resolves_relative_and_reports_missing(tmp_path: Path) -> None:
    playlist = tmp_path / "mix.m3u8"
    track = tmp_path / "relative.mp3"
    track.write_bytes(b"audio")
    playlist.write_text(
        "#EXTM3U\n#EXTINF:-1,relative\nrelative.mp3\nmissing.mp3\n",
        encoding="utf-8",
    )

    result = playlists.read_m3u8(playlist)

    assert result.tracks == [track.resolve()]
    assert result.missing == [tmp_path / "missing.mp3"]
