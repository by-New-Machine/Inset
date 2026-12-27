"""Structured repairable errors for Intelligent UI validation and rendering."""

from __future__ import annotations

import json


class IuiError(Exception):
    """Machine-readable validation or parse error (CLI exit 2)."""

    def __init__(self, code: str, path: str, message: str, hint: str = "") -> None:
        super().__init__(message)
        self.code = code
        self.path = path
        self.message = message
        self.hint = hint

    def to_json(self) -> str:
        payload = {
            "error": {
                "code": self.code,
                "path": self.path,
                "message": self.message,
                "hint": self.hint,
            }
        }
        return json.dumps(payload, ensure_ascii=False)
