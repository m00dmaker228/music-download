"""M3U8 playlists that reference existing audio files without copying them."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from . import paths


@dataclass(slots=True)
class PlaylistReadResult:
    tracks: list[Path]
    missing: list[Path]


def playlist_dir() -> Path:
    return paths.config_dir() / "playlists"


def list_playlists() -> list[Path]:
    directory = playlist_dir()
    if not directory.is_dir():
        return []
    return sorted(directory.glob("*.m3u8"), key=lambda path: path.name.casefold())


def write_m3u8(path: Path, tracks: list[Path]) -> None:
    """Atomically save an M3U8 playlist containing absolute references to tracks."""
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = ["#EXTM3U"]
    for track in tracks:
        lines.extend((f"#EXTINF:-1,{track.stem}", track.resolve().as_posix()))
    temporary = path.with_name(path.name + ".tmp")
    try:
        temporary.write_text("\n".join(lines) + "\n", encoding="utf-8")
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def read_m3u8(path: Path) -> PlaylistReadResult:
    """Read playlist paths, resolving relative entries beside the playlist file."""
    tracks: list[Path] = []
    missing: list[Path] = []
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        entry = line.strip()
        if not entry or entry.startswith("#"):
            continue
        track = Path(entry)
        if not track.is_absolute():
            track = path.parent / track
        if track.is_file():
            tracks.append(track.resolve())
        else:
            missing.append(track)
    return PlaylistReadResult(tracks, missing)
