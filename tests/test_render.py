"""Tests for bin/inset (v1 compatibility + v2 catalog, AST, security, parity)."""

from __future__ import annotations

import io
import json
import random
import runpy
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
BIN = ROOT / "bin" / "inset"

if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tests.browser import run_browser
from tests.fixtures import (
    SAMPLE_SPEC,
    assert_exported_html,
    make_browser_examples,
    make_extra_components_spec,
    make_v2_demo_spec,
)


def run_executable(payload: str | bytes | None = None, extra_args: list[str] | None = None) -> subprocess.CompletedProcess[str]:
    cmd = [str(BIN)] + (extra_args or [])
    if isinstance(payload, bytes):
        proc = subprocess.run(cmd, input=payload, capture_output=True, check=False)
        return subprocess.CompletedProcess(
            proc.args,
            proc.returncode,
            proc.stdout.decode("utf-8", errors="replace"),
            proc.stderr.decode("utf-8", errors="replace"),
        )
    return subprocess.run(cmd, input=payload, text=True, capture_output=True, check=False)


def run_cli(payload: str, extra_args: list[str] | None = None) -> subprocess.CompletedProcess[str]:
    """Run the text validation matrix through the same entry point, reusing imports.

    Keep process-level success and error probes, binary input and file I/O in run_executable.
    """
    cmd = [str(BIN), *(extra_args or [])]
    stdout, stderr = io.StringIO(), io.StringIO()
    stdin = io.TextIOWrapper(io.BytesIO(payload.encode("utf-8")), encoding="utf-8")
    with stdin, patch.multiple(sys, argv=cmd, stdin=stdin, stdout=stdout, stderr=stderr, path=sys.path.copy()):
        try:
            runpy.run_path(str(BIN), run_name="__main__")
        except SystemExit as exc:
            if not isinstance(exc.code, int):
                raise
            return subprocess.CompletedProcess(cmd, exc.code, stdout.getvalue(), stderr.getvalue())
    raise AssertionError("inset did not report an exit status")


def assert_validation_error(tc: unittest.TestCase, res: subprocess.CompletedProcess[str], expected_code: str) -> dict[str, Any]:
    tc.assertEqual(res.returncode, 2, f"expected exit 2 ({expected_code}), got {res.returncode}\nstdout={res.stdout!r}\nstderr={res.stderr!r}")
    tc.assertEqual(res.stdout, "", f"stdout must be empty on exit 2, got {res.stdout!r}")
    data = json.loads(res.stderr)
    tc.assertIsInstance(data, dict)
    err = data["error"]
    tc.assertEqual(err.get("code"), expected_code, f"got error={err!r}")
    for key in ("path", "message", "hint"):
        tc.assertIn(key, err)
    return err


class InsetRenderTest(unittest.TestCase):
    """Existing v1 compatibility contract + v1 hardening."""

    def test_renders_all_primitives_and_escapes_html_and_script_json(self) -> None:
        spec = json.loads(json.dumps(SAMPLE_SPEC))
        spec["views"][0]["id"] = 'arch"\\][1'
        spec["views"][0]["items"][0]["note"] = "<!--<script>alert(1)</script>\u2028\u2029"
        spec["views"][1]["before"]["lines"].append("<script>alert(1)</script>")
        spec["views"][3]["steps"][0]["bars"].extend(["inf", "-inf", "nan", "bad"])
        with tempfile.TemporaryDirectory() as tmp:
            in_file = Path(tmp) / "spec.json"
            in_file.write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8")
            out = Path(tmp) / "out.html"
            res = subprocess.run([str(BIN), "--input", str(in_file), "--out", str(out)], text=True, capture_output=True, check=True)
            self.assertEqual(Path(res.stdout.strip()), out.resolve())
            body = out.read_text(encoding="utf-8")
            self.assertIn("[ ROUTING · PR #16 ]", body)
            self.assertIn("[ WHAT THE RESEARCH COST ]", body)
            self.assertIn("[ AI IS AN AMPLIFIER ]", body)
            self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt;", body)
            self.assertEqual(body.count('style="height:2px"'), 6)
            self.assertNotIn("<script>alert(1)</script>", body)
            self.assertNotIn("<!--<script>", body)
            self.assertIn("\\u003c!--\\u003cscript\\u003e", body)
            self.assertNotIn("\u2028", body)
            self.assertNotIn("\u2029", body)
            self.assertIn("overflow-x: auto", body)
            self.assertNotIn("--border: var(--border", body)
            self.assertIn("--frame-border:", body)
            assert_exported_html(self, body, mode="t3", is_v2=False)

    def test_defaults_to_temp_file_output_with_0600_mode(self) -> None:
        res = run_executable(json.dumps({"title": "Temp", "views": [{"id": "t", "kind": "blueprint", "steps": [{"label": "A"}]}]}))
        self.assertEqual(res.returncode, 0, res.stderr)
        out_path = Path(res.stdout.strip())
        try:
            self.assertTrue(out_path.exists())
            self.assertEqual(out_path.suffix, ".html")
            self.assertEqual(stat.S_IMODE(out_path.stat().st_mode), 0o600)
        finally:
            out_path.unlink(missing_ok=True)

    def test_rejects_empty_duplicate_malformed_and_unknown_v1_views(self) -> None:
        assert_validation_error(self, run_executable(json.dumps({"title": "Empty", "views": []})), "INVALID_SPEC")
        assert_validation_error(
            self,
            run_cli(json.dumps({"title": "Dup", "views": [{"id": "a", "kind": "blueprint"}, {"id": "a", "kind": "diff"}]})),
            "DUPLICATE_VIEW_ID",
        )
        for bad_kind in ("chart", "", 123, True):
            assert_validation_error(self, run_cli(json.dumps({"title": "Bad", "views": [{"id": "v", "kind": bad_kind}]})), "UNKNOWN_KIND")
        # Malformed v1 nested shapes fail cleanly with exit 2 JSON (no Python traceback)
        for bad_view in (
            {"id": "v", "kind": "blueprint", "steps": ["not-a-dict"]},
            {"id": "v", "kind": "table", "rows": [123]},
            {"id": "v", "kind": "interactive", "items": [123]},
            {"id": "v", "kind": "diff", "before": "bad"},
        ):
            assert_validation_error(self, run_cli(json.dumps({"title": "BadShape", "views": [bad_view]})), "INVALID_SPEC")
        assert_validation_error(self, run_cli(json.dumps({"title": "Proto", "views": [{"id": "__proto__", "kind": "blueprint"}]})), "FORBIDDEN_KEY")
        self.assertEqual(run_executable(json.dumps({"title": "DefaultBP", "views": [{"id": "v", "steps": [{"label": "A"}]}]}), ["--validate-only"]).returncode, 0)


class InsetV2AdversarialTest(unittest.TestCase):
    """Adversarial table A1-A25 + security regression cases."""

    def test_lab_presets_have_a_closed_numeric_vocabulary(self) -> None:
        def validate(props: dict[str, Any]) -> subprocess.CompletedProcess[str]:
            doc = {"version": 2, "root": "b", "elements": {"b": {"type": "Blueprint", "props": props}}}
            return run_cli(json.dumps(doc), ["--validate-only"])

        valid = (
            {"figure": "radii", "params": {"outer": 16, "inset": 4}},
            {"figure": "radii", "params": {"outer": 4, "inset": 16}},
            {"figure": "spring", "params": {"mass": 1.2, "stiffness": 180, "damping": 8}},
            {"figure": "ease", "params": {"x1": 1, "x2": 0, "y2": 1.25, "duration": 400}},
        )
        for props in valid:
            with self.subTest(valid=props):
                res = validate(props)
                self.assertEqual(res.returncode, 0, res.stderr)
        invalid = (
            {"figure": []}, {"figure": "markup"}, {"figure": "ease", "title": []},
            {"figure": "radii", "params": None}, {"figure": "spring", "params": []},
            {"figure": "ease", "steps": []}, {"figure": "spring", "formulas": []},
            {"steps": [], "params": {}}, {"steps": [], "title": "mixed"},
            {"figure": "radii", "params": {"outer": False}}, {"figure": "radii", "params": {"outer": 5.5}},
            {"figure": "radii", "params": {"inset": -1}}, {"figure": "ease", "params": {"x1": 1.01}},
            {"figure": "ease", "params": {"x2": "0"}}, {"figure": "spring", "params": {"mass": 0}},
            {"figure": "spring", "params": {"damping": -1}}, {"figure": "spring", "params": {"mass": 1.03}},
            {"figure": "spring", "params": {"stiffness": 1e99}}, {"figure": "spring", "params": {"markup": "x"}},
            {"figure": "radii", "params": {"inset": 2.0000001}}, {"figure": "spring", "params": {"duration": 200}},
        )
        for props in invalid:
            with self.subTest(invalid=props):
                assert_validation_error(self, validate(props), "INVALID_PROP")

    def test_plot_observations_are_bounded_and_distinct_from_formula_inputs(self) -> None:
        def validate(props: dict[str, Any]) -> subprocess.CompletedProcess[str]:
            doc = {"version": 2, "root": "p", "elements": {"p": {"type": "Plot", "props": props}}}
            return run_cli(json.dumps(doc), ["--validate-only"])

        for values in ([0], [None, -1.25, 0, None], [-1e9, 0.000001, 1e9], [7.25] * 256):
            with self.subTest(values=values[:4]):
                result = validate({"values": values})
                self.assertEqual(result.returncode, 0, result.stderr)

        for bad, field in (
            ({"values": []}, "values"),
            ({"values": [None, None]}, "values"),
            ({"values": "12.5"}, "values"),
            ({"values": [1, False]}, "values[1]"),
            ({"values": [1, "0"]}, "values[1]"),
            ({"values": [1, {}]}, "values[1]"),
            ({"values": [1, 0.0000001]}, "values[1]"),
            ({"values": [1, 1e9 + 1]}, "values[1]"),
            ({"labels": ["a"]}, "labels"),
            ({"labels": ["a", " "]}, "labels"),
            ({"labels": ["a", 123]}, "labels"),
            ({"labels": "ab"}, "labels"),
            ({"yUnit": {}}, "yUnit"),
            ({"formula": "x"}, "formula"),
            ({"bindX": "x"}, "bindX"),
            ({"xMin": 0}, "xMin"),
            ({"samples": 2}, "samples"),
        ):
            with self.subTest(bad=bad):
                err = assert_validation_error(self, validate({"values": [1, 2], **bad}), "INVALID_PROP")
                self.assertEqual(err["path"], "$.elements.p.props." + field)
        assert_validation_error(self, validate({"values": [1] * 257}), "LIMIT_EXCEEDED")
        formula = {"formula": "x", "xVar": "x", "xMin": 0, "xMax": 1, "yMin": 0, "yMax": 1}
        assert_validation_error(self, validate({**formula, "labels": ["a", "b"]}), "INVALID_PROP")

    def test_a1_a3_a4_a5_a18_catalog_and_graph_guards(self) -> None:
        err = assert_validation_error(self, run_executable(json.dumps({"version": 2, "root": "a", "elements": {"a": {"type": "UnknownWidget"}}})), "UNKNOWN_TYPE")
        self.assertIn("Slider", err["hint"])
        for key in ("visible", "on", "repeat"):
            spec = {"version": 2, "root": "a", "elements": {"a": {"type": "Text", "props": {"text": "hi", key: {}}}}}
            assert_validation_error(self, run_cli(json.dumps(spec)), "RESERVED_KEY_IN_PROPS")
        # Unknown props and raw internal _*Ast keys rejected
        assert_validation_error(
            self,
            run_cli(json.dumps({"version": 2, "root": "t", "elements": {"t": {"type": "Text", "props": {"text": "ok", "href": "javascript:1"}}}})),
            "INVALID_PROP",
        )
        assert_validation_error(
            self,
            run_cli(json.dumps({"version": 2, "root": "m", "elements": {"m": {"type": "Metric", "props": {"label": "x", "_ast": ["/", 1, 0]}}}})),
            "INVALID_PROP",
        )
        # Recursive '_'-key guard catches Matrix row _ast
        assert_validation_error(
            self,
            run_cli(json.dumps({"version": 2, "root": "m", "elements": {"m": {"type": "Matrix", "props": {"rows": [{"label": "evil", "_ast": ["/", 1, 0]}]}}}})),
            "INVALID_PROP",
        )
        # Nested path traversing through scalar/slider var rejected
        assert_validation_error(
            self,
            run_cli(json.dumps({"version": 2, "root": "r", "state": {"x": 5}, "elements": {"r": {"type": "Stack", "children": ["s", "b", "f"]}, "s": {"type": "Slider", "props": {"label": "x", "bind": "x", "min": 1, "max": 10, "step": 1}}, "b": {"type": "Badge", "on": {"click": {"action": "setState", "path": "/x/sub", "value": 1}}, "props": {"text": "x"}}, "f": {"type": "FormulaValue", "props": {"formula": "1 / x"}}}})),
            "INVALID_POINTER",
        )
        # Unhashable list/int types in bind/action/align/options return clean exit 2 JSON
        for bad_spec, code in (
            ({"version": 2, "root": "b", "elements": {"b": {"type": "Badge", "on": {"click": {"action": "setState", "bind": [], "value": 1}}, "props": {"text": "x"}}}}, "INVALID_ACTION"),
            ({"version": 2, "root": "b", "elements": {"b": {"type": "Badge", "on": {"click": {"action": []}}, "props": {"text": "x"}}}}, "INVALID_ACTION"),
            ({"version": 2, "root": "t", "elements": {"t": {"type": "Text", "props": {"bind": []}}}}, "INVALID_PROP"),
            ({"version": 2, "root": "t", "elements": {"t": {"type": "Table", "props": {"columns": ["A"], "align": [[]], "rows": []}}}}, "INVALID_PROP"),
            ({"version": 2, "root": "s", "state": {"m": "a"}, "elements": {"s": {"type": "SegmentedControl", "props": {"bind": "m", "options": 123}}}}, "INVALID_PROP"),
        ):
            assert_validation_error(self, run_cli(json.dumps(bad_spec)), code)
        # Cycles, missing refs, diamond DAG
        assert_validation_error(
            self,
            run_cli(json.dumps({"version": 2, "root": "a", "elements": {"a": {"type": "Stack", "children": ["b"]}, "b": {"type": "Stack", "children": ["a"]}}})),
            "ELEMENT_CYCLE",
        )
        assert_validation_error(self, run_cli(json.dumps({"version": 2, "root": "nope", "elements": {}})), "MISSING_ROOT")
        assert_validation_error(self, run_cli(json.dumps({"version": 2, "root": "a", "elements": {"a": {"type": "Stack", "children": ["ghost"]}}})), "MISSING_CHILD")
        assert_validation_error(
            self,
            run_cli(json.dumps({"version": 2, "root": "e0", "elements": {"e0": {"type": "Stack", "children": ["e1", "e1"]}, "e1": {"type": "Text", "props": {"text": "x"}}}})),
            "DUPLICATE_CHILD_REF",
        )

    def test_a6_a22_prototype_keys_pointers_and_array_length_guard(self) -> None:
        for bad_key in ("__proto__", "constructor", "prototype", "hasOwnProperty", "toString"):
            assert_validation_error(
                self,
                run_cli(json.dumps({"version": 2, "root": "a", "state": {"nested": {bad_key: 1}}, "elements": {"a": {"type": "Text", "props": {"text": "ok"}}}})),
                "FORBIDDEN_KEY",
            )
            assert_validation_error(
                self,
                run_cli(json.dumps({"version": 2, "root": "a", "state": {"k": "a"}, "elements": {"a": {"type": "Text", "props": {"bind": "k", "stateMap": {bad_key: "boom"}}}}})),
                "FORBIDDEN_KEY",
            )
        # Action bind + path bypass rejected
        assert_validation_error(
            self,
            run_cli(json.dumps({"version": 2, "root": "b", "state": {"ok": 1}, "elements": {"b": {"type": "Badge", "on": {"click": {"action": "setState", "bind": "__proto__", "path": "/ok", "value": 1}}, "props": {"text": "x"}}}})),
            "INVALID_ACTION",
        )
        # /arr/length pointer mutation rejected
        assert_validation_error(
            self,
            run_cli(json.dumps({"version": 2, "root": "b", "state": {"arr": [1, 2]}, "elements": {"b": {"type": "Badge", "on": {"click": {"action": "setState", "path": "/arr/length", "value": 999999}}, "props": {"text": "x"}}}})),
            "INVALID_POINTER",
        )
        for bad_ptr in ("", "no_slash", "/a~2b", "/a~", "/arr/999999999"):
            assert_validation_error(
                self,
                run_cli(json.dumps({"version": 2, "root": "a", "state": {"a": 1}, "elements": {"a": {"type": "Text", "visible": {"path": bad_ptr, "eq": 1}, "props": {"text": "ok"}}}})),
                "INVALID_POINTER",
            )

    def test_a7_to_a10_a14_a19_formula_security_and_plot_sliders(self) -> None:
        def wrap(formula: Any, state: dict[str, Any] | None = None, derived: dict[str, Any] | None = None) -> dict[str, Any]:
            spec: dict[str, Any] = {"version": 2, "root": "f", "state": state if state is not None else {"x": 10}, "elements": {"f": {"type": "FormulaValue", "props": {"formula": formula}}}}
            if derived is not None:
                spec["derived"] = derived
            return spec

        assert_validation_error(self, run_cli(json.dumps(wrap("__import__('os')"))), "FORMULA_SYNTAX_ERROR")
        assert_validation_error(self, run_cli(json.dumps(wrap("x; alert(1)"))), "FORMULA_SYNTAX_ERROR")
        assert_validation_error(self, run_cli(json.dumps(wrap(["eval", "1"]))), "FORMULA_BLOCKED_OP")
        assert_validation_error(self, run_cli(json.dumps(wrap("(" * 20 + "x" + ")" * 20))), "FORMULA_LIMIT_EXCEEDED")
        assert_validation_error(self, run_cli(json.dumps(wrap("1+" * 300 + "1"))), "FORMULA_LIMIT_EXCEEDED")
        assert_validation_error(self, run_cli(json.dumps(wrap("10 ^ 10000"))), "FORMULA_DOMAIN_ERROR")
        assert_validation_error(self, run_cli(json.dumps(wrap("(-2) ^ 0.5"))), "FORMULA_DOMAIN_ERROR")
        assert_validation_error(self, run_cli(json.dumps(wrap("1 / (x - 10)", {"x": 10}))), "FORMULA_DOMAIN_ERROR")
        assert_validation_error(self, run_cli(json.dumps(wrap("a", {"x": 1}, {"a": "b + 1", "b": "a + 1"}))), "FORMULA_CYCLE")
        assert_validation_error(self, run_cli(json.dumps(wrap("missing_var + 1", {"x": 1}))), "FORMULA_UNKNOWN_VAR")

        # Derived 30-level diamond runs instantaneously via memoization
        chain = {"d0": "x + 1"}
        for i in range(1, 30):
            chain[f"d{i}"] = f"d{i - 1} + d{i - 1}"
        self.assertEqual(run_cli(json.dumps(wrap("d29", {"x": 1}, chain)), ["--validate-only"]).returncode, 0)

        # Plot discontinuity OK when >= 2 finite pts, fails when < 2 finite pts, and checks dependent slider_grids
        plot_ok = {"version": 2, "root": "p", "state": {"x": 10}, "elements": {"p": {"type": "Plot", "props": {"formula": "100 / (x - 50)", "xVar": "x", "xMin": 0, "xMax": 100, "yMin": -50, "yMax": 50, "samples": 20, "allowDiscontinuity": True}}}}
        self.assertEqual(run_cli(json.dumps(plot_ok), ["--validate-only"]).returncode, 0)
        plot_nan = json.loads(json.dumps(plot_ok))
        plot_nan["elements"]["p"]["props"]["formula"] = "sqrt(-1 - x)"
        assert_validation_error(self, run_cli(json.dumps(plot_nan), ["--validate-only"]), "FORMULA_DOMAIN_ERROR")

        plot_slider_pole = {
            "version": 2, "root": "r", "state": {"s": 10},
            "elements": {
                "r": {"type": "Stack", "children": ["sl", "pl"]},
                "sl": {"type": "Slider", "props": {"label": "s", "bind": "s", "min": 0, "max": 10, "step": 1}},
                "pl": {"type": "Plot", "props": {"formula": "x / s", "xVar": "x", "xMin": 1, "xMax": 10, "yMin": 0, "yMax": 10, "samples": 10, "allowDiscontinuity": False}},
            },
        }
        assert_validation_error(self, run_cli(json.dumps(plot_slider_pole), ["--validate-only"]), "FORMULA_DOMAIN_ERROR")

    def test_a16_a21_fixed_point_grid_presets_and_setstate_path(self) -> None:
        # Exact 0.3 pole caught
        spec_03 = {"version": 2, "root": "r", "state": {"x": 0.0}, "elements": {"r": {"type": "Stack", "children": ["s", "f"]}, "s": {"type": "Slider", "props": {"label": "x", "bind": "x", "min": 0, "max": 1, "step": 0.1}}, "f": {"type": "FormulaValue", "props": {"formula": "1 / (x - 0.3)"}}}}
        assert_validation_error(self, run_cli(json.dumps(spec_03)), "FORMULA_DOMAIN_ERROR")
        # Multi-slider > 4096 fails closed
        spec_cart = {"version": 2, "root": "r", "state": {"a": 0, "b": 0, "c": 0}, "elements": {"r": {"type": "Stack", "children": ["sa", "sb", "sc", "f"]}, "sa": {"type": "Slider", "props": {"label": "a", "bind": "a", "min": 0, "max": 20, "step": 1}}, "sb": {"type": "Slider", "props": {"label": "b", "bind": "b", "min": 0, "max": 20, "step": 1}}, "sc": {"type": "Slider", "props": {"label": "c", "bind": "c", "min": 0, "max": 20, "step": 1}}, "f": {"type": "FormulaValue", "props": {"formula": "a + b + c"}}}}
        assert_validation_error(self, run_cli(json.dumps(spec_cart)), "FORMULA_GRID_LIMIT")
        # setState via path checked against slider bounds & formula poles
        spec_path_oob = {"version": 2, "root": "r", "state": {"x": 5}, "elements": {"r": {"type": "Stack", "children": ["s", "b", "f"]}, "s": {"type": "Slider", "props": {"label": "x", "bind": "x", "min": 1, "max": 10, "step": 1}}, "b": {"type": "Badge", "on": {"click": {"action": "setState", "path": "/x", "value": 0}}, "props": {"text": "zero"}}, "f": {"type": "FormulaValue", "props": {"formula": "1 / x"}}}}
        assert_validation_error(self, run_cli(json.dumps(spec_path_oob)), "INVALID_PROP")
        # Preset x Slider Cartesian pole caught
        spec_preset_slider = {"version": 2, "root": "r", "state": {"a": 1, "b": 1}, "elements": {"r": {"type": "Stack", "children": ["sb", "pr", "f"]}, "sb": {"type": "Slider", "props": {"label": "b", "bind": "b", "min": 0, "max": 2, "step": 1}}, "pr": {"type": "PresetBar", "props": {"presets": [{"id": "z", "label": "Zero A", "values": {"a": 0}}]}}, "f": {"type": "FormulaValue", "props": {"formula": "1 / (a + b)"}}}}
        assert_validation_error(self, run_cli(json.dumps(spec_preset_slider)), "FORMULA_DOMAIN_ERROR")
        # Duplicate Slider bind rejected
        spec_dup_sl = {"version": 2, "root": "r", "state": {"x": 5}, "elements": {"r": {"type": "Stack", "children": ["s1", "s2"]}, "s1": {"type": "Slider", "props": {"label": "x1", "bind": "x", "min": 0, "max": 10, "step": 1}}, "s2": {"type": "Slider", "props": {"label": "x2", "bind": "x", "min": 0, "max": 5, "step": 1}}}}
        # Either slider can be visited second, depending on the process hash seed.
        err = assert_validation_error(self, run_executable(json.dumps(spec_dup_sl)), "INVALID_PROP")
        self.assertIn(err["path"], ("$.elements.s1.props.bind", "$.elements.s2.props.bind"))

    def test_a11_a12_a13_a15_a20_xss_caps_and_json_bypasses(self) -> None:
        spec_xss = make_v2_demo_spec()
        spec_xss["title"] = "</script><img src=x onerror=alert(1)>"
        spec_xss["elements"]["simBadge"]["props"]["text"] = "<!--<script>alert(2)</script>\u2028\u2029"
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "xss.html"
            res = run_executable(json.dumps(spec_xss), ["--out", str(out)])
            self.assertEqual(res.returncode, 0, res.stderr)
            body = out.read_text(encoding="utf-8")
            self.assertNotIn("<img src=x", body)
            self.assertNotIn("<!--<script>alert(2)</script>", body)
            assert_exported_html(self, body, mode="standalone")

        assert_validation_error(self, run_cli(json.dumps({"version": 2, "root": "g", "elements": {"g": {"type": "PixelGrid", "props": {"mode": "saturation", "cols": 100, "rows": 50}}}})), "LIMIT_EXCEEDED")
        assert_validation_error(self, run_cli(json.dumps({"version": 2, "root": "i", "elements": {"i": {"type": "PixelIcon", "props": {"bitmap": ["<script>", "........"]}}}})), "INVALID_BITMAP")
        assert_validation_error(self, run_cli(json.dumps({"version": 2, "root": "b", "elements": {"b": {"type": "Badge", "on": {"click": {"action": "execJs"}}, "props": {"text": "x"}}}})), "INVALID_ACTION")
        assert_validation_error(self, run_cli('{"version": 2, "version": 2, "root": "a", "elements": {}}'), "INVALID_JSON")
        assert_validation_error(self, run_cli('{"version": 2, "root": "a", "state": {"x": NaN}, "elements": {"a": {"type": "Text", "props": {"text": "x"}}}}'), "INVALID_JSON")
        assert_validation_error(self, run_cli("[" * 45 + "1" + "]" * 45), "LIMIT_EXCEEDED")
        assert_validation_error(self, run_cli('{"version": 2, "root": "a", "elements": {"a": {"type": "Text", "props": {"text": "\\ud800"}}}}'), "INVALID_JSON")
        assert_validation_error(self, run_cli('{"version": true, "root": "a", "elements": {}}'), "INVALID_SPEC")
        # 10**310 integer overflow returns clean exit 2 JSON
        assert_validation_error(self, run_cli('{"version": 2, "root": "a", "state": {"x": ' + ("1" + "0" * 310) + '}, "elements": {"a": {"type": "Text", "props": {"text": "x"}}}}'), "INVALID_JSON")
        assert_validation_error(self, run_executable(b" " * (512 * 1024 + 64)), "LIMIT_EXCEEDED")

    def test_a17_a24_safe_atomic_out_and_symlink_rejection(self) -> None:
        valid_json = json.dumps(make_v2_demo_spec())
        with tempfile.TemporaryDirectory() as tmp:
            tdir = Path(tmp)
            target = tdir / "secret.txt"
            target.write_text("KEEP_ME", encoding="utf-8")
            link = tdir / "out-link.html"
            link.symlink_to(target)
            self.assertEqual(run_executable(valid_json, ["--out", str(link)]).returncode, 1)
            self.assertEqual(target.read_text(encoding="utf-8"), "KEEP_ME")
            self.assertEqual([p.name for p in tdir.iterdir() if p.name.startswith(".inset-tmp-")], [])

            broken = tdir / "broken.html"
            broken.symlink_to(tdir / "missing.txt")
            self.assertEqual(run_executable(valid_json, ["--out", str(broken)]).returncode, 1)
            sub = tdir / "subdir"
            sub.mkdir()
            self.assertEqual(run_executable(valid_json, ["--out", str(sub)]).returncode, 1)
            # Trailing "/." refused
            self.assertEqual(run_executable(valid_json, ["--out", str(target) + "/."]).returncode, 1)
            self.assertEqual(run_executable(None, ["--input", "/dev/null"]).returncode, 1)


class InsetAstParityAndJsCoreTest(unittest.TestCase):
    """Property/fuzz tests verifying Python AST == Node JS Core within 1e-9 + JS pointer/slider parity."""

    def test_series_connectors_keep_samples_and_do_not_create_extrema(self) -> None:
        from inset.v2_js_plot import JS_PLOT

        script = "const ru = true;\n" + JS_PLOT + """
const assert = require("node:assert/strict");
const input = [0, 8, 8, 11, -9, -8.97, -4, null, 2, null, 4, 0];
const { line, dots } = seriesPath(input, i => i * 6, y => y);
const parts = line.trim().split(/(?=[MC])/);
assert.equal(parts.length, input.filter(Number.isFinite).length);
for (const part of parts) {
  const coords = part.slice(1).trim().split(/ +/).map(Number);
  const i = coords.at(-2) / 6;
  assert.equal(coords.at(-1), input[i]);
  if (!Number.isFinite(input[i - 1])) {
    assert.equal(part[0], "M");
    continue;
  }
  assert.equal(part[0], "C");
  assert.equal(coords.length, 6);
  const ys = [input[i - 1], coords[1], coords[3], input[i]];
  const ordered = [...ys].sort((a, b) => a - b);
  assert.deepEqual(ys, input[i] >= input[i - 1] ? ordered : ordered.reverse());
}
assert.ok(dots.includes("48.00 2.00"), "the isolated point stays visible");
"""
        res = subprocess.run(["node", "-e", script], text=True, capture_output=True, check=False)
        self.assertEqual(res.returncode, 0, res.stderr)

    def test_figure_math_at_critical_damping_and_flat_curve_derivative(self) -> None:
        from inset.v2_js_ease import JS_EASE
        from inset.v2_js_spring import JS_SPRING

        script = "const figureBuilders = {};\n" + JS_SPRING + JS_EASE + """
const assert = require("node:assert/strict");
const close = (x, y) => assert.ok(Math.abs(x - y) < 1e-7, x + " != " + y);
const response = (k, c) => springResponse({stiffness: k, damping: c, mass: 1});
close(response(101, 2)(Math.PI / 10), -Math.exp(-Math.PI / 10));
close(response(100, 20)(0.1), 2 / Math.E);
close(response(75, 20)(0.2), 1.5 * Math.exp(-1) - 0.5 * Math.exp(-3));
for (const stiffness of [20, 500]) for (const mass of [0.5, 3]) for (const damping of [1, 60]) {
  const y = springResponse({stiffness, mass, damping});
  close(y(0), 1);
  for (let i = 0; i <= 160; i++) assert.ok(Math.abs(y(i / 100)) <= 1 + 1e-12);
}
close(timingCurve({x1: 1, x2: 0, y1: 0, y2: 1}, 0.5), 0.5);
close(timingCurve({x1: 0, x2: 0, y1: 1, y2: 1}, 0.125), 0.875);
for (const time of [0, 0.01, 0.25, 0.5, 0.91, 1]) {
  close(timingCurve({x1: 0, x2: 1, y1: 0, y2: 1}, time), time);
}
"""
        res = subprocess.run(["node", "-e", script], text=True, capture_output=True, check=False)
        self.assertEqual(res.returncode, 0, res.stderr)

    def test_python_and_js_ast_parity_and_js_state_store(self) -> None:
        from inset.ast_eval import compile_formula, eval_ast
        from inset.v2_js_core import JS_CORE

        cases = [
            ("-2 ^ 2", {}), ("2 ^ 3 ^ 2", {}), ("-7 % 3", {}),
            ("round(2.5)", {}), ("round(-2.5)", {}), ("round(-0.4)", {}),
            ("if(x == 0, 0, 1 / x)", {"x": 0}), ("if(x == 0, 0, 1 / x)", {"x": 4}),
            ("clamp(x * 1.5 - 3, 0, 10)", {"x": 5}),
            ("sqrt(abs(x)) + ln(y + 1) + log10(y + 10) + exp(0.1)", {"x": -9, "y": 4}),
        ]
        rng = random.Random(20261225)
        for _ in range(40):
            a, b = round(rng.uniform(-50, 50), 3), round(rng.uniform(1, 50), 3)
            cases.append(("(a * 0.35 + b) / (b + 1) - floor(a / 3) + ceil(b / 4)", {"a": a, "b": b}))

        payload = [{"expr": e, "ast": compile_formula(e), "env": env, "py": eval_ast(compile_formula(e), env)} for e, env in cases]
        node_script = JS_CORE + """
const cases = JSON.parse(process.argv[1]);
for (const c of cases) {
  const jsVal = evalAst(c.ast, c.env);
  if (Object.is(jsVal, -0)) throw new Error("Negative zero for " + c.expr);
  if (Math.abs(jsVal - c.py) > 1e-9) throw new Error(`Parity mismatch for ${c.expr}: py=${c.py} js=${jsVal}`);
}
const st = hydrateNullProto({ "a/b": { "c~d": 42 }, arr: [1, 2] });
if (getPtr(st, "/a~1b/c~0d") !== 42) throw new Error("RFC6901 unescape failed");
if (getPtr(st, "/arr/0") !== 1 || getPtr({"01": 9}, "/01") !== 9) throw new Error("Pointer key mismatch");
for (const seg of ["01", " 1", "1.0", "1e0", "", "-0", "2"]) {
  if (getPtr(st, "/arr/" + seg) !== undefined) throw new Error("Invalid array read: " + seg);
}
for (const bad of ["/__proto__/x", "/arr/length", "/arr/99"]) {
  let threw = false;
  try { setPtr(st, bad, 1); } catch (_) { threw = true; }
  if (!threw) throw new Error("setPtr failed to reject " + bad);
}
if (snapSlider(0.30000000000000004, 0, 1, 0.1) !== 0.3) throw new Error("x1e6 snap drift");
if (snapSlider(10, 0, 10, 3) !== 10) throw new Error("non-divisible max unreachable");
if (snapSlider(NaN, 0, 10, 1) !== 0) throw new Error("NaN snap guard failed");
const ruForms = ["файл", "файла", "файлов"];
const enForms = ["file", "files"];
const ruChecks = [[0,"файлов"],[1,"файл"],[2,"файла"],[4,"файла"],[5,"файлов"],[11,"файлов"],[14,"файлов"],[21,"файл"],[22,"файла"],[25,"файлов"],[101,"файл"],[111,"файлов"],[1.5,"файла"],[-2,"файла"]];
for (const [n, exp] of ruChecks) {
  if (formatPlural(n, ruForms) !== exp) throw new Error(`RU plural mismatch for ${n}: got ${formatPlural(n, ruForms)}`);
}
if (formatPlural(1, enForms) !== "file" || formatPlural(2, enForms) !== "files" || formatPlural(0, enForms) !== "files") {
  throw new Error("EN plural mismatch");
}
console.log("JS_CORE_OK");
"""
        res = subprocess.run(["node", "-e", node_script, json.dumps(payload)], text=True, capture_output=True, check=False)
        self.assertEqual(res.returncode, 0, f"Node JS core check failed:\n{res.stdout}\n{res.stderr}")
        self.assertIn("JS_CORE_OK", res.stdout)


class InsetV2CatalogAndRenderTest(unittest.TestCase):
    """Catalog CLI, --mode, and rendering of all 24 v2 components + exported HTML checks."""

    def test_same_dark_palette_in_both_modes_and_legacy_renderer(self) -> None:
        from inset import build_html

        for doc, mode, is_v2 in (
            (SAMPLE_SPEC, "t3", False),
            (make_extra_components_spec(), "t3", True),
            (make_v2_demo_spec(), "standalone", True),
        ):
            page = build_html(doc, mode)
            assert_exported_html(self, page, mode=mode, is_v2=is_v2)

    def test_catalog_cli_outputs_all_24_components(self) -> None:
        res = run_executable(None, ["--catalog"])
        self.assertEqual(res.returncode, 0, res.stderr)
        for comp in (
            "Topbar", "Stack", "Grid", "Stage", "Tabs", "Slider", "SegmentedControl", "Toggle",
            "PresetBar", "CopyButton", "Metric", "FormulaValue", "Badge", "Text", "Matrix",
            "Table", "Diff", "Blueprint", "Plot", "Flashcard", "PixelIcon", "PixelNodes",
            "PixelGrid", "PixelCanvas",
        ):
            self.assertIn(comp, res.stdout)

    def test_v2_demo_and_all_24_components_render_clean(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            for name, spec, extra, mode in (
                ("demo-t3.html", make_v2_demo_spec(), ["--mode", "t3"], "t3"),
                ("demo-sa.html", make_v2_demo_spec(), [], "standalone"),
                ("extra-24.html", make_extra_components_spec(), ["--mode", "t3"], "t3"),
            ):
                out = Path(tmp) / name
                res = run_executable(json.dumps(spec), extra + ["--out", str(out)])
                self.assertEqual(res.returncode, 0, f"{name}: {res.stderr}")
                assert_exported_html(self, out.read_text(encoding="utf-8"), mode=mode)

    def test_browser_smoke_all_24_components(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            paths = []
            for name, spec in make_browser_examples().items():
                out = Path(tmp) / name
                res = run_executable(json.dumps(spec), ["--mode", "t3", "--out", str(out)])
                self.assertEqual(res.returncode, 0, res.stderr)
                paths.append(str(out))
            smoke = run_browser(paths)
            self.assertEqual(smoke.returncode, 0, f"Browser smoke failed:\n{smoke.stdout}\n{smoke.stderr}")
            self.assertIn("BROWSER_SMOKE_OK", smoke.stdout)

    def test_catalog_json_and_templates_cli_and_smoke(self) -> None:
        from inset.plural import plural_form

        ru_forms = ("файл", "файла", "файлов")
        for n, exp in ((0, "файлов"), (1, "файл"), (2, "файла"), (5, "файлов"), (11, "файлов"), (21, "файл"), (22, "файла"), (1.5, "файла")):
            self.assertEqual(plural_form(n, ru_forms), exp)

        cat_res = run_executable(None, ["--catalog-json"])
        self.assertEqual(cat_res.returncode, 0, cat_res.stderr)
        cat_data = json.loads(cat_res.stdout)
        self.assertEqual(len(cat_data["components"]), 24)
        self.assertEqual(sorted(cat_data["templates"].keys()), ["architecture", "audit", "compare", "lab", "list", "simulator", "trend"])
        self.assertEqual(cat_data["templates"]["lab"]["requiredKeys"], ["figure"])
        self.assertEqual(set(cat_data["templates"]["lab"]["figures"]), {"radii", "spring", "ease"})
        self.assertEqual(cat_data["templates"]["lab"]["figures"]["spring"]["mass"]["step"], 0.1)
        self.assertEqual(cat_data["templates"]["trend"]["requiredKeys"], ["title", "values"])
        self.assertEqual(cat_data["templates"]["list"]["requiredKeys"], ["title", "items"])
        self.assertEqual(cat_data["templates"]["list"]["optionalKeys"], ["lang", "provenance", "provenanceKind"])
        self.assertIn("layout", cat_data["components"]["Tabs"]["allowedProps"])
        self.assertIn("values", cat_data["components"]["Plot"]["allowedProps"])

        list_res = run_executable(None, ["--list-templates"])
        self.assertEqual(list_res.returncode, 0, list_res.stderr)
        for name in cat_data["templates"]:
            self.assertIn(name, list_res.stdout)

        bad_tpl = run_executable(json.dumps({"template": "nope", "title": "x"}), ["--validate-only"])
        self.assertEqual(bad_tpl.returncode, 2)
        self.assertEqual(json.loads(bad_tpl.stderr)["error"]["code"], "UNKNOWN_TEMPLATE")

        tpl_payloads = {
            "lab": {"template": "lab", "figure": "radii", "params": {"outer": 16, "inset": 4}},
            "spring": {"template": "lab", "figure": "spring"},
            "ease": {"template": "lab", "figure": "ease", "params": {"duration": 1200}},
            "trend": {
                "template": "trend",
                "title": "Время ответа",
                "unit": "мс",
                "values": [None, 0.3, 0, None, -0.2, 0.1],
                "labels": ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб"],
            },
            "architecture": {
                "template": "architecture",
                "title": "АРХИТЕКТУРА",
                "preset": "flow",
                "provenance": "код",
                "metrics": [{"label": "Узлы", "value": 2, "unitForms": ["узел", "узла", "узлов"]}],
                "nodes": [
                    {"id": "a", "icon": "spec", "label": "Спека", "tag": "JSON", "detail": "Входной контракт"},
                    {"id": "b", "icon": "pixel", "label": "Рендер", "tag": "HTML", "detail": "Офлайн сборка"},
                ],
                "steps": [{"label": "Спека", "bars": [8]}, {"label": "HTML", "bars": [9]}],
                "footer": "Источник: тест",
            },
            "stages": {
                "template": "architecture", "title": "Путь письма",
                "nodes": [{"id": "request", "label": "Заявка", "detail": "На входе"},
                          {"id": "mail", "label": "Письмо", "detail": "Отправлено"}],
            },
            "compare": {
                "template": "compare",
                "title": "СРАВНЕНИЕ",
                "columns": ["Вариант", "Задержка", "Запросы", "Идентификатор"],
                "rows": [
                    ["А", "105,0 мс", "11 200", "10x"],
                    ["Б", "2,1 мс", "9\u00a0400", "2.0.1"],
                    ["В", "12,5 мс", "18\u202f500", "1.1"],
                    ["Г", "−0,05 мс", "990", "100x"],
                ],
                "scores": [{"label": "Вариант A", "value": 9, "text": "9/10"}],
                "verdictColumns": ["Шаг", "Вывод"],
                "verdictRows": [["Выбор", "Берём A"]],
            },
            "simulator": {
                "template": "simulator",
                "title": "СИМУЛЯТОР",
                "state": {"nodes": 3, "rps": 100},
                "derived": {"per_node": "rps / nodes"},
                "presets": [{"id": "base", "label": "База", "values": {"nodes": 3, "rps": 100}}],
                "sliders": [
                    {"label": "Узлы", "bind": "nodes", "min": 1, "max": 10, "step": 1, "unitForms": ["узел", "узла", "узлов"]},
                    {"label": "Нагрузка", "bind": "rps", "min": 50, "max": 500, "step": 50, "unit": " rps"},
                ],
                "metrics": [
                    {"label": "На узел", "formula": "per_node", "precision": 1, "unit": " rps", "accentWhen": "per_node > 100"},
                    {"label": "Кластер", "formula": "nodes", "unitForms": ["узел", "узла", "узлов"]},
                ],
                "plot": {"formula": "rps / x", "xVar": "x", "xMin": 1, "xMax": 10, "yMin": 0, "yMax": 500, "bindX": "nodes"},
                "copy": {"label": "Скопировать", "copiedLabel": "Готово", "stateKeys": ["nodes", "rps"]},
            },
            "audit": {
                "template": "audit",
                "title": "АУДИТ",
                "metrics": [{"label": "Находки", "value": 1, "unitForms": ["находка", "находки", "находок"], "accent": True}],
                "columns": ["Файл", "Статус"],
                "rows": [["app.py", "ok"]],
                "coverage": [{"label": "Тесты", "value": 9, "text": "9/10"}],
                "diff": {"before": {"tag": "БЫЛО", "lines": ["x = 1"]}, "after": {"tag": "СТАЛО", "lines": ["x = 2"]}},
            },
            "english": {
                "template": "audit", "lang": "en", "title": "Timing",
                "metrics": [{"label": "Runs", "value": 3}], "columns": ["Time"],
                "rows": [["1,001.2 ms"], ["3 ms"], ["18.5 ms"]],
            },
        }
        with tempfile.TemporaryDirectory() as tmp:
            rendered = []
            for tname, payload in tpl_payloads.items():
                out = Path(tmp) / f"tpl-{tname}.html"
                res = run_executable(json.dumps(payload), ["--mode", "t3", "--out", str(out)])
                self.assertEqual(res.returncode, 0, f"template {tname}: {res.stderr}")
                assert_exported_html(self, out.read_text(encoding="utf-8"), mode="t3")
                rendered.append(str(out))
            smoke = run_browser(rendered)
            self.assertEqual(smoke.returncode, 0, f"Template CDP smoke failed:\n{smoke.stdout}\n{smoke.stderr}")
            self.assertIn("BROWSER_SMOKE_OK", smoke.stdout)

    def test_lab_selects_only_reachable_drawings_and_escapes_title(self) -> None:
        spec = {"version": 2, "root": "a", "elements": {
            "a": {"type": "Blueprint", "props": {"figure": "radii", "title": "</script><b>title</b>"}},
            "b": {"type": "Blueprint", "props": {"figure": []}},
            "c": {"type": "Blueprint", "props": {"figure": "ease"}},
            "d": {"type": "Plot", "props": {"values": [0, 1]}},
        }}
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "drawing.html"
            res = run_executable(json.dumps(spec), ["--out", str(output)])
            self.assertEqual(res.returncode, 0, res.stderr)
            body = output.read_text(encoding="utf-8")
            for token in ("</script><b>", "function playback(", "function buildPlot(", "function timingCurve(", ".lab-bezier {"):
                self.assertNotIn(token, body)
            self.assertIn("figureBuilders.radii", body)
            res = run_executable('{"figure":"ease","lang":"en"}', ["--template", "lab", "--out", str(output)])
            self.assertEqual(res.returncode, 0, res.stderr)
            self.assertIn("<title>Sheet motion</title>", output.read_text(encoding="utf-8"))

    def test_compact_trend_is_offline_and_leaves_out_unrelated_builders(self) -> None:
        payload = {"title": "Тест", "values": [1, 2], "labels": ["</script><script>1</script>", "Вторая"]}
        for lang in ([], 1, 'en" onload="bad'):
            assert_validation_error(self, run_cli(json.dumps(payload | {"lang": lang}), ["--template", "trend", "--validate-only"]), "INVALID_SPEC")
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "trend.html"
            args = ["--template", "trend", "--out", str(path)]
            res = run_executable(json.dumps(payload), args)
            self.assertEqual(res.returncode, 0, res.stderr)
            html = path.read_text(encoding="utf-8")
            self.assertNotIn("<script>1</script>", html)
            assert_exported_html(self, html, mode="standalone")
            self.assertNotIn("function buildPixelCanvas(", html)
            self.assertNotIn("function buildSlider(", html)
            self.assertNotIn("function buildTable(", html)
            self.assertNotIn("function buildMatrix(", html)
            self.assertNotIn(".pixel-canvas {", html)
            self.assertNotIn(".em-table {", html)
            self.assertIn(".plot-guide {", html)
            for bad in ({"values": []}, {"unit": 23}, {"formula": "x"}):
                assert_validation_error(self, run_cli(json.dumps(payload | bad), [*args, "--validate-only"]), "INVALID_TEMPLATE")

    def test_unnamed_artwork_and_duplicate_details_are_omitted(self) -> None:
        from inset.templates import expand_template

        payload = {"template": "architecture", "title": "Flow", "nodes": [{"id": "a", "label": "Start"}]}
        elements = expand_template(payload)["elements"]
        self.assertEqual(elements["root"]["children"], ["top", "nodes"])
        self.assertNotIn("icon", elements["nodes"]["props"]["nodes"][0])
        self.assertEqual(run_cli(json.dumps(payload), ["--validate-only"]).returncode, 0)

    def test_plot_can_be_the_only_simulator_readout(self) -> None:
        from inset.templates import expand_template

        payload = {
            "template": "simulator", "title": "Load", "state": {"x": 1},
            "sliders": [{"label": "X", "bind": "x", "min": 1, "max": 5, "step": 1}],
            "plot": {"formula": "x", "xVar": "x", "bindX": "x", "xMin": 1, "xMax": 5, "yMin": 0, "yMax": 5},
        }
        expanded = expand_template(payload)
        self.assertEqual(expanded["elements"]["root"]["children"], ["top", "plot", "controls"])
        self.assertEqual(run_cli(json.dumps(payload), ["--validate-only"]).returncode, 0)
        for invalid in ({"metrics": []}, {"metrics": None}, {"plot": None}):
            assert_validation_error(self, run_cli(json.dumps(payload | invalid), ["--validate-only"]), "INVALID_TEMPLATE")
        payload.pop("plot")
        assert_validation_error(self, run_cli(json.dumps(payload), ["--validate-only"]), "INVALID_TEMPLATE")

    def test_list_template_and_tabs_list_validation(self) -> None:
        from inset.templates import expand_template

        expanded = expand_template({
            "template": "list",
            "title": "Заметки",
            "provenance": "код",
            "provenanceKind": "fact",
            "items": [
                {"title": "Размер", "detail": "Текст 14 px."},
                {"title": "Размер", "summary": "Кнопка", "group": "Действия", "detail": "Высота от 44 px."},
            ],
        })
        self.assertEqual(expanded["lang"], "ru")
        self.assertEqual(expanded["elements"]["top"]["type"], "Topbar")
        self.assertEqual(expanded["elements"]["top"]["props"]["bracket"], "Заметки")
        self.assertEqual(expanded["elements"]["top"]["props"]["provenance"], "код")
        tabs_props = expanded["elements"]["tabs"]["props"]
        self.assertEqual(tabs_props["layout"], "list")
        self.assertNotIn("bind", tabs_props)
        tabs = tabs_props["tabs"]
        self.assertEqual([t["label"] for t in tabs], ["Размер", "Размер"])
        self.assertEqual(len({t["id"] for t in tabs}), 2)
        self.assertEqual(len({t["child"] for t in tabs}), 2)
        self.assertNotIn("summary", tabs[0])
        self.assertNotIn("group", tabs[0])
        self.assertEqual(tabs[1]["summary"], "Кнопка")
        self.assertEqual(tabs[1]["group"], "Действия")
        self.assertEqual(expanded["elements"][tabs[0]["child"]], {"type": "Text", "props": {"variant": "note", "text": "Текст 14 px."}})
        self.assertEqual(expanded["elements"]["root"]["children"], ["top", "tabs"])

    def test_comparison_and_audit_keep_tab_label_casing(self) -> None:
        from inset.templates import expand_template

        cmp_doc = expand_template({
            "template": "compare",
            "title": "Сравнение",
            "columns": ["K", "V"],
            "rows": [["a", "1"]],
            "verdictColumns": ["Step", "Decision"],
            "verdictRows": [["Pick", "A"]],
            "compareTab": "API Diff",
            "verdictTab": "Go / No-Go",
        })
        self.assertEqual([t["label"] for t in cmp_doc["elements"]["tabs"]["props"]["tabs"]], ["API Diff", "Go / No-Go"])
        cmp_default = expand_template({
            "template": "compare", "lang": "en", "title": "Cmp",
            "columns": ["K"], "rows": [["a"]], "verdictColumns": ["V"], "verdictRows": [["b"]],
        })
        self.assertEqual([t["label"] for t in cmp_default["elements"]["tabs"]["props"]["tabs"]], ["Compare", "Verdict"])
        aud_doc = expand_template({
            "template": "audit",
            "title": "Audit",
            "lang": "en",
            "metrics": [{"label": "Hits", "value": 1}],
            "columns": ["File"],
            "rows": [["a.py"]],
            "coverage": [{"label": "Tests", "value": 9}],
            "diff": {"before": {"tag": "OLD", "lines": ["1"]}, "after": {"tag": "NEW", "lines": ["2"]}},
            "findingsTab": "P0 Bugs",
            "coverageTab": "E2E",
            "diffTab": "PR #12",
        })
        self.assertEqual([t["label"] for t in aud_doc["elements"]["tabs"]["props"]["tabs"]], ["P0 Bugs", "E2E", "PR #12"])

    def test_list_text_escapes_inert_script_and_roundtrips(self) -> None:
        hostile = "</script><img src=x onerror=alert(1)><!--<script>alert(2)</script>\u2028\u2029"
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "list-xss.html"
            payload = {
                "title": hostile,
                "provenance": hostile,
                "items": [{"title": hostile, "summary": hostile, "group": hostile, "detail": hostile}],
            }
            res = run_executable(json.dumps(payload), ["--template", "list", "--out", str(out)])
            self.assertEqual(res.returncode, 0, res.stderr)
            html = out.read_text(encoding="utf-8")
            self.assertNotIn("<img src=x", html)
            self.assertNotIn("<!--<script>alert(2)</script>", html)
            assert_exported_html(self, html, mode="standalone")
            marker = '<script type="application/json" id="iui-v2-data">'
            raw_json = html.split(marker, 1)[1].split("</script>", 1)[0]
            self.assertNotIn("</script>", raw_json)
            parsed = json.loads(raw_json)
            self.assertEqual(parsed["elements"]["tabs"]["props"]["tabs"][0]["label"], hostile)
            self.assertEqual(parsed["elements"]["tabs"]["props"]["tabs"][0]["summary"], hostile)
            self.assertEqual(parsed["elements"]["tabs"]["props"]["tabs"][0]["group"], hostile)
            self.assertEqual(parsed["elements"]["top"]["props"]["provenance"], hostile)

    def test_rejects_malformed_list_templates(self) -> None:
        item = {"title": "A", "detail": "B"}
        base = {"template": "list", "title": "Notes", "items": [item]}
        malformed = [
            {"title": "   "}, {"title": 123}, {"items": []}, {"items": "bad"},
            {"extra": 1}, {"_evil": 1}, {"provenance": "   "}, {"provenance": 123},
        ]
        for value in ("bad", {"title": "A"}, {"detail": "B"}):
            malformed.append({"items": [value]})
        for key, value in (
            ("title", "  "), ("detail", ""), ("detail", 5), ("summary", ""), ("summary", None),
            ("group", "   "), ("group", 1), ("extra", "x"), ("_id", "x"),
        ):
            malformed.append({"items": [{**item, key: value}]})
        cases = [(change, "INVALID_TEMPLATE") for change in malformed]
        cases.extend([({"provenanceKind": "guess"}, "INVALID_PROP"), ({"lang": "fr"}, "INVALID_SPEC")])
        for change, code in cases:
            with self.subTest(change=change):
                assert_validation_error(self, run_cli(json.dumps(base | change), ["--validate-only"]), code)
        mismatch = json.dumps(base | {"template": "trend"})
        assert_validation_error(self, run_cli(mismatch, ["--template", "list", "--validate-only"]), "INVALID_TEMPLATE")

    def test_raw_tabs_list_metadata_and_compatibility(self) -> None:
        def tabs(props: dict[str, Any]) -> subprocess.CompletedProcess[str]:
            doc = {
                "version": 2, "root": "t", "state": {"tab": "a"},
                "elements": {"t": {"type": "Tabs", "props": props}, "c": {"type": "Text", "props": {"text": "ok"}}},
            }
            return run_cli(json.dumps(doc), ["--validate-only"])

        child = {"id": "a", "child": "c"}
        base = {"tabs": [child]}
        entry = {**child, "label": "Alpha", "summary": "S", "group": "G", "provenance": "code", "provenanceKind": "fact", "bracket": "Alpha"}
        valid = {"layout": "list", "bind": "tab", "tabs": [entry]}
        for props in (base, {**base, "bind": "tab", "layout": "tabs"}, valid):
            result = tabs(props)
            self.assertEqual(result.returncode, 0, result.stderr)
        invalid = [{**base, "layout": kind} for kind in ("grid", 123, "", "list")]
        for key, value in (
            ("label", "   "), ("label", 42), ("summary", ""), ("summary", None), ("group", 7),
            ("provenance", "  "), ("provenance", None), ("bracket", ""), ("provenanceKind", "bad"),
        ):
            invalid.append({**valid, "tabs": [{**entry, key: value}]})
        invalid.extend([{"layout": "tabs", "tabs": [{**entry, "summary": "  "}]}, {"tabs": [{**entry, "group": None}]}])
        for props in invalid:
            with self.subTest(props=props):
                assert_validation_error(self, tabs(props), "INVALID_PROP")

    def test_template_and_plural_negative_edge_cases(self) -> None:
        from inset.plural import format_count, plural_form

        ru_forms = ("файл", "файла", "файлов")
        self.assertEqual(plural_form(1.0000000001, ru_forms), "файл")
        self.assertEqual(plural_form(2.0000000001, ru_forms), "файла")
        self.assertEqual(format_count(True, ru_forms, sign=True), "True файлов")
        with self.assertRaises(ValueError):
            plural_form(float("nan"), ("only_one",))

        empty_tpl_cli = run_executable(json.dumps({"title": "X"}), ["--template", "", "--validate-only"])
        self.assertEqual(empty_tpl_cli.returncode, 2)
        self.assertEqual(json.loads(empty_tpl_cli.stderr)["error"]["code"], "UNKNOWN_TEMPLATE")

        base_sim = {
            "template": "simulator",
            "title": "SIM",
            "state": {"x": 1},
            "sliders": [{"label": "X", "bind": "x", "min": 1, "max": 5, "step": 1}],
            "metrics": [{"label": "M", "formula": "x"}],
        }
        base_arch = {"template": "architecture", "title": "ARCH", "nodes": [{"id": "a", "label": "A"}]}
        base_cmp = {"template": "compare", "title": "CMP", "columns": ["K", "V"], "rows": [["a", "1"]]}
        base_aud = {"template": "audit", "title": "AUD", "metrics": [{"label": "M", "value": "1"}], "columns": ["F"], "rows": [["a"]]}

        bad_payloads = [
            ({**base_sim, "plot": 123}, "INVALID_TEMPLATE"),
            ({**base_sim, "plot": [["a", 1]]}, "INVALID_TEMPLATE"),
            ({**base_sim, "grid": "bad"}, "INVALID_TEMPLATE"),
            ({**base_sim, "copy": True}, "INVALID_TEMPLATE"),
            ({**base_sim, "plot": {}}, "INVALID_PROP"),
            ({**base_aud, "diff": 123}, "INVALID_TEMPLATE"),
            ({**base_aud, "diff": {}}, "INVALID_PROP"),
            ({**base_arch, "bogus": 1}, "INVALID_TEMPLATE"),
            ({**base_arch, "_evil": 1}, "INVALID_TEMPLATE"),
            ({**base_arch, "nodes": [{"id": "a", "label": "A", "details": "typo"}]}, "INVALID_TEMPLATE"),
            ({**base_arch, "nodes": [{"id": "a", "label": "A", "_bitmap": []}]}, "INVALID_TEMPLATE"),
            ({**base_arch, "nodes": [{"id": "dup", "label": "1"}, {"id": "dup", "label": "2"}]}, "INVALID_TEMPLATE"),
            ({**base_arch, "nodes": [{"id": "   ", "label": "Blank"}]}, "INVALID_TEMPLATE"),
            ({**base_arch, "footer": 123}, "INVALID_TEMPLATE"),
            ({**base_arch, "provenance": {"a": 1}}, "INVALID_TEMPLATE"),
            ({**base_cmp, "verdictColumns": ["A", "B"]}, "INVALID_TEMPLATE"),
            ({**base_cmp, "verdictColumns": ["A"], "verdictRows": [["1"]], "compareTab": 99}, "INVALID_TEMPLATE"),
            (
                {
                    "version": 2,
                    "root": "n",
                    "state": {"x": "a"},
                    "elements": {"n": {"type": "PixelNodes", "props": {"bind": "x", "nodes": [{"id": "a"}, {"id": "a"}]}}},
                },
                "INVALID_PROP",
            ),
            (
                {
                    "version": 2,
                    "root": "m",
                    "elements": {"m": {"type": "Metric", "props": {"label": "M", "value": 1, "unitForms": ["   ", "b"]}}},
                },
                "INVALID_PROP",
            ),
            (
                {
                    "version": 2,
                    "root": "m",
                    "elements": {"m": {"type": "Metric", "props": {"label": "M", "value": 1, "unitForms": ["only_one"]}}},
                },
                "INVALID_PROP",
            ),
        ]
        for idx, (payload, exp_code) in enumerate(bad_payloads):
            res = run_cli(json.dumps(payload), ["--validate-only"])
            self.assertEqual(res.returncode, 2, f"case #{idx} returned {res.returncode}: {res.stderr}")
            err = json.loads(res.stderr)
            self.assertEqual(err["error"]["code"], exp_code, f"case #{idx}: {err}")

    def test_exported_html_dark_theme_and_mode_parity(self) -> None:
        raw = json.dumps(make_v2_demo_spec())
        with tempfile.TemporaryDirectory() as tmp:
            out_default = Path(tmp) / "default.html"
            out_standalone = Path(tmp) / "standalone.html"
            out_t3 = Path(tmp) / "t3.html"
            for out, args in (
                (out_default, []),
                (out_standalone, ["--mode", "standalone"]),
                (out_t3, ["--mode", "t3"]),
            ):
                res = run_executable(raw, [*args, "--out", str(out)])
                self.assertEqual(res.returncode, 0, f"{out.name}: {res.stderr}")
            html_default = out_default.read_text(encoding="utf-8")
            html_standalone = out_standalone.read_text(encoding="utf-8")
            html_t3 = out_t3.read_text(encoding="utf-8")
            self.assertEqual(html_default, html_standalone)
            assert_exported_html(self, html_default, mode="standalone")
            assert_exported_html(self, html_t3, mode="t3")
            mod = subprocess.run(
                [sys.executable, "-m", "inset", "--catalog-json"],
                cwd=ROOT,
                text=True,
                capture_output=True,
                check=True,
            )
            cli = run_executable(None, ["--catalog-json"])
            self.assertEqual(json.loads(mod.stdout), json.loads(cli.stdout))


if __name__ == "__main__":
    unittest.main()
