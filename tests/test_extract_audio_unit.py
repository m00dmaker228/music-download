from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.core import binaries, process


def test_extract_audio_accepts_original_and_rejects_unknown() -> None:
    assert process.extract_audio([], fmt="original") == []
    with pytest.raises(ValueError):
        process.extract_audio([], fmt="wma")


@pytest.mark.parametrize(
    ("codec", "expected_ext", "expected_args"),
    [
        ("aac", "m4a", ["-c:a", "copy"]),
        ("opus", "opus", ["-c:a", "copy"]),
        ("vorbis", "ogg", ["-c:a", "copy"]),
        ("mp3", "mp3", ["-c:a", "copy"]),
        ("flac", "flac", ["-c:a", "copy"]),
        ("pcm_s16le", "wav", ["-c:a", "copy"]),
        ("wmav2", "m4a", ["-c:a", "aac", "-b:a", "256k"]),
        (None, "m4a", ["-c:a", "aac", "-b:a", "256k"]),
    ],
)
def test_extract_target_and_codec_original(
    monkeypatch, tmp_path: Path, codec: str | None, expected_ext: str, expected_args: list[str]
) -> None:
    monkeypatch.setattr(process, "audio_codec_of", lambda _p: codec)
    ext, args = process._extract_target_and_codec(tmp_path / "clip.mp4", "original")
    assert ext == expected_ext
    assert args == expected_args


def test_extract_audio_original_invokes_ffmpeg_with_copy(monkeypatch, tmp_path: Path) -> None:
    video = tmp_path / "clip.mp4"
    video.write_bytes(b"fake-video")

    monkeypatch.setattr(binaries, "find", lambda name: Path(f"/fake/{name}"))

    def fake_run(args, timeout=60):
        return SimpleNamespace(
            returncode=0,
            stdout=json.dumps({"format": {"duration": "2.0"}, "streams": [{"codec_name": "aac"}]}),
        )

    monkeypatch.setattr(binaries, "run", fake_run)

    captured: list[list[str]] = []

    def fake_popen(args):
        cmd = [str(a) for a in args]
        captured.append(cmd)
        Path(cmd[-1]).write_bytes(b"fake-m4a")
        return SimpleNamespace()

    monkeypatch.setattr(binaries, "popen", fake_popen)
    monkeypatch.setattr(binaries, "stream_lines", lambda proc, on_line, is_cancelled: 0)

    results = process.extract_audio([video], fmt="original")
    assert len(results) == 1
    assert results[0].ok, results[0].error
    assert results[0].output_path == tmp_path / "clip_audio.m4a"
    assert results[0].output_path.read_bytes() == b"fake-m4a"
    assert "-map" in captured[0] and "0:a:0" in captured[0]
    assert "-vn" in captured[0]
    assert "-c:a" in captured[0] and "copy" in captured[0]


def test_output_policy_custom_output_dir(monkeypatch, tmp_path: Path) -> None:
    src_dir = tmp_path / "src"
    out_dir = tmp_path / "out" / "nested"
    src_dir.mkdir()
    video = src_dir / "clip.mp4"
    video.write_bytes(b"fake-video")

    monkeypatch.setattr(binaries, "find", lambda name: Path(f"/fake/{name}"))
    monkeypatch.setattr(
        binaries,
        "run",
        lambda args, timeout=60: SimpleNamespace(
            returncode=0,
            stdout=json.dumps({"format": {"duration": "2.0"}, "streams": [{"codec_name": "aac"}]}),
        ),
    )

    def fake_popen(args):
        cmd = [str(a) for a in args]
        Path(cmd[-1]).write_bytes(b"fake-m4a")
        return SimpleNamespace()

    monkeypatch.setattr(binaries, "popen", fake_popen)
    monkeypatch.setattr(binaries, "stream_lines", lambda proc, on_line, is_cancelled: 0)

    policy = process.OutputPolicy(output_dir=out_dir)
    results = process.extract_audio([video], fmt="original", policy=policy)
    assert len(results) == 1
    assert results[0].ok, results[0].error
    assert results[0].output_path == out_dir / "clip_audio.m4a"
    assert results[0].output_path.is_file()

