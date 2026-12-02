"""Inspect and prune task logs without traversing directory links."""
from __future__ import annotations

import os
import stat
import time
from dataclasses import dataclass
from pathlib import Path

RETENTION_DAYS = 7


@dataclass(frozen=True)
class LogStorage:
    size: int
    removed: int
    reclaimed: int
    errors: int


def _is_link(info: os.stat_result) -> bool:
    return bool(stat.S_ISLNK(info.st_mode) or
                getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT)


def inspect_logs(directory: Path, *, prune: bool = False, protected: tuple[Path, ...] = ()) -> LogStorage:
    """Count file bytes and optionally remove expired logs and run screenshots."""
    try:
        info = directory.lstat()
    except FileNotFoundError:
        return LogStorage(0, 0, 0, 0)
    if _is_link(info) or not stat.S_ISDIR(info.st_mode):
        raise ValueError("日志目录必须是普通目录")
    root = directory.resolve(strict=True)
    if prune and root == Path(root.anchor):
        raise ValueError("不能清理磁盘根目录")
    cutoff = time.time() - RETENTION_DAYS * 24 * 60 * 60
    size = removed = reclaimed = errors = 0
    empty_screens = []

    def inaccessible(_error: OSError) -> None:
        nonlocal errors
        errors += 1

    for folder, dirs, files in os.walk(root, topdown=True, onerror=inaccessible, followlinks=False):
        here = Path(folder)
        for name in dirs[:]:
            try:
                if _is_link((here / name).lstat()):
                    dirs.remove(name)
            except FileNotFoundError:
                dirs.remove(name)
            except OSError as error:
                dirs.remove(name)
                inaccessible(error)
        screens = any(part.endswith("-screens") for part in here.relative_to(root).parts)
        if prune and screens:
            empty_screens.append(here)
        for name in files:
            path = here / name
            file_size = 0
            try:
                file = path.lstat()
                if _is_link(file) or not stat.S_ISREG(file.st_mode):
                    continue
                file_size = file.st_size
                suffix = path.suffix.lower()
                log = suffix in {".log", ".jsonl"} or name == "gui-selftest.txt"
                screenshot = screens and suffix in {".png", ".jpg", ".jpeg", ".webp"}
                if prune and file.st_mtime < cutoff and (log or screenshot):
                    target = path.resolve(strict=True)
                    if not target.is_relative_to(root):
                        raise ValueError("日志路径超出目录范围")
                    if target in protected:
                        size += file_size
                        continue
                    path.unlink()
                    removed += 1
                    reclaimed += file_size
                else:
                    size += file_size
            except FileNotFoundError:
                continue
            except OSError as error:
                size += file_size
                inaccessible(error)
    for folder in reversed(empty_screens):
        try:
            if folder.resolve(strict=True).is_relative_to(root) and not _is_link(folder.lstat()):
                folder.rmdir()
        except OSError:
            pass
    return LogStorage(size, removed, reclaimed, errors)
