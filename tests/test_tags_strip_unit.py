from __future__ import annotations

import wave
from pathlib import Path

from mutagen.id3 import TALB, TIT2, TPE1, TXXX
from mutagen.wave import WAVE

from app.core import tags


def test_strip_preserves_artist_and_uses_filename_title(tmp_path: Path, monkeypatch) -> None:
    path = tmp_path / "PH_Track Name.wav"
    with wave.open(str(path), "wb") as audio:
        audio.setnchannels(1)
        audio.setsampwidth(2)
        audio.setframerate(8000)
        audio.writeframes(b"\0\0" * 8000)

    audio = WAVE(path)
    audio.add_tags()
    audio.tags.add(TIT2(encoding=3, text=["Old title"]))
    audio.tags.add(TPE1(encoding=3, text=["Existing artist"]))
    audio.tags.add(TALB(encoding=3, text=["Old album"]))
    audio.tags.add(TXXX(encoding=3, desc="custom", text=["Remove me"]))
    audio.save()
    monkeypatch.setattr(tags.binaries, "find", lambda _name: None)

    (result,) = tags.strip_metadata([path])

    assert result.ok, result.error
    clean = WAVE(path)
    assert tags.basic_tags(path).title == "PH_Track Name"
    assert tags.basic_tags(path).artist == "Existing artist"
    assert tags.basic_tags(path).album == ""
    assert set(clean.tags.keys()) == {"TIT2", "TPE1"}
