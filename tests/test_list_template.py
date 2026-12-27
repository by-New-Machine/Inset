"""Tests for compact list template expansion, validation, and CLI/API behavior."""

from __future__ import annotations

import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from inset import (
    IuiError,
    build_html,
    expand_template,
    format_catalog_json,
    format_templates_text,
    validate_spec,
)
from tests.fixtures import assert_exported_html


def _cli(payload: str, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "inset", *args],
        cwd=ROOT,
        input=payload,
        text=True,
        capture_output=True,
        check=False,
    )


def _list_doc(item: dict[str, Any], **extra: Any) -> dict[str, Any]:
    return {"template": "list", "title": "Guide", "items": [item], **extra}


INVALID_CASES: list[tuple[str, dict[str, Any]]] = [
    # Missing / ambiguous selectors
    ("empty_detail", {"title": "A", "detail": {}}),
    ("title_only", {"title": "A", "detail": {"title": "X"}}),
    ("labels_only", {"title": "A", "detail": {"labels": ["a"]}}),
    ("params_only", {"title": "A", "detail": {"params": {"outer": 12}}}),
    ("formulas_only", {"title": "A", "detail": {"formulas": ["a = b"]}}),
    ("values_and_figure", {"title": "A", "detail": {"values": [1], "figure": "radii"}}),
    ("values_and_steps", {"title": "A", "detail": {"values": [1], "steps": [{"label": "S"}]}}),
    ("figure_and_steps", {"title": "A", "detail": {"figure": "radii", "steps": [{"label": "S"}]}}),
    ("all_three", {"title": "A", "detail": {"values": [1], "figure": "radii", "steps": [{"label": "S"}]}}),
    # Nested templates, recursive layouts, formula code, raw elements
    ("nested_trend", {"title": "A", "detail": {"template": "trend", "values": [1]}}),
    ("nested_trend_values", {"title": "A", "detail": {"template": "trend", "title": "X", "values": [1]}}),
    ("nested_list", {"title": "A", "detail": {"template": "list", "title": "X", "items": []}}),
    ("recursive_layout", {"title": "A", "detail": {"layout": "list", "tabs": []}}),
    ("raw_component", {"title": "A", "detail": {"type": "Plot", "props": {"values": [1]}}}),
    ("formula_only", {"title": "A", "detail": {"formula": "x + 1"}}),
    ("plot_formula_mix", {"title": "A", "detail": {"values": [1], "formula": "x + 1"}}),
    ("plot_xvar", {"title": "A", "detail": {"values": [1], "xVar": "x"}}),
    ("plot_bindx", {"title": "A", "detail": {"values": [1], "bindX": "x"}}),
    # Internal / extra keys
    ("detail_internal", {"title": "A", "detail": {"_ast": []}}),
    ("plot_internal", {"title": "A", "detail": {"values": [1], "_ast": []}}),
    ("plot_yunit_extra", {"title": "A", "detail": {"values": [1], "yUnit": "ms"}}),
    ("figure_internal", {"title": "A", "detail": {"figure": "radii", "_controls": {}}}),
    ("figure_extra_unit", {"title": "A", "detail": {"figure": "radii", "unit": "px"}}),
    ("steps_extra_title", {"title": "A", "detail": {"steps": [{"label": "S"}], "title": "X"}}),
    ("steps_internal", {"title": "A", "detail": {"steps": [{"label": "S"}], "_x": 1}}),
    ("step_extra_key", {"title": "A", "detail": {"steps": [{"label": "S", "extra": 1}]}}),
    ("step_internal_key", {"title": "A", "detail": {"steps": [{"label": "S", "_id": 1}]}}),
    # Bad plot values / labels / unit / title
    ("plot_empty_values", {"title": "A", "detail": {"values": []}}),
    ("plot_all_null", {"title": "A", "detail": {"values": [None, None]}}),
    ("plot_bool_value", {"title": "A", "detail": {"values": [True]}}),
    ("plot_str_value", {"title": "A", "detail": {"values": ["0"]}}),
    ("plot_nan", {"title": "A", "detail": {"values": [float("nan")]}}),
    ("plot_too_precise", {"title": "A", "detail": {"values": [0.0000001]}}),
    ("plot_too_large", {"title": "A", "detail": {"values": [1e9 + 1]}}),
    ("plot_too_many", {"title": "A", "detail": {"values": [1] * 257}}),
    ("plot_label_mismatch", {"title": "A", "detail": {"values": [1, 2], "labels": ["only"]}}),
    ("plot_blank_label", {"title": "A", "detail": {"values": [1], "labels": ["   "]}}),
    ("plot_null_label", {"title": "A", "detail": {"values": [1], "labels": [None]}}),
    ("plot_labels_null", {"title": "A", "detail": {"values": [1], "labels": None}}),
    ("plot_blank_unit", {"title": "A", "detail": {"values": [1], "unit": "   "}}),
    ("plot_null_unit", {"title": "A", "detail": {"values": [1], "unit": None}}),
    ("plot_blank_title", {"title": "A", "detail": {"values": [1], "title": ""}}),
    ("plot_null_title", {"title": "A", "detail": {"values": [1], "title": None}}),
    # Bad figure / params / title
    ("figure_unknown", {"title": "A", "detail": {"figure": "chart"}}),
    ("figure_non_str", {"title": "A", "detail": {"figure": []}}),
    ("figure_params_null", {"title": "A", "detail": {"figure": "radii", "params": None}}),
    ("figure_params_unknown", {"title": "A", "detail": {"figure": "radii", "params": {"other": 1}}}),
    ("figure_params_bool", {"title": "A", "detail": {"figure": "radii", "params": {"outer": False}}}),
    ("figure_params_range", {"title": "A", "detail": {"figure": "radii", "params": {"outer": 99}}}),
    ("figure_blank_title", {"title": "A", "detail": {"figure": "radii", "title": "  "}}),
    ("figure_null_title", {"title": "A", "detail": {"figure": "radii", "title": None}}),
    # Bad steps / bars / formulas
    ("steps_empty", {"title": "A", "detail": {"steps": []}}),
    ("steps_null", {"title": "A", "detail": {"steps": None}}),
    ("steps_non_obj", {"title": "A", "detail": {"steps": ["Parse"]}}),
    ("step_missing_label", {"title": "A", "detail": {"steps": [{"bars": [1]}]}}),
    ("step_blank_label", {"title": "A", "detail": {"steps": [{"label": "   "}]}}),
    ("step_non_str_label", {"title": "A", "detail": {"steps": [{"label": 1}]}}),
    ("step_bars_null", {"title": "A", "detail": {"steps": [{"label": "S", "bars": None}]}}),
    ("step_bars_str", {"title": "A", "detail": {"steps": [{"label": "S", "bars": "123"}]}}),
    ("step_bars_obj", {"title": "A", "detail": {"steps": [{"label": "S", "bars": [{"formula": "x"}]}]}}),
    ("step_bar_bool_true", {"title": "A", "detail": {"steps": [{"label": "S", "bars": [True]}]}}),
    ("step_bar_bool_false", {"title": "A", "detail": {"steps": [{"label": "S", "bars": [False]}]}}),
    ("step_bar_str", {"title": "A", "detail": {"steps": [{"label": "S", "bars": ["2"]}]}}),
    ("step_bar_null", {"title": "A", "detail": {"steps": [{"label": "S", "bars": [None]}]}}),
    ("step_bar_list", {"title": "A", "detail": {"steps": [{"label": "S", "bars": [[]]}]}}),
    ("step_bar_nan", {"title": "A", "detail": {"steps": [{"label": "S", "bars": [float("nan")]}]}}),
    ("step_bar_inf", {"title": "A", "detail": {"steps": [{"label": "S", "bars": [float("inf")]}]}}),
    ("step_bar_ninf", {"title": "A", "detail": {"steps": [{"label": "S", "bars": [float("-inf")]}]}}),
    ("step_bar_overflow", {"title": "A", "detail": {"steps": [{"label": "S", "bars": [10**400]}]}}),
    ("formulas_null", {"title": "A", "detail": {"steps": [{"label": "S"}], "formulas": None}}),
    ("formulas_str", {"title": "A", "detail": {"steps": [{"label": "S"}], "formulas": "a = b"}}),
    ("formulas_blank", {"title": "A", "detail": {"steps": [{"label": "S"}], "formulas": ["  "]}}),
    ("formulas_int", {"title": "A", "detail": {"steps": [{"label": "S"}], "formulas": [1]}}),
    ("formulas_obj", {"title": "A", "detail": {"steps": [{"label": "S"}], "formulas": [{"op": "+"}]}}),
    # Bad item provenance
    ("item_prov_blank", {"title": "A", "detail": "ok", "provenance": "  "}),
    ("item_prov_null", {"title": "A", "detail": "ok", "provenance": None}),
    ("item_prov_int", {"title": "A", "detail": "ok", "provenance": 1}),
    ("item_kind_bad", {"title": "A", "detail": "ok", "provenanceKind": "guess"}),
    ("item_kind_null", {"title": "A", "detail": "ok", "provenanceKind": None}),
    ("item_kind_bool", {"title": "A", "detail": "ok", "provenanceKind": True}),
]


class ListTemplateTest(unittest.TestCase):
    def test_catalog_documents_compact_detail_forms(self) -> None:
        cat = json.loads(format_catalog_json())["templates"]["list"]
        self.assertEqual(cat["requiredKeys"], ["title", "items"])
        self.assertEqual(cat["optionalKeys"], ["lang", "provenance", "provenanceKind"])
        for token in ("values", "labels?", "unit?", "figure", "params?", "steps", "formulas?", "provenance?", "provenanceKind?"):
            self.assertIn(token, cat["summary"])
        self.assertIn(cat["summary"], format_templates_text())

    def test_text_compatibility_and_top_level_provenance(self) -> None:
        bare = _list_doc({"title": "Spacing", "summary": "8px grid", "group": "Layout", "detail": "Use 8px steps."})
        self.assertEqual(
            expand_template(bare),
            {
                "version": 2,
                "lang": "ru",
                "title": "Guide",
                "root": "tabs",
                "elements": {
                    "row_0": {"type": "Text", "props": {"variant": "note", "text": "Use 8px steps."}},
                    "tabs": {"type": "Tabs", "props": {"layout": "list", "tabs": [{"id": "item_0", "label": "Spacing", "child": "row_0", "summary": "8px grid", "group": "Layout"}]}},
                },
            },
        )
        assert_exported_html(self, build_html(bare))

        sourced = _list_doc({"title": "Spacing", "detail": "Use 8px steps."}, provenance="spec", provenanceKind="fact")
        expanded = expand_template(sourced)
        self.assertEqual(expanded["root"], "root")
        self.assertEqual(expanded["elements"]["top"]["props"], {"bracket": "Guide", "provenanceKind": "fact", "provenance": "spec"})
        self.assertNotIn("provenance", expanded["elements"]["tabs"]["props"]["tabs"][0])
        assert_exported_html(self, build_html(sourced))

    def test_compact_modes_expansion_and_provenance(self) -> None:
        doc = {
            "template": "list",
            "lang": "en",
            "title": "Mixed",
            "items": [
                {"title": "Latency", "summary": "4 slots", "detail": {"values": [None, 0, 0.0, -1.25], "labels": ["Mon", "Tue", "Wed", "Thu"], "unit": " ms"}, "provenanceKind": "estimate"},
                {"title": "Errors", "detail": {"values": [0, 2], "title": "Daily error count"}, "provenance": "docs/a.md"},
                {"title": "Corners", "detail": {"figure": "radii", "params": {"outer": 20, "inset": 4}}, "provenance": "model v1", "provenanceKind": "sim"},
                {"title": "Bounce", "detail": {"figure": "spring", "title": "Custom spring"}},
                {"title": "Pipeline", "group": "Flow", "detail": {"steps": [{"label": "Parse", "bars": [0, 3.5]}, {"label": "Render"}], "formulas": ["total = parse + render"]}},
            ],
        }
        snapshot = copy.deepcopy(doc)
        expanded = expand_template(doc)
        validate_spec(doc)
        en_html = build_html(doc)
        self.assertEqual(doc, snapshot)

        els = expanded["elements"]
        self.assertEqual(expanded["root"], "tabs")
        self.assertNotIn("top", els)
        self.assertEqual(els["row_0"], {"type": "Plot", "props": {"values": [None, 0, 0.0, -1.25], "labels": ["Mon", "Tue", "Wed", "Thu"], "yUnit": " ms", "title": "Latency"}})
        self.assertEqual(els["row_1"], {"type": "Plot", "props": {"values": [0, 2], "title": "Daily error count"}})
        self.assertEqual(els["row_2"], {"type": "Blueprint", "props": {"figure": "radii", "params": {"outer": 20, "inset": 4}}})
        self.assertEqual(els["row_3"], {"type": "Blueprint", "props": {"figure": "spring", "title": "Custom spring"}})
        self.assertEqual(els["row_4"], {"type": "Blueprint", "props": {"steps": [{"label": "Parse", "bars": [0, 3.5]}, {"label": "Render"}], "formulas": ["total = parse + render"]}})
        self.assertTrue(all(not k.startswith("_") for k in els["row_2"]["props"]))

        tabs = els["tabs"]["props"]["tabs"]
        self.assertEqual(tabs[0]["provenanceKind"], "estimate")
        self.assertNotIn("provenance", tabs[0])
        self.assertEqual(tabs[1]["provenance"], "docs/a.md")
        self.assertNotIn("provenanceKind", tabs[1])
        self.assertEqual((tabs[2]["provenance"], tabs[2]["provenanceKind"]), ("model v1", "sim"))

        # Output must not alias input containers.
        doc["items"][0]["detail"]["values"].append(9)
        doc["items"][0]["detail"]["labels"].append("Fri")
        doc["items"][2]["detail"]["params"]["outer"] = 30
        doc["items"][4]["detail"]["steps"][0]["bars"].append(9)
        doc["items"][4]["detail"]["formulas"].append("extra")
        self.assertEqual(els["row_0"]["props"]["values"], [None, 0, 0.0, -1.25])
        self.assertEqual(els["row_0"]["props"]["labels"], ["Mon", "Tue", "Wed", "Thu"])
        self.assertEqual(els["row_2"]["props"]["params"]["outer"], 20)
        self.assertEqual(els["row_4"]["props"]["steps"][0]["bars"], [0, 3.5])
        self.assertEqual(els["row_4"]["props"]["formulas"], ["total = parse + render"])

        self.assertIn("Nested radii", en_html)
        self.assertIn("function buildBlueprint(", en_html)
        self.assertIn("Вложенные радиусы", build_html({**snapshot, "lang": "ru"}))
        assert_exported_html(self, en_html)

    def test_rejects_invalid_detail_shapes_in_process(self) -> None:
        for label, item in INVALID_CASES:
            with self.subTest(case=label):
                with self.assertRaises(IuiError) as caught:
                    expand_template(_list_doc(item))
                self.assertTrue(caught.exception.path.startswith("$.items[0]"), f"{label}: {caught.exception.path}")
                self.assertTrue(caught.exception.message.strip(), label)
                self.assertTrue(caught.exception.hint.strip(), label)

    def test_python_key_error_names_the_actual_problem(self) -> None:
        for detail in ({1: "x"}, {"steps": [{"label": "Check", 2: True}]}):
            with self.assertRaises(IuiError) as err:
                expand_template(_list_doc({"title": "Keys", "detail": detail}))
            self.assertIn("string", err.exception.hint)
        node = {"id": "test", 1: "x"}
        with self.assertRaises(IuiError) as err:
            expand_template({"template": "architecture", "title": "Keys", "nodes": [node]})
        self.assertIn("string", err.exception.hint)

    def test_raw_blueprint_bars_contract_unchanged(self) -> None:
        raw = {
            "version": 2,
            "root": "bp",
            "elements": {
                "bp": {"type": "Blueprint", "props": {"steps": [{"label": "S", "bars": [1, 2.5, "inf", "-inf", "nan", "bad", None]}]}}
            },
        }
        validated = validate_spec(raw)
        self.assertEqual(validated["elements"]["bp"]["props"]["steps"][0]["bars"], [1, 2.5, "inf", "-inf", "nan", "bad", None])

    def test_representative_cli_valid_and_invalid(self) -> None:
        hostile = "</script><img src=x onerror=alert(1)>"
        doc = {
            "title": "Mixed guide",
            "lang": "en",
            "items": [
                {"title": "Note", "detail": hostile, "provenance": hostile, "provenanceKind": "fact"},
                {"title": "Trend", "detail": {"values": [None, 0, 1.5], "labels": ["a", "b", "c"], "unit": " s"}},
                {"title": "Radii", "detail": {"figure": "radii", "params": {"outer": 18, "inset": 6}}},
                {"title": "Flow", "detail": {"steps": [{"label": "One", "bars": [2]}, {"label": "Two"}]}},
            ],
        }
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "mixed.html"
            res = _cli(json.dumps(doc), "--template", "list", "--out", str(out))
            self.assertEqual(res.returncode, 0, res.stderr)
            html = out.read_text(encoding="utf-8")
            self.assertNotIn("<img src=x", html)
            assert_exported_html(self, html)
            marker = '<script type="application/json" id="iui-v2-data">'
            payload = json.loads(html.split(marker, 1)[1].split("</script>", 1)[0])
            self.assertEqual([payload["elements"][f"row_{i}"]["type"] for i in range(4)], ["Text", "Plot", "Blueprint", "Blueprint"])

        bad_cli = [
            ("mixed_mode", _list_doc({"title": "A", "detail": {"values": [1], "figure": "radii"}}), "INVALID_TEMPLATE", "$.items[0].detail"),
            ("nested_tpl", _list_doc({"title": "A", "detail": {"template": "trend", "values": [1]}}), "INVALID_TEMPLATE", "$.items[0].detail.template"),
            ("nested_tpl_only", _list_doc({"title": "A", "detail": {"template": "list", "items": []}}), "INVALID_TEMPLATE", "$.items[0].detail"),
            ("bad_bar_bool", _list_doc({"title": "A", "detail": {"steps": [{"label": "S", "bars": [True]}]}}), "INVALID_TEMPLATE", "$.items[0].detail.steps[0].bars[0]"),
            ("bad_figure", _list_doc({"title": "A", "detail": {"figure": "chart"}}), "INVALID_PROP", "$.items[0].detail.figure"),
            ("bad_kind", _list_doc({"title": "A", "detail": "ok", "provenanceKind": "guess"}), "INVALID_PROP", "$.items[0].provenanceKind"),
        ]
        for label, payload, code, path in bad_cli:
            with self.subTest(cli=label):
                res = _cli(json.dumps(payload), "--validate-only")
                self.assertEqual(res.returncode, 2, res.stderr)
                err = json.loads(res.stderr)["error"]
                self.assertEqual((err["code"], err["path"]), (code, path))

        mismatch = _cli(json.dumps({**doc, "template": "list"}), "--template", "trend", "--validate-only")
        self.assertEqual(mismatch.returncode, 2)
        self.assertEqual(json.loads(mismatch.stderr)["error"]["code"], "INVALID_TEMPLATE")


if __name__ == "__main__":
    unittest.main()
