"""Shared v1 and v2 JSON spec fixtures and HTML assertions for tests."""

from __future__ import annotations

import json
from typing import Any

SAMPLE_SPEC: dict[str, Any] = {
    "title": "ROUTING · PR #16",
    "hint": "click tier · switch route",
    "footer": "quality > speed > cost",
    "footer_meta": "a1b2c3d",
    "views": [
        {
            "id": "arch",
            "label": "architecture",
            "kind": "interactive",
            "scenarios": [
                {"id": "balanced", "label": "standard / policy", "primary": "primary", "secondary": ["fast"]},
                {"id": "audit", "label": "strict audit", "primary": "audit", "secondary": ["primary"]},
            ],
            "items": [
                {
                    "id": "fast", "key": "tier-fast", "accent": "standard",
                    "title": "Fast Tier", "subtitle": "provider-a · workhorse",
                    "metrics": [{"label": "cost", "value": 4}, {"label": "depth", "value": 6}],
                    "note": "Обычные задачи и стандартное ревью.",
                },
                {
                    "id": "primary", "key": "tier-primary", "accent": "main · follow-up",
                    "title": "Primary Tier · high", "subtitle": "provider-a + provider-b",
                    "metrics": [{"label": "cost", "value": 7}, {"label": "depth", "value": 9}],
                    "note": "Архитектура, дебаг и все повторные раунды.",
                },
                {
                    "id": "audit", "key": "tier-audit", "accent": "round 1 audit (~5%)",
                    "title": "Audit Tier · high", "subtitle": "read-only audit pair",
                    "metrics": [{"label": "cost", "value": 10}, {"label": "depth", "value": 10}],
                    "note": "Только первый аудит критичных систем.",
                },
            ],
        },
        {
            "id": "diff", "label": "before / after", "kind": "diff",
            "before": {"tag": "BEFORE · policy.md", "lines": ["audit: <= 5-10%", "no round-1-only lock"], "caption": "размытая граница"},
            "after": {"tag": "AFTER · a1b2c3d", "lines": ["audit: ~5% round 1 only", "follow-up -> primary high"], "caption": "чёткий периметр"},
        },
        {
            "id": "cost", "label": "cost", "kind": "table", "bracket": "WHAT THE RESEARCH COST",
            "columns": ["Agent", "Tokens", "Calls", "Time"],
            "rows": [["Inks and paper", "115,207", "120", "16m"], ["Naming the patterns", "186,716", "112", "18m"]],
            "total": ["Total", "301,923", "232", "~34m"],
        },
        {
            "id": "flow", "label": "flow", "kind": "blueprint", "bracket": "AI IS AN AMPLIFIER",
            "steps": [{"label": "your taste", "bars": [1, 2, 4, 2, 1]}, {"label": "AI"}, {"label": "amplified", "bars": [4, 8, 10, 8, 4]}],
            "formulas": ["inner = outer - inset", "12px = 16px - 4px"],
        },
    ],
}


def assert_exported_html(tc: Any, html: str, *, mode: str = "standalone", is_v2: bool = True) -> None:
    """Assert offline CSP, dark palette, and mode-specific metadata on exported HTML."""
    tc.assertIn("<!doctype html>", html.lower())
    tc.assertIn('<meta name="color-scheme" content="dark"', html)
    tc.assertIn("color-scheme: dark;", html)
    tc.assertNotIn("color-scheme: light dark", html)
    tc.assertNotIn("const darkMq", html)
    tc.assertNotIn("#1e50e2", html)
    tc.assertIn("#1a8cff", html)
    tc.assertIn("default-src 'none'", html)
    tc.assertIn("base-uri 'none'", html)
    tc.assertIn("form-action 'none'", html)
    tc.assertNotIn("http://", html.replace("http://www.w3.org/2000/svg", ""))
    tc.assertNotIn("https://", html)
    tc.assertNotIn(".innerHTML", html)
    if not is_v2:
        return
    if mode == "standalone":
        tc.assertIn('<meta name="theme-color" content="#0a0b0a"', html)
        tc.assertEqual(html.count('name="theme-color"'), 1)
        tc.assertIn("background: #0a0b0a;", html)
    else:
        tc.assertNotIn('name="theme-color"', html)
        tc.assertIn("@media (prefers-color-scheme: light)", html)
    marker = '<script type="application/json" id="iui-v2-data">'
    tc.assertIn(marker, html)
    raw_json = html.split(marker, 1)[1].split("</script>", 1)[0]
    tc.assertNotIn("\u2028", raw_json)
    tc.assertNotIn("\u2029", raw_json)
    parsed = json.loads(raw_json)
    tc.assertEqual(parsed.get("version"), 2)


def make_v2_demo_spec() -> dict[str, Any]:
    """Primary 2-tab v2 demo exercising pixel blueprint + reactive AST simulator."""
    return {
        "version": 2,
        "title": "INSET V2 · PIXEL BLUEPRINT & REACTIVE SIM",
        "state": {"tab": "pipe", "stage": "spec", "hit": 75, "rps": 800, "showDetails": True},
        "derived": {
            "miss": "1 - hit / 100",
            "dbQps": "rps * miss",
            "latMs": "4 + miss * (42 + 0.045 * dbQps)",
            "satPct": "min(100, 100 * dbQps / 500)",
            "headroom": "max(0, 100 - satPct)",
        },
        "root": "app",
        "elements": {
            "app": {"type": "Stack", "props": {"direction": "vertical", "gap": "md"}, "children": ["tabs"]},
            "tabs": {
                "type": "Tabs",
                "props": {
                    "bind": "tab",
                    "tabs": [
                        {"id": "pipe", "label": "pipeline", "bracket": "INSET V2 · PIXEL BLUEPRINT", "provenance": "FACT · OFFLINE", "provenanceKind": "fact", "child": "pipeView"},
                        {"id": "sim", "label": "reactive sim", "bracket": "INSET V2 · REACTIVE SIM", "provenance": "SIM · AST MODEL", "provenanceKind": "sim", "child": "simView"},
                    ],
                },
            },
            "pipeView": {"type": "Stack", "props": {"direction": "vertical", "gap": "md"}, "children": ["pipeStage", "pipeReadout", "card"]},
            "pipeStage": {"type": "Stage", "props": {}, "children": ["pipeHeader", "pipeNodes", "pipeCanvas"]},
            "pipeHeader": {"type": "Stack", "props": {"direction": "horizontal", "gap": "sm", "align": "between"}, "children": ["pipeCaption", "pipeActions"]},
            "pipeCaption": {"type": "Text", "props": {"variant": "caption", "text": "12x12 crispEdges glyphs + 3px square pixel stream"}},
            "pipeActions": {"type": "Stack", "props": {"direction": "horizontal", "gap": "sm", "align": "end"}, "children": ["copyBtn", "toggleDetails"]},
            "copyBtn": {"type": "CopyButton", "props": {"label": "copy spec", "copiedLabel": "copied", "stateKeys": ["stage", "hit", "rps"]}},
            "toggleDetails": {"type": "Toggle", "props": {"label": "details", "bind": "showDetails", "onLabel": "shown", "offLabel": "hidden"}},
            "pipeNodes": {
                "type": "PixelNodes",
                "props": {
                    "bind": "stage",
                    "nodes": [
                        {"id": "spec", "icon": "spec", "label": "01 SPEC", "tag": "flat v2 json"},
                        {"id": "guard", "icon": "guard", "label": "02 GUARD", "tag": "ast + csp"},
                        {"id": "pixel", "icon": "pixel", "label": "03 PIXEL", "tag": "svg + lut"},
                        {"id": "t3", "icon": "t3", "label": "04 EMBED", "tag": "native tokens"},
                    ],
                },
            },
            "pipeCanvas": {
                "type": "PixelCanvas",
                "props": {
                    "preset": "flow", "focusBind": "stage",
                    "focusMap": {"spec": 0.125, "guard": 0.375, "pixel": 0.625, "t3": 0.875},
                    "caption": "LUT: 4-step mono + 1 blue", "showControls": True,
                },
            },
            "pipeReadout": {"type": "Grid", "visible": {"path": "/showDetails", "eq": True}, "props": {"columns": 2, "gap": "lg"}, "children": ["stageCopy", "stageMatrix"]},
            "stageCopy": {"type": "Stack", "props": {"direction": "vertical", "gap": "sm"}, "children": ["stageTitle", "stageSub", "stageNote"]},
            "stageTitle": {
                "type": "Text",
                "props": {
                    "variant": "title", "bind": "stage",
                    "stateMap": {
                        "spec": "Flat catalog spec { root, elements, state }",
                        "guard": "Strict validator & zero-eval prefix AST",
                        "pixel": "Crisp pixel graphics on monochrome + blue",
                        "t3": "Native embedded render (dark)",
                    },
                },
            },
            "stageSub": {
                "type": "Text",
                "props": {
                    "variant": "subtitle", "bind": "stage",
                    "stateMap": {
                        "spec": "flat catalog pattern · single source of truth",
                        "guard": "strict validation discipline · fixed-point 1e6 grid",
                        "pixel": "crispEdges bitmaps + pixelated canvas",
                        "t3": "transparent body · :root tokens · 320px + 728px",
                    },
                },
            },
            "stageNote": {
                "type": "Text",
                "props": {
                    "variant": "note", "bind": "stage",
                    "stateMap": {
                        "spec": "Strict component catalog with top-level visible/on.",
                        "guard": "Unknown types fail with repairable JSON codes.",
                        "pixel": "12x12 ASCII bitmaps and low-res LUT streams.",
                        "t3": "Adapts to host theme variables with offline CSP.",
                    },
                },
            },
            "stageMatrix": {
                "type": "Matrix",
                "props": {"rows": [{"label": "safety", "value": 10, "text": "10/10"}, {"label": "compact", "value": 9, "text": "9/10"}, {"label": "offline", "value": 10, "text": "0 req"}]},
            },
            "card": {
                "type": "Flashcard",
                "props": {
                    "badge": "CHECK", "front": "Why pre-validate slider grids at ×1e6?",
                    "back": "Integer stepping avoids 0.1 + 0.2 drift and catches poles before HTML leaves Python.",
                    "hint": "click to reveal",
                },
            },
            "simView": {"type": "Stack", "props": {"direction": "vertical", "gap": "md"}, "children": ["presets", "sliders", "simStage", "simTable", "simFoot"]},
            "presets": {
                "type": "PresetBar",
                "props": {
                    "label": "scenario", "hint": "drag curve or sliders · fixed 140 ms scale",
                    "presets": [
                        {"id": "cold", "label": "cold start (15%)", "values": {"hit": 15, "rps": 600}},
                        {"id": "steady", "label": "steady (75%)", "values": {"hit": 75, "rps": 800}},
                        {"id": "spike", "label": "traffic spike", "values": {"hit": 60, "rps": 1600}},
                    ],
                },
            },
            "sliders": {"type": "Grid", "props": {"columns": 2, "gap": "lg"}, "children": ["hitSlider", "rpsSlider"]},
            "hitSlider": {"type": "Slider", "props": {"label": "cache hit rate", "bind": "hit", "min": 0, "max": 95, "step": 1, "unit": "%"}},
            "rpsSlider": {"type": "Slider", "props": {"label": "incoming traffic", "bind": "rps", "min": 100, "max": 2000, "step": 50, "keyStep": 50, "unit": " req/s"}},
            "simStage": {"type": "Stage", "props": {}, "children": ["simBody"]},
            "simBody": {"type": "Grid", "props": {"columns": 2, "gap": "lg"}, "children": ["simPlot", "simKpis"]},
            "simPlot": {
                "type": "Plot",
                "props": {"title": "p95 latency (ms) vs cache hit rate", "formula": "latMs", "xVar": "hit", "bindX": "hit", "xMin": 0, "xMax": 95, "yMin": 0, "yMax": 140, "samples": 48, "xUnit": "%", "yUnit": " ms"},
            },
            "simKpis": {"type": "Stack", "props": {"direction": "vertical", "gap": "md"}, "children": ["kpiRow", "satGrid"]},
            "kpiRow": {"type": "Grid", "props": {"columns": 3, "gap": "sm"}, "children": ["kpiLat", "kpiDb", "kpiHead"]},
            "kpiLat": {"type": "Metric", "props": {"label": "p95 latency", "formula": "latMs", "unit": " ms", "precision": 0, "accent": True}},
            "kpiDb": {"type": "Metric", "props": {"label": "db load", "formula": "dbQps", "unit": " q/s", "precision": 0}},
            "kpiHead": {"type": "Metric", "props": {"label": "db headroom", "formula": "headroom", "unit": "%", "precision": 0, "accentWhen": "satPct >= 100"}},
            "satGrid": {
                "type": "PixelGrid",
                "props": {"mode": "saturation", "cols": 10, "rows": 4, "label": "db saturation (cap 500 q/s)", "valueFormula": "satPct", "peakFormula": "dbQps > 500", "peakLabel": "100% · cap", "unit": "%"},
            },
            "simTable": {
                "type": "Table",
                "props": {
                    "columns": ["Profile (AST)", "Hit", "RPS", "DB q/s", "p95 ms"],
                    "align": ["left", "right", "right", "right", "right"],
                    "sortable": True,
                    "rows": [
                        ["Cold start", "15%", "600", "510", "59"],
                        ["Steady", "75%", "800", "200", "17"],
                        ["Traffic spike", "60%", "1600", "640", "32"],
                        {"highlight": True, "cells": ["Current slider", {"formula": "hit", "unit": "%", "precision": 0}, {"formula": "rps", "precision": 0}, {"formula": "dbQps", "precision": 0}, {"formula": "latMs", "precision": 0}]},
                    ],
                },
            },
            "simFoot": {"type": "Stack", "props": {"direction": "horizontal", "gap": "md"}, "children": ["formulaVal", "simBadge"]},
            "formulaVal": {"type": "FormulaValue", "props": {"label": "AST p95:", "formula": "latMs", "unit": " ms", "precision": 1}},
            "simBadge": {"type": "Badge", "props": {"text": "SIM · illustrative model", "tone": "sim"}},
        },
    }


def make_extra_components_spec() -> dict[str, Any]:
    """Covers remaining v2 catalog components (Topbar, SegmentedControl, Diff, Blueprint, PixelIcon, bitmap PixelGrid, Canvas presets)."""
    return {
        "version": 2,
        "title": "EXTRA COMPONENTS",
        "state": {"mode": "a", "speed": 1.5},
        "root": "root",
        "elements": {
            "root": {"type": "Stack", "props": {"direction": "vertical", "gap": "md", "wrap": False}, "children": ["top", "seg", "ico", "diff", "bp", "bm", "cQ", "cM", "cP"]},
            "top": {"type": "Topbar", "props": {"bracket": "COVERAGE", "provenance": "FACT", "provenanceKind": "fact", "rightChild": "btnAct"}},
            "btnAct": {"type": "Badge", "on": {"click": {"action": "setState", "bind": "mode", "value": "b"}}, "props": {"text": "switch", "tone": "neutral"}},
            "seg": {"type": "SegmentedControl", "props": {"label": "mode", "bind": "mode", "variant": "pill", "options": [{"value": "a", "label": "Alpha"}, {"value": "b", "label": "Beta"}]}},
            "ico": {"type": "PixelIcon", "on": {"click": {"action": "copyText", "text": "ok"}}, "props": {"icon": "lock", "size": "lg", "label": "Lock icon"}},
            "diff": {"type": "Diff", "props": {"before": {"tag": "OLD", "lines": ["a = 1"]}, "after": {"tag": "NEW", "lines": ["a = 2"], "caption": "fixed"}}},
            "bp": {"type": "Blueprint", "props": {"steps": [{"label": "In", "bars": [2, 5]}, {"label": "Out"}], "formulas": ["y = x + 1"]}},
            "bm": {"type": "PixelGrid", "props": {"mode": "bitmap", "cols": 4, "rows": 2, "label": "LUT bitmap", "cells": [[0, 1, 2, 3], [3, 2, 1, 0]]}},
            "cQ": {"type": "PixelCanvas", "props": {"preset": "queue", "rateFormula": "speed", "width": 120, "height": 12}},
            "cM": {"type": "PixelCanvas", "props": {"preset": "memory", "width": 120, "height": 12}},
            "cP": {"type": "PixelCanvas", "props": {"preset": "packets", "width": 120, "height": 12}},
        },
    }


def make_browser_examples() -> dict[str, dict[str, Any]]:
    """Mixed documents for the renderer's offline browser checks."""
    drawings = {
        "version": 2, "root": "bundle", "lang": "en",
        "elements": {
            "bundle": {"type": "Stack", "children": ["top", "tabs", "old"]},
            "top": {"type": "Topbar", "props": {"bracket": "Motion", "rightChild": "copy"}},
            "copy": {"type": "Badge", "props": {"text": "Test"}},
            "tabs": {"type": "Tabs", "props": {"tabs": [
                {"id": "one", "label": "Geometry", "child": "one"},
                {"id": "two", "label": "Spring", "child": "two"},
                {"id": "three", "label": "Motion", "child": "three"},
                {"id": "other", "label": "Another", "child": "other"},
            ]}},
            "one": {"type": "Blueprint", "props": {"figure": "radii", "params": {"inset": 7}}},
            "two": {"type": "Blueprint", "props": {"figure": "spring", "params": {"damping": 20, "stiffness": 100}}},
            "three": {"type": "Blueprint", "props": {"figure": "ease", "params": {"y1": -0.25, "y2": 1.25}}},
            "other": {"type": "Blueprint", "props": {"figure": "radii"}},
            "old": {"type": "Blueprint", "props": {"steps": [{"label": "One"}, {"label": "Two"}]}},
        },
    }
    plots = {
        "version": 2, "root": "root", "state": {"x": 0.25, "k": 1.5, "cursor": 0.1234, "tail": 1},
        "derived": {"wait": "x * k"},
        "elements": {
            "root": {"type": "Stack", "children": [
                "x", "k", "model", "pole", "series", "flat", "single", "precise", "startGap", "free", "result", "partial", "timeline",
            ]},
            "x": {"type": "Slider", "props": {"bind": "x", "min": 0, "max": 1, "step": 0.125}},
            "k": {"type": "Slider", "props": {"bind": "k", "min": 0.5, "max": 2, "step": 0.5, "precision": 2}},
            "model": {"type": "Plot", "props": {"formula": "wait", "xVar": "x", "bindX": "x", "xMin": 0, "xMax": 1, "yMin": 0, "yMax": 2, "yUnit": " мс"}},
            "pole": {"type": "Plot", "props": {"formula": "1 / (t - 0.5)", "xVar": "t", "bindX": "x", "xMin": 0, "xMax": 1, "yMin": -10, "yMax": 10}},
            "series": {"type": "Plot", "props": {"values": [None, 0.3, 0, None, -0.2, 0.1], "labels": ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб"], "yUnit": "мс"}},
            "flat": {"type": "Plot", "props": {"values": [5, 5, None], "yUnit": "%"}},
            "single": {"type": "Plot", "props": {"values": [0]}},
            "precise": {"type": "Plot", "props": {
                "values": [999999999.123456, 999999999.123457], "yUnit": "%",
                "labels": ["До", "Очень длинная последняя подпись, которая заведомо шире экрана телефона"],
            }},
            "startGap": {"type": "Plot", "props": {
                "formula": "1 / (t - 0.25)", "xVar": "t", "bindX": "x", "allowDiscontinuity": True,
                "xMin": 0, "xMax": 1, "yMin": -10, "yMax": 10,
            }},
            "free": {"type": "Plot", "props": {
                "formula": "t", "xVar": "t", "bindX": "cursor", "xMin": 0, "xMax": 1, "yMin": 0, "yMax": 1,
            }},
            "result": {"type": "FormulaValue", "props": {"formula": "cursor * 1000"}},
            "partial": {"type": "Slider", "props": {"bind": "tail", "min": 0, "max": 1, "step": 0.3}},
            "timeline": {"type": "Plot", "props": {
                "title": "Latency", "values": list(range(14)),
                "labels": [f"2026-12-{day} 09:00" for day in range(14, 28)],
            }},
        },
    }
    listing = {
        "template": "list",
        "title": "Заметки",
        "items": [
            {"title": "Поля", "summary": "Сетка", "group": "Экран", "detail": "Внешний отступ 16 px."},
            {"title": "Размер", "summary": "Шрифт", "group": "Экран", "detail": "Основной текст 14 px."},
            {"title": "Размер", "summary": "Кнопка", "group": "Действия", "detail": "Высота от 44 px."},
        ],
    }
    return {
        "demo.html": make_v2_demo_spec(),
        "clock.html": {
            "version": 2, "root": "streams", "lang": "en",
            "elements": {
                "streams": {"type": "Stack", "children": ["slow", "fast"]},
                "slow": {"type": "PixelCanvas", "props": {"preset": "flow"}},
                "fast": {"type": "PixelCanvas", "props": {"preset": "flow"}},
            },
        },
        "extra.html": make_extra_components_spec(),
        "plot-readings.html": plots,
        "drawings.html": drawings,
        "reading-drawings.html": make_reading_drawings(),
        "reading-sources.html": make_reading_drawings(with_sources=True),
        "tpl-list.html": listing,
        "list-details.html": make_list_details(),
    }


def make_reading_drawings(with_sources: bool = False) -> dict[str, Any]:
    sections = {"radii": "Скругления", "spring": "Пружина", "ease": "Выезд панели", "plot": "Задержка"}
    tabs = [{"id": key, "label": label, "child": key} for key, label in sections.items()]
    if with_sources:
        for tab in tabs:
            tab["provenanceKind"] = "sim"
        tabs[-1]["provenance"] = "Пример"
    return {
        "version": 2, "root": "menu", "title": "Примеры", "lang": "ru",
        "elements": {
            "menu": {"type": "Tabs", "props": {"layout": "list", "tabs": tabs}},
            "radii": {"type": "Blueprint", "props": {"figure": "radii"}},
            "spring": {"type": "Blueprint", "props": {"figure": "spring"}},
            "ease": {"type": "Blueprint", "props": {"figure": "ease"}},
            "plot": {"type": "Plot", "props": {"title": "Время ответа", "values": [5, 7]}},
        },
    }


def make_list_details() -> dict[str, Any]:
    """Two linked views, a nested list and enough rows to test actual scroll restoration."""
    tabs = [{"id": f"r{i}", "label": f"Entry {i}", "summary": f"Kind {i % 2}", "child": f"n{i}"} for i in range(32)]
    tabs[3]["child"] = "nested"
    tabs[25]["child"] = "plot"
    return {
        "version": 2, "root": "bundle", "lang": "en", "state": {"current": "r3", "a": 1, "b": 2},
        "elements": {
            **{f"n{i}": {"type": "Text", "props": {"text": f"Text {i}"}} for i in range(32) if i not in (1, 3, 25, 30)},
            "n30": {"type": "Stack", "props": {"surface": "panel"}, "children": ["blank", "series"]},
            "blank": {"type": "Topbar", "props": {"bracket": "   "}},
            "series": {"type": "Plot", "props": {"values": [3, 2, 1]}},
            "n1": {"type": "Stack", "props": {"surface": "panel"}, "children": ["heading", "controls"]},
            "heading": {"type": "Topbar", "props": {"bracket": "Entry 1"}},
            "controls": {"type": "Grid", "props": {"columns": 2}, "children": ["a", "b"]},
            "a": {"type": "Slider", "props": {"label": "Photos", "bind": "a", "min": 0, "max": 10}},
            "b": {"type": "Slider", "props": {"label": "Average size", "bind": "b", "min": 0, "max": 10}},
            "bundle": {"type": "Stack", "children": ["tabs", "output", "reset"]},
            "tabs": {"type": "Tabs", "props": {"layout": "list", "bind": "current", "tabs": tabs}},
            "nested": {"type": "Tabs", "props": {
                "layout": "list", "tabs": [{"id": "inside", "label": "Inside", "child": "note"}],
            }},
            "note": {"type": "Text", "props": {"text": "Text"}},
            "plot": {"type": "Plot", "props": {"values": [4, 1, 7], "title": "Timing"}},
            "output": {"type": "Text", "props": {"variant": "mono", "bind": "current", "stateMap": {"r3": "Three", "r25": "Chart"}}},
            "reset": {"type": "PresetBar", "props": {"presets": [{"id": "r3", "label": "Reset", "values": {"current": "r3"}}]}},
        },
    }
