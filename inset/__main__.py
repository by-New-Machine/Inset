"""Render a JSON specification or a compact template as offline HTML."""

from __future__ import annotations

import argparse
import sys

from . import (
    IuiError,
    build_html,
    expand_template,
    format_catalog,
    format_catalog_json,
    format_templates_text,
    parse_json_strict,
    read_input_bytes,
    validate_spec,
    write_output_atomic,
)


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="inset",
        description="Turn a JSON specification or a compact template into an offline HTML page."
    )
    parser.add_argument("--input", "-i", help="Path to JSON spec (defaults to stdin)")
    parser.add_argument("--out", "-o", help="Output HTML path (defaults to temp file)")
    parser.add_argument("--catalog", action="store_true", help="Print compact v2 component catalog summary and exit")
    parser.add_argument("--catalog-json", action="store_true", help="Print machine-readable JSON catalog and templates and exit")
    parser.add_argument("--list-templates", action="store_true", help="Print available layout templates and exit")
    parser.add_argument("--template", help="Expand compact data JSON using a template from --list-templates")
    parser.add_argument("--validate-only", action="store_true", help="Check the document and its formulas without writing HTML")
    parser.add_argument("--mode", choices=("standalone", "embed", "t3"), default="standalone",
                        help="Standalone page (default) or embedded view (embed, alias t3)")
    return parser


def main() -> int:
    args = _build_parser().parse_args()
    if args.catalog:
        sys.stdout.write(format_catalog())
        return 0
    if args.catalog_json:
        sys.stdout.write(format_catalog_json())
        return 0
    if args.list_templates:
        sys.stdout.write(format_templates_text())
        return 0

    try:
        raw_bytes = read_input_bytes(args.input)
        spec = parse_json_strict(raw_bytes)
        if args.template is not None:
            spec = expand_template(spec, args.template)
        if args.validate_only:
            validate_spec(spec)
            return 0
        doc = build_html(spec, mode=args.mode)
        out_path = write_output_atomic(doc, args.out)
    except IuiError as exc:
        sys.stderr.write(exc.to_json() + "\n")
        return 2
    except OSError as exc:
        sys.stderr.write(f"inset: {exc}\n")
        return 1

    print(str(out_path))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
