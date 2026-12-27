"""Inset renders a JSON specification as an interactive, offline HTML document."""

from __future__ import annotations

from typing import Any

from .catalog import CATALOG, format_catalog, format_catalog_json
from .errors import IuiError
from .io_safe import parse_json_strict, read_input_bytes, write_output_atomic
from .plural import format_count, plural_form
from .templates import expand_template, format_templates_text
from .v1 import render_v1
from .v2_render import render_v2
from .validate import validate_spec as _validate_expanded


def validate_spec(spec: Any) -> dict[str, Any]:
    """Validate a compact template or a complete document and return its expanded form."""
    if isinstance(spec, dict) and "template" in spec and "version" not in spec:
        spec = expand_template(spec)
    return _validate_expanded(spec)


def build_html(spec: dict[str, Any], mode: str = "standalone") -> str:
    """Turn a compact template or a complete document into a self-contained HTML string."""
    if mode not in ("standalone", "embed", "t3"):
        raise ValueError("mode must be 'standalone' or 'embed' (alias 't3')")
    validated = validate_spec(spec)
    if validated["version"] == 1:
        return render_v1(validated)
    return render_v2(validated, mode=mode)


__all__ = [
    "CATALOG",
    "IuiError",
    "build_html",
    "expand_template",
    "format_catalog",
    "format_catalog_json",
    "format_count",
    "format_templates_text",
    "parse_json_strict",
    "plural_form",
    "read_input_bytes",
    "validate_spec",
    "write_output_atomic",
]
