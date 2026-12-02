"""Helpers for verifying and re-reading a rewards task list."""
from __future__ import annotations

import re
from collections.abc import Callable, Iterable
from typing import TypeVar

from droidfleet import ocr

Page = TypeVar("Page")
Fingerprint = dict[str, float]


def fingerprint(lines: Iterable[tuple[str, float, float]]) -> Fingerprint:
    rows = {}
    for text, x, y in lines:
        if not (0.04 <= x <= 0.65 and 0.16 <= y <= 0.86):
            continue
        label = "".join(re.findall(r"[\u4e00-\u9fff]", text))
        if len(label) >= 4:
            rows[label] = y
    return rows


def same_position(before: Fingerprint, after: Fingerprint) -> bool:
    aligned = sum(abs(before[text] - after[text]) <= 0.012 for text in before.keys() & after.keys())
    return aligned >= 2 and aligned >= min(len(before), len(after)) * 0.65


def rewind(initial: Page, *, read: Callable[[], Page], scroll_up: Callable[[Page], None],
           is_list: Callable[[Page], bool], at_top: Callable[[Page], bool],
           position: Callable[[Page], Fingerprint], max_swipes: int = 12) -> Page | None:
    """Rewind the list and require a top marker after a swipe no longer moves it."""
    current = initial
    previous: Fingerprint = {}
    stationary = 0
    for attempt in range(max_swipes + 1):
        if not is_list(current):
            current = read()
            if not is_list(current):
                return None
        visible = position(current)
        stationary = stationary + 1 if same_position(previous, visible) else 0
        if attempt and stationary and at_top(current):
            return current
        if stationary >= 2:
            return None
        if attempt < max_swipes:
            previous = visible
            scroll_up(current)
            current = read()
    return None


def focused_ocr(screen: ocr.Screen) -> ocr.Screen | None:
    """Read titles and buttons separately, preserving their original screen coordinates."""
    if not screen.png or screen.width >= screen.height:
        return None
    columns = ((0.025, 0.68), (0.64, 0.98))
    top, bottom = 0.12, 0.88
    middle = 0.66
    groups = []
    for index, (left, right) in enumerate(columns):
        bounds = (round(left * screen.width), round(top * screen.height),
                  round(right * screen.width), round(bottom * screen.height))
        groups.append([line for line in ocr.read_crop(screen, bounds) if (line.x >= middle) == bool(index)])
    if not any(groups):
        return None
    lines = [line for line in screen.lines
             if not top <= line.y <= bottom or not groups[int(line.x >= middle)]]
    lines.extend(line for group in groups for line in group)
    return ocr.Screen(screen.png, screen.width, screen.height, lines)
