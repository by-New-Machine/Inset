"""Validation must cover every control that can write the plot cursor."""

from __future__ import annotations

import unittest

from inset import IuiError, validate_spec


def plot_spec(*, extra=None, **changes):
    props = {"formula": "t", "xVar": "t", "bindX": "x", "xMin": 0, "xMax": 10, "yMin": 0, "yMax": 10}
    siblings = {"plot": {"type": "Plot", "props": {**props, **changes}}, **(extra or {})}
    elements = {"root": {"type": "Stack", "children": list(siblings)}, **siblings}
    return {"version": 2, "root": "root", "state": {"x": 5}, "elements": elements}


def readout(formula):
    return {"type": "FormulaValue", "props": {"formula": formula}}


class PlotBindingTests(unittest.TestCase):
    def test_numeric_cursor_rejects_non_numeric_writers(self):
        actions = [
            {"action": "setState", "bind": "x", "value": "bad"},
            {"action": "setState", "path": "/x", "value": {}},
            {"action": "applyPreset", "values": {"x": None}},
            {"action": "toggleState", "bind": "x"},
        ]
        widgets = [
            {"type": "SegmentedControl", "props": {"bind": "x", "options": [{"value": "bad"}]}},
            {"type": "Toggle", "props": {"bind": "x"}},
            {"type": "PixelNodes", "props": {"bind": "x", "nodes": [{"id": "a"}]}},
            {"type": "PresetBar", "props": {"presets": [{"id": "a", "values": {"x": "bad"}}]}},
            *({"type": "Badge", "on": {"click": action}} for action in actions),
        ]
        for widget in widgets:
            for axis in ("t", "x"):
                with self.subTest(widget=widget, axis=axis):
                    with self.assertRaises(IuiError) as err:
                        validate_spec(plot_spec(extra={"control": widget}, xVar=axis, formula=axis))
                    self.assertEqual(err.exception.code, "INVALID_PROP")
        tabs = {"type": "Tabs", "props": {"bind": "x", "tabs": [{"id": "a", "child": "panel"}]}}
        spec = plot_spec(extra={"tabs": tabs})
        spec["elements"]["panel"] = {"type": "Text"}
        with self.assertRaises(IuiError):
            validate_spec(spec)

    def test_cursor_checks_dependent_readouts_even_without_slider(self):
        for formula in ("1 / x", "1 / (x - 2)", "sqrt(x - 1)"):
            with self.subTest(formula=formula):
                with self.assertRaises(IuiError) as err:
                    validate_spec(plot_spec(extra={"readout": readout(formula)}))
                self.assertEqual(err.exception.code, "FORMULA_DOMAIN_ERROR")
        indirect = plot_spec(extra={"readout": readout("1 / scale")})
        indirect["derived"] = {"scale": "x - 2"}
        with self.assertRaises(IuiError) as err:
            validate_spec(indirect)
        self.assertEqual(err.exception.code, "FORMULA_DOMAIN_ERROR")

    def test_valid_readout_and_slider_clamping(self):
        validate_spec(plot_spec(xVar="x", formula="x * 2", extra={"out": readout("x + 1")}))
        slider = {"type": "Slider", "props": {"bind": "x", "min": 1, "max": 8, "step": 1}}
        validate_spec(plot_spec(extra={"out": readout("1 / x"), "slider": slider}))
        validate_spec(plot_spec(formula="1 / (t - 5)", allowDiscontinuity=True))
        validate_spec({"version": 2, "root": "p", "elements": {
            "p": {"type": "Plot", "props": {"values": [None, 1, None, 2]}},
        }})

    def test_numeric_grids_include_initial_and_patch_values_between_steps(self):
        y = {"type": "Slider", "props": {"bind": "y", "min": 0, "max": 10, "step": 1}}
        cases = [
            (0, {}),
            (5, {"preset": {"type": "PresetBar", "props": {"presets": [{"id": "p", "values": {"x": 0}}]}}}),
            (5, {"set": {"type": "Badge", "on": {"click": {"action": "setState", "path": "/x", "value": 0}}}}),
            (5, {"seg": {"type": "SegmentedControl", "props": {"bind": "x", "options": [{"value": 0}]}}}),
        ]
        for initial, writer in cases:
            with self.subTest(initial=initial, writer=writer):
                doc = plot_spec(xMin=1, extra={"y": y, "out": readout("1 / (x + y)"), **writer})
                doc["state"] = {"x": initial, "y": 5}
                with self.assertRaises(IuiError) as err:
                    validate_spec(doc)
                self.assertEqual(err.exception.code, "FORMULA_DOMAIN_ERROR")
                doc["elements"]["out"] = readout("1 / (x + y + 1)")
                validate_spec(doc)

        x = {"type": "Slider", "props": {"bind": "x", "min": 0, "max": 8, "step": 2}}
        doc = plot_spec(extra={"x": x, "y": y, "out": readout("1 / ((x - 5) * (x - 5) + y)")})
        doc["state"]["y"] = 5
        with self.assertRaises(IuiError) as err:
            validate_spec(doc)
        self.assertEqual(err.exception.code, "FORMULA_DOMAIN_ERROR")
