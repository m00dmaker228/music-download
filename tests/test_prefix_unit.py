from pathlib import Path

import pytest

from app.core import process


def test_rename_prefix_all_files(tmp_path: Path) -> None:
    first = tmp_path / "Track 1.mp3"
    second = tmp_path / "Track 2.flac"
    first.write_bytes(b"one")
    second.write_bytes(b"two")

    results = process.rename_prefix([first, second], prefix="PH_")

    assert all(result.ok for result in results)
    assert (tmp_path / "PH_Track 1.mp3").read_bytes() == b"one"
    assert (tmp_path / "PH_Track 2.flac").read_bytes() == b"two"


def test_rename_prefix_skips_existing(tmp_path: Path) -> None:
    src = tmp_path / "PH_Track.mp3"
    src.write_bytes(b"x")

    results = process.rename_prefix([src], prefix="PH_")

    assert results[0].ok
    assert results[0].output_path == src
    assert src.read_bytes() == b"x"


def test_rename_prefix_rejects_empty() -> None:
    with pytest.raises(ValueError):
        process.rename_prefix([], prefix="")
