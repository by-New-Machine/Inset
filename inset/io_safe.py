"""Bounded JSON parsing, safe HTML/JS escaping, and atomic symlink-safe output."""

from __future__ import annotations

import html
import json
import math
import os
import stat
import sys
import tempfile
from pathlib import Path
from typing import Any

from .errors import IuiError

MAX_INPUT_BYTES = 512 * 1024
MAX_JSON_DEPTH = 32


def esc(val: Any) -> str:
    return html.escape(str(val), quote=True)


def safe_json(data: Any) -> str:
    raw = json.dumps(data, ensure_ascii=False, allow_nan=False)
    return (
        raw.replace("&", "\\u0026")
        .replace("<", "\\u003c")
        .replace(">", "\\u003e")
        .replace("\u2028", "\\u2028")
        .replace("\u2029", "\\u2029")
    )


def read_input_bytes(input_path: str | None) -> bytes:
    if input_path is None:
        data = sys.stdin.buffer.read(MAX_INPUT_BYTES + 1)
    else:
        fd = os.open(input_path, os.O_RDONLY | getattr(os, "O_NONBLOCK", 0))
        try:
            st = os.fstat(fd)
            if not stat.S_ISREG(st.st_mode):
                raise OSError(f"input is not a regular file: {input_path}")
            with os.fdopen(fd, "rb") as fh:
                fd = -1
                data = fh.read(MAX_INPUT_BYTES + 1)
        finally:
            if fd >= 0:
                os.close(fd)
    return _limit_size(data)


def _limit_size(data: bytes) -> bytes:
    if len(data) > MAX_INPUT_BYTES:
        raise IuiError(
            "LIMIT_EXCEEDED",
            "$",
            f"JSON input exceeds {MAX_INPUT_BYTES} byte limit",
            "Keep specs compact and under 512 KiB.",
        )
    return data


def _check_json_depth(text: str) -> None:
    depth = 0
    in_str = False
    escaped = False
    for ch in text:
        if in_str:
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == '"':
                in_str = False
            continue
        if ch == '"':
            in_str = True
        elif ch in "{[":
            depth += 1
            if depth > MAX_JSON_DEPTH:
                raise IuiError(
                    "LIMIT_EXCEEDED",
                    "$",
                    f"JSON nesting exceeds {MAX_JSON_DEPTH} levels",
                    "Flatten deeply nested objects or arrays.",
                )
        elif ch in "}]":
            depth = max(0, depth - 1)


def _reject_constant(token: str) -> Any:
    raise IuiError(
        "INVALID_JSON",
        "$",
        f"Non-finite JSON constant not allowed: {token}",
        "Use finite numeric literals only.",
    )


def _has_lone_surrogate(text: str) -> bool:
    return any(0xD800 <= ord(ch) <= 0xDFFF for ch in text)


def _reject_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for k, v in pairs:
        if _has_lone_surrogate(k):
            raise IuiError("INVALID_JSON", "$", "Lone UTF-16 surrogate in JSON key", "Use valid UTF-8 keys.")
        if k in out:
            raise IuiError(
                "INVALID_JSON",
                f"$.{k}",
                f"Duplicate JSON object key: {k!r}",
                "Remove duplicate keys from JSON objects.",
            )
        out[k] = v
    return out


def _check_finite_number(obj: float, path: str) -> None:
    try:
        fv = float(obj)
    except OverflowError as exc:
        raise IuiError("INVALID_JSON", path, "Integer exceeds IEEE-754 double range", "Use numbers within ±1e308.") from exc
    if not math.isfinite(fv):
        raise IuiError("INVALID_JSON", path, "Non-finite number not allowed", "Use finite numbers.")


def _check_values_strict(obj: Any, path: str = "$") -> None:
    if isinstance(obj, str):
        if _has_lone_surrogate(obj):
            raise IuiError("INVALID_JSON", path, "Lone UTF-16 surrogate code point is not allowed", "Use valid Unicode characters.")
        return
    if isinstance(obj, (int, float)) and not isinstance(obj, bool):
        _check_finite_number(obj, path)
        return
    if isinstance(obj, dict):
        for k, v in obj.items():
            if _has_lone_surrogate(k):
                raise IuiError("INVALID_JSON", path, "Lone surrogate in key", "Use valid UTF-8 keys.")
            _check_values_strict(v, f"{path}.{k}")
    elif isinstance(obj, list):
        for idx, item in enumerate(obj):
            _check_values_strict(item, f"{path}[{idx}]")


def parse_json_strict(raw_bytes: bytes) -> Any:
    try:
        text = _limit_size(raw_bytes).decode("utf-8", errors="strict")
    except UnicodeDecodeError as exc:
        raise IuiError("INVALID_JSON", "$", f"Invalid UTF-8 input: {exc}", "Encode spec as UTF-8.") from exc

    _check_json_depth(text)
    try:
        parsed = json.loads(
            text,
            parse_constant=_reject_constant,
            object_pairs_hook=_reject_duplicate_keys,
        )
    except IuiError:
        raise
    except (json.JSONDecodeError, RecursionError, ValueError) as exc:
        raise IuiError("INVALID_JSON", "$", f"Malformed JSON: {exc}", "Fix JSON syntax.") from exc

    _check_values_strict(parsed)
    return parsed


def _check_target_leaf(target: Path) -> None:
    try:
        st = os.lstat(target)
    except FileNotFoundError:
        return
    if stat.S_ISLNK(st.st_mode):
        raise OSError(f"refusing to write through symlink: {target}")
    if not stat.S_ISREG(st.st_mode):
        raise OSError(f"refusing to overwrite non-regular path: {target}")


def write_output_atomic(doc: str, out_arg: str | None) -> Path:
    if out_arg is None:
        fd, name = tempfile.mkstemp(prefix="inset-", suffix=".html")
        out_path = Path(name).resolve()
        try:
            os.chmod(fd, 0o600)
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                fh.write(doc)
        except Exception:
            out_path.unlink(missing_ok=True)
            raise
        return out_path

    raw_base = os.path.basename(out_arg)
    if not raw_base or raw_base in (".", "..") or out_arg.endswith(("/", os.sep, "/.", "/..")):
        raise OSError(f"invalid output file path: {out_arg}")

    parent = Path(os.path.dirname(out_arg) or ".").resolve()
    parent.mkdir(parents=True, exist_ok=True)
    target = parent / raw_base
    _check_target_leaf(target)

    tmp_path: Path | None = None
    try:
        fd, tmp_name = tempfile.mkstemp(prefix=".inset-tmp-", suffix=".html", dir=str(parent))
        tmp_path = Path(tmp_name)
        os.chmod(fd, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(doc)
        _check_target_leaf(target)
        os.replace(tmp_path, target)
        tmp_path = None
    finally:
        if tmp_path is not None:
            tmp_path.unlink(missing_ok=True)
    return target
