"""Intelligent UI v2 HTML document assembler."""

from __future__ import annotations

from typing import Any

from .io_safe import esc, safe_json
from .v1 import CSP_HEADER
from .v2_css import build_v2_css
from .v2_js_controls import JS_CONTROLS
from .v2_js_core import JS_CORE
from .v2_js_ease import JS_EASE
from .v2_js_lab import JS_LAB, JS_PLAYBACK
from .v2_js_list import JS_LIST, JS_SEARCH
from .v2_js_plot import JS_PLOT
from .v2_js_radii import JS_RADII
from .v2_js_spring import JS_SPRING
from .v2_js_visuals import JS_VISUALS
from .v2_js_widgets import JS_WIDGETS, JS_WIDGETS_HEAD, JS_WIDGETS_TAIL

_BUILDERS = {
    "Search": JS_SEARCH, "List": JS_LIST,
    **JS_WIDGETS, **JS_CONTROLS, **JS_VISUALS, "Plot": JS_PLOT,
    "Lab": JS_LAB, "Playback": JS_PLAYBACK, "radii": JS_RADII, "spring": JS_SPRING, "ease": JS_EASE,
}


def _features(spec: dict[str, Any]) -> set[str]:
    # Validation retains only reachable nodes, including hidden tabs and Topbar children.
    features = set()
    for element in spec["elements"].values():
        kind = element["type"]
        props = element["props"]
        if kind == "Slider" or (kind == "Plot" and len(props.get("values", [])) > 1):
            features.add("Stepper")
        if kind == "Table" and props.get("filterable"):
            features.add("Search")
        if kind == "Tabs" and props.get("layout") == "list":
            features.update(("List", "Search"))
        elif kind == "Blueprint" and "figure" in props:
            name = props["figure"]
            features.update(("Lab", name))
            if name in ("spring", "ease"):
                features.add("Playback")
        else:
            features.add(kind)
    if features & {"Tabs", "SegmentedControl", "PixelNodes"}:
        features.add("ChoiceKeys")
    if features & {"Tabs", "SegmentedControl", "PixelNodes", "PresetBar"}:
        features.add("Indicator")
    if features & {"Indicator", "List"}:
        features.add("Feedback")
    return features


def render_v2(spec: dict[str, Any], mode: str = "standalone") -> str:
    title = spec.get("title") or "Inset"
    lang = "en" if spec.get("lang") == "en" else "ru"
    types = _features(spec)
    builders = "\n".join(source for name, source in _BUILDERS.items() if name in types)
    theme_meta = '<meta name="theme-color" content="#0a0b0a" />\n' if mode == "standalone" else ""
    payload_json = safe_json(spec)
    css = build_v2_css(mode, types)

    return f"""<!doctype html>
<html lang="{lang}">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover" />
<meta name="color-scheme" content="dark" />
{theme_meta}<meta http-equiv="Content-Security-Policy" content="{CSP_HEADER}" />
<title>{esc(title)}</title>
<style>
{css}
</style>
</head>
<body>
<main><div class="iui-root" id="iui-root"></div></main>
<script type="application/json" id="iui-v2-data">{payload_json}</script>
<script>
{JS_CORE}
{JS_WIDGETS_HEAD}
{builders}
{JS_WIDGETS_TAIL}
</script>
</body>
</html>
"""
