from pathlib import Path

from app.core import duplicates


def test_find_exact_duplicates_uses_contents_and_deduplicates_roots(
    tmp_path: Path,
) -> None:
    first = tmp_path / "one" / "song.mp3"
    second = tmp_path / "two" / "renamed.flac"
    different = tmp_path / "two" / "other.ogg"
    first.parent.mkdir()
    second.parent.mkdir()
    first.write_bytes(b"same audio bytes")
    second.write_bytes(b"same audio bytes")
    different.write_bytes(b"other audio data")

    result = duplicates.find_exact_duplicates([first.parent, second.parent])

    assert len(result.groups) == 1
    assert set(result.groups[0].paths) == {first, second}
    assert result.groups[0].sha256
    assert result.errors == []
    assert not result.cancelled


def test_find_exact_duplicates_reports_missing_folder(tmp_path: Path) -> None:
    result = duplicates.find_exact_duplicates([tmp_path / "missing"])

    assert result.groups == []
    assert len(result.errors) == 1
    assert "папку не знайдено" in result.errors[0]


def test_find_exact_duplicates_can_cancel_before_scanning(tmp_path: Path) -> None:
    folder = tmp_path / "music"
    folder.mkdir()

    result = duplicates.find_exact_duplicates([folder], is_cancelled=lambda: True)

    assert result.cancelled
    assert result.groups == []
