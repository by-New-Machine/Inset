"""Parameter grids shared by the Blueprint catalog, validation and live drawings."""

from __future__ import annotations

from typing import Any, NamedTuple

from .ast_eval import FP_SCALE, is_real_number
from .errors import IuiError


class Control(NamedTuple):
    initial: float
    minimum: float
    maximum: float
    step: float

    def accepts(self, value: Any) -> bool:
        if not is_real_number(value) or not self.minimum <= value <= self.maximum:
            return False
        point = round(value * FP_SCALE)
        offset = point - round(self.minimum * FP_SCALE)
        return point / FP_SCALE == value and offset % round(self.step * FP_SCALE) == 0


class Figure(NamedTuple):
    title: str
    title_en: str
    controls: dict[str, Control]


FIGURES = {
    "radii": Figure("Вложенные радиусы", "Nested radii", {
        "outer": Control(16, 4, 32, 1),
        "inset": Control(4, 0, 24, 1),
    }),
    "spring": Figure("Пружина", "Spring", {
        "stiffness": Control(180, 20, 500, 1),
        "damping": Control(8, 1, 60, 1),
        "mass": Control(1, 0.5, 3, 0.1),
    }),
    "ease": Figure("Движение панели", "Sheet motion", {
        "x1": Control(0.32, 0, 1, 0.01),
        "y1": Control(0.72, -0.25, 1.25, 0.01),
        "x2": Control(0, 0, 1, 0.01),
        "y2": Control(1, -0.25, 1.25, 0.01),
        "duration": Control(400, 100, 1200, 10),
    }),
}


def figure_for(name: Any, path: str) -> Figure:
    if not isinstance(name, str) or name not in FIGURES:
        raise IuiError("INVALID_PROP", path, "Unknown Blueprint figure", f"Use one of: {', '.join(FIGURES)}.")
    return FIGURES[name]


def prepare_figure(p: dict[str, Any], path: str) -> None:
    if "steps" in p or "formulas" in p:
        raise IuiError("INVALID_PROP", path, "Mixed Blueprint modes", "Choose steps or a figure.")
    if "title" in p and (not isinstance(p["title"], str) or not p["title"].strip()):
        raise IuiError("INVALID_PROP", f"{path}.title", "Invalid figure title", "Pass a non-empty string.")
    figure = figure_for(p.get("figure"), f"{path}.figure")
    values = p.get("params", {})
    if not isinstance(values, dict) or values.keys() - figure.controls.keys():
        names = ", ".join(figure.controls)
        raise IuiError("INVALID_PROP", f"{path}.params", "Invalid figure parameters", f"Use an object with any of: {names}.")
    controls = {}
    for key, control in figure.controls.items():
        value = values.get(key, control.initial)
        if not control.accepts(value):
            raise IuiError(
                "INVALID_PROP", f"{path}.params.{key}", f"Invalid {key}",
                f"Use a number from {control.minimum} to {control.maximum} in steps of {control.step}.",
            )
        controls[key] = {"value": value, "min": control.minimum, "max": control.maximum, "step": control.step}
    p["_controls"] = controls
    p["_titles"] = [figure.title, figure.title_en]
