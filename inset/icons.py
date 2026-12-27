"""Built-in crisp 12x12 pixel icon bitmaps and rectangular bitmap validator."""

from __future__ import annotations

from typing import Any

from .errors import IuiError

MAX_ICON_DIM = 16
VALID_BITMAP_CHARS = frozenset(".#a")

BUILTIN_ICONS: dict[str, list[str]] = {
    "spec": [
        "..######....",
        "..#....##...",
        "..#....#.#..",
        "..#....###..",
        "..#......#..",
        "..#.aaaa.#..",
        "..#......#..",
        "..#.aa...#..",
        "..#......#..",
        "..#.aaa..#..",
        "..#......#..",
        "..########..",
    ],
    "guard": [
        "....####....",
        "..##....##..",
        ".#........#.",
        ".#......a.#.",
        ".#.....a..#.",
        ".#..a.a...#.",
        ".#...a....#.",
        "..#......#..",
        "...#....#...",
        "....#..#....",
        ".....##.....",
        "............",
    ],
    "pixel": [
        "............",
        ".##..##..aa.",
        ".##..##..aa.",
        "............",
        ".##..aa..##.",
        ".##..aa..##.",
        "............",
        ".aa..##..##.",
        ".aa..##..##.",
        "............",
        "............",
        "............",
    ],
    "t3": [
        "............",
        ".##########.",
        ".#........#.",
        ".##########.",
        ".#........#.",
        ".#.a......#.",
        ".#..a.....#.",
        ".#.a..aaa.#.",
        ".#........#.",
        ".#........#.",
        ".##########.",
        "............",
    ],
    "db": [
        "...######...",
        ".##......##.",
        ".#..aaaa..#.",
        ".##......##.",
        ".#........#.",
        ".#........#.",
        ".##......##.",
        ".#........#.",
        ".#..aaaa..#.",
        ".##......##.",
        "...######...",
        "............",
    ],
    "cache": [
        "............",
        "..########..",
        ".#........#.",
        ".#.aa..aa.#.",
        ".#.aa..aa.#.",
        ".#........#.",
        ".#.aa..##.#.",
        ".#.aa..##.#.",
        ".#........#.",
        "..########..",
        "............",
        "............",
    ],
    "server": [
        ".##########.",
        ".#.aa....#.#",
        ".##########.",
        "............",
        ".##########.",
        ".#.aa....#.#",
        ".##########.",
        "............",
        ".##########.",
        ".#.##....#.#",
        ".##########.",
        "............",
    ],
    "lock": [
        "....####....",
        "...#....#...",
        "...#....#...",
        "..########..",
        "..#......#..",
        "..#..aa..#..",
        "..#..aa..#..",
        "..#......#..",
        "..#......#..",
        "..########..",
        "............",
        "............",
    ],
    "bolt": [
        "......###...",
        ".....##.....",
        "....##......",
        "...###......",
        "..aaaaaaaa..",
        "......aaa...",
        ".....aaa....",
        "....aa......",
        "...aa.......",
        "..aa........",
        "............",
        "............",
    ],
    "graph": [
        ".#..........",
        ".#........a.",
        ".#.......a..",
        ".#.....aa...",
        ".#....a.....",
        ".#..aa......",
        ".#.a........",
        ".#..........",
        ".##########.",
        "............",
        "............",
        "............",
    ],
    "file": [
        "..######....",
        "..#....##...",
        "..#....#.#..",
        "..#....###..",
        "..#......#..",
        "..#.####.#..",
        "..#......#..",
        "..#.aaaa.#..",
        "..#......#..",
        "..#.####.#..",
        "..########..",
        "............",
    ],
    "check": [
        "............",
        "..........a.",
        ".........aa.",
        "........aa..",
        ".......aa...",
        ".a....aa....",
        ".aa..aa.....",
        "..aaaa......",
        "...aa.......",
        "............",
        "............",
        "............",
    ],
}


def validate_bitmap(bitmap: Any, path: str) -> list[str]:
    if not isinstance(bitmap, list) or not (1 <= len(bitmap) <= MAX_ICON_DIM):
        raise IuiError(
            "INVALID_BITMAP",
            path,
            f"Bitmap must be a list of 1..{MAX_ICON_DIM} rows",
            "Provide 1..16 equal-length strings using only '.', '#', 'a'.",
        )
    width: int | None = None
    out: list[str] = []
    for idx, row in enumerate(bitmap):
        if not isinstance(row, str) or not (1 <= len(row) <= MAX_ICON_DIM):
            raise IuiError(
                "INVALID_BITMAP",
                f"{path}[{idx}]",
                f"Bitmap row must be a string of length 1..{MAX_ICON_DIM}",
                "Keep icon dimensions within 16x16.",
            )
        if width is None:
            width = len(row)
        elif len(row) != width:
            raise IuiError(
                "INVALID_BITMAP",
                f"{path}[{idx}]",
                "Bitmap rows must have identical length",
                f"Expected row length {width}, got {len(row)}.",
            )
        if any(ch not in VALID_BITMAP_CHARS for ch in row):
            raise IuiError(
                "INVALID_BITMAP",
                f"{path}[{idx}]",
                "Bitmap contains disallowed character",
                "Use only '.' (empty), '#' (ink), and 'a' (accent).",
            )
        out.append(row)
    return out


def resolve_icon_bitmap(icon: Any, bitmap: Any, path: str) -> list[str]:
    if bitmap is not None:
        return validate_bitmap(bitmap, f"{path}.bitmap")
    if isinstance(icon, str) and icon in BUILTIN_ICONS:
        return BUILTIN_ICONS[icon]
    allowed = ", ".join(sorted(BUILTIN_ICONS))
    raise IuiError(
        "INVALID_PROP",
        f"{path}.icon",
        f"Unknown icon: {icon!r}",
        f"Use a built-in icon ({allowed}) or provide a valid 'bitmap'.",
    )
