"""Exact audio-file duplicate detection using size and SHA-256."""

from __future__ import annotations

import hashlib
import logging
import os
from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from . import library

log = logging.getLogger(__name__)

ProgressFn = Callable[[int, int, Path], None]
CancelFn = Callable[[], bool]
_CHUNK_SIZE = 1024 * 1024


@dataclass(slots=True)
class DuplicateGroup:
    size_bytes: int
    sha256: str
    paths: list[Path] = field(default_factory=list)


@dataclass(slots=True)
class DuplicateScanResult:
    groups: list[DuplicateGroup]
    errors: list[str]
    cancelled: bool = False


def _digest(path: Path, is_cancelled: CancelFn) -> str | None:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        while chunk := stream.read(_CHUNK_SIZE):
            if is_cancelled():
                return None
            digest.update(chunk)
    return digest.hexdigest()


def find_exact_duplicates(
    folders: list[Path],
    progress: ProgressFn | None = None,
    is_cancelled: CancelFn | None = None,
) -> DuplicateScanResult:
    """Find byte-identical audio files in folders and their subfolders."""
    cancelled = is_cancelled or (lambda: False)
    errors: list[str] = []
    files: dict[str, Path] = {}
    for folder in folders:
        if cancelled():
            return DuplicateScanResult([], errors, cancelled=True)
        if not folder.is_dir():
            errors.append(f"{folder}: папку не знайдено")
            continue
        try:
            found = library.list_audio_files(folder, recursive=True)
        except OSError as exc:
            errors.append(f"{folder}: {exc}")
            log.warning("Cannot scan duplicate folder %s: %s", folder, exc)
            continue
        for path in found:
            files.setdefault(os.path.normcase(str(path.resolve())), path)

    size_groups: dict[int, list[Path]] = defaultdict(list)
    for path in files.values():
        try:
            size_groups[path.stat().st_size].append(path)
        except OSError as exc:
            errors.append(f"{path}: {exc}")
            log.warning("Cannot stat duplicate candidate %s: %s", path, exc)

    candidates = [
        path
        for same_size in size_groups.values()
        if len(same_size) > 1
        for path in same_size
    ]
    hashes: dict[tuple[int, str], list[Path]] = defaultdict(list)
    total = len(candidates)
    for index, path in enumerate(candidates, 1):
        if cancelled():
            return DuplicateScanResult([], errors, cancelled=True)
        try:
            before = path.stat()
            digest = _digest(path, cancelled)
            if digest is None:
                return DuplicateScanResult([], errors, cancelled=True)
            after = path.stat()
            if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
                errors.append(f"{path}: файл змінився під час сканування")
            else:
                hashes[(after.st_size, digest)].append(path)
        except OSError as exc:
            errors.append(f"{path}: {exc}")
            log.warning("Cannot hash duplicate candidate %s: %s", path, exc)
        if progress:
            progress(index, total, path)

    groups = [
        DuplicateGroup(size, digest, sorted(members, key=lambda p: str(p).casefold()))
        for (size, digest), members in hashes.items()
        if len(members) > 1
    ]
    groups.sort(key=lambda group: (-group.size_bytes, str(group.paths[0]).casefold()))
    return DuplicateScanResult(groups, errors)
