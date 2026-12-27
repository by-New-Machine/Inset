"""Specs that pass validation must be safe to display and update in the browser."""

from __future__ import annotations

import json
import subprocess
import sys
import unittest
from pathlib import Path

from inset import IuiError, build_html, validate_spec


def spec_for(kind, props, **fields):
    element = {"type": kind, "props": props, **fields}
    return {"version": 2, "root": "a", "elements": {"a": element}}


class ValidationTests(unittest.TestCase):
    def assert_invalid(self, spec, path, code="INVALID_PROP"):
        with self.assertRaises(IuiError) as err:
            validate_spec(spec)
        self.assertEqual((err.exception.path, err.exception.code), (path, code))

    def test_root_fields_match_catalog(self):
        for key, value in (("titel", "test"), ("title", True), ("title", {}), ("title", None)):
            with self.subTest(key=key):
                self.assert_invalid({**spec_for("Text", {}), key: value}, "$." + key, "INVALID_SPEC")

    def test_invalid_display_values_point_to_the_exact_field(self):
        cases = [
            ("Table", {"columns": ["C"], "rows": [[{"text": "Hi"}]]}, "rows[0][0]"),
            ("Table", {"columns": ["C"], "rows": [{"cells": [[1]]}]}, "rows[0].cells[0]"),
            ("Table", {"columns": ["C"], "rows": [[{"formula": "1", "unit": {}}]]}, "rows[0][0].unit"),
            ("Table", {"columns": [{}]}, "columns[0]"),
            ("Table", {"columns": ["C"], "total": [{}]}, "total[0]"),
            ("Metric", {"value": {"price": 12}}, "value"),
            ("Text", {"text": {}}, "text"),
            ("Text", {"bind": "x", "stateMap": {"a": {}}}, "stateMap.a"),
            ("Matrix", {"rows": [{"text": {}}]}, "rows[0].text"),
            ("SegmentedControl", {"bind": "x", "options": [{"value": "a", "label": {}}]}, "options[0].label"),
            ("PixelNodes", {"bind": "x", "nodes": [{"id": "a", "tag": []}]}, "nodes[0].tag"),
            ("PresetBar", {"presets": [{"id": "x", "values": {}, "label": {}}]}, "presets[0].label"),
            ("PixelGrid", {"cols": 1, "rows": 1, "mode": "bitmap", "cells": [[{}]]}, "cells[0][0]"),
            ("Diff", {"before": {"lines": [{}]}, "after": {}}, "before.lines[0]"),
            ("Blueprint", {"steps": [{"bars": [1, {}]}]}, "steps[0].bars[1]"),
            ("Blueprint", {"steps": [], "formulas": [{}]}, "formulas[0]"),
        ]
        for kind, props, path in cases:
            with self.subTest(kind=kind, path=path):
                self.assert_invalid(spec_for(kind, props), "$.elements.a.props." + path)
        tabs = spec_for("Tabs", {"tabs": [{"id": "a", "label": {}, "child": "b"}]})
        tabs["elements"]["b"] = {"type": "Text"}
        self.assert_invalid(tabs, "$.elements.a.props.tabs[0].label")
        click = {"action": "copyText", "text": {}}
        self.assert_invalid(spec_for("Badge", {}, on={"click": click}), "$.elements.a.on.click.text")

    def test_all_scalar_bindings_check_initial_and_future_values(self):
        doc = spec_for("Text", {"bind": "x"})
        self.assert_invalid({**doc, "state": {"x": {"name": 1}}}, "$.state.x")
        for action in [
            {"action": "setState", "bind": "x", "value": {}},
            {"action": "setState", "path": "/x/child", "value": 1},
            {"action": "applyPreset", "values": {"x": []}},
        ]:
            with self.subTest(action=action), self.assertRaises(IuiError):
                validate_spec(spec_for("Text", {"bind": "x"}, on={"click": action}))
        validate_spec({**doc, "state": {"other": [{"a": 1}], "x": "hello"}})

    def test_comparisons_reject_objects_but_truthiness_supports_them(self):
        spec = spec_for("Text", {}, visible={"path": "/item/count", "gte": 2})
        self.assert_invalid({**spec, "state": {"item": {"count": {}}}}, "$.elements.a.visible.path")
        spec["elements"]["a"]["visible"]["gte"] = {}
        self.assert_invalid(spec, "$.elements.a.visible.gte")
        validate_spec({**spec_for("Text", {}, visible={"path": "/item", "truthy": True}), "state": {"item": {}}})

    def test_array_indices_are_ascii_and_bounded_but_object_keys_are_unicode(self):
        for key in ("²", "٠", "０", "01", "9" * 5000):
            with self.subTest(key=key[:10]):
                click = {"action": "setState", "path": "/arr/" + key, "value": 7}
                doc = spec_for("Badge", {}, on={"click": click})
                self.assert_invalid({**doc, "state": {"arr": [0, 1]}}, "$.elements.a.on.click.path", "INVALID_POINTER")
        for key in ("²", "٠", "０", "01"):
            doc = spec_for("Text", {}, visible={"path": "/" + key, "eq": "yes"})
            validate_spec({**doc, "state": {key: "yes"}})

    def test_cli_rejects_bad_cells_before_writing_html(self):
        spec = spec_for("Table", {"columns": ["C"], "rows": [[{"text": "Hi"}]]})
        for args in (["--validate-only"], []):
            result = subprocess.run(
                [sys.executable, "-m", "inset", *args], cwd=Path(__file__).resolve().parents[1],
                input=json.dumps(spec), capture_output=True, text=True, timeout=5, check=False,
            )
            self.assertEqual(result.returncode, 2, result.stderr)
            self.assertFalse(result.stdout)
            self.assertEqual(json.loads(result.stderr)["error"]["path"], "$.elements.a.props.rows[0][0]")
        build_html(spec_for("Table", {"columns": ["C"], "rows": [[{"formula": "1 + 1", "unit": "ms"}]]}))
