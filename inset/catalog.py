"""Single-source component catalog for Intelligent UI v2 and --catalog CLI output."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class ComponentSpec:
    name: str
    category: str
    summary: str
    allowed_props: frozenset[str]
    allows_children: bool = False


CATALOG: dict[str, ComponentSpec] = {
    # Layout & Structure
    "Topbar": ComponentSpec(
        "Topbar", "layout",
        "Topbar(bracket, provenance?, provenanceKind?:fact|estimate|sim, rightChild?)",
        frozenset({"bracket", "provenance", "provenanceKind", "rightChild"}),
    ),
    "Stack": ComponentSpec(
        "Stack", "layout",
        "Stack(direction?:vertical|horizontal, gap?:sm|md|lg, align?:start|center|end|between, wrap?:bool, surface?:panel) [children]",
        frozenset({"direction", "gap", "align", "wrap", "surface"}),
        True,
    ),
    "Grid": ComponentSpec(
        "Grid", "layout",
        "Grid(columns?:1..4, gap?:sm|md|lg) [children]",
        frozenset({"columns", "gap"}),
        True,
    ),
    "Stage": ComponentSpec(
        "Stage", "layout",
        "Stage(caption?) [children] — sharp 0px canvas with flush viewfinder brackets",
        frozenset({"caption"}),
        True,
    ),
    "Tabs": ComponentSpec(
        "Tabs", "layout",
        "Tabs(bind?, layout?:tabs|list, tabs:[{id,label,summary?,group?,bracket?,provenance?,provenanceKind?,child}])",
        frozenset({"bind", "layout", "tabs"}),
    ),
    # Controls & State
    "Slider": ComponentSpec(
        "Slider", "control",
        "Slider(label, bind, min, max, step, unit?, unitForms?:[one,other]|[one,few,many], keyStep?, precision?)",
        frozenset({"label", "bind", "min", "max", "step", "unit", "unitForms", "keyStep", "precision"}),
    ),
    "SegmentedControl": ComponentSpec(
        "SegmentedControl", "control",
        "SegmentedControl(bind, options:[{value,label}], label?, variant?:pill|preset)",
        frozenset({"bind", "options", "label", "variant"}),
    ),
    "Toggle": ComponentSpec(
        "Toggle", "control",
        "Toggle(label, bind, onLabel?, offLabel?)",
        frozenset({"label", "bind", "onLabel", "offLabel"}),
    ),
    "PresetBar": ComponentSpec(
        "PresetBar", "control",
        "PresetBar(presets:[{id,label,values:{...}}], label?, hint?)",
        frozenset({"presets", "label", "hint"}),
    ),
    "CopyButton": ComponentSpec(
        "CopyButton", "control",
        "CopyButton(label, copiedLabel?, text?, stateKeys?:[...])",
        frozenset({"label", "copiedLabel", "text", "stateKeys"}),
    ),
    # Data & Reactive Readouts
    "Metric": ComponentSpec(
        "Metric", "data",
        "Metric(label?, value?|formula?, unit?, unitForms?:[one,other]|[one,few,many], precision?, accent?:bool, accentWhen?:formula)",
        frozenset({"label", "value", "formula", "unit", "unitForms", "precision", "accent", "accentWhen"}),
    ),
    "FormulaValue": ComponentSpec(
        "FormulaValue", "data",
        "FormulaValue(formula, label?, unit?, unitForms?:[one,other]|[one,few,many], precision?, prefix?, suffix?)",
        frozenset({"formula", "label", "unit", "unitForms", "precision", "prefix", "suffix"}),
    ),
    "Badge": ComponentSpec(
        "Badge", "data",
        "Badge(text, tone?:fact|estimate|sim|neutral)",
        frozenset({"text", "tone"}),
    ),
    "Text": ComponentSpec(
        "Text", "data",
        "Text(variant?:title|subtitle|note|mono|caption, text? | bind+stateMap)",
        frozenset({"variant", "text", "bind", "stateMap"}),
    ),
    "Matrix": ComponentSpec(
        "Matrix", "data",
        "Matrix(rows:[{label, value?(0..10)|formula?, text?}])",
        frozenset({"rows"}),
    ),
    "Table": ComponentSpec(
        "Table", "data",
        "Table(columns:[...], rows:[[cell]|{cells,highlight?}], align?, total?, sortable?, filterable?)",
        frozenset({"columns", "rows", "align", "total", "sortable", "filterable"}),
    ),
    "Diff": ComponentSpec(
        "Diff", "data",
        "Diff(before:{tag,lines,caption?}, after:{tag,lines,caption?})",
        frozenset({"before", "after"}),
    ),
    "Blueprint": ComponentSpec(
        "Blueprint", "data",
        "Blueprint(steps:[{label,bars?}], formulas?:[...]) or Blueprint(figure:radii|spring|ease, params?, title?)",
        frozenset({"steps", "formulas", "figure", "params", "title"}),
    ),
    "Plot": ComponentSpec(
        "Plot", "data",
        "Plot(values:[number|null], labels?, yUnit?, title?) for ordered observations, or "
        "Plot(formula, xVar, xMin, xMax, yMin, yMax, samples?, bindX?, xUnit?, yUnit?, title?, allowDiscontinuity?)",
        frozenset({"values", "labels", "formula", "xVar", "xMin", "xMax", "yMin", "yMax", "samples", "bindX", "xUnit", "yUnit", "title", "allowDiscontinuity"}),
    ),
    "Flashcard": ComponentSpec(
        "Flashcard", "data",
        "Flashcard(front, back, hint?, badge?)",
        frozenset({"front", "back", "hint", "badge"}),
    ),
    # Pixel Layer
    "PixelIcon": ComponentSpec(
        "PixelIcon", "pixel",
        "PixelIcon(icon?|bitmap?, size?:sm|md|lg, label?)",
        frozenset({"icon", "bitmap", "size", "label"}),
    ),
    "PixelNodes": ComponentSpec(
        "PixelNodes", "pixel",
        "PixelNodes(bind, nodes:[{id,icon?|bitmap?,label,tag?}])",
        frozenset({"bind", "nodes"}),
    ),
    "PixelGrid": ComponentSpec(
        "PixelGrid", "pixel",
        "PixelGrid(cols, rows, mode?:saturation|bitmap, valueFormula?, peakFormula?, peakLabel?, cells?, label?, unit?)",
        frozenset({"cols", "rows", "mode", "valueFormula", "peakFormula", "peakLabel", "cells", "label", "unit"}),
    ),
    "PixelCanvas": ComponentSpec(
        "PixelCanvas", "pixel",
        "PixelCanvas(preset:flow|queue|memory|packets, focusBind?, focusMap?, rateFormula?, width?, height?, caption?, showControls?)",
        frozenset({"preset", "focusBind", "focusMap", "rateFormula", "width", "height", "caption", "showControls"}),
    ),
}

V1_KINDS = frozenset({"interactive", "diff", "table", "blueprint"})
V2_ROOT_KEYS = ("version", "title", "lang", "state", "derived", "root", "elements")
RESERVED_TOP_KEYS = frozenset({"visible", "on", "repeat"})
ELEMENT_TOP_KEYS = frozenset({"type", "props", "children", "visible", "on"})
TONES = frozenset({"fact", "estimate", "sim", "neutral"})
CANVAS_PRESETS = frozenset({"flow", "queue", "memory", "packets"})


def format_catalog() -> str:
    lines = [
        "# Inset component catalog (version 2)",
        "# Root schema: { version: 2, title, lang?: ru|en, state?, derived?, root, elements: { id: { type, props?, children?, visible?, on? } } }",
        "# Top-level element keys (never inside props): visible, on. Actions: setState, toggleState, applyPreset, copyText.",
        "# Formula ops: + - * / % ^ == != < <= > >= sqrt floor ceil round abs ln log10 exp min max clamp if.",
    ]
    for spec in CATALOG.values():
        lines.append(f"- {spec.name} [{spec.category}]: {spec.summary}")
    return "\n".join(lines) + "\n"


def format_catalog_json() -> str:
    from .templates import templates_catalog_json

    payload: dict[str, Any] = {
        "schemaVersion": 2,
        "id": "iui-v2-catalog",
        "rootKeys": V2_ROOT_KEYS,
        "elementKeys": sorted(ELEMENT_TOP_KEYS),
        "actions": ["setState", "toggleState", "applyPreset", "copyText"],
        "formulaOps": [
            "+", "-", "*", "/", "%", "^", "==", "!=", "<", "<=", ">", ">=",
            "sqrt", "floor", "ceil", "round", "abs", "ln", "log10", "exp", "min", "max", "clamp", "if",
        ],
        "tones": sorted(TONES),
        "canvasPresets": sorted(CANVAS_PRESETS),
        "components": {
            name: {
                "category": spec.category,
                "allowsChildren": spec.allows_children,
                "allowedProps": sorted(spec.allowed_props),
                "summary": spec.summary,
            }
            for name, spec in CATALOG.items()
        },
        "templates": templates_catalog_json(),
    }
    return json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
