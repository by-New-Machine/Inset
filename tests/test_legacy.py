"""Regression tests for legacy v1 specification validation."""

from __future__ import annotations

import copy
import json
import subprocess
import sys
import unittest
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
BIN = ROOT / "bin" / "inset"

if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from inset import IuiError, build_html, validate_spec
from tests.fixtures import SAMPLE_SPEC, assert_exported_html


def _wrap(view: dict[str, Any], **top: Any) -> dict[str, Any]:
    return {"title": "Legacy Test", **top, "views": [view]}


class LegacyV1ValidationTest(unittest.TestCase):
    """Malformed v1 views fail with structured IuiError and exact paths."""

    def _assert_invalid(self, spec: dict[str, Any], expected_path: str) -> None:
        with self.assertRaises(IuiError) as caught:
            validate_spec(spec)
        err = caught.exception
        self.assertEqual(err.code, "INVALID_SPEC", f"path={expected_path} got={err.to_json()}")
        self.assertEqual(err.path, expected_path, f"got={err.to_json()}")
        self.assertTrue(err.message)

    def test_table_validation_rejects_malformed_shapes(self) -> None:
        cases = (
            ({"id": "t", "kind": "table", "align": 123}, "$.views[0].align"),
            ({"id": "t", "kind": "table", "align": True}, "$.views[0].align"),
            ({"id": "t", "kind": "table", "align": "left"}, "$.views[0].align"),
            ({"id": "t", "kind": "table", "align": {"0": "left"}}, "$.views[0].align"),
            ({"id": "t", "kind": "table", "align": ["center"]}, "$.views[0].align[0]"),
            ({"id": "t", "kind": "table", "align": ["left", 123]}, "$.views[0].align[1]"),
            ({"id": "t", "kind": "table", "align": [[]]}, "$.views[0].align[0]"),
            ({"id": "t", "kind": "table", "align": [None]}, "$.views[0].align[0]"),
            ({"id": "t", "kind": "table", "total": 123}, "$.views[0].total"),
            ({"id": "t", "kind": "table", "total": True}, "$.views[0].total"),
            ({"id": "t", "kind": "table", "total": "Total"}, "$.views[0].total"),
            ({"id": "t", "kind": "table", "total": {"a": 1}}, "$.views[0].total"),
            ({"id": "t", "kind": "table", "total": ["ok", {}]}, "$.views[0].total[1]"),
            ({"id": "t", "kind": "table", "total": [[]]}, "$.views[0].total[0]"),
            ({"id": "t", "kind": "table", "columns": 123}, "$.views[0].columns"),
            ({"id": "t", "kind": "table", "columns": "AB"}, "$.views[0].columns"),
            ({"id": "t", "kind": "table", "columns": [{}]}, "$.views[0].columns[0]"),
            ({"id": "t", "kind": "table", "columns": [True]}, "$.views[0].columns[0]"),
            ({"id": "t", "kind": "table", "rows": 123}, "$.views[0].rows"),
            ({"id": "t", "kind": "table", "rows": [123]}, "$.views[0].rows[0]"),
            ({"id": "t", "kind": "table", "rows": [["ok", {}]]}, "$.views[0].rows[0][1]"),
            ({"id": "t", "kind": "table", "rows": [[[]]]}, "$.views[0].rows[0][0]"),
        )
        for view, path in cases:
            with self.subTest(view=view):
                self._assert_invalid(_wrap(view), path)

    def test_blueprint_validation_rejects_malformed_shapes(self) -> None:
        cases = (
            ({"id": "b", "kind": "blueprint", "formulas": 123}, "$.views[0].formulas"),
            ({"id": "b", "kind": "blueprint", "formulas": True}, "$.views[0].formulas"),
            ({"id": "b", "kind": "blueprint", "formulas": "a = b"}, "$.views[0].formulas"),
            ({"id": "b", "kind": "blueprint", "formulas": {"a": 1}}, "$.views[0].formulas"),
            ({"id": "b", "kind": "blueprint", "formulas": ["ok", {}]}, "$.views[0].formulas[1]"),
            ({"id": "b", "kind": "blueprint", "formulas": [123]}, "$.views[0].formulas[0]"),
            ({"id": "b", "kind": "blueprint", "formulas": [None]}, "$.views[0].formulas[0]"),
            ({"id": "b", "kind": "blueprint", "steps": 123}, "$.views[0].steps"),
            ({"id": "b", "kind": "blueprint", "steps": ["bad"]}, "$.views[0].steps[0]"),
            ({"id": "b", "kind": "blueprint", "steps": [None]}, "$.views[0].steps[0]"),
            ({"id": "b", "kind": "blueprint", "steps": [{"bars": 123}]}, "$.views[0].steps[0].bars"),
            ({"id": "b", "kind": "blueprint", "steps": [{"bars": True}]}, "$.views[0].steps[0].bars"),
            ({"id": "b", "kind": "blueprint", "steps": [{"bars": "123"}]}, "$.views[0].steps[0].bars"),
            ({"id": "b", "kind": "blueprint", "steps": [{"bars": {"a": 1}}]}, "$.views[0].steps[0].bars"),
            ({"id": "b", "kind": "blueprint", "steps": [{"bars": [1, {}]}]}, "$.views[0].steps[0].bars[1]"),
            ({"id": "b", "kind": "blueprint", "steps": [{"bars": [[]]}]}, "$.views[0].steps[0].bars[0]"),
            ({"id": "b", "kind": "blueprint", "steps": [{"bars": [True]}]}, "$.views[0].steps[0].bars[0]"),
            ({"id": "b", "kind": "blueprint", "steps": [{"label": {}}]}, "$.views[0].steps[0].label"),
            ({"id": "b", "kind": "blueprint", "steps": [{"label": []}]}, "$.views[0].steps[0].label"),
            ({"id": "b", "kind": "blueprint", "steps": [{"label": True}]}, "$.views[0].steps[0].label"),
        )
        for view, path in cases:
            with self.subTest(view=view):
                self._assert_invalid(_wrap(view), path)

    def test_interactive_validation_rejects_malformed_shapes(self) -> None:
        cases = (
            ({"id": "i", "kind": "interactive", "scenarios": 123}, "$.views[0].scenarios"),
            ({"id": "i", "kind": "interactive", "scenarios": ["bad"]}, "$.views[0].scenarios[0]"),
            ({"id": "i", "kind": "interactive", "scenarios": [{"secondary": 123}]}, "$.views[0].scenarios[0].secondary"),
            ({"id": "i", "kind": "interactive", "scenarios": [{"secondary": True}]}, "$.views[0].scenarios[0].secondary"),
            ({"id": "i", "kind": "interactive", "scenarios": [{"secondary": "fast"}]}, "$.views[0].scenarios[0].secondary"),
            ({"id": "i", "kind": "interactive", "scenarios": [{"secondary": {"a": 1}}]}, "$.views[0].scenarios[0].secondary"),
            ({"id": "i", "kind": "interactive", "scenarios": [{"secondary": ["ok", {}]}]}, "$.views[0].scenarios[0].secondary[1]"),
            ({"id": "i", "kind": "interactive", "scenarios": [{"secondary": [[]]}]}, "$.views[0].scenarios[0].secondary[0]"),
            ({"id": "i", "kind": "interactive", "scenarios": [{"secondary": [None]}]}, "$.views[0].scenarios[0].secondary[0]"),
            ({"id": "i", "kind": "interactive", "scenarios": [{"secondary": [True]}]}, "$.views[0].scenarios[0].secondary[0]"),
            ({"id": "i", "kind": "interactive", "scenarios": [{"primary": {}}]}, "$.views[0].scenarios[0].primary"),
            ({"id": "i", "kind": "interactive", "scenarios": [{"primary": []}]}, "$.views[0].scenarios[0].primary"),
            ({"id": "i", "kind": "interactive", "scenarios": [{"primary": True}]}, "$.views[0].scenarios[0].primary"),
            ({"id": "i", "kind": "interactive", "scenarios": [{"id": []}]}, "$.views[0].scenarios[0].id"),
            ({"id": "i", "kind": "interactive", "scenarios": [{"label": {}}]}, "$.views[0].scenarios[0].label"),
            ({"id": "i", "kind": "interactive", "items": 123}, "$.views[0].items"),
            ({"id": "i", "kind": "interactive", "items": [None]}, "$.views[0].items[0]"),
            ({"id": "i", "kind": "interactive", "items": [{"metrics": 123}]}, "$.views[0].items[0].metrics"),
            ({"id": "i", "kind": "interactive", "items": [{"metrics": True}]}, "$.views[0].items[0].metrics"),
            ({"id": "i", "kind": "interactive", "items": [{"metrics": "bad"}]}, "$.views[0].items[0].metrics"),
            ({"id": "i", "kind": "interactive", "items": [{"metrics": {"label": "x"}}]}, "$.views[0].items[0].metrics"),
            ({"id": "i", "kind": "interactive", "items": [{"metrics": ["bad"]}]}, "$.views[0].items[0].metrics[0]"),
            ({"id": "i", "kind": "interactive", "items": [{"metrics": [None]}]}, "$.views[0].items[0].metrics[0]"),
            ({"id": "i", "kind": "interactive", "items": [{"metrics": [{"label": []}]}]}, "$.views[0].items[0].metrics[0].label"),
            ({"id": "i", "kind": "interactive", "items": [{"metrics": [{"label": 123}]}]}, "$.views[0].items[0].metrics[0].label"),
            ({"id": "i", "kind": "interactive", "items": [{"metrics": [{"label": "c", "value": "bad"}]}]}, "$.views[0].items[0].metrics[0].value"),
            ({"id": "i", "kind": "interactive", "items": [{"metrics": [{"label": "c", "value": True}]}]}, "$.views[0].items[0].metrics[0].value"),
            ({"id": "i", "kind": "interactive", "items": [{"metrics": [{"label": "c", "value": []}]}]}, "$.views[0].items[0].metrics[0].value"),
            ({"id": "i", "kind": "interactive", "items": [{"metrics": [{"label": "c", "value": {}}]}]}, "$.views[0].items[0].metrics[0].value"),
            ({"id": "i", "kind": "interactive", "items": [{"id": {}}]}, "$.views[0].items[0].id"),
            ({"id": "i", "kind": "interactive", "items": [{"key": []}]}, "$.views[0].items[0].key"),
            ({"id": "i", "kind": "interactive", "items": [{"accent": True}]}, "$.views[0].items[0].accent"),
            ({"id": "i", "kind": "interactive", "items": [{"title": {}}]}, "$.views[0].items[0].title"),
            ({"id": "i", "kind": "interactive", "items": [{"subtitle": []}]}, "$.views[0].items[0].subtitle"),
            ({"id": "i", "kind": "interactive", "items": [{"note": True}]}, "$.views[0].items[0].note"),
        )
        for view, path in cases:
            with self.subTest(view=view):
                self._assert_invalid(_wrap(view), path)

    def test_diff_and_common_fields_reject_malformed_shapes(self) -> None:
        cases = (
            (_wrap({"id": "d", "kind": "diff", "before": "bad"}), "$.views[0].before"),
            (_wrap({"id": "d", "kind": "diff", "after": []}), "$.views[0].after"),
            (_wrap({"id": "d", "kind": "diff", "before": {"lines": "bad"}}), "$.views[0].before.lines"),
            (_wrap({"id": "d", "kind": "diff", "after": {"lines": 123}}), "$.views[0].after.lines"),
            (_wrap({"id": "d", "kind": "diff", "before": {"lines": ["ok", {}]}}), "$.views[0].before.lines[1]"),
            (_wrap({"id": "d", "kind": "diff", "after": {"lines": [123]}}), "$.views[0].after.lines[0]"),
            (_wrap({"id": "d", "kind": "diff", "before": {"tag": []}}), "$.views[0].before.tag"),
            (_wrap({"id": "d", "kind": "diff", "after": {"caption": True}}), "$.views[0].after.caption"),
            (_wrap({"id": [], "kind": "blueprint"}), "$.views[0].id"),
            (_wrap({"id": {}, "kind": "blueprint"}), "$.views[0].id"),
            (_wrap({"id": True, "kind": "blueprint"}), "$.views[0].id"),
            (_wrap({"id": "v", "kind": "blueprint", "label": []}), "$.views[0].label"),
            (_wrap({"id": "v", "kind": "blueprint", "bracket": {}}), "$.views[0].bracket"),
            (_wrap({"id": "v", "kind": "blueprint", "hint": True}), "$.views[0].hint"),
            (_wrap({"id": "v", "kind": "blueprint"}, title=[]), "$.title"),
            (_wrap({"id": "v", "kind": "blueprint"}, hint={}), "$.hint"),
            (_wrap({"id": "v", "kind": "blueprint"}, footer=True), "$.footer"),
            (_wrap({"id": "v", "kind": "blueprint"}, footer_meta=[]), "$.footer_meta"),
        )
        for spec, path in cases:
            with self.subTest(path=path, spec=spec):
                self._assert_invalid(spec, path)

    def test_cli_validate_only_and_render_exit_2_without_traceback(self) -> None:
        bad_specs = (
            (_wrap({"id": "t", "kind": "table", "align": 123}), "$.views[0].align"),
            (_wrap({"id": "t", "kind": "table", "total": 123}), "$.views[0].total"),
            (_wrap({"id": "b", "kind": "blueprint", "formulas": 123}), "$.views[0].formulas"),
            (_wrap({"id": "b", "kind": "blueprint", "steps": [{"bars": 123}]}), "$.views[0].steps[0].bars"),
            (_wrap({"id": "i", "kind": "interactive", "scenarios": [{"secondary": 123}]}), "$.views[0].scenarios[0].secondary"),
            (_wrap({"id": "i", "kind": "interactive", "items": [{"metrics": 123}]}), "$.views[0].items[0].metrics"),
        )
        for spec, expected_path in bad_specs:
            payload = json.dumps(spec)
            for flags in (["--validate-only"], []):
                with self.subTest(path=expected_path, flags=flags):
                    res = subprocess.run([str(BIN), *flags], input=payload, text=True, capture_output=True, check=False)
                    self.assertEqual(res.returncode, 2, f"stdout={res.stdout!r} stderr={res.stderr!r}")
                    self.assertEqual(res.stdout, "")
                    self.assertNotIn("Traceback", res.stderr)
                    err = json.loads(res.stderr)["error"]
                    self.assertEqual(err["code"], "INVALID_SPEC")
                    self.assertEqual(err["path"], expected_path)

    def test_preserves_valid_defaults_optionals_and_sample_output(self) -> None:
        minimal = {
            "views": [
                {"kind": "table"},
                {"kind": "blueprint"},
                {"kind": "interactive"},
                {"kind": "diff"},
                {
                    "id": 1,
                    "kind": "table",
                    "columns": ["A", "B"],
                    "align": ["left", "right"],
                    "rows": [["x", 1], [None, True]],
                    "total": ["Sum", 1],
                },
                {
                    "id": "bp-nulls",
                    "kind": "blueprint",
                    "steps": [{"label": "S", "bars": [1, 2.5, "inf", "-inf", "nan", "bad", None]}],
                    "formulas": [],
                },
                {
                    "id": "i-opt",
                    "kind": "interactive",
                    "items": [{"id": 10, "metrics": [{"label": "m", "value": 4}, {}]}],
                    "scenarios": [{"id": 20, "primary": 10, "secondary": [10]}],
                },
                {
                    "id": "all-none",
                    "kind": "interactive",
                    "items": None,
                    "scenarios": None,
                },
                {
                    "id": "t-none",
                    "kind": "table",
                    "columns": None,
                    "align": None,
                    "rows": None,
                    "total": None,
                },
                {
                    "id": "b-none",
                    "kind": "blueprint",
                    "steps": None,
                    "formulas": None,
                },
                {
                    "id": "d-none",
                    "kind": "diff",
                    "before": None,
                    "after": {"lines": None},
                },
            ]
        }
        html = build_html(minimal)
        assert_exported_html(self, html, mode="standalone", is_v2=False)

        sample_copy = copy.deepcopy(SAMPLE_SPEC)
        sample_html = build_html(sample_copy)
        assert_exported_html(self, sample_html, mode="standalone", is_v2=False)
        self.assertIn("[ ROUTING · PR #16 ]", sample_html)
        self.assertIn("[ WHAT THE RESEARCH COST ]", sample_html)
        self.assertIn("[ AI IS AN AMPLIFIER ]", sample_html)


if __name__ == "__main__":
    unittest.main()
