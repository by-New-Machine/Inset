"""Public examples exercise the source checkout, Python API and standalone pages."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from inset import (
    IuiError,
    build_html,
    format_catalog_json,
    parse_json_strict,
    validate_spec,
)
from inset.io_safe import MAX_INPUT_BYTES
from tests.browser import run_browser
from tests.fixtures import assert_exported_html, make_v2_demo_spec

ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = ROOT / "examples"


class ExampleTests(unittest.TestCase):
    def test_composition_in_readme_renders_and_reuses_builders(self) -> None:
        instructions = (ROOT / "README.md").read_text(encoding="utf-8")
        spec = json.loads(instructions.split("```json\n", 1)[1].split("```", 1)[0])
        page = build_html(spec)
        self.assertIn("function buildSlider(", page)
        self.assertNotIn("function buildPlot(", page)
        spec["elements"]["panel"]["children"].append("history")
        spec["elements"]["history"] = {
            "type": "Tabs", "props": {"layout": "list", "tabs": [
                {"id": tab, "label": tab, "child": tab} for tab in ("intro", "first", "second")
            ]},
        }
        spec["elements"]["intro"] = {"type": "Blueprint", "props": {"figure": "radii"}}
        for key in ("first", "second"):
            spec["elements"][key] = {"type": "Plot", "props": {"values": [30, 25]}}
        mixed = build_html(spec)
        for name in ("buildPlot", "buildSlider", "stepper", "radiiEquation"):
            self.assertEqual(mixed.count(f"function {name}("), 1)
        for name in ("playback", "timingCurve", "buildTable"):
            self.assertNotIn(f"function {name}(", mixed)

    def test_surface_is_part_of_stack_and_requires_an_explicit_value(self) -> None:
        props = {"surface": "panel"}
        spec = {"version": 2, "root": "s", "elements": {
            "s": {"type": "Stack", "props": props, "children": ["m"]},
            "m": {"type": "Metric", "props": {"value": 500, "unit": " MB"}},
        }}
        self.assertEqual(validate_spec(spec)["elements"]["s"]["props"]["surface"], "panel")
        for bad in ("white", False, {}):
            props["surface"] = bad
            with self.assertRaises(IuiError) as err:
                validate_spec(spec)
            self.assertEqual(err.exception.path, "$.elements.s.props.surface")

    def test_validation_and_rendering_preserve_nested_inputs(self) -> None:
        template = json.loads((EXAMPLES / "audit.json").read_text(encoding="utf-8"))
        template["coverage"] = [{"label": "Score", "formula": "1 + 2"}]
        template["rows"][0][2] = {"formula": "3 * 2"}
        for name, spec in (("document", make_v2_demo_spec()), ("template", template)):
            with self.subTest(input=name):
                original = json.dumps(spec)
                validate_spec(spec)
                self.assertEqual(spec, json.loads(original))
                for mode in ("embed", "standalone"):
                    self.assertEqual(build_html(spec, mode), build_html(json.loads(original), mode))
                self.assertEqual(spec, json.loads(original))

    def test_examples_cover_catalog_and_match_cli(self) -> None:
        templates = set()
        with tempfile.TemporaryDirectory() as work:
            for src in sorted(EXAMPLES.glob("*.json")):
                with self.subTest(example=src.name):
                    spec = parse_json_strict(src.read_bytes())
                    if "template" in spec:
                        templates.add(spec["template"])
                    self.assertEqual(validate_spec(spec)["version"], 2)
                    page = build_html(spec)
                    assert_exported_html(self, page)
                    out = Path(work) / (src.stem + ".html")
                    result = subprocess.run(
                        [sys.executable, "-m", "inset", "-i", str(src), "-o", str(out)],
                        cwd=ROOT, capture_output=True, text=True, check=True,
                    )
                    self.assertEqual(Path(result.stdout.strip()), out.resolve())
                    self.assertEqual(out.read_text(encoding="utf-8"), page)
        self.assertEqual(templates, set(json.loads(format_catalog_json())["templates"]))

    def test_standalone_examples_run_offline(self) -> None:
        with tempfile.TemporaryDirectory() as work:
            pages = []
            for src in sorted(EXAMPLES.glob("*.json")):
                out = Path(work) / (src.stem + ".html")
                out.write_text(build_html(parse_json_strict(src.read_bytes())), encoding="utf-8")
                pages.append(str(out))
            smoke = run_browser(pages)
            self.assertEqual(smoke.returncode, 0, smoke.stdout + smoke.stderr)
            self.assertIn("BROWSER_SMOKE_OK", smoke.stdout)

    def test_embed_and_standalone_from_outside_checkout(self) -> None:
        src = EXAMPLES / "guide.json"
        doc = parse_json_strict(src.read_bytes())
        embed = build_html(doc, mode="embed")
        self.assertEqual(embed, build_html(doc, mode="t3"))
        self.assertNotEqual(embed, build_html(doc))
        with tempfile.TemporaryDirectory() as work:
            for mode in ("embed", "standalone"):
                with self.subTest(mode=mode):
                    subprocess.run(
                        [str(ROOT / "bin" / "inset"), "--mode", mode, "-o", "guide.html"],
                        input=src.read_bytes(), cwd=work, check=True, capture_output=True,
                    )
                    self.assertEqual((Path(work) / "guide.html").read_text(encoding="utf-8"), build_html(doc, mode))
        with self.assertRaises(ValueError):
            build_html(doc, mode="invalid")

    def test_direct_parser_enforces_the_same_input_limit_as_the_cli(self) -> None:
        payload = b"{}" + b" " * (MAX_INPUT_BYTES - 2)
        self.assertEqual(parse_json_strict(payload), {})
        with self.assertRaises(IuiError) as caught:
            parse_json_strict(payload + b" ")
        self.assertEqual(caught.exception.code, "LIMIT_EXCEEDED")
